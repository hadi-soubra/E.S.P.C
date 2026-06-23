"""Write regenerated scope bodies back into the document (replacing each sub-section body)."""

from __future__ import annotations

from copy import deepcopy

from lxml import etree

from espc.scope.sections import W, find_scope_sections, slug, _text

XML = "http://www.w3.org/XML/1998/namespace"


def _qn(tag: str) -> str:
    return f"{{{W}}}{tag}"


def _para_from(exemplar: etree._Element, text: str) -> etree._Element:
    """Clone an exemplar body paragraph (keeps its list style/numbering), set the line text."""
    p = deepcopy(exemplar)
    for child in list(p):
        if child.tag != _qn("pPr"):  # keep only the paragraph properties (style, numbering)
            p.remove(child)
    run = etree.SubElement(p, _qn("r"))
    t = etree.SubElement(run, _qn("t"))
    t.set(f"{{{XML}}}space", "preserve")
    t.text = text
    return p


def set_scope_bodies(root: etree._Element, scope_text: dict[str, str]) -> int:
    """Replace each detected scope sub-section's body with new ListParagraph lines. Returns count."""
    written = 0
    for s in find_scope_sections(root):
        sl = slug(s.title)
        body_text = scope_text.get(sl, "")
        if not body_text.strip():
            continue
        lines = [ln.strip() for ln in body_text.splitlines() if ln.strip()]
        exemplar = next((p for p in s.body if p.tag == _qn("p") and _text(p)), None)
        exemplar = deepcopy(exemplar) if exemplar is not None else None

        for el in s.body:  # remove the old body
            if el.getparent() is not None:
                el.getparent().remove(el)

        anchor = s.heading
        for line in lines:
            para = _para_from(exemplar, line) if exemplar is not None else _basic_para(line)
            anchor.addnext(para)
            anchor = para
        written += 1
    return written


def _basic_para(text: str) -> etree._Element:
    p = etree.Element(_qn("p"))
    ppr = etree.SubElement(p, _qn("pPr"))
    style = etree.SubElement(ppr, _qn("pStyle"))
    style.set(_qn("val"), "ListParagraph")
    run = etree.SubElement(p, _qn("r"))
    t = etree.SubElement(run, _qn("t"))
    t.set(f"{{{XML}}}space", "preserve")
    t.text = text
    return p
