# Layers 4-10 — Fill engine (split by source)

## 1. What it is

The fill engine reads the uploaded source documents and produces **values keyed by marker /
semantic_key** for the assembly layer to write into the anchored content controls. It is split by
source type: one sub-layer per source, all returning the same `FieldValue` shape.

## 2. Why it exists

Each source needs different handling (Excel cached cells vs free-text Word vs PDF vs user typing).
Splitting by source keeps each sub-layer small, separately testable against its real sample file, and
honest about what it can and cannot extract. The shared `FieldValue` interface lets assembly treat
every field uniformly.

## 3. What it needs / common interface

```python
# espc/fill/base.py
FieldValue(marker, semantic_key, kind,        # kind: text|table|image|empty|user_input
           text=None, table=None, image_path=None,
           provenance="", conflicts=(), needs_user_input=False)
```
Every sub-layer takes the relevant source path(s) + the `Registry` and returns `list[FieldValue]`.
`conflicts` surfaces matrix-vs-document disagreements; `needs_user_input` marks fields the wizard
must collect or confirm.

## 4. Sub-layers

| Sub-layer | Mechanics | Source | Status |
|---|---|---|---|
| `fill_annex` | C (cells), D (ranges->tables), E (derived) | Annex.xlsx | built |
| `fill_loa` | A (text), B (tables), static records | LoA.docx | built (names/plant/records; tables + dates flagged) |
| `fill_stakeholders` | G (name-triggered row), I (group images) | stakeholder_and_commplan.xlsx | built (lookup; images pending) |
| `fill_userinput` | H (typed + dropdown triggers), [4] filename | wizard | built |
| `fill_schedule` | F (milestone dates), I ([41] image) | Schedule.pdf | built (date candidates flagged; [41] rendered) |
| `fill_iga` | [42] adjusted baselines | IGA.pdf | built (locates candidate page; form flagged) |
| `fill_generation` | J ([22] AI prose, [23] locked scope) | Technical Profile / none | built ([22] needs key+profile; [23] no-op) |

### fill_annex
Reads cached values (`data_only=True`; nothing recomputes without Excel). Renders each cell via its
number format (thousands / decimals / percent). Mechanic D copies a range into a table, dropping empty
rows and (by emptiness threshold) empty columns. Mechanic E computes `[61]=[14]`, `[62]=[15]`,
`[63]=[14]/[60]` (percent).

### fill_loa
Extracts party names from the signature anchors and the plant from the subject. Trade licenses / origins
/ P.O. boxes ([24]-[29]) are **static company records** - surfaced as `needs_user_input`, never guessed
(verified absent from the sample LoA). Dates ([30]/[31]) and efficiency ([65]/[66]) are candidates with
a conflict note. Payment tables ([68]/[69]) are pulled by heading where found.

### fill_stakeholders
Parses the people table (header row 8, partitioned by Organization). A selected name fills the dependent
fields: title (Role), mobile (the single Phone column), email. Office phone is user input. Group/comm
images ([76]-[79]) are recognized but rendering is deferred (open: image vs rebuilt table).

### fill_userinput
Declares the Mechanic-H fields the wizard must collect (with titles), accepts provided values, and fills
[4] from the uploaded filename.

## 5. Open questions (the flagged candidates need confirmation before they are trusted)

- **Schedule date mapping** ([9]-[11], [32]-[40]): which task rows, and the rule (latest finish date?).
- **[42] form**: number, table, or chart — and from the Word IGA or the 130-page PDF.
- **AI for [22]**: provider/key and the Technical Profile source; everything else stays deterministic.

## 6. What it does NOT do

- Does not write into the document (assembly does), render the final images, or resolve cross-field
  ordering beyond Annex-derived fields.

## 7. What the next layer receives

A combined `list[FieldValue]` (all sub-layers merged) keyed by marker. Assembly writes each into the
matching content control(s), fanning out across occurrences sharing a semantic tag, and inserts tables
and images.
