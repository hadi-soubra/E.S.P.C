# Layer 2 — Template (as built)

## 1. Overview

Replaces every `[n]` marker token in `contract.docx` **in place** with an inline Word content control
(SDT) carrying the field's `semantic_key` (w:tag) and title (w:alias), preserving the run's formatting.
No surrounding text is removed and no value spans are guessed — the template author positions `[n]` and
removes the old sample value. A `check_template` companion validates an edited template against the matrix.

## 2. File map

| File | Purpose |
|---|---|
| `backend/espc/template/anchor.py` | `anchor_template`, SDT builder, run-span surgery (with `rPr` copy). |
| `backend/espc/template/check.py` | `check_template` + CLI (`python -m espc.template.check`). |
| `backend/espc/common/docx_markers.py` | `scan_markers` (split-run + headers/footers aware). |
| `backend/tests/test_template.py` | tests against the real file. |

## 3. Function signatures (as built)

```python
anchor_template(docx_path, registry) -> AnchorResult
AnchorResult.docx_bytes: bytes
AnchorResult.occurrences: list[AnchorOccurrence]   # one per template marker occurrence
AnchorResult.leftover_markers: dict[int, int]      # markers that could not be anchored
AnchorResult.review_items -> list[...]             # always empty (no span guessing)

check_template(template_path, matrix_path) -> CheckReport
CheckReport(orphan_markers, missing_markers, stuck_values, uncleaned, leftover_markers, ok)
```

Every occurrence has `action="replace_marker"`, `confidence="HIGH"`, `detected_span=""` — the unified rule.

## 4. Behaviour

- Each `[n]` token is replaced by an SDT at that exact position; the SDT's content run inherits the
  `w:rPr` of the run the marker sat in, so filled values match the surrounding font/weight.
- **Markers are anchored in the body AND in headers/footers** (`word/document.xml`, `header*.xml`,
  `footer*.xml`) - the template author may place fields in any of them. The template's own pre-existing
  content controls (e.g. footer doc-properties) are left untouched.
- Repeated fields share one `w:tag` (the semantic key), which assembly uses to fan out a single value to
  all occurrences (edit-once-update-everywhere).

### Checker (`espc.template.check`)

| Report | Meaning | Fix |
|---|---|---|
| orphan markers | `[n]` in template, no matrix row | add the matrix row or delete `[n]` |
| missing markers | matrix field, no `[n]` in template | add `[n]` |
| `uncleaned` | a value-like token still sits before a `[n]` (license no., date, email) | delete it in Word |
| `stuck_values` (FYI) | emails/phones with no marker | advisory — fixed text unless you mark them; does NOT fail the check |
| leftover_markers | `[n]` that could not be anchored | restructure that spot |

`ok` is True when orphan/missing/uncleaned/leftover are all empty (stuck values are advisory).

## 5. Deviations from the Roadmap

- **Pivoted to the unified "replace `[n]` in place" rule.** Earlier builds tried to detect the value span
  before each marker (clean-cell / `Label: Value` / title-line / in-sentence), which produced "old value +
  box" duplication for in-sentence cases. That logic was removed at the user's direction: the template now
  carries `[n]` exactly where the value goes (sample value removed), and the engine just substitutes.
- **Custom XML data-binding** for native Word edit-once was never added — the app-layer fan-out (shared
  `w:tag`, in assembly) is the guaranteed mechanism, and the pixel-faithful editor that motivated binding
  was dropped (see `editor.md`).

## 6. How to run / test

```bash
cd backend
./.venv/bin/python -m pytest tests/test_template.py -q
./.venv/bin/python -m espc.template.check          # validate an edited template
```

## 7. Known limitations / TODOs

- The author must position `[n]` and remove sample values; the checker's `uncleaned`/`stuck` lists guide
  this but a few enumerations are intentionally ignored (e.g. `(1)`, `2)`).
- Markers nested in unusual structures (none in the current template) are reported, not anchored.
