# Layer 11 — Assembly (as built)

## 1. Overview

Joins the anchored base document with the merged `FieldValue`s and writes each value into every
content control sharing its semantic tag (edit-once fan-out), producing the filled `.docx`. v1 fills
TEXT fully; TABLE/IMAGE get labelled placeholders; empty/needs-input controls keep their placeholder.

## 2. File map

| File | Purpose |
|---|---|
| `backend/espc/assembly/assemble.py` | `assemble(anchored_docx, values) -> AssemblyResult`. |
| `backend/tests/test_assembly.py` | fan-out + reopen + placeholder tests. |

## 3. Function signatures (as built)

```python
assemble(anchored_docx: bytes, values: list[FieldValue]) -> AssemblyResult
AssemblyResult(docx_bytes, filled: dict[str, int], unresolved_keys: list[str])
```

## 4. Behaviour

- Indexes values by `semantic_key`; iterates all `<w:sdt>`; writes by kind.
- Fan-out: filling marker [1] (employer name, 8 occurrences) writes the value into all 8 controls -
  this is how edit-once-update-everywhere is guaranteed in-app, independent of the editor preserving
  Word's custom-XML binding.

## 5. Deviations from the Roadmap

- **Real tables and images now inserted** (was placeholders). `espc/assembly/richcontent.py` builds a
  bordered `w:tbl` for TABLE fields (inserted after the field's paragraph) and an inline `w:drawing`
  for IMAGE fields with a rendered file (adds the PNG to `word/media/`, a relationship to
  `document.xml.rels`, and a `png` default to `[Content_Types].xml`). Verified end-to-end: the generated
  contract has the cost-breakdown tables with real content and the schedule Gantt embedded as an image.
- Image fields with **no rendered file** (the Stakeholders/Comm-Plan screenshots [76]-[79]) still fall
  back to a `[Image: ...]` placeholder - they need an Excel-sheet renderer (not available locally).

## 6. How to run / test it

```bash
cd backend
./.venv/bin/python -m pytest tests/test_assembly.py -q
```

## 7. Known limitations / TODOs

- Real Word table insertion for [70]-[74] and image insertion for [41],[76]-[79].
- The custom-XML data-binding path (native Word edit-once after download) is still deferred to the
  OnlyOffice spike; the fan-out here is the guaranteed mechanism meanwhile.
