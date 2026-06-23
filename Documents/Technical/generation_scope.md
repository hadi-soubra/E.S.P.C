# AI generation — [22] plant description + [23] Scope of Work (as built)

## Overview

The two genuinely generative fields, AI-fenced and editable. `[22]` is a multi-line plant description
generated from the IGA; `[23]` is the Scope-of-Works section whose ~15 sub-section bodies are each
regenerated from the scope docs + manual additions. All numbers are deterministic and inlined into the
prompts (no fabricated figures); with no `ANTHROPIC_API_KEY` both fall back to needs-input.

## File map

| File | Purpose |
|---|---|
| `backend/espc/common/ai.py` | `ai_available()`, `generate(system, user)` — the only model caller (`claude-sonnet-4-6`, key from `ANTHROPIC_API_KEY`). |
| `backend/espc/common/pdftext.py` | `extract_text`, `section_text` (pull a doc's relevant portion). |
| `backend/espc/fill/generation.py` | `[22]` from the IGA facility text; `[23]` anchor blank; current date. |
| `backend/espc/scope/sections.py` | `find_scope_sections` — detect sub-sections by `w:outlineLvl`; `slug()`. |
| `backend/espc/scope/generate.py` | `generate_scope` — per-section AI regeneration (injectable `generate`). |
| `backend/espc/scope/apply.py` | `set_scope_bodies` — replace each sub-section body with the new lines (clones the list style). |
| `backend/espc/render/docmodel.py` | emits one editable `{t:"scope",slug,title}` block per sub-section. |
| `backend/espc/assembly/assemble.py` | multi-line `_set_sdt_text` (`w:br`); applies `scope_text` via `set_scope_bodies`. |
| `backend/app/main.py`, `static/wizard.html`, `static/index.html` | 3 scope uploads + manual box + AI indicator; multi-line/scope editable boxes. |
| `backend/tests/test_scope.py`, `test_generation_ai.py` | mock-AI tests + section detection + multi-line assembly. |

## Flow

1. `run_pipeline` runs the deterministic fill, then (if `ai_available()` + scope docs present) parses the
   anchored body, builds a `Title: value` summary of the computed values, and calls `generate_scope`
   (sources = Annex 6 + Annex 8 + RFP text, + the manual scope additions). `[22]` is generated in
   `fill_generation` from the IGA facility text.
2. Results enter the session: `scope_base` ({slug: text}) + `values` map (`scope:<slug>` entries, kind
   `scopetext`; `[22]` is a multi-line text field). The editor renders each as a multi-line editable box.
3. `POST /api/generate` overrides the AI base with any user edits, then `assemble(..., scope_text=...)`
   writes `[22]` (with `w:br`) and replaces each scope sub-section body (`set_scope_bodies`).

## Key decisions / notes

- **Section detection** uses `w:outlineLvl` (reliable; the TOC and body text lack it) - 15 sub-sections
  on the current template. The last section ends at the next "Schedule N>2" heading.
- **Determinism**: efficiency/term/savings etc. are computed first and passed into the scope/`[22]` prompts;
  the regenerated text inlines them rather than carrying `[n]` tokens.
- **Editability**: the doc model maps each sub-section body to one editable block; on download the edited
  text is written back as ListParagraph lines (style cloned from the original body).
- **lxml gotcha handled**: `build_doc_model` retains the `find_scope_sections` result so element `id()`s
  stay stable while matching headings/bodies.

## Enabling / running

Set `ANTHROPIC_API_KEY` in the server's environment, then run the app; the wizard shows "AI is ON". With
no key the contract still generates and `[22]`/scope show needs-input. Tests mock the model, so the suite
(39 pass / 19 skip) is green without a key.
