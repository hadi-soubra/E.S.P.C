# How to edit the contract template yourself

The app reads two files fresh on every run, so you fix things directly — no code change:
- `samples/contract.docx` — the contract template (Word)
- `samples/Matrix.xlsx` — the field map (Excel, `Sheet1`: title | `[n]` | source)

After any edit, run the checker and fix what it flags:
```bash
cd backend
./.venv/bin/python -m espc.template.check
```

## The one rule: `[n]` is replaced *in place* by its value

Wherever you put `[n]`, the extracted value is dropped exactly there — nothing else is touched, no
guessing. So:

1. **Put `[n]` exactly where the value should appear.**
2. **Remove the old sample value** so only `[n]` is left at that spot.

Examples (ready vs will-duplicate):
```
ready:      Contract Term: [6] Years          ready:  Total project value: [12]
duplicate:  Contract Term: 6.0 [6] Years      duplicate:  hani@emicool.com [50]
```
Labels and surrounding wording stay (`Contract Term:`, ` Years`); only the **value** is removed and
becomes `[n]`. Every `[n]` must have a matching row in `Matrix.xlsx` or it's an "orphan".

## What the checker reports
- **orphan markers** — `[n]` in the template with no matrix row → add the row, or delete the `[n]`.
- **missing markers** — a matrix field with no `[n]` in the template → add the `[n]` where it belongs.
- **STUCK values** — an email/phone with **no** marker → it will never be replaced. Delete it, or add a
  marker + matrix row. (This is your "stuck" `aref.abouzahr@arkenergy.ae`.)
- **UN-CLEANED** — a value still sits right before a `[n]` (e.g. `887281`, `28-Sep-23`, `hani@Emicool.com`).
  Delete that value in Word so only `[n]` remains. This is the punch-list to finish cleaning the template.

When the checker says **"OK — no blocking issues"**, regenerate from the wizard.

## Adding a new field
1. In Word, put `[n]` (next free number) where the value goes.
2. In `Matrix.xlsx` `Sheet1`, add a row: `Title | [n] | source`, where source is one of:
   - `Input by User` (typed in the wizard)
   - `LoA` · `Annex 5, Sheet "X" Cell Y` · `Annex 5, Sheet "X" Cells A1:B9` · `Stakeholders Excel Sheet` · `Schedule` · `IGA`
   - `File Name` (user-typed; any title containing "File Name") · `Current Date` (auto = today, dd-mmm-yy)
   - `AI Output from Technical Profile` (the AI plant description, `[22]`)
3. Re-run the checker, then regenerate.

## AI-generated parts (need ANTHROPIC_API_KEY)
- **`[22]` plant description** — written from the IGA. Multi-line; editable in the editor.
- **Scope of Work (`[23]` section)** — each sub-section body is regenerated from the scope docs
  (RFP + Annex 6 + Annex 8) + your manual additions; detected by the headings' outline level, so just
  keep the headings/structure. Editable per sub-section. Don't add `[n]` markers to scope bodies.

## How a value gets filled
The matrix `source` decides where each `[n]`'s value comes from (an Excel cell, the LoA text, the
Stakeholders row, the Schedule, user input, the file name, today's date, or AI). Repeated fields (same
`[n]` in several places) all get the same value automatically. Tables and images are inserted where
their `[n]` sits; the scope sub-sections and `[22]` are written as multi-line, editable content.
