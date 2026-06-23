# Layer 1 — Matrix (as built)

## 1. Overview

Parses `Matrix.xlsx` `Sheet1` into a `Registry` of 76 `FieldSpec`s — one per bracket marker —
each classified into a fill mechanic (A-J) with a typed `SourceSpec`, and reconciles that field set
against the markers actually present in a template `.docx`. Validated end-to-end against the real
sample files (`samples/Matrix.xlsx` + `samples/contract.docx`).

## 2. File map

| File | Purpose |
|---|---|
| `backend/espc/matrix/registry.py` | Mechanic enum, `SourceSpec`, `FieldSpec`, `Registry`, `ReconcileReport`, classifier, `load_registry`. |
| `backend/espc/matrix/__init__.py` | Public exports. |
| `backend/espc/common/docx_markers.py` | `scan_markers(docx)` -> `{marker: count}` (split-run + headers/footers aware). Shared with the template layer. |
| `backend/espc/common/paths.py` | Canonical sample/file locations. |
| `backend/espc/common/errors.py` | `EspcError`, `MatrixError`, `TemplateError`. |
| `backend/tests/test_matrix.py` | 12 tests against the real files. |

## 3. Function signatures / interfaces (as built)

```python
load_registry(matrix_path: str | Path) -> Registry
Registry.get(marker: int) -> FieldSpec
Registry.by_key(semantic_key: str) -> FieldSpec
Registry.of_mechanic(mechanic: Mechanic) -> list[FieldSpec]
Registry.markers -> set[int]
Registry.reconcile(template_markers: dict[int, int]) -> ReconcileReport
scan_markers(docx_path: str | Path) -> dict[int, int]
```

## 4. Schema as built

`Mechanic = Enum(A..J, UNKNOWN)`. `SourceSpec(kind, sheet, cell, cell_range, cleanup, formula, deps,
attribute, trigger_marker, image_kind, group)`. `FieldSpec(marker, semantic_key, title, mechanic,
source, source_raw, locked, repeats, occurrences, notes)`. `ReconcileReport(missing_in_template,
orphan_in_template, repeated_markers, ok)`. Both spec dataclasses are frozen; `reconcile` updates
`repeats`/`occurrences` by `dataclasses.replace`.

The field set is **matrix-driven** (not a fixed count) - it grows as the template author adds rows.
Original sample: 76 fields, markers `{1..79} \ {18,19,20}`. After the author's edits: 80 fields
(added `[80]` IGA File Name, `[81]` Employer NickName, `[82]` ESP Nick Name, `[83]` Current Date).

`J` (generated/special) `SourceSpec.kind` values: `ai` ([22]), `scope` ([23]), `iga` ([42]),
`filename` (any title containing "File Name", e.g. [4], [80] - user-typed), `current_date` ([83] -
the contract's generation date). Reconcile vs `contract.docx` is clean.

## 5. Deviations from the Roadmap

- **`[22]` canonical title.** Cell A19 holds the long sample plant-description prose rather than a
  title, so `_CANONICAL_TITLE[22] = "Plant/Premise Description"` overrides it; the prose stays in
  `source_raw`. This is the only title we override (no typos are corrected, per the Roadmap).
- **Office-phone override** is applied in `load_registry` (markers 48, 56 → Mechanic H, with a recorded
  note), exactly as the Roadmap's locked decision specified.
- **Mechanic counts** differ slightly from the Roadmap's estimate (e.g. A=13 vs ~11): A includes the
  trade-license / P.O.-box / origin fields `[24]-[29]` and plant-efficiency `[65][66]`, all labelled
  "LoA" in the matrix. These are flagged in `Project_context.md` §5 as possibly *static company
  records*; that distinction is handled in the LoA fill layer (Mechanic A sub-handling with conflict
  surfacing), not here — the registry faithfully reflects the matrix source string.

## 6. How to run / test it

```bash
cd backend
./.venv/bin/python -m pytest tests/test_matrix.py -q
```

## 7. Known limitations / TODOs

- Per-occurrence content conflicts (e.g. `[2]` used 4× as the ESP name and 1× as an address; `[29]`
  divergent across its 4 occurrences) are **not** detected here — they surface in the template layer,
  which sees each occurrence's surrounding text.
- `cleanup.drop_columns` records the matrix's literal instruction (`[74]` → D, E). The Annex fill layer
  must apply emptiness-threshold dropping for multi-client safety rather than trusting fixed letters.
- `UNKNOWN` mechanic is currently empty on the sample; if a future matrix introduces an unrecognized
  source string, the field is kept and flagged rather than dropped.
