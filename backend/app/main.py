"""ESPC web app — multi-client wizard + inline-box editor.

  GET  /                      -> editor (uses a session if ?session=, else the bundled sample)
  GET  /wizard                -> upload-your-own-files wizard
  GET  /api/document          -> { blocks, values }            (?session=ID optional)
  POST /api/build             -> multipart upload -> { session } (runs the pipeline on the files)
  POST /api/generate          -> { values } -> <File Name [4]>.docx     (?session=ID optional)

The contract TEMPLATE is fixed (the DCP-1 ESPC agreement, constant across clients); the wizard
uploads the SOURCE documents (LoA, Annex, Schedule, IGA, Stakeholders). Each layer runs only if its
source was provided, so partial uploads still work (missing fields stay 'needs input').

Run:  cd backend && ./.venv/bin/python -m uvicorn app.main:app --port 8000
"""

from __future__ import annotations

import io
import re
import tempfile
import uuid
import zipfile
from dataclasses import replace
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from lxml import etree

from espc.assembly.assemble import assemble
from espc.common import ai, paths
from espc.common.docx_markers import scan_markers
from espc.common.pdftext import extract_text
from espc.fill import (
    fill_annex, fill_generation, fill_iga, fill_loa, fill_schedule,
    fill_stakeholders, fill_userinput, load_people,
)
from espc.fill.base import TEXT
from espc.scope.generate import generate_scope
from espc.matrix.registry import load_registry
from espc.render.docmodel import build_doc_model
from espc.template.anchor import anchor_template

STATIC = Path(__file__).resolve().parent / "static"
app = FastAPI(title="ESPC")
SESSIONS: dict[str, dict] = {}

DEFAULT_DOWNLOAD_NAME = "contract.generated.docx"
_ILLEGAL_FILENAME = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


def _download_name(raw: str) -> str:
    """Turn the user's File Name [4] value into a safe download name. Strips any extension,
    replaces filesystem-illegal characters, forces .docx; falls back to the default if blank."""
    base = _ILLEGAL_FILENAME.sub("_", (raw or "").strip())
    base = re.sub(r"\.docx?$", "", base, flags=re.IGNORECASE).strip(" .")
    return f"{base}.docx" if base else DEFAULT_DOWNLOAD_NAME


def _content_disposition(name: str) -> str:
    """attachment header with an ASCII fallback plus RFC 5987 UTF-8 form (handles non-ASCII names)."""
    ascii_name = _ILLEGAL_FILENAME.sub("_", name.encode("ascii", "ignore").decode())
    if not re.sub(r"\.docx?$", "", ascii_name, flags=re.IGNORECASE).strip(" ."):
        ascii_name = DEFAULT_DOWNLOAD_NAME  # nothing ASCII survived (e.g. all non-Latin) -> generic fallback
    return f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(name)}"


def _status(fv) -> str:
    if fv.needs_user_input:
        return "needs_input"
    if fv.conflicts:
        return "candidate"
    if fv.text or fv.table or fv.image_path:
        return "filled"
    return "empty"


def _values_summary(reg, by_key: dict) -> str:
    """Compact 'Title: value' list of the filled deterministic values, for the scope prompt."""
    lines = []
    for fv in by_key.values():
        if fv.kind == "text" and fv.text and fv.marker in reg.markers:
            lines.append(f"{reg.get(fv.marker).title}: {fv.text}")
    return "\n".join(lines)


def run_pipeline(sources: dict[str, str], out_dir: Path,
                 employer_director: str | None = None,
                 esp_representative: str | None = None,
                 provided: dict[int, str] | None = None,
                 scope_manual: str = "") -> dict:
    """Run the full engine over whichever source files are provided. Returns a session dict."""
    reg = load_registry(paths.MATRIX_XLSX)
    reg.reconcile(scan_markers(paths.CONTRACT_DOCX))
    anchored = anchor_template(paths.CONTRACT_DOCX, reg)

    values = []
    if sources.get("annex"):
        values += fill_annex(sources["annex"], reg)
    if sources.get("loa"):
        values += fill_loa(sources["loa"], reg)
    if sources.get("stakeholders"):
        values += fill_stakeholders(sources["stakeholders"], reg,
                                    employer_director=employer_director, esp_representative=esp_representative)
    values += fill_userinput(reg, provided=provided)
    if sources.get("schedule"):
        values += fill_schedule(sources["schedule"], reg, out_dir=out_dir)
    if sources.get("iga"):
        values += fill_iga(sources["iga"], reg)
    values += fill_generation(reg, iga_path=sources.get("iga"))
    by_key = {v.semantic_key: v for v in values}

    # [23] Scope of Work: regenerate each sub-section from the scope docs + manual additions (AI)
    scope_base: dict[str, str] = {}
    scope_srcs = [sources[k] for k in ("rfp", "annex6", "annex8") if sources.get(k)]
    if ai.ai_available() and scope_srcs:
        root = etree.fromstring(zipfile.ZipFile(io.BytesIO(anchored.docx_bytes)).read("word/document.xml"))
        source_text = "\n\n".join(extract_text(s, max_pages=40) for s in scope_srcs)
        scope_base = generate_scope(root, source_text, _values_summary(reg, by_key), scope_manual)

    vmap = {
        v.semantic_key: {"value": v.text or "", "kind": v.kind,
                         "status": _status(v), "note": (v.conflicts[0] if v.conflicts else "")}
        for v in values
    }
    for sl, text in scope_base.items():
        vmap[sl] = {"value": text, "kind": "scopetext",
                    "status": "ai" if text else "needs_input", "note": ""}

    return {
        "anchored": anchored.docx_bytes,
        "base": by_key,
        "scope_base": scope_base,
        "blocks": build_doc_model(anchored.docx_bytes),
        "values": vmap,
    }


