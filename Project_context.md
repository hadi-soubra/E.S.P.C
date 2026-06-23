# PROJECT_CONTEXT.md — Contract Automation Platform

This is the full project brief carried forward from the planning conversation. It captures what the product is, everything we have locked, everything still open, and the findings from inspecting the real source files. Read `CLAUDE.md` first for how to work; read this for what is being built.

Throughout, items are tagged:
- **[LOCKED]** — decided and agreed. Treat as settled unless the user reopens it.
- **[OPEN]** — not yet decided. Must be planned with the user before building.
- **[PROPOSAL]** — Claude's suggested direction and self-critique, carried forward to continue the discussion. Not yet agreed — stress-test it with the user.

---

## 1. What the product is  [LOCKED]

A web application that generates a filled, editable ESPC (Energy Savings Performance Contract) from a set of uploaded source documents.

The flow, as the user envisions it:

1. User clicks **Generate Contract**.
2. A **guided wizard** walks them through, card by card:
   - **Upload cards** — prompted for one source document at a time (LoA, then Annex 5, then Schedule, then Stakeholders/Comm workbook, then IGA). Guided, not a single bulk dump.
   - **Manual input card(s)** — the fields the user types directly, including dropdowns that trigger lookups.
3. The system fills the contract and the **generated document appears** in an in-browser editor.
4. The user can **edit every filled field**, with a **side panel listing each field title and the text it filled**; clicking a field in the panel jumps to that field's location in the document. (If a field appears in multiple places, see the open question on multi-instance behaviour.)
5. The user **downloads** the final contract as a Word document.

Key UX requirement on the editable document: it must look exactly like the real contract, but with a blank editable space before each former marker position. **No `[x]` numbers appear in the editable document** — the bracket numbers exist only for setup/mapping. The editable doc is effectively the template, copy-paste faithful, with the markers replaced by filled editable regions.

This is NOT an Emicool-only tool. It serves many clients, each with different stakeholders, different document contents, and different table sizes. Nothing may be hardcoded to the sample files.

---

## 2. The contract template  [LOCKED as ground truth]

- The template is the **DCP-1 ESPC Agreement** Word file (`EMICOOL___DCP_1_ESPC_Agreement__GSEPC__231218_v4_CLEAN.docx`).
- It contains bracket markers `[1]` … `[79]` at the points to be filled.
- Some markers repeat: in the sample, `[1]` (Employer Name) appears 5 times, `[2]` and `[3]` appear 4 times each. **"Edit once, update everywhere" is therefore a hard requirement** — correcting a repeated field once must update all its occurrences. This is confirmed from the actual template, not hypothetical.
- The matrix numbering evolved between drafts; the **template's actual markers are ground truth**, not the matrix's numbering. Re-scan the live template when building.

---

## 3. The field matrix — 79 fields, ten fill mechanics  [LOCKED]

The matrix (`Matrix.xlsx`, latest version) defines 79 fields. Each row is: field title, marker, source/mechanic. The mechanics are NOT interchangeable. They group as follows.

### Mechanic A — LoA text lookup
Direct extraction of a value from the Letter of Award (a Word doc).
Fields: [1] Employer Name, [2] ESP Legal Name, [21] Plant/Building Name, [24] ESP Trade License, [25] ESP Origin, [26] ESP P.O. Box & Location, [27] Employer Trade License, [28] Employer Origin, [29] Employer P.O. Box & Location, [30] Project Schedule Submission Date by ESP, [31] Project Award, [65] Baseline plant efficiency kW/TR, [66] Post-retrofit plant efficiency kW/TR.

### Mechanic B — LoA tables
Copy a table (not a single value) from the LoA.
Fields: [68] Payment Terms during Construction Phase, [69] Payment Terms during Operations Phase for Works Completed in the Construction Phase.

### Mechanic C — Annex 5 Excel, exact named cell
Read one specific cell from the Annex 5 cashflow/pricing workbook. The matrix gives exact sheet + cell, e.g. Sheet "1. ESPC Models" Cell E11.
Fields: [3] Project Name (Sheet "1. ESPC Models" C3), [6] Contract Term (E11), [7] Initial Project CapEx of Employer (E19), [8] Balance of Project OpEx paid by Employer over time (E20), [12] Total project value (E21), [14] Forecasted Annual Energy Savings (Sheet "3. ECM Savings & PBT" G23), [15] Forecasted Annual Energy Cost Savings (F23), [16] Forecasted Annual Water Cost Savings (H23), [17] Guaranteed savings share for Employer (Sheet "1. ESPC Models" E18), [59] Baseline energy costs AED (Sheet "3. ECM Savings & PBT" F27), [60] Baseline energy consumption kWh (G27), [64] Forecast energy cost reduction % (Sheet "3. ECM Savings & PBT" E23), [67] Payback in years (Sheet "3. ECM Savings & PBT" J23).

