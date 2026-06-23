# Layers 12-13 — Editor + Export (web UI)

## 1. What it is

A lightweight web app that shows the generated contract as **readable text with each fill point as an
inline editable box**. The user edits plain text in the boxes; repeated fields sync automatically
(edit-once); and a **Generate contract** button downloads the fully-styled Word `.docx`.

## 2. Why it exists

This replaces the earlier pixel-faithful OnlyOffice editor (see Deviations). The user does not need the
exact Word layout on screen - they need to see the answers in context and edit the text. A custom UI on
top of the engine we already built is far simpler: no document-server container, no licensing, no SSRF
config, and it deploys online as a plain web app.

## 3. What it needs

| Input | Source |
|---|---|
| Anchored base doc + doc model | Template layer + `render.docmodel.build_doc_model` |
| Initial field values | Fill engine (all sub-layers), keyed by semantic tag |
| Edited values (on generate) | The browser, posted back |

Dependencies: FastAPI + uvicorn (backend), vanilla HTML/CSS/JS (frontend, no build step).

## 4. What it does

1. On startup: run the pipeline (registry -> anchor -> fill all sources), cache the anchored doc, the
   doc model (blocks), and the per-field values (value + kind + status + note).
2. `GET /api/document` returns the blocks + values; the frontend renders the contract with text and
   inline editable boxes. Field status is colour-coded: filled / needs input / confirm.
3. Editing a box updates every box sharing its tag (edit-once, live in the browser).
4. A **Fields** navigator lists every field; clicking scrolls to and highlights it.
5. `POST /api/generate` merges the edited text over the base values and runs the assembly layer to
   produce the `.docx`, returned as a download (text fields filled; tables/images as placeholders for now).

## 5. Schema / endpoints

```
GET  /                -> single-page UI (app/static/index.html)
GET  /api/document    -> { blocks: [...], values: { tag: {value,kind,status,note} } }
POST /api/generate    -> body { values: { tag: text } } -> contract.generated.docx
```
Doc model block shapes: `{"t":"p","heading":int,"children":[{"t":"text","text"} | {"t":"field","tag","title"}]}`
and `{"t":"table","rows":[[ [paras...] ]]}`.

## 6. Error handling

| Scenario | Behaviour |
|---|---|
| Field value empty | Box shows the field title as a muted placeholder. |
| Field is a table/image (not text) | Rendered as a non-editable chip (full insertion is a follow-up). |
| Generate with missing edits | Uses the engine's base value for any field the user did not touch. |

## 7. What it does NOT do

- Not pixel-faithful to Word on screen (deliberate); the downloaded `.docx` carries the real styling.
- Does not yet insert real Word tables/images (placeholders) or persist edits server-side between sessions.
- No auth/multi-user yet (single-session dev app).

## 8. What the next step receives

The downloaded `contract.generated.docx`. For production this app is deployed as-is (FastAPI service +
static frontend) behind HTTPS; uploads/multi-client wizard and table/image insertion are the follow-ups.
