# Layer 1 — Matrix (field registry)

## 1. What it is

The matrix layer reads `Matrix.xlsx` and turns it into the **field registry**: the canonical,
in-memory list of the 76 contract fields, one entry per bracket marker, each carrying its title,
its fill mechanic (A–J), and a parsed description of where its value comes from. It also
**reconciles** that field set against the markers actually present in the template and reports any
disagreement. Nothing in the system invents a field — every field exists because the matrix says so.

## 2. Why it exists

`Matrix.xlsx` is the "matrix is sacred" source of truth (`CLAUDE.md`, `Project_context.md` §9).
Every later layer (template anchoring, the fill layers, the side panel) needs a single, validated,
machine-readable description of *what each field is* and *how it is filled*. Parsing the spreadsheet
once, centrally, keeps that knowledge in one place and makes conflicts (matrix vs template) explicit
instead of letting each layer re-interpret a free-text spreadsheet differently.

## 3. What it needs

| Input | Source | Notes |
|---|---|---|
| `Matrix.xlsx` | `samples/Matrix.xlsx` (and per-client uploads later) | Read **`Sheet1` only**; `Sheet2` holds junk. **No header row** — data starts at row 1. Cols: A=title, B=marker `[n]`, C=source. |
| Template marker set | Provided by Layer 2 (`template`) as `{marker: occurrence_count}` | Used only for reconciliation; the matrix layer does not open the `.docx` itself. |
| Config: phone override | Locked decision (this session) | `[48]`/`[56]` Office Phone = user input (not the sheet); `[49]`/`[57]` Mobile = sheet. |

Dependencies: `openpyxl` (read with `read_only=True, data_only=True`). No network, no other layers.

## 4. What it does

1. Open `Matrix.xlsx`, select `Sheet1` explicitly (never "first sheet"); read rows 1..N as data.
2. For each row: parse the marker `[n]` → integer; normalize the title (collapse embedded tabs/newlines
   and repeated spaces; keep original text otherwise — do **not** fix typos, they are stable join data).
3. **Classify the mechanic** from the free-text source column by keyword pattern (not exact string match):
   - `Table from LoA` → **B**; plain `LoA` → **A**
   - `Annex 5 … Cell X` (single) → **C**; `Annex 5 … Cells X:Y` (range) → **D**
   - `Schedule` → **F**, *except* a title containing "Gant"/"Chart" → **I** (image)
   - `Screenshots from … Excel Sheet` → **I** (image)
   - `Stakeholders Excel Sheet` → **G** (row lookup)
   - `Input by User` / `To be inputted by user` → **H**
   - a bare marker ref like `[14]` or `[14]/[60]` → **E** (derived)
   - `AI Output …` → **J/ai**; `IGA` → **J/iga**; `File Name` → **J/filename**; `Must Stay as Is …` → **J/scope (locked)**
   - anything unmatched → mechanic `UNKNOWN`, recorded as a conflict (never guessed).
4. **Parse the source detail** per mechanic into a typed `SourceSpec` (sheet+cell, sheet+range+cleanup,
   derived formula+deps, stakeholder attribute+trigger marker, image kind, etc. — see §5).
5. Assign a stable, unique `semantic_key` (slug of the normalized title; on collision — e.g. `[9]` and
   `[38]` are both "Completion of Installation" — append `_<marker>`). The **marker stays the true join key**.
6. Apply the **locked phone override**: set `[48]`/`[56]` mechanic to H with a recorded `note`/deviation.
7. **Reconcile** against the template marker set: compute `missing_in_template` (matrix markers with no
   template location) and `orphan_in_template` (template markers with no matrix rule); fill `repeats`/
   `occurrences` from the count map. Return a `ReconcileReport`. (Per-occurrence *content* conflicts —
   e.g. `[2]` used once as an address — are detected in Layer 2, not here.)

## 5. Schema / tables

