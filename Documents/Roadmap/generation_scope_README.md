# Layer — AI Generation ([22] Plant Description + [23] Scope of Work)

## 1. What it is

The one genuinely generative part of the engine. It produces two fields with a language model:
- **[22] Plant/Premise Description** — a short multi-line paragraph describing the plant, written from
  the IGA.
- **[23] Scope of Work** — the "Schedule 2 – Scope of Works" section; each of its ~15 sub-section bodies
  is regenerated for the current client from the scope source documents plus any manual additions, while
  the section structure, headings and style stay.

Both are AI **drafts that the user edits** in the editor before download.

## 2. Why it exists

Every numeric/legal field is filled deterministically; these two are inherently prose and client-specific.
The plant description and the scope vary entirely per project, so they are authored from the client's own
documents (the IGA for the plant; the RFP + Annex 6 + Annex 8 for the scope) in the contract's house
style, rather than hardcoded or hand-written each time. AI is fenced to exactly these two so it can never
land in a figure or a clause.

## 3. What it needs

| Input | Source | Notes |
|---|---|---|
| `ANTHROPIC_API_KEY` | `backend/.env` (auto-loaded) or environment | Absent -> both fields fall back to needs-input. |
| IGA document | wizard upload | facility text for [22]. |
| RFP, Annex 6 (ESPC scope), Annex 8 (SCADA scope) | wizard uploads | source material for the scope sub-sections. |
| Manual scope additions | wizard ("Additional scope items") | optional extra scope items. |
| Computed deterministic values | the fill layers (efficiency, term, savings, …) | passed into the prompts and inlined - the model never invents numbers. |

Dependencies: the `anthropic` SDK (model `claude-sonnet-4-6`), `pdfplumber` (source text), `lxml`.

## 4. What it does

1. Detect the scope sub-sections in the template (by paragraph `outlineLvl`); each has a heading + body.
2. Extract source text from the IGA (facility portion) and the scope docs (RFP/Annex 6/Annex 8).
3. Build a compact "Title: value" summary of the computed deterministic values.
4. **[22]**: prompt the model with the IGA facility text + a layout exemplar -> a multi-line paragraph.
5. **[23]**: for each sub-section, prompt with its title, the existing body as a style exemplar, the
   source text, the value summary, and the manual additions -> the regenerated body lines (no `[n]`
   tokens; values inlined).
6. The results become a scope base ({slug: text}) + a [22] value; the editor shows each as a multi-line
   editable box; assembly writes [22] (with line breaks) and replaces each sub-section body.

## 5. Schema / interfaces

```python
# espc/common/ai.py
ai_available() -> bool                       # ANTHROPIC_API_KEY present
generate(system, user, *, max_tokens) -> str # single-turn; the only model caller

# espc/scope/
find_scope_sections(root) -> [ScopeSection(title, level, heading, body)]
slug(title) -> "scope:<slug>"
generate_scope(root, source_text, values, manual, *, generate=None) -> { "scope:<slug>": body_text }
set_scope_bodies(root, scope_text) -> int    # replace each sub-section body (clones list style)

# espc/fill/generation.py
fill_generation(registry, *, iga_path=None, generate=None) -> [FieldValue]  # [22], [23]-blank, current date
```
Editor value shape: `scope:<slug>` and `[22]` are kind `text`/`scopetext`, rendered as multi-line boxes.

## 6. Error handling

| Scenario | Behaviour |
|---|---|
| No `ANTHROPIC_API_KEY` | [22] + scope skipped; both surface as needs-input; the rest of the contract still generates. |
| IGA not uploaded | [22] falls back to needs-input. |
| Scope docs not uploaded | scope not regenerated; base template scope stays. |
| Section boundary ambiguous | detection is by `outlineLvl`; bodies are reviewable/editable, never silently trusted. |
| Model returns odd text | it is a draft - the user edits it in the editor before download. |

## 7. What it does NOT do

- Does not fabricate numbers - deterministic values are computed first and inlined into the prompts.
- Does not touch any deterministic field, table, or image.
- Does not run without a key (no client-specific default text is invented).
- Does not require markers in the scope body - sub-sections are detected by heading outline level.

## 8. What the next layer receives

The assembly layer receives the `[22]` value (written with `w:br` line breaks) and the scope base /
edited `scope_text` ({slug: body}), which it applies via `set_scope_bodies` (replacing each sub-section
body in the template's list style). The editor renders both as multi-line editable boxes; on download the
user's edits override the AI base. See `Technical/generation_scope.md` for the as-built detail.
