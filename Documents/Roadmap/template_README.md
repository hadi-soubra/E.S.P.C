# Layer 2 — Template (anchoring)

## 1. What it is

The template layer turns the raw `contract.docx` into the **anchored base document**: a copy where every
`[n]` marker token is replaced **in place** by a Word content control (SDT) carrying the field's semantic
key and title. A companion **checker** validates an edited template against the matrix.

## 2. Why it exists

Each fill point in the template is a marker `[n]` positioned exactly where the value belongs. Replacing
each marker with a content control gives the fill/assembly layers a stable, tagged target to write into,
enables edit-once across repeated fields, and produces a clean multi-client base (no client-specific
sample values, since the template author removes them). Content controls (not bookmarks) carry the
field's semantic tag so every later layer can find each fill point.

## 3. What it needs

| Input | Source | Notes |
|---|---|---|
| `contract.docx` | `samples/contract.docx` | The fixed ESPC template (same across clients). |
| Field registry | Layer 1 (`load_registry`) | Supplies each marker's `semantic_key` and `title`. |

Dependencies: `lxml` for OOXML surgery, `zipfile` for repackaging, `espc.common.docx_markers`.

## 4. What it does

1. Open the `.docx`; load `word/document.xml`.
2. Find every `[n]` marker occurrence (split-run aware) and its container (body vs table cell).
3. **Replace the `[n]` token in place** with an inline SDT content control:
   - `w:tag` = `semantic_key` (shared across all occurrences of a field), `w:alias` = title, a unique
     `w:id`, placeholder `‹title›`, and the formatting (`rPr`) of the run it sits in (so the filled value
     matches the surrounding font/weight). Nothing else in the paragraph is touched.
4. Repackage into a new `.docx` (the anchored base doc); validate it re-opens; report any markers that
   could not be anchored (e.g. nested in an unusual structure).

There is **no span detection or guessing** — the template author positions `[n]` and removes the old
sample value (the checker helps with that).

## 5. Schema / interfaces

```python
# espc/template/anchor.py
anchor_template(docx_path, registry) -> AnchorResult
AnchorOccurrence(marker, semantic_key, title, sdt_id, container,
                 action="replace_marker", detected_span="", confidence="HIGH", paragraph_preview)
AnchorResult(docx_bytes, occurrences, leftover_markers, review_items)  # review_items empty (no guessing)

# espc/template/check.py
check_template(template_path, matrix_path) -> CheckReport
CheckReport(orphan_markers, missing_markers, stuck_values, uncleaned, leftover_markers, ok)
```

## 6. Error handling

| Scenario | Behaviour |
|---|---|
| Marker has no registry entry | Anchored with a generic `orphan_<n>` tag; surfaced by the checker as an orphan. |
| Marker split across runs | Handled — replacement operates on concatenated paragraph text mapped back to runs. |
| Marker nested in an unusual structure | Left as text; reported in `leftover_markers`. |
| Output `.docx` fails to re-open | Raise `TemplateError`. |
| (Checker) value still before a marker / unmarked email/phone | Reported as `uncleaned` / `stuck_values`. |

## 7. What it does NOT do

- Does not fill values (fill + assembly layers do that).
- Does not remove or guess sample values — the template author cleans those (verified by the checker).
- Does not render images or build tables (assembly does, at the marker's position).

## 8. What the next layer receives

The anchored base `.docx` (every `[n]` now a tagged, empty content control), plus the per-occurrence
manifest. The fill layers produce values keyed by `semantic_key`; assembly writes them into the controls
(fanning out across occurrences that share a tag) and inserts tables/images.