### Mechanic D — Annex 5 Excel, cell range → table (with cleanup rules)
Copy a cell range from Annex 5 into the contract as an editable Word table, applying stated cleanup. These appear as tables in the final ESPC and must be pasted as editable tables (cells editable like any Word file), NOT as images.
Fields:
- [70] Construction Cost Breakdown — Sheet "4. Cost-Breakdown Input" B17:E31 (remove empty rows)
- [71] Engineering and Audit Cost Breakdown — B35:D47 (remove empty rows)
- [72] Operations, Maintenance and M&V Fees — B54:F67 (remove empty rows)
- [73] Admin, Legal, Insurance and Bonds (if applicable) — B82:D89 (remove empty rows)
- [74] Material Cost for UMS (if applicable) — B93:H114 (remove empty rows AND remove columns D & E)

### Mechanic E — Derived / calculated
Computed from other fields, not from a document.
Fields: [61] Forecast annual energy savings kWh = [14]; [62] Forecast energy cost savings AED = [15]; [63] Forecast energy consumption reduction % = [14]/[60].

### Mechanic F — Schedule PDF, date lookup
Dates pulled from the project schedule PDF (a Gantt/task list). Requires finding the right task(s) and taking the relevant (often latest) date. Some interpretation.
Fields: [9] Completion of Installation, [10] Completion of Testing & Commissioning (incl. Stabilization Period), [11] Operations Date and Reporting Period starts, [32] Last Approval Date of Material Submittal, [33] Last Approval Date of Pre-qualification Submittal, [34] Last Approval Date of Technical Submittals, [35] Last Approval Date of Method Statements, [36] Last Delivery Date, [37] Last Testing and Commissioning Date, [38] Completion of Installation, [39] Stabilization Period, [40] Commencement of Measurement & Verification. Also [41] (see Mechanic I — it is an image of the whole schedule, not a date).

### Mechanic G — Stakeholders Excel, name-triggered row lookup
The user selects a person's name from a dropdown; the system pulls that person's other attributes from the same row of the Stakeholders sheet.
- [46] Employer's Project Director Name is selected by the user (dropdown). Then [47] Title, [48] Office Phone, [49] Mobile Phone, [50] Email are read from that person's row.
- [54] ESP's Representative Name is selected by the user (dropdown). Then [55] Title, [56] Office Phone, [57] Mobile Phone, [58] Email are read from that person's row.

### Mechanic H — User input (typed on the site, no source document)
Blank inputs the user fills in the wizard.
Fields: [5] Project Number, [13] Employer deployment payment (advance), [43] Employer Office Phone, [44] Employer Office Fax, [45] Employer Website, [46] Employer's Project Director Name (dropdown — see Mechanic G), [51] ESP Office Phone, [52] ESP Office Fax, [53] ESP Website, [54] ESP's Representative Name (dropdown — see Mechanic G), [75] Additional Notes.

### Mechanic I — Image / screenshot insertion
A picture inserted into the contract.
- [41] Project Plan Gantt Charts — a screenshot of the WHOLE schedule PDF.
- [76] Communication Plan — a screenshot of the ENTIRE "Comm. Plan" sheet.
- [77] Stakeholders — Client — the Client-organization rows of the Stakeholders sheet.
- [78] Stakeholders — Consultant — the Consultant-organization rows.
- [79] Stakeholders — ESP — the ESP-organization rows.

### Mechanic J — Generated / special
- [22] Plant/premise description — AI-generated from the Technical Facility Profile. The matrix carries a sample DCP-1 description (5 Trane chillers 2,250 TR each, 11,250 TR installed + 8,200 TRh TES tank, six variable-speed cooling towers, etc.) and points to Employer's ANNEX-3 (Technical Facility Profile) of the RFP. This is the one genuinely generative prose field.
- [23] Scope of Work — must stay as-is; only changes if the user explicitly asks to add or remove something. Locked-by-default in the editor, opt-in edit.
- [42] Adjusted Baselines — from the IGA report (a Word doc / large PDF). Form (number, table, or chart) is not yet pinned — see open questions.

---

## 4. The source documents and their real formats  [LOCKED]

