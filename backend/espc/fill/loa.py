"""LoA fill layer — Mechanic A (text lookup), B (tables), and static company records.

The Letter of Award is free-text Word. We extract the values that sit at reliable
anchors (party names in the signature block, plant name in the subject), pull the
payment-terms tables (Mechanic B), and SURFACE the rest rather than guess:

- Trade licenses / origins / P.O. boxes ([24]-[29]) are static company records that
  the brief confirmed are often absent from the LoA (verified: no trade-license number
  appears in the sample). They are flagged as needs_user_input, not blindly extracted.
- Dates ([30], [31]) and plant efficiency ([65], [66]) are extracted as candidates with
  a conflict note, because their mapping is interpretive.
"""

from __future__ import annotations

import re
from pathlib import Path

import docx
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph

from espc.common.dates import to_ddmmmyy
from espc.fill.base import TABLE, TEXT, FieldValue
from espc.matrix.registry import Mechanic, Registry

_STATIC_RECORD_MARKERS = {24, 25, 26, 27, 28, 29}
_QUOTE = r"[\"“”‘’']"


def _iter_blocks(doc: docx.Document):
    """Yield ('p', Paragraph) or ('tbl', Table) in document order."""
    body = doc.element.body
    for child in body.iterchildren():
        if child.tag == qn("w:p"):
            yield "p", Paragraph(child, doc)
        elif child.tag == qn("w:tbl"):
            yield "tbl", Table(child, doc)


def _table_after(blocks, heading_substrings: list[str]) -> tuple[tuple[str, ...], ...] | None:
    want = [h.lower() for h in heading_substrings]
    seen_heading = False
    for kind, block in blocks:
        if kind == "p":
            txt = block.text.strip().lower()
            if any(h in txt for h in want):
                seen_heading = True
        elif kind == "tbl" and seen_heading:
            return tuple(tuple(c.text.strip() for c in row.cells) for row in block.rows)
    return None


def _first(pattern: str, text: str, group: int = 1) -> str | None:
    m = re.search(pattern, text, re.IGNORECASE)
    return m.group(group).strip() if m else None


def fill_loa(loa_path: str | Path, registry: Registry) -> list[FieldValue]:
    doc = docx.Document(loa_path)
    blocks = list(_iter_blocks(doc))
    # Search text must include paragraphs nested in tables (the signature block is one).
    text = "\n".join(
        "".join(t.text or "" for t in p.iter(qn("w:t")))
        for p in doc.element.body.iter(qn("w:p"))
    )

    employer = _first(rf"On behalf of\s+(.+?)\s*\(\s*{_QUOTE}?\s*Employer", text)
    esp = _first(rf"On behalf of\s+(.+?)\s*\(\s*{_QUOTE}?\s*ESP", text)
    plant = _first(r"Project for\s+(DCP\s*\d+)", text)
    efficiency = _first(r"efficiency\s+to\s+([0-9.]+)", text)
    effective_date = _first(r"effective date of this LoA is\s+([0-9A-Za-z\-]+)", text)
    submitted_on = _first(r"submitted on\s+([0-9A-Za-z\-]+)", text)

    construction_tbl = _table_after(blocks, ["payment terms - construction", "4.1 payment terms"])
    operations_tbl = _table_after(blocks, ["payment terms – operations", "payment terms - operations", "4.2 payment terms"])

    out: list[FieldValue] = []
    for f in registry.of_mechanic(Mechanic.A):
        m = f.marker
        if m == 1:
            out.append(_text(f, employer, "LoA signature block"))
        elif m == 2:
            out.append(_text(f, esp, "LoA signature block"))
        elif m == 21:
            out.append(_text(f, plant, "LoA subject line"))
        elif m in _STATIC_RECORD_MARKERS:
            out.append(FieldValue(m, f.semantic_key, TEXT, text="", needs_user_input=True,
                                  provenance="static company record",
                                  conflicts=("static company record; not present in the LoA - supply from stored company data",)))
        elif m in (65, 66):
            out.append(FieldValue(m, f.semantic_key, TEXT, text=efficiency or "",
                                  provenance="LoA efficiency mention",
                                  conflicts=("candidate only; baseline vs post-retrofit mapping unconfirmed",)))
        elif m == 30:
            out.append(FieldValue(m, f.semantic_key, TEXT, text=to_ddmmmyy(submitted_on),
                                  provenance="LoA 'submitted on'",
                                  conflicts=("candidate only; confirm this is the ESP schedule submission date",)))
        elif m == 31:
            out.append(FieldValue(m, f.semantic_key, TEXT, text=to_ddmmmyy(effective_date),
                                  provenance="LoA effective date",
                                  conflicts=("candidate only; confirm Project Award value",)))
        else:
            out.append(FieldValue(m, f.semantic_key, TEXT, text="", needs_user_input=True,
                                  provenance="LoA", conflicts=("no reliable anchor; confirm manually",)))

    for f in registry.of_mechanic(Mechanic.B):
        tbl = construction_tbl if f.marker == 68 else operations_tbl
        if tbl:
            out.append(FieldValue(f.marker, f.semantic_key, TABLE, table=tbl, provenance="LoA payment table"))
        else:
            out.append(FieldValue(f.marker, f.semantic_key, TABLE, table=(),
                                  provenance="LoA payment table",
                                  conflicts=("payment-terms table not found by heading",)))

    return out


def _text(field, value: str | None, provenance: str) -> FieldValue:
    if value:
        return FieldValue(field.marker, field.semantic_key, TEXT, text=value, provenance=provenance)
    return FieldValue(field.marker, field.semantic_key, TEXT, text="", needs_user_input=True,
                      provenance=provenance, conflicts=("not found in LoA",))
