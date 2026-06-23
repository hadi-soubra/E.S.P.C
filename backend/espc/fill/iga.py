"""IGA fill layer — [42] Adjusted Baselines.

The IGA is a 130-page PDF. The output form (number / table / chart) and whether to
use a Word IGA vs the PDF are open decisions, so this layer locates a candidate page
and surfaces the decision rather than committing to a form.
"""

from __future__ import annotations

from pathlib import Path

import pdfplumber

from espc.fill.base import TEXT, FieldValue
from espc.matrix.registry import Registry


def fill_iga(iga_path: str | Path, registry: Registry, max_pages: int = 25) -> list[FieldValue]:
    f = registry.get(42)
    page_hit = None
    with pdfplumber.open(iga_path) as pdf:
        for i, page in enumerate(pdf.pages[:max_pages], start=1):
            txt = (page.extract_text() or "").lower()
            if "adjusted baseline" in txt or ("baseline" in txt and "table" in txt):
                page_hit = i
                break
    note = f"candidate location: IGA.pdf p.{page_hit}" if page_hit else "'adjusted baseline' not found in first pages"
    return [
        FieldValue(42, f.semantic_key, TEXT, text="", needs_user_input=True,
                   provenance="IGA.pdf",
                   conflicts=(f"form undecided (number/table/chart); {note}",))
    ]