| Source | Format | Used for |
|---|---|---|
| Letter of Award (LoA) | Word .docx | Mechanics A, B |
| Annex 5 — ECMs Cashflow and Pricing Model | Excel .xlsx | Mechanics C, D |
| Project Schedule — DCP4 | PDF | Mechanics F, I ([41]) |
| IGA report | Word .docx (sample also present as large PDF) | [42] |
| Stakeholders + Comm Plan | Single Excel .xlsx with multiple sheets; the two relevant sheets are named exactly **"Stakeholders"** and **"Comm. Plan"** | Mechanics G, I ([76][77][78][79]) |

Note the IGA: the user stated it is a Word doc; a large (~11 MB) PDF version was also uploaded. Confirm which is canonical for [42].

---

## 5. Findings from inspecting the real files  [LOCKED facts]

These are verified against the actual uploaded files and must inform the build.

**Extraction of the 8 original LoA fields was tested and works.** Pulled correctly from the DCP-4 LoA: Employer = Emicool Plus Cooling Co. LLC; ESP = SIEMENS INDUSTRIAL LLC; Project Name = Energy Efficiency Retrofit, Automation and UMS Project for DCP 04; Contract Term = 72 Months; Total Project Value = AED 6,066,600 (excl. VAT); Plant = DCP 04.

**Critical correction — some "LoA" fields are actually static company records, not extractions.** Cross-checking the template showed the ESP/Employer trade-license blocks carry fixed reference data: Siemens Trade License No. 887281, P.O. Box 116338, Dubai; Emicool Trade Licence No. 713875, P.O. Box 9152, Dubai. These are static company records that travel with each party. The matrix labels them "LoA," but they may not appear in every LoA. **Treat these as a stored-constants lookup with surfacing, not blind extraction — and flag any matrix-vs-document conflict rather than guessing.** (See the "matrix is sacred" principle below.)

**Stakeholders sheet structure (verified).** Table starts at row 8. Headers: B=ID, C=Organization, D=Name, E=Role, F=Abrv., G=Phone, H=Email, then involvement columns (Meeting Invites, Involvement in Project Phase, Involvement in Submission Reviews). Data rows 9–35 in the sample. **The Organization column (C) cleanly partitions the three groups** — in the sample: EMICOOL (rows 9–17) = Client, Ark Energy (rows 18–23) = Consultant, Siemens (rows 24–35) = ESP. A legend at the bottom confirms Client / Consultant / ESP Management / ESP Project Team.

**Colour-coding is NOT a safe key.** The original idea was to capture [77][78][79] by cell fill colour (grey/blue/yellow). This is rejected: row ranges and colours change per client and as people are added/removed. **Organization (column C value) is the robust grouping key.** This was a real correction made during planning.

**Phone columns.** The sample Stakeholders sheet has a single Phone column (G), not separate office/mobile columns. The matrix asks for both [48] Office Phone and [49] Mobile Phone (and [56]/[57] for the ESP rep). This mapping needs resolution — one phone column cannot cleanly fill two fields. Flag and decide. (See open questions.)

---

## 6. Decisions locked during planning

- **[LOCKED]** Two-doc setup: `CLAUDE.md` (rules) + `PROJECT_CONTEXT.md` (this file). Documentation discipline per CLAUDE.md (Roadmap before code, Technical after).
- **[LOCKED]** The product is a guided wizard ending in an in-browser editor with a field side panel and Word download.
- **[LOCKED]** Editable document is copy-paste faithful to the template, markers replaced by blank editable regions, no `[x]` numbers visible.
- **[LOCKED]** Edit-once-update-everywhere for repeated fields.
- **[LOCKED]** Multi-client from day one — no hardcoded client-specific ranges, colours, or row positions. Semantic keys only (organization name, sheet name, named cell reference, milestone name).
- **[LOCKED]** Stakeholder grouping keys on the Organization column, not colour or fixed rows.
- **[LOCKED]** Cost-breakdown fields [70]–[74] are editable Word tables, not images.
- **[LOCKED]** Name fields [46]/[54] are dropdowns populated from the Stakeholders sheet; selecting a name auto-fills that person's dependent fields.
- **[LOCKED]** Static company records (trade licenses, P.O. boxes) are a stored-constants lookup with conflict surfacing, not blind extraction.

---

## 7. Open questions to resolve before / during planning

