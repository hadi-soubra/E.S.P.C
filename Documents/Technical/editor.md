# Layers 12-13 — Editor + Export (as built)

## 1. Overview

A FastAPI web app that renders the generated contract as readable text with each fill point as an
inline editable box; edits sync across repeated fields live; a Generate button assembles and downloads
the styled `.docx`. Verified end-to-end: editing `employer_name` and generating produced a valid docx
with the value in all 8 occurrences and the Annex numbers intact.

## 2. File map

| File | Purpose |
|---|---|
| `backend/espc/render/docmodel.py` | `build_doc_model` -> ordered blocks (paragraphs/tables) with field spans + one `scope` block per scope sub-section. |
| `backend/app/main.py` | FastAPI app + `run_pipeline` (deterministic fill + AI [22]/scope). |
| `backend/app/static/index.html` | Editor SPA (field boxes + multi-line/scope textareas). |
| `backend/app/static/wizard.html` | Two-step upload + details wizard. |
| `backend/tests/test_docmodel.py` | doc model tests. |

## 3. Endpoints (as built)

```
GET  /                -> editor (redirects to /wizard without a valid ?session=)
GET  /wizard          -> the upload + details wizard
GET  /api/document    -> { blocks, values:{key:{value,kind,status,note}} }
POST /api/upload      -> multipart sources -> { session, typedFields, nameFields, candidates, suggested, ai_on }
                         (suggested is always {} - file-name fields are no longer prefilled)
POST /api/build       -> { session, inputs, employerDirector, espRep, scopeManual } -> { session }
POST /api/generate    -> { values } -> <File Name [4]>.docx (attachment; Content-Disposition)
```

## 4. Behaviour

- A session is built per upload (no bundled sample). The doc model is cached + the field values map.
- Frontend renders blocks; single-line field spans are `contenteditable` boxes coloured by status
  (filled / needs input / confirm); a Fields navigator jumps to any field; editing one box updates all
  with the same tag (edit-once).
- **Multi-line / AI content** renders as `textarea` blocks: `[22]` plant description (newlines) and each
  Scope-of-Works sub-section (`{t:"scope",slug,title}` blocks from `docmodel`, kind `scopetext`). The
  doc model collapses each scope sub-section body into one editable block.
- Generate merges edited text over the engine's base values + the AI scope base and runs assembly
  (`assemble(..., scope_text=...)`).
- **Download name** = the final **File Name `[4]`** value (`file_name`; the edited value wins over the
  base). `main._download_name` strips any extension, replaces filesystem-illegal characters
  (`/ \ : * ? " < > |`, control chars, leading/trailing dots) with `_`, and forces `.docx`; blank falls
  back to `contract.generated.docx`. `main._content_disposition` emits an ASCII `filename` plus an RFC 5987
  `filename*=UTF-8''` form for non-Latin names; the editor (`filenameFrom` in `index.html`) reads it for
  `a.download`.
- **No prefill.** The File Name fields (`[4]`, `[80]`) start blank in the wizard; `/api/upload` returns
  `suggested: {}` and the wizard renders the inputs empty (`META.suggested||{}`).

## 5. Deviations from the Roadmap

- **Editor pivot.** The locked plan called for a pixel-faithful in-browser Word editor (OnlyOffice).
  During the spike OnlyOffice Community proved heavy and limited: 4.3 GB container, it filled the root
  disk, needed an SSRF-config change to fetch documents, and **gates the connector** (jump-to-field /
  live edit-once) behind the paid Developer Edition. The user reprioritised: no pixel-faithful on-screen
  view is needed - just see the answers in context and edit text. We therefore built this custom UI on
  the existing engine. The styled Word output is unchanged (assembly), so nothing load-bearing was lost.
  OnlyOffice is stopped (not removed) should pixel-faithful preview be wanted later.

## 6. How to run

```bash
cd backend
# AI ([22] + scope) needs a key: put ANTHROPIC_API_KEY in backend/.env (auto-loaded) or the env
./.venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8010
# open http://localhost:8010  (redirects to /wizard)
```

## 7. Multi-client wizard (added)

`GET /wizard` (`app/static/wizard.html`) is a two-step flow:
1. **Upload** -> `POST /api/upload` (multipart). Sources: LoA, Annex (5), Schedule, Stakeholders, IGA, and
   the AI scope docs **RFP, Annex 6, Annex 8**. Returns the session id, the manual-input `typedFields`
   (incl. `[4]` File Name / `[80]` IGA File Name / `[81]`/`[82]` nicknames), `nameFields` `[46]`/`[54]`,
   stakeholder `candidates`, `suggested` (always `{}` - file-name fields start blank), and **`ai_on`** (key present).
2. **Your details** -> `POST /api/build` (json: session, inputs, employerDirector, espRep, **scopeManual**)
   runs the pipeline (incl. AI for `[22]` from the IGA and scope regeneration), stores the result, returns
   the session.

The editor opens with `/?session=ID`. Upload-first: `GET /` redirects to `/wizard` unless a valid
`?session=` is present; no sample contract. `/api/document` (404 without a session) and `/api/generate`
are session-aware. The wizard shows an AI on/off indicator and an "Additional scope items" box.

## 8. Known limitations / TODOs

- **Large multi-file upload fails** with "Did not find CR at end of boundary" (python-multipart 0.0.12);
  single/small uploads work. Needs a python-multipart upgrade or chunked upload (open).
- Stakeholder/Comm images ([76]-[79]) render as chips - need an Excel-sheet image renderer.
- Sessions are in-memory (no persistence/auth yet); on-screen view is clean, not Word-faithful (by design).
- AI scope regeneration runs synchronously (~16 sequential model calls) - parallelizing is the main speedup.
