"""Template layer — replace each [n] marker with a labelled content control.

Produces the anchored base document: a copy of the contract where every [n] marker
token is replaced IN PLACE by a Word content control (SDT) carrying the field's
semantic key and title. No surrounding text is removed and no value spans are guessed
- the template author positions [n] exactly where the value belongs and removes any
sample value. See Documents/Roadmap/template_README.md.
"""

from __future__ import annotations

import io
import re
import zipfile
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path

import docx  # python-docx, used only to validate the repackaged docx re-opens
from lxml import etree

from espc.common.docx_markers import scan_markers
from espc.common.errors import TemplateError
from espc.matrix.registry import Registry

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
XML = "http://www.w3.org/XML/1998/namespace"
_MARKER_RE = re.compile(r"\[(\d+)\]")
_PART_RE = re.compile(r"word/(document|header\d*|footer\d*)\.xml")  # parts that can hold markers
_PLACEHOLDER = "‹{}›"  # guillemets: <title>


def _qn(tag: str) -> str:
    return f"{{{W}}}{tag}"


def _set_preserve(t_el: etree._Element) -> None:
    t_el.set(f"{{{XML}}}space", "preserve")


@dataclass(frozen=True)
class AnchorOccurrence:
    marker: int
    semantic_key: str
    title: str
    sdt_id: int
    container: str          # "cell" | "body"
    action: str             # "replace_value" | "after"
    detected_span: str      # sample text removed (replace_value) or candidate kept (after/LOW)
    confidence: str         # "HIGH" | "LOW"
    paragraph_preview: str


@dataclass
class AnchorResult:
    docx_bytes: bytes
    occurrences: list[AnchorOccurrence]
    leftover_markers: dict[int, int]   # markers that could not be anchored (nested in structures)

    @property
    def review_items(self) -> list[AnchorOccurrence]:
        return [o for o in self.occurrences if o.confidence == "LOW"]

    def divergent_repeats(self) -> dict[int, list[str]]:
        """Markers whose occurrences had materially different sample text (surfaced, not hidden)."""
        by_marker: dict[int, list[str]] = {}
        for o in self.occurrences:
            by_marker.setdefault(o.marker, []).append(" ".join(o.detected_span.split()))
        return {
            m: spans
            for m, spans in by_marker.items()
            if len({s for s in spans if s}) > 1
        }


# --------------------------------------------------------------------------- #
# OOXML helpers
# --------------------------------------------------------------------------- #


def _make_sdt(tag: str, alias: str, sdt_id: int) -> etree._Element:
    sdt = etree.Element(_qn("sdt"))
    pr = etree.SubElement(sdt, _qn("sdtPr"))
    etree.SubElement(pr, _qn("alias")).set(_qn("val"), alias)
    etree.SubElement(pr, _qn("tag")).set(_qn("val"), tag)
    etree.SubElement(pr, _qn("id")).set(_qn("val"), str(sdt_id))
    etree.SubElement(pr, _qn("text"))  # plain-text content control
    content = etree.SubElement(sdt, _qn("sdtContent"))
    run = etree.SubElement(content, _qn("r"))
    t = etree.SubElement(run, _qn("t"))
    t.text = _PLACEHOLDER.format(alias)
    _set_preserve(t)
    return sdt


def _set_run_text(run: etree._Element, text: str) -> None:
    for t in run.findall(_qn("t")):
        run.remove(t)
    t = etree.SubElement(run, _qn("t"))
    t.text = text
    _set_preserve(t)


def _run_infos(paragraph: etree._Element):
    """Return ([(run, start, end, text), ...], concatenated_text) over direct run children."""
    infos = []
    pos = 0
    for child in paragraph:
        if child.tag == _qn("r"):
            text = "".join(t.text or "" for t in child.findall(_qn("t")))
            infos.append((child, pos, pos + len(text), text))
            pos += len(text)
    return infos, "".join(i[3] for i in infos)


