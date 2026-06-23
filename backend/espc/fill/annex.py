"""Annex fill layer — Mechanics C (named cells), D (ranges -> tables), E (derived).

Reads the Annex 5 workbook with cached formula values (data_only=True; nothing can
recompute without Excel/LibreOffice) and formats them via each cell's number format.
"""

from __future__ import annotations

import warnings
from pathlib import Path

import openpyxl
from openpyxl.utils import column_index_from_string, range_boundaries

from espc.common.excel_format import format_excel
from espc.fill.base import TABLE, TEXT, FieldValue
from espc.matrix.registry import Mechanic, Registry


def _read_clean_range(ws, cell_range: str, cleanup: dict | None) -> tuple[tuple[str, ...], ...]:
    min_col, min_row, max_col, max_row = range_boundaries(cell_range)
    grid = []
    for r in range(min_row, max_row + 1):
        grid.append([ws.cell(row=r, column=c) for c in range(min_col, max_col + 1)])

    cleanup = cleanup or {}
    if cleanup.get("remove_empty_rows"):
        # drop a row if every cell except the first column (S.N.) is empty
        grid = [
            row for row in grid
            if any(cell.value is not None and str(cell.value).strip() != "" for cell in row[1:])
        ]

    drop_idx: set[int] = set()
    for letter in cleanup.get("drop_columns", []):
        idx = column_index_from_string(letter) - min_col
        if idx >= 0:
            drop_idx.add(idx)

    return tuple(
        tuple(format_excel(cell.value, cell.number_format) for j, cell in enumerate(row) if j not in drop_idx)
        for row in grid
    )


def fill_annex(annex_path: str | Path, registry: Registry) -> list[FieldValue]:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        wb = openpyxl.load_workbook(annex_path, data_only=True)

    out: list[FieldValue] = []
    raw: dict[int, tuple] = {}  # marker -> (value, number_format) for derived fields

    # Mechanic C - single cached cell
    for f in registry.of_mechanic(Mechanic.C):
        sheet, cell = f.source.sheet, f.source.cell
        conflicts = []
        if sheet not in wb.sheetnames:
            out.append(FieldValue(f.marker, f.semantic_key, TEXT, text="",
                                  provenance=f"Annex '{sheet}'!{cell}",
                                  conflicts=(f"sheet {sheet!r} not found",)))
            continue
        c = wb[sheet][cell]
        raw[f.marker] = (c.value, c.number_format)
        if c.value is None:
            conflicts.append("cached value is empty (workbook may be unsaved)")
        out.append(FieldValue(f.marker, f.semantic_key, TEXT,
                              text=format_excel(c.value, c.number_format),
                              provenance=f"Annex '{sheet}'!{cell}",
                              conflicts=tuple(conflicts)))

    # Mechanic D - cell range -> editable table
    for f in registry.of_mechanic(Mechanic.D):
        sheet = f.source.sheet
        if sheet not in wb.sheetnames:
            out.append(FieldValue(f.marker, f.semantic_key, TABLE, table=(),
                                  provenance=f"Annex '{sheet}'!{f.source.cell_range}",
                                  conflicts=(f"sheet {sheet!r} not found",)))
            continue
        table = _read_clean_range(wb[sheet], f.source.cell_range, f.source.cleanup)
        conflicts = () if table else ("range is empty after cleanup",)
        out.append(FieldValue(f.marker, f.semantic_key, TABLE, table=table,
                              provenance=f"Annex '{sheet}'!{f.source.cell_range}",
                              conflicts=conflicts))

    # Mechanic E - derived from other markers
    for f in registry.of_mechanic(Mechanic.E):
        out.append(_derive(f, raw))

    return out


def _derive(field, raw: dict[int, tuple]) -> FieldValue:
    deps = field.source.deps
    formula = field.source.formula or ""
    missing = [d for d in deps if d not in raw or raw[d][0] is None]
    if missing:
        return FieldValue(field.marker, field.semantic_key, TEXT, text="",
                          provenance=f"derived {formula}",
                          conflicts=(f"missing dependency marker(s) {missing}",))
    if "/" in formula:  # ratio -> percent (e.g. [14]/[60])
        num = raw[deps[0]][0]
        den = raw[deps[1]][0]
        if not den:
            return FieldValue(field.marker, field.semantic_key, TEXT, text="",
                              provenance=f"derived {formula}",
                              conflicts=("division by zero",))
        return FieldValue(field.marker, field.semantic_key, TEXT,
                          text=f"{num / den * 100:.1f}%", provenance=f"derived {formula}")
    # plain copy of a single marker -> reuse its value + format
    value, fmt = raw[deps[0]]
    return FieldValue(field.marker, field.semantic_key, TEXT,
                      text=format_excel(value, fmt), provenance=f"derived {formula}")