- **[OPEN] Layering of "field fill."** Is the fill engine ONE layer with ten internal mechanics (they share a "field in → value out" interface and a common output shape), or do the mechanics SPLIT into separate layers (text-lookups vs spreadsheet-cells vs schedule-dates vs images vs generation)? See proposal + self-critique in section 8.
- **[OPEN] [77][78][79] as image vs rebuilt editable table.** Since colour/range is rejected and Organization is the key, the system selects the right people per group — but should the output be a rendered image (faithful snapshot, but static and not editable, and needs an Excel-rendering capability such as LibreOffice on the server) or a rebuilt Word table in brand style (editable, survives reformatting, but not a pixel-faithful snapshot of the source sheet)? This is a real fork. Note the same question colours [41] (whole schedule) and [76] (whole Comm Plan) — those are described as whole-sheet/whole-PDF screenshots, which leans image; but consistency across the stakeholder/comm/schedule visuals should be decided deliberately.
- **[OPEN] Phone column mapping.** One Phone column in the sheet vs two fields ([48] office / [49] mobile, [56]/[57]). Options: map both to the single column, add user input for the missing one, or expect a second column in the canonical sheet. Decide.
- **[OPEN] [42] Adjusted Baselines form.** Number, table, or chart/image? From the Word IGA or the PDF IGA? The IGA is large — pin exactly what is pulled and in what form.
- **[OPEN] Schedule date interpretation.** The milestone fields ([32]–[40]) name things like "Last Approval Date of Material Submittal." Should the system derive these by matching task rows and taking the latest finish date, or will exact target task rows/IDs be specified? There is interpretation risk here. Note the sample schedule has named tasks (e.g. "1.4 Installation," "1.6 Stabilisation Period," "1.7.6 Commencement of Measurement & Verification Period") whose dates map plausibly to several of these fields — confirm the mapping per field.
- **[OPEN] Multi-instance navigation in the side panel.** For a repeated field, does clicking the panel entry cycle through instances, jump to the first, or highlight all? UX detail to settle.
- **[OPEN] Tech stack.** Not chosen. Needs: .docx parsing that preserves structure and finds markers; .docx generation with editable tables and inserted images; .xlsx reading (named cells, ranges, fills, sheet names); PDF reading (text + possibly rendering pages to images for [41]); an in-browser document editor faithful to Word layout with a linked side panel; AI call for [22]. Whether the on-screen editor must be pixel-faithful to Word or "clean content editor, formatting applied on download" is itself an open fork (the latter is much simpler and was floated as the likely first-version choice).
- **[OPEN] Where AI is allowed.** Only [22] (and arguably [42] if it needs prose) are generative. Everything legally load-bearing is deterministic. Confirm AI is fenced to these.

---

## 8. Claude's layering proposal and self-critique  [PROPOSAL — stress-test this]

Proposed layers:

1. **Template parsing** — read the .docx, find the markers, hold the editable structure.
2. **Source ingestion** — accept and validate uploaded files per type (the wizard's upload cards feed this).
3. **Field extraction/fill** — the ten mechanics that turn sources + user input into values.
4. **Document assembly** — put values back into the editable contract (text, editable tables, images).
5. **Wizard UI** — the upload → input → review flow.
6. **Editor UI** — in-browser edit with the field side panel and jump-to-field.
7. **Export** — final .docx download.

Self-critique (carried forward so the user can react):
- **Layer 3 is a monster.** Bundling ten mechanics as one "layer" arguably violates the spirit of small, separately-documented layers. It may need to split (e.g. text-lookups / spreadsheet-cells / spreadsheet-tables / schedule-dates / stakeholder-images / generation).
- **Counter-argument:** all ten share one interface (field in → value out) and one output shape, so it could be one layer with sub-modules, each sub-module documented within. Splitting prematurely could fragment the docs.
- This tension (one fat layer with sub-modules vs many thin layers) is the **first planning decision** to settle with the user, because it shapes the entire Documents/ tree and the build order.

Other big-picture flags raised during planning:
- **Multi-client generalization is the dominant design force.** The single most repeated lesson was that anything keyed to the sample (colours, row ranges, fixed positions) breaks on client #2. Every layer must be designed against "what happens when the documents are not Emicool's."
- **Determinism boundary.** Keep the generative model strictly away from load-bearing fields. The architecture should make it structurally hard for AI output to land in a numeric/legal field.

---

## 9. The "matrix is sacred" principle  [LOCKED]

The field matrix is the single source of truth for what every placeholder becomes. Two standing rules:

1. **Never hardcode a value, row range, or cell position that is really client-specific.** Keys must be semantic (organization name, sheet name, named cell reference, milestone name), never positional assumptions that hold only for the sample files.
2. **When the matrix and a real document disagree, surface it — do not silently pick one.** (Already hit: fields labelled "LoA" that are really static company records belong in a stored-constants lookup, not extraction. Flag, do not guess.)
