"""Assembly layer — write filled values into the anchored content controls.

Takes the anchored base document (from the template layer) and the merged FieldValues
(from the fill layers) and writes each value into every content control sharing its
semantic tag - the app-layer fan-out that delivers edit-once-update-everywhere.

TEXT fields fill the control. TABLE fields insert a real bordered Word table after the
control's paragraph. IMAGE fields with a rendered file embed an inline image. Empty /
needs-user-input fields keep their `‹Field Name›` placeholder.
"""

from __future__ import annotations

import io
import zipfile
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path

import docx
from lxml import etree
from PIL import Image

from espc.assembly import richcontent as rc
from espc.common.errors import TemplateError
from espc.fill.base import IMAGE, TABLE, TEXT, FieldValue

import re

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
XML = "http://www.w3.org/XML/1998/namespace"
_PART_RE = re.compile(r"word/(document|header\d*|footer\d*)\.xml")  # parts that can hold fields


def _qn(tag: str) -> str:
    return f"{{{W}}}{tag}"


def _sdt_tag(sdt: etree._Element) -> str | None:
    for tag_el in sdt.iter(_qn("tag")):
        return tag_el.get(_qn("val"))
    return None


def _sdt_alias(sdt: etree._Element) -> str:
    for el in sdt.iter(_qn("alias")):
        return el.get(_qn("val")) or ""
    return ""


def _set_sdt_text(sdt: etree._Element, text: str) -> None:
    content = sdt.find(_qn("sdtContent"))
    if content is None:
        return
    existing = content.find(_qn("r"))
    rpr = existing.find(_qn("rPr")) if existing is not None else None  # preserve formatting
    for child in list(content):
        content.remove(child)
    run = etree.SubElement(content, _qn("r"))
    if rpr is not None:
        run.append(deepcopy(rpr))
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if i > 0:
            etree.SubElement(run, _qn("br"))  # newline -> Word line break
        t = etree.SubElement(run, _qn("t"))
        t.set(f"{{{XML}}}space", "preserve")
        t.text = line


def _paragraph_of(sdt: etree._Element) -> etree._Element | None:
    node = sdt.getparent()
    while node is not None and node.tag != _qn("p"):
        node = node.getparent()
    return node


@dataclass
class AssemblyResult:
    docx_bytes: bytes
    filled: dict[str, int]
    unresolved_keys: list[str]


def assemble(anchored_docx: bytes, values: list[FieldValue],
             scope_text: dict[str, str] | None = None) -> AssemblyResult:
    with zipfile.ZipFile(io.BytesIO(anchored_docx)) as zf:
        names = list(zf.namelist())
        parts = {n: zf.read(n) for n in names}
    by_key = {v.semantic_key: v for v in values}
    filled: Counter = Counter()
    unresolved: set[str] = set()
    img_n = 0
    has_images = False

    # process the body and every header/footer (fields can live in any of them)
    target_parts = [n for n in names if _PART_RE.fullmatch(n)]
    roots = {name: etree.fromstring(parts[name]) for name in target_parts}

    for name, root in roots.items():
        is_body = name == "word/document.xml"
        for sdt in list(root.iter(_qn("sdt"))):
            tag = _sdt_tag(sdt)
            if tag is None:
                continue
            value = by_key.get(tag)
            if value is None:
                _set_sdt_text(sdt, "")
                unresolved.add(tag)
                continue

            if value.kind == TEXT:
                # Empty / needs-input fields render BLANK (not the ‹title› placeholder).
                _set_sdt_text(sdt, value.text or "")
                if value.text:
                    filled["text"] += 1
                else:
                    unresolved.add(tag)

            elif value.kind == TABLE and value.table and is_body:
                para = _paragraph_of(sdt)
                if para is not None and para.getparent() is not None:
                    para.addnext(rc.build_table([list(r) for r in value.table]))
                    _remove(sdt)
                    filled["table"] += 1
                else:
                    _set_sdt_text(sdt, f"[Table: {_sdt_alias(sdt)}]")
                    unresolved.add(tag)

            elif value.kind == IMAGE and value.image_path and Path(value.image_path).exists() and is_body:
                para = _paragraph_of(sdt)
                if para is not None and para.getparent() is not None:
                    img_n += 1
                    png = Path(value.image_path).read_bytes()
                    parts[f"word/media/espc_img{img_n}.png"] = png
                    rels_xml, rel_id = rc.add_image_relationship(
                        parts["word/_rels/document.xml.rels"], f"media/espc_img{img_n}.png")
                    parts["word/_rels/document.xml.rels"] = rels_xml
                    px_w, px_h = Image.open(io.BytesIO(png)).size
                    w_emu, h_emu = rc.scaled_emu(px_w, px_h)
                    para.addnext(rc.build_image_paragraph(rel_id, w_emu, h_emu, f"image{img_n}", 8000 + img_n))
                    _remove(sdt)
                    has_images = True
                    filled["image"] += 1
                else:
                    _set_sdt_text(sdt, f"[Image: {_sdt_alias(sdt)}]")
                    unresolved.add(tag)

            elif value.kind in (TABLE, IMAGE):
                _set_sdt_text(sdt, f"[{value.kind.title()}: {_sdt_alias(sdt)}]")
                unresolved.add(tag)
            else:
                # user_input / empty kinds with no value -> blank, not the ‹title› placeholder
                _set_sdt_text(sdt, "")
                unresolved.add(tag)

    if has_images:
        parts["[Content_Types].xml"] = rc.ensure_png_default(parts["[Content_Types].xml"])

    # regenerated Scope-of-Works sub-section bodies (espc.scope), applied to the body
    if scope_text:
        from espc.scope.apply import set_scope_bodies
        set_scope_bodies(roots["word/document.xml"], scope_text)

    for name, root in roots.items():
        parts[name] = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zout:
        for name, data in parts.items():
            zout.writestr(name, data)
    out = buf.getvalue()

    try:
        docx.Document(io.BytesIO(out))
    except Exception as exc:  # noqa: BLE001
        raise TemplateError(f"assembled docx failed to re-open: {exc}") from exc

    return AssemblyResult(docx_bytes=out, filled=dict(filled), unresolved_keys=sorted(unresolved))


def _remove(el: etree._Element) -> None:
    parent = el.getparent()
    if parent is not None:
        parent.remove(el)
