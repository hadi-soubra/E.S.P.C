# ESPC Contract Automation — Overview

## What it is

A web app that generates a filled, editable ESPC (Energy Savings Performance Contract) Word document
from uploaded source files. A guided wizard collects the sources and the manual inputs; the engine fills
the contract; an in-browser editor lets the user review/edit each value; and the final styled `.docx`
downloads. Multi-client by design — nothing is hardcoded to one client's files.

## How it flows

```
Wizard upload (LoA, Annex, Schedule, Stakeholders, IGA, + scope docs RFP/Annex 6/Annex 8)
   -> matrix     : Matrix.xlsx -> field registry (the "matrix is sacred" source of truth)
   -> template   : contract.docx -> each [n] marker replaced in place by a content control
   -> fill       : read each source -> a value per field (deterministic; provenance + conflict flags)
   -> generate   : AI for [22] (from IGA) + [23] scope sub-sections (from scope docs + manual)  [if key set]
   -> assembly   : write values into the controls (edit-once fan-out) + tables/images + scope bodies
   -> editor     : contract shown with editable boxes (incl. multi-line [22] + scope); status colours
   -> export     : download the styled .docx
```

## Layers (code + docs)

| Layer | Code | Docs |
|---|---|---|
| Matrix (field registry) | `backend/espc/matrix/registry.py` | `Roadmap/matrix_README.md`, `Technical/matrix.md` |
| Template (anchoring) | `backend/espc/template/anchor.py`, `check.py` | `Roadmap/template_README.md`, `Technical/template.md` |
| Fill (7 source readers) | `backend/espc/fill/*.py` | `Roadmap/fill_README.md`, `Technical/fill.md` |
| AI generation ([22] + scope) | `backend/espc/common/ai.py`, `espc/scope/*.py`, `fill/generation.py` | `Roadmap/generation_scope_README.md`, `Technical/generation_scope.md` |
| Assembly | `backend/espc/assembly/assemble.py`, `richcontent.py` | `Roadmap/assembly_README.md`, `Technical/assembly.md` |
| Render (doc model) | `backend/espc/render/docmodel.py` | (covered in editor docs) |
| Editor + Export (web app) | `backend/app/main.py`, `app/static/*.html` | `Roadmap/editor_README.md`, `Technical/editor.md` |
| Common | `backend/espc/common/*.py` | — |

The field-fill engine is **split by source** (one module per source: LoA, Annex, Schedule, Stakeholders,
IGA, user-input, generation), all returning the same `FieldValue` shape.

## Key principles

- **Matrix is sacred** — `Matrix.xlsx` maps every `[n]` marker to its title and source; the engine never
  invents a field. Conflicts between the matrix and a document are surfaced, never guessed.
- **Unified anchoring** — wherever `[n]` sits in the template, its value is dropped in place. No span
  guessing; the template author positions `[n]` and removes the old sample value.
- **Determinism boundary** — every numeric/legal field is read deterministically (exact Excel cells,
  fixed text anchors, table row lookups) with provenance. AI is fenced to two fields only: `[22]` plant
  description (generated from the IGA) and the `[23]` Scope-of-Works prose (each sub-section regenerated
  from the scope docs — Annex 6/8 + RFP — plus manual additions). All numbers are computed deterministically
  and inlined into the prompts (the model never fabricates figures); AI output is editable in the editor;
  with no `ANTHROPIC_API_KEY` these fall back to needs-input and the rest of the contract still generates.
  See `espc/common/ai.py`, `espc/fill/generation.py`, `espc/scope/`.
- **Multi-client** — the template + matrix are fixed assets; the source documents are uploaded per
  contract. Semantic keys only (organization name, sheet name, named cell, milestone), never positions.

## Editor editions (history)

The locked plan called for a pixel-faithful in-browser Word editor (OnlyOffice). The spike showed it was
heavy and gated the needed APIs behind paid tiers, and the user did not need exact on-screen Word layout —
so we pivoted to a custom lightweight UI (contract text + inline editable boxes). The downloaded `.docx`
still carries the real Word styling. See `Technical/editor.md`.

## How to run

```bash
cd backend
# AI ([22] + scope) is enabled when a key is present: put ANTHROPIC_API_KEY in backend/.env
# (auto-loaded, gitignored; see backend/.env.example) or export it in the environment.
./.venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8010
# open http://localhost:8010  -> redirects to the wizard
```
- **Wizard** (`/wizard`): upload sources (incl. IGA + RFP/Annex 6/Annex 8 for AI) -> fill manual inputs
  (typed fields, File Name, name dropdowns, optional scope items) -> generate -> editor.
- **Editor** (`/?session=ID`): edit boxes (repeats sync live; `[22]` + scope are multi-line), Fields
  navigator, **Generate contract** -> download.
- **AI off** (no key): the contract still generates; `[22]` and the scope show needs-input.

Run the tests:
```bash
cd backend && ./.venv/bin/python -m pytest -q
```
Fill-layer tests skip when their sample source isn't in `samples/` (sources are upload-only).

## Editing the template

`samples/contract.docx` + `samples/Matrix.xlsx` are editable directly; after edits run the checker:
```bash
cd backend && ./.venv/bin/python -m espc.template.check
```
Full guide: `Documents/HOW_TO_EDIT_TEMPLATE.md`.

## Project layout

```
E.S.P.C/
  CLAUDE.md, Project_context.md   original planning docs
  samples/                        fixed assets: contract.docx (template) + Matrix.xlsx (field map)
  Documents/  Roadmap/ Technical/ OVERVIEW.md HOW_TO_EDIT_TEMPLATE.md
  backend/
    espc/   matrix template fill assembly render common
    app/    main.py + static/ (index.html editor, wizard.html)
    tests/  out/  requirements.txt  .venv/
```
