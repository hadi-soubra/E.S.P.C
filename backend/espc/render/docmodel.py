"""Render the anchored contract into a readable, JSON-serializable document model.

The web UI shows the contract text with each fill point as an inline editable box.
This does NOT aim for pixel-faithful Word styling - it produces clean, ordered blocks
(paragraphs and tables) where each content control becomes a {"t":"field"} span the
frontend renders as a highlighted, editable box.
"""

from __future__ import annotations

import io
import zipfile

from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def _qn(tag: str) -> str:
    return f"{{{W}}}{tag}"


def _run_text(run: etree._Element) -> str:
    out: list[str] = []
    for el in run.iter():
        if el.tag == _qn("t"):
            out.append(el.text or "")
        elif el.tag == _qn("tab"):
            out.append("\t")
        elif el.tag in (_qn("br"), _qn("cr")):
            out.append("\n")
    return "".join(out)


def _heading_level(p: etree._Element) -> int:
    ppr = p.find(_qn("pPr"))
    if ppr is None:
        return 0
    style = ppr.find(_qn("pStyle"))
    if style is None:
        return 0
    val = (style.get(_qn("val")) or "").lower()
    if "title" in val:
        return 1
    if val.startswith("heading"):
        digits = "".join(c for c in val if c.isdigit())
        return int(digits) if digits else 2
    return 0


_JC_MAP = {"center": "center", "right": "right", "end": "right", "both": "justify"}


def _parse_style_jc(styles_root) -> dict[str, str]:
    """Map paragraph styleId -> justification, resolving basedOn inheritance."""
    direct: dict[str, str] = {}
    based: dict[str, str] = {}
    if styles_root is None:
        return {}
    for st in styles_root.findall(_qn("style")):
        sid = st.get(_qn("styleId"))
        if not sid:
            continue
        ppr = st.find(_qn("pPr"))
        jc = ppr.find(_qn("jc")) if ppr is not None else None
        if jc is not None and jc.get(_qn("val")):
            direct[sid] = jc.get(_qn("val")).lower()
        b = st.find(_qn("basedOn"))
        if b is not None and b.get(_qn("val")):
            based[sid] = b.get(_qn("val"))

    def resolve(sid: str, seen=()) -> str | None:
        if sid in direct:
            return direct[sid]
        if sid in based and sid not in seen:
            return resolve(based[sid], seen + (sid,))
        return None

    return {sid: r for sid in set(direct) | set(based) if (r := resolve(sid))}


def _align(p: etree._Element, style_jc: dict[str, str]) -> str:
    ppr = p.find(_qn("pPr"))
    val = ""
    if ppr is not None:
        jc = ppr.find(_qn("jc"))
        if jc is not None:
            val = (jc.get(_qn("val")) or "").lower()
        if not val:
            style = ppr.find(_qn("pStyle"))
            if style is not None:
                val = style_jc.get(style.get(_qn("val")), "")
    return _JC_MAP.get(val, "")


def _sdt_field(sdt: etree._Element) -> dict:
    tag = alias = ""
    pr = sdt.find(_qn("sdtPr"))
    if pr is not None:
        t = pr.find(_qn("tag"))
        a = pr.find(_qn("alias"))
        tag = t.get(_qn("val")) if t is not None else ""
        alias = a.get(_qn("val")) if a is not None else ""
    return {"t": "field", "tag": tag, "title": alias}


def _paragraph(p: etree._Element, style_jc: dict[str, str]) -> dict:
    children: list[dict] = []
    for el in p:
        if el.tag == _qn("r"):
            txt = _run_text(el)
            if txt:
                children.append({"t": "text", "text": txt})
        elif el.tag == _qn("hyperlink"):
            txt = "".join(_run_text(r) for r in el.findall(_qn("r")))
            if txt:
                children.append({"t": "text", "text": txt})
        elif el.tag == _qn("sdt"):
            children.append(_sdt_field(el))
    return {"t": "p", "heading": _heading_level(p), "align": _align(p, style_jc), "children": children}


def _table(tbl: etree._Element, style_jc: dict[str, str]) -> dict:
    rows = []
    for tr in tbl.findall(_qn("tr")):
        cells = []
        for tc in tr.findall(_qn("tc")):
            cells.append([_paragraph(p, style_jc) for p in tc.findall(_qn("p"))])
        rows.append(cells)
    return {"t": "table", "rows": rows}


def build_doc_model(docx_bytes: bytes) -> list[dict]:
    from espc.scope.sections import find_scope_sections, slug

    with zipfile.ZipFile(io.BytesIO(docx_bytes)) as zf:
        root = etree.fromstring(zf.read("word/document.xml"))
        styles_root = None
        if "word/styles.xml" in zf.namelist():
            styles_root = etree.fromstring(zf.read("word/styles.xml"))
    style_jc = _parse_style_jc(styles_root)

    # scope sub-section bodies render as ONE editable block each (keyed by slug).
    # Retain `sections` so the lxml element wrappers stay alive (keeps id() stable).
    sections = find_scope_sections(root)
    heading_block: dict[int, tuple[str, str]] = {}
    body_skip: set[int] = set()
    for s in sections:
        heading_block[id(s.heading)] = (slug(s.title), s.title)
        for el in s.body:
            body_skip.add(id(el))

    body = root.find(_qn("body"))
    blocks: list[dict] = []
    for el in body:
        if id(el) in body_skip:
            continue  # the section body is shown as a single editable scope block
        if el.tag == _qn("p"):
            blocks.append(_paragraph(el, style_jc))
            if id(el) in heading_block:
                sl, title = heading_block[id(el)]
                blocks.append({"t": "scope", "slug": sl, "title": title})
        elif el.tag == _qn("tbl"):
            blocks.append(_table(el, style_jc))
    return blocks


def count_fields(blocks: list[dict]) -> int:
    n = 0
    for b in blocks:
        if b["t"] == "p":
            n += sum(1 for c in b["children"] if c["t"] == "field")
        elif b["t"] == "table":
            for row in b["rows"]:
                for cell in row:
                    n += count_fields(cell)
    return n