@app.on_event("startup")
def _startup() -> None:
    (paths.BACKEND_DIR / "out").mkdir(exist_ok=True)


def _session(request: Request) -> dict | None:
    sid = request.query_params.get("session")
    return SESSIONS.get(sid) if sid else None


@app.get("/")
def index(request: Request):
    # No sample contract: the editor only opens for a real uploaded session.
    if _session(request) is None:
        return RedirectResponse("/wizard")
    return FileResponse(STATIC / "index.html")


@app.get("/wizard")
def wizard() -> FileResponse:
    return FileResponse(STATIC / "wizard.html")


@app.get("/api/document")
def document(request: Request) -> JSONResponse:
    s = _session(request)
    if s is None:
        return JSONResponse({"error": "no session; start at /wizard"}, status_code=404)
    return JSONResponse({"blocks": s["blocks"], "values": s["values"]})


@app.post("/api/upload")
async def upload(
    loa: UploadFile | None = None,
    annex: UploadFile | None = None,
    schedule: UploadFile | None = None,
    iga: UploadFile | None = None,
    stakeholders: UploadFile | None = None,
    rfp: UploadFile | None = None,
    annex6: UploadFile | None = None,
    annex8: UploadFile | None = None,
) -> JSONResponse:
    """Step 1: store the uploaded sources and return the manual-input fields + name choices."""
    sid = uuid.uuid4().hex[:12]
    sdir = Path(tempfile.mkdtemp(prefix=f"espc_{sid}_"))
    sources: dict[str, str] = {}
    for name, up in (("loa", loa), ("annex", annex), ("schedule", schedule), ("iga", iga),
                     ("stakeholders", stakeholders), ("rfp", rfp), ("annex6", annex6), ("annex8", annex8)):
        if up is not None and up.filename:
            dest = sdir / up.filename
            dest.write_bytes(await up.read())
            sources[name] = str(dest)
    SESSIONS[sid] = {"sources": sources, "dir": str(sdir)}

    reg = load_registry(paths.MATRIX_XLSX)
    name_markers = {46, 54}
    typed = [{"key": f.semantic_key, "title": f.title, "marker": f.marker}
             for f in reg
             if (f.mechanic.name == "H" or f.source.kind == "filename") and f.marker not in name_markers]
    typed.sort(key=lambda f: f["marker"])
    names = [{"key": reg.get(m).semantic_key, "title": reg.get(m).title, "marker": m} for m in (46, 54)]

    # File-name fields ([4], [80]) are not prefilled - the user types them from scratch.
    suggested: dict[str, str] = {}

    candidates = []
    if sources.get("stakeholders"):
        try:
            candidates = [{"name": p.name, "org": p.org, "role": p.role}
                          for p in load_people(sources["stakeholders"])]
        except Exception:  # noqa: BLE001
            candidates = []

    return JSONResponse({"session": sid, "uploaded": sorted(sources), "typedFields": typed,
                         "nameFields": names, "candidates": candidates, "suggested": suggested,
                         "ai_on": ai.ai_available()})


@app.post("/api/build")
async def build(request: Request) -> JSONResponse:
    """Step 2: run the pipeline with the manual inputs + name selections."""
    body = await request.json()
    sid = body.get("session")
    sess = SESSIONS.get(sid)
    if not sess or "sources" not in sess:
        return JSONResponse({"error": "unknown session; upload first"}, status_code=404)

    reg = load_registry(paths.MATRIX_XLSX)
    key2marker = {f.semantic_key: f.marker for f in reg}
    provided = {key2marker[k]: v for k, v in (body.get("inputs") or {}).items() if k in key2marker and v}

    result = run_pipeline(sess["sources"], Path(sess["dir"]),
                          employer_director=body.get("employerDirector") or None,
                          esp_representative=body.get("espRep") or None,
                          provided=provided,
                          scope_manual=body.get("scopeManual") or "")
    SESSIONS[sid] = {**sess, **result}
    return JSONResponse({"session": sid})


@app.post("/api/generate")
async def generate(request: Request) -> Response:
    s = _session(request)
    if s is None:
        return JSONResponse({"error": "no session"}, status_code=400)
    body = await request.json()
    edits: dict[str, str] = body.get("values", {})
    merged = []
    for key, fv in s["base"].items():
        merged.append(replace(fv, text=edits[key]) if (fv.kind == TEXT and key in edits) else fv)
    # scope sub-sections: edited text overrides the AI base
    scope_text = {sl: edits.get(sl, base) for sl, base in s.get("scope_base", {}).items()}
    out = assemble(s["anchored"], merged, scope_text=scope_text)
    # name the download after the final File Name [4] value (edited value wins over the base)
    fname_fv = s["base"].get("file_name")
    raw_name = edits["file_name"] if "file_name" in edits else (fname_fv.text if fname_fv else "")
    return Response(
        out.docx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": _content_disposition(_download_name(raw_name))},
    )