def _replace_span(paragraph: etree._Element, infos, s: int, e: int, sdt: etree._Element) -> bool:
    """Replace character range [s, e) of the paragraph's run text with `sdt`. Preserves
    formatting of the kept prefix/suffix by cloning the boundary runs."""
    overlapping = [(run, rs, re_, txt) for (run, rs, re_, txt) in infos if not (re_ <= s or rs >= e)]
    if not overlapping:
        return False
    first_run = overlapping[0][0]
    # carry the replaced text's character formatting into the control, so the filled
    # value renders in the same font/weight as the text it replaces.
    rpr = first_run.find(_qn("rPr"))
    if rpr is not None:
        content_run = sdt.find(_qn("sdtContent")).find(_qn("r"))
        if content_run is not None and content_run.find(_qn("rPr")) is None:
            content_run.insert(0, deepcopy(rpr))
    anchor_idx = list(paragraph).index(first_run)

    f_run, f_rs, _f_re, f_txt = overlapping[0]
    l_run, l_rs, _l_re, l_txt = overlapping[-1]
    prefix = f_txt[: max(0, s - f_rs)]
    suffix = l_txt[max(0, e - l_rs):]

    for run, *_rest in overlapping:
        paragraph.remove(run)

    new_nodes = []
    if prefix:
        pr = deepcopy(f_run)
        _set_run_text(pr, prefix)
        new_nodes.append(pr)
    new_nodes.append(sdt)
    if suffix:
        sr = deepcopy(l_run)
        _set_run_text(sr, suffix)
        new_nodes.append(sr)
    for offset, node in enumerate(new_nodes):
        paragraph.insert(anchor_idx + offset, node)
    return True


def _in_table(paragraph: etree._Element) -> bool:
    ancestor = paragraph.getparent()
    while ancestor is not None:
        if ancestor.tag == _qn("tbl"):
            return True
        ancestor = ancestor.getparent()
    return False


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #


def _repackage(src_path: str | Path, transformed: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(src_path) as zin, zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            zout.writestr(item, transformed.get(item.filename, zin.read(item.filename)))
    return buf.getvalue()


def anchor_template(docx_path: str | Path, registry: Registry) -> AnchorResult:
    with zipfile.ZipFile(docx_path) as zf:
        # markers can live in the body and in headers/footers - anchor them all
        targets = [n for n in zf.namelist() if _PART_RE.fullmatch(n)]
        parts = {n: zf.read(n) for n in targets}

    occurrences: list[AnchorOccurrence] = []
    next_id = 900001
    transformed: dict[str, bytes] = {}

    for name, data in parts.items():
        root = etree.fromstring(data)
        for paragraph in root.iter(_qn("p")):
            _, concat = _run_infos(paragraph)
            if not _MARKER_RE.search(concat):
                continue
            container = "cell" if _in_table(paragraph) else "body"

            # Unified rule: replace each [n] token in place with a content control. Nothing
            # else is touched - the template author positions [n] exactly where the value
            # belongs (and removes any sample value). No span guessing.
            while True:
                infos, concat = _run_infos(paragraph)
                m = _MARKER_RE.search(concat)
                if not m:
                    break
                marker = int(m.group(1))
                try:
                    field = registry.get(marker)
                    semantic_key, title = field.semantic_key, field.title
                except KeyError:
                    semantic_key, title = f"orphan_{marker}", f"[{marker}]"

                sdt = _make_sdt(semantic_key, title, next_id)
                ok = _replace_span(paragraph, infos, m.start(), m.end(), sdt)
                if not ok:
                    break  # marker nested in a structure we don't edit; left for leftover detection

                occurrences.append(
                    AnchorOccurrence(
                        marker=marker,
                        semantic_key=semantic_key,
                        title=title,
                        sdt_id=next_id,
                        container=container,
                        action="replace_marker",
                        detected_span="",
                        confidence="HIGH",
                        paragraph_preview=" ".join(concat.split())[:160],
                    )
                )
                next_id += 1
        transformed[name] = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)

    docx_bytes = _repackage(docx_path, transformed)

    # Validate the package re-opens; any [n] still present (body/headers/footers) is un-anchored.
    try:
        docx.Document(io.BytesIO(docx_bytes))
    except Exception as exc:  # noqa: BLE001
        raise TemplateError(f"anchored docx failed to re-open: {exc}") from exc
    leftover = scan_markers(io.BytesIO(docx_bytes))

    return AnchorResult(docx_bytes=docx_bytes, occurrences=occurrences, leftover_markers=leftover)