```python
# espc/matrix/registry.py
Mechanic = Enum("Mechanic", "A B C D E F G H I J UNKNOWN")  # A..J per Project_context §3

@dataclass(frozen=True)
class SourceSpec:
    kind: str                 # loa_text | loa_table | annex_cell | annex_range | derived
                              # | schedule_date | stakeholders_lookup | user_input | image
                              # | ai | iga | filename | scope
    sheet: str | None = None  # C/D: exact sheet name incl. spaces/punct ("3. ECM Savings & PBT")
    cell: str | None = None   # C: e.g. "E11"
    cell_range: str | None = None             # D: e.g. "B17:E31"
    cleanup: dict | None = None               # D: {"remove_empty_rows": True, "drop_columns": ["D","E"]?}
    formula: str | None = None                # E: "[14]/[60]" (raw)
    deps: tuple[int, ...] = ()                # E: (14, 60)
    attribute: str | None = None              # G: "title" | "mobile" | "email" ...
    trigger_marker: int | None = None         # G: the name-dropdown marker (46 or 54)
    image_kind: str | None = None             # I: "schedule" | "comm" | "stakeholders"
    group: str | None = None                  # I: "employer" | "consultant" | "esp" (for [77][78][79])

@dataclass(frozen=True)
class FieldSpec:
    marker: int               # 1..79 (stable join key); set excludes 18,19,20
    semantic_key: str         # unique slug, e.g. "employer_name"
    title: str                # normalized human title for the side panel
    mechanic: Mechanic
    source: SourceSpec
    source_raw: str           # original column-C text (audit trail / matrix-is-sacred)
    locked: bool = False      # True for [23] scope
    repeats: bool = False     # filled by reconcile()
    occurrences: int = 0      # filled by reconcile()
    notes: tuple[str, ...] = ()   # deviations/conflicts (e.g. office-phone override)

# Registry = dict[int, FieldSpec]  (also indexable by semantic_key)
```

Expected result on the sample: **76 fields**, markers `[1..79] \ {18,19,20}`. Mechanic tallies
(approx, to assert in tests): A≈11, B=2, C=13, D=5, E=3, F=11, G=8, H=11, I=5, J=4 (`[4] [22] [23] [42]`),
with `[48]/[56]` moved A/G→H by the override.

## 6. Error handling

| Scenario | Behaviour |
|---|---|
| `Sheet1` missing | Raise `MatrixError` — cannot proceed. |
| Row has empty/blank marker cell | Skip row, record a warning (likely a spacer row). |
| Marker not parseable as `[n]` | Record conflict; do not invent a number. |
| Duplicate marker across rows | Raise `MatrixError` (verified none in sample; would corrupt the join). |
| Source string matches no pattern | Mechanic `UNKNOWN`; field kept, flagged in report for human review. |
| Annex source missing sheet or cell/range token | Mechanic stays C/D but `SourceSpec` flagged incomplete. |
| Reconcile: `missing_in_template` non-empty | Report it; the field cannot be placed — surfaced, not dropped silently. |
| Reconcile: `orphan_in_template` non-empty | Report it; a template marker has no fill rule — surfaced for review. |

## 7. What it does NOT do

- Does not open or parse the template `.docx` (Layer 2 owns that; it only consumes the marker count map).
- Does not read any source document (LoA, Annex, Schedule, IGA, Stakeholders) — that is the fill layers.
- Does not compute derived values or fetch cell values — only records *where* they come from.
- Does not assign per-occurrence anchors or detect per-occurrence content conflicts (Layer 2).
- Does not fix matrix typos or override the matrix beyond the one locked phone decision.

## 8. What the next layer receives

A `Registry` (dict keyed by marker, also lookup-able by `semantic_key`) of 76 `FieldSpec`s, plus a
`ReconcileReport`. Layer 2 (`template`) uses each `FieldSpec` to wrap its marker occurrence(s) with a
content-control anchor tagged by `semantic_key`, carrying the mechanic so the fill layers know who
owns each field. The fill layers consume the `SourceSpec` to know exactly which cell/range/attribute
to read.
