# Layer 11 — Assembly

## 1. What it is

The assembly layer takes the anchored base document (from the template layer) and the merged
`FieldValue`s (from the fill layers) and writes each value into the content controls, producing the
filled contract `.docx`. A value is written into **every** control that shares its semantic tag - the
app-layer fan-out that delivers edit-once-update-everywhere.

## 2. Why it exists

The template layer produces empty tagged controls; the fill layers produce values keyed by
`semantic_key`. Assembly is the single place that joins them, so the fan-out (one value -> all
occurrences) and the placeholder behaviour live in one tested module rather than being scattered.

## 3. What it needs

| Input | Source |
|---|---|
| Anchored base `.docx` (bytes) | Template layer (`anchor_template(...).docx_bytes`) |
| Merged `FieldValue` list | All fill layers concatenated |

Dependency: `lxml` (read/modify `word/document.xml`), `zipfile`, `python-docx` (re-open validation).

## 4. What it does

1. Read `word/document.xml` from the anchored package; index `FieldValue`s by `semantic_key`.
2. For every `<w:sdt>` control, read its `w:tag` and look up the value:
   - TEXT with content -> write the text into the control (fan-out: every control with that tag).
   - TABLE -> insert a real bordered Word table after the control's paragraph (via `richcontent`).
   - IMAGE with a rendered file -> embed an inline image (media + relationship + `png` content type).
   - IMAGE with no rendered file -> labelled `[Image: ...]` placeholder (e.g. sheet screenshots, no renderer).
   - empty / needs_user_input -> render BLANK (no `‹title›` placeholder leaks into the output).
3. Repackage into a new `.docx`; validate it re-opens.

## 5. Schema / tables

```python
assemble(anchored_docx: bytes, values: list[FieldValue]) -> AssemblyResult
AssemblyResult.docx_bytes: bytes
AssemblyResult.filled: dict[str, int]      # kind -> controls written
AssemblyResult.unresolved_keys: list[str]  # tags still placeholder (empty/table/image)
```

## 6. Error handling

| Scenario | Behaviour |
|---|---|
| Tag has no matching value | Control blanked; recorded in `unresolved_keys`. |
| Value present but empty / needs_user_input | Control blanked (the user fills it in the editor). |
| Assembled package fails to re-open | Raise `TemplateError`. |

## 7. What it does NOT do

- Does not render images that have no rendered file (sheet screenshots [76]-[79] need a renderer) - those
  stay as `[Image: ...]` placeholders. Real tables ([70]-[74]) and the rendered schedule image ([41]) ARE inserted.
- Does not collect user input or run the fill layers (callers do that and pass the merged values).
- Does not render the editor or export (later layers).

## 8. What the next layer receives

The filled `.docx`. The editor (custom web UI) renders it as a doc model with inline editable boxes
(built from the tag -> title map) and re-runs the fan-out when the user edits a repeated field; the
export endpoint serves the
final download.
