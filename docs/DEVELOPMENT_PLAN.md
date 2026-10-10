# Cadlete mfg-tools: Development Plan (first direction)

Status: draft for team review, October 2026.
Audience: Cadlete engineers and whoever maintains www.cadletedesigns.com.
Sources: product discussions with the Cadlete owner, desk research on viewers, DFM tools, quote APIs and competitor platforms, a read of https://www.pcbway.com/orderonline.aspx, and `docs/CADLETE_PCB_Supplier_Capability_Form.xlsx`.

---

## 1. Goal

Cadlete Designs is building a customer-facing PCB ordering tool in the style of JLCPCB and PCBWay, embedded on www.cadletedesigns.com.

**The heart of the project is a stable, good Gerber viewer.** It takes a full manufacturing package (Gerbers, drill, BOM, pick-and-place, stack-up) and produces a clean package that Cadlete can forward to a PCB design house or supplier.

The friction to remove: today Cadlete emails fab houses, waits, interprets the reply and relays it to the customer. The target is to quote quickly and then go straight to manufacturing, with the tool understanding the design well enough to know what capability it needs and to estimate the price. Quotes should get more precise as more quotes are seen.

Why Cadlete can beat JLCPCB/PCBWay on service: ask DFM questions up front, so customers think about failure and supply-chain risk before they order.

Build order of the whole product: viewer and package ingest, then analysis, then spec confirmation, then DFM questions, then quote, then supplier shortlisting, then automatic RFQs.

**Scope now:** electronics, PCB **fabrication** first. Assembly (BOM/pick-and-place quoting) follows once fabrication works; the viewer still ingests BOM and pick-and-place early so the package is complete. Mechanical (CNC, 3D printing, sheet metal) is a separate tool with its own checks and is deferred, since it is a huge effort.

---

## 2. Decisions already made

| # | Decision | Why |
|---|---|---|
| D1 | **Upload first, parse, pre-fill, customer confirms.** | Many customers are non-technical (including people whose boards were designed by AI) and do not know their own board's layers, vias, copper or finish. Parsing gives them a head start. |
| D2 | **The customer has the final say.** Every spec field is shown for check, edit and confirm. What they confirm is what goes into the quote and into production. | The parse can be wrong or incomplete, and production must build exactly what the customer agreed to. |
| D3 | **Uncertainty is visible.** Fields are green (detected), yellow (check) or red (needed). | Draws attention to what needs a human decision. |
| D4 | **No "not sure" option.** Every field must be decided and accepted. | An "unsure" box pushes work and time into production. A quote is requested only on a spec the customer has explicitly agreed to. |
| D5 | **The spec form copies PCBWay's field set and order**, pre-filled from the file. | PCBWay's process is the most mature and standard, and familiar to customers. |
| D6 | **Never build what already exists and is deployed.** Adopt first, build only the glue, and weigh cost vs. efficiency and cost vs. time. | Small team, large scope. |
| D7 | **Viewer: GRX self-hosted** (MIT). **Parser/analysis: gerbonara** (Apache-2.0) behind a swappable `AnalysisProvider`. | See section 8. |
| D8 | **AI proposes, deterministic measurement is the guardrail.** | Numbers like layer count, size and drill sizes always come from the parser. |
| D9 | **A Gerber zip from any common EDA tool must work by just uploading it**, with no renaming or special export settings. | This is how JLCPCB and PCBWay behave. It is the hard requirement for the parser. |
| D10 | **Every selectable capability must be covered by at least one supplier.** | Otherwise the customer can pick something nobody can build. |
| D11 | **Fabrication quote first, assembly later.** | Smaller first milestone. |
| D12 | **Green fields can be confirmed in bulk** ("These look right", one click per section). **Yellow and red fields are confirmed individually.** Bulk confirmation still records each field as confirmed, and all green fields appear in the final summary. | Keeps the flow fast for reliable detections while forcing a conscious decision on uncertain ones. |
| D13 | **Build standalone and embed-ready; decide the embed method later.** Milestone 1 is the Olimex ESP32-DevKit-LiPo Rev D sample, upload, safe unpack, layer detection, viewer, and the confirm form with the final gate. Quote and DFM follow. | The website is a static Astro site on Hostinger with a strict CSP and no backend, so the tool needs its own host. Keeping the app embed-ready (env-driven API URL and frame-ancestors, `lang`/`embed` URL params, resize helper) makes the later embed a small step. See section 11.1. |
| D14 | **UI quality bar: Elecbits XOR, PCBWay and JLCPCB.** Collapsible cards in XOR's order, label-left chip rows (no dropdowns), picture tiles where a choice needs one, a dark JLCPCB-style start screen, and a rotatable 3D board. Confirming works by clicking: rows are pre-selected, a click on a chip (even the selected one) confirms it, green rows confirm together, and each card has "Use standard options" for its red rows. | The first customer experience must feel familiar and quick. References and screenshots: `docs/research/ui-references.md`. |
| D15 | **The supplier capability form is the source of truth for every option a customer can pick.** Each option is linked to a question ID and tick-box in the xlsx, checked when the catalogue is generated. What PCBWay, JLCPCB and XOR show but the form does not ask is removed from the customer UI and listed under `notInForm` until the form asks it. **The tool does not go live until suppliers have confirmed coverage** (`npm run golive:check`). | Suppliers return exactly this form and the quote logic reads their answers. An option outside it cannot be matched to a supplier. |
| D16 | **Minimal layout: big viewer, few essentials beside it, details below.** Viewer left, sized to the window on desktop so it is fully visible without scrolling (full screen with Esc to exit), essentials panel right (board type, size, quantity, layers only), six cards underneath (Material and thickness open first, then the five detail cards, collapsed, showing their current choices), and an always-visible bottom bar for progress and the review button. | Matches how JLCPCB, PCBWay and XOR users work, and removes the cramped 400 px viewer. |
| D17 | **Show the customer's own STEP model.** If the upload contains a STEP file, the 3D view shows that model with its components (toggle back to the Gerber-built board). Read in the browser with OpenCascade (`occt-import-js`). | The STEP is the realistic design the customer made. |

---

## 3. Customer flow

```
Top of every page: location + currency selector (USA/USD, India/INR, Germany/EUR, UK/GBP)

Step 1  Upload package     zip (or loose files), optional BOM / pick-and-place / fab notes
                           -> safe extraction -> parse -> viewer renders the board
Step 2  Review & confirm   PCBWay-style spec form, pre-filled, each field tagged green / yellow / red
                           -> every field confirmed -> summary screen -> "I confirm these are
                              the exact specifications I want for my PCB"
Step 3  DFM questions      Yes/No checkbox + optional note per question, shown with the quote
        + quote            quote is requested on the confirmed spec
Step 4  Mark final         locks a versioned spec snapshot, sends to the Cadlete review queue,
                           Cadlete shortlists suppliers internally
```

Step 2 keeps the board visible next to the form. The customer can contact Cadlete at any time, but that happens outside the form; no field is ever left open inside it.

Upload screen basics (from the MakerVerse upload screen): drag and drop, a "Use our sample" board, a list of accepted files with size guidance (the website's current 10 MB limit is too small for Gerbers), units note, T&C and prohibited-items notice (IP infringement, export-controlled items, weapons), and a valid VAT ID for EU orders.

---

## 4. The confirmation model (core of the design)

Every spec field is stored with where it came from, not just its value:

```
FieldValue {
  value
  source:    jobfile | gerber_x2 | gerber_geometry | drill_file | fab_notes_ai | default | customer
  evidence:  short text, e.g. "Board outline layer, 100.2 x 80.1 mm"
  status:    detected (green) | check (yellow) | needed (red)
  confirmed: { by: customer, at: timestamp } | null
}
```

| Status | Meaning | What the customer must do |
|---|---|---|
| **Green: detected** | Read from structured data with a strong signal (job file, X2 attributes, outline geometry, drill file) and no conflict between sources | Quick confirm. A single "These look right" per section is allowed, and all green fields are still listed in the final summary |
| **Yellow: check** | Derived by heuristic or AI, taken from free text, partly detectable, or two sources disagree | Confirm or edit **individually** |
| **Red: needed** | Cannot be known from the files, or detection failed | Choose a value. A suggested value may be pre-selected but only counts once the customer clicks Confirm |

**Gate:** the quote request and "Mark final" stay disabled until every field is confirmed and the final "I confirm" tick is set. Changing a confirmed field re-opens just that field.

**Edit rules**
- The customer can edit any field, green included. An edit sets `source: customer`, and that value wins.
- If the customer's value contradicts the files (for example 2 layers selected for a 4-copper-layer set), show a visible conflict with both values and ask which is right. Never overwrite either side silently.
- On "Mark final", save an **immutable, versioned `BoardSpec` snapshot** plus the audit trail (sources, edits, timestamps, the final confirmation). This snapshot, not the raw parse, feeds the RFQ and the production hand-off.

**Helping a non-technical customer decide**
- Every field has a one-line plain-language explanation (EN/DE), the typical choice and why we suggest it ("Most boards use 1 oz copper").
- Red fields can show a suggested value (for example FR-4, 1.6 mm, 1 oz, HASL lead-free, which is the standard board in supplier-form sheet 11 case FAB-A; ENIG when fine-pitch parts or BGAs are present).
- DFM questions can prompt a change ("This board has BGA parts. Do you want ENIG?").
- Stretch: clicking a field highlights its evidence on the board (outline for size, smallest drill for min hole, mask openings for via process).

**If parsing fails** (corrupt or incomplete zip), the flow degrades to an all-red manual form. It never shows an error page.

---

## 5. What can realistically be detected from a Gerber package

This is a desk assessment. The Phase 0 spike must record the real result per fixture.

| Spec field (PCBWay order) | Source | Expected status |
|---|---|---|
| Layer count | Count of copper layers via X2 `FileFunction` or filenames; `.gbrjob` job file if present | Green |
| Board size X, Y | Outline layer bounding box (watch for cutouts, slots, panel rails) | Green; yellow if the outline is missing or has several closed shapes |
| Board type (single / panel) | Outline shape count, V-score or tab features | Yellow |
| Min hole size, hole count, plated vs. unplated, slots | Drill files (Excellon or X2) | Green; yellow if plating cannot be told |
| Min track / space | Geometry measurement on copper layers | Yellow at first. Promote to green only after it matches known values on all fixtures |
| Via process (tented / plugged / open) | Mask openings over via pads | Yellow |
| Edge connector, castellated holes, edge plating | Geometry heuristics at the board edge | Yellow, low confidence |
| Surface finish, thickness, copper weight, material, Tg | **Not in the Gerber.** Sometimes in `.gbrjob` (thickness, finish, stack-up), a stack-up file, a readme or a fab drawing. AI reads these text sources and quotes them as evidence | Green only from structured job-file data; yellow if AI-read text; otherwise red |
| Solder mask colour, silkscreen colour | **Never in the files** (layers show only where mask and ink go) | Red, with a common default suggested |
| Impedance control, blind/buried vias, special stack-up | Stack-up file or fab notes if given | Red or yellow |
| Quantity, lead time, destination | Customer only | Red until chosen |

Consequence: the physical fields (layers, size, holes) mostly come out green; the commercial and material fields mostly stay red until the customer picks. That is the intended behaviour and the reason the parse is never trusted alone.

### Role of AI (narrow on purpose)
- Read non-Gerber hints (readme, fab drawing text, stack-up file, `.gbrjob` notes, BOM) and propose values for what Gerber cannot carry. Each proposal quotes its source text and is yellow at best.
- Explain each field in plain language and say why a value is suggested.
- Never produce a number that measurement can produce.
- The first release can ship with no AI at all: parser-only detection plus red fields. AI is added later without changing the data model.

---

## 6. The spec form: PCBWay field set to reproduce

> **Superseded in part (October 2026, D15):** the options customers see now come from the supplier capability form, not from PCBWay. Section 12.2 and `docs/CAPABILITY_CROSSCHECK.md` list what changed. The table below is the original PCBWay reading, kept for reference.

Same order and wording as https://www.pcbway.com/orderonline.aspx (read in October 2026). Notes on how PCBWay itself works: upload is optional at the top and pre-fills layer count and size; the real file upload happens on the cart page after "Save to Cart"; price is calculated on a button click; lead time (including expedited) is chosen in the pricing panel. Cadlete differs by uploading first, as decided in D1.

| # | Field | Choices | Supplier-form IDs |
|---|---|---|---|
| 1 | Board type | Single pieces / Panel by customer / Panel by supplier | FAB-082, FAB-097 |
| 2 | Panel options (if panel) | Break-away rail yes/no; route process (supplier preference, V-score, tab route, both); X-out allowance accept/not; different designs 1 to 6 | FAB-083..088, FAB-097, FAB-098 |
| 3 | Size X, Y | mm / inch toggle | FAB-008..012 |
| 4 | Quantity | Presets 5 to 10,000 plus "Other" | FAB-091, FAB-092, FAB-094 |
| 5 | Layers | 1, 2, 4, 6, 8, 10, 12, 14 (extend later) | FAB-001..003 |
| 6 | Material | FR-4, Aluminium, Rogers, HDI (4+ layers), Copper base | FAB-004, FAB-005 |
| 6a | Material sub-options | FR-4 Tg (130-140, 150-160, 170-180, S1000H TG150, S1000-2M TG170); Rogers model (4003C, 4350B); thermal conductivity (1.0, 1.5, 2.0, 3.0 W/m·K); MCPCB structure (metal core in middle / metal base on bottom) | FAB-004, 007, 118, 120 |
| 7 | Thickness | Options depend on material (for example 0.2 to 3.2 mm for FR-4) | FAB-015..017 |
| 8 | Min track / spacing | 3/3, 4/4, 5/5, 6/6, 8/8 mil | FAB-026..029, FAB-033 |
| 9 | Min hole size | 0.15, 0.2, 0.25, 0.3, 0.8, 1.0 mm, no drill | FAB-034, FAB-047 |
| 10 | Solder mask colour | Green, Red, Yellow, Blue, White, Black, Purple, Matte black, Matte green, None | FAB-058 |
| 11 | Silkscreen colour | White, Black, Yellow, None | FAB-064 |
| 12 | Surface finish | HASL leaded, HASL lead-free, ENIG, OSP, hard gold, immersion silver, immersion tin, ENEPIG, selective combinations, none; thickness sub-selectors per finish | FAB-055..057 |
| 13 | Via process | Tenting / Plugged with solder mask / Not covered | FAB-049, FAB-103 |
| 14 | Finished (outer) copper | Bare to 13 oz | FAB-020, FAB-022 |
| 15 | Inner copper | 1, 1.5, 2, 3, 4, 5, 6 oz | FAB-021, FAB-023 |
| 16 | Edge connector (gold fingers) | Yes/No; bevel none, 20, 30, 45 degrees; edge finish | FAB-024, FAB-025, FAB-112 |
| 17 | Advanced options (collapsed) | Peelable mask, hole copper thickness (20 to 70 µm), UL marking, date code, serial numbers, remove product no.; checkboxes for castellated holes, edge plating, impedance control, halogen-free, custom stack-up, carbon ink, resin-filled/capped vias, via-in-pad, press-fit, countersink/counterbore, Z-axis milling, black FR4, embedded copper, cavity, semi-flex, hybrid, back-drill, partial hard gold | FAB-024, 044, 049..054, 061..063, 067..069, 101, 102 |
| 18 | Special request | Free text, 200 characters; PO number | Goes with the confirmed spec |
| 19 | Layer order (optional) | L1 to L8 text | Custom stack-up |
| 20 | Ship to | Country, shipping method with cost and days | Location/currency selector |

Deferred: SMD stencil section, Assembly section (turnkey / kitted / combo, side, quantity, sensitive parts, part counts), FPC / rigid-flex (FAB-071..081 exist in the supplier form), CNC / 3D.

**Rules**
- Option lists are **generated from the supplier capability data** (the xlsx imported to JSON), not hard-coded, so the form and the supplier data cannot drift apart.
- An option no supplier covers is shown disabled with "Ask us".
- Dependent options work like PCBWay: choosing aluminium hides Tg and shows thermal conductivity; the thickness list changes with material; HDI needs 4+ layers.
- Defaults equal sheet-11 case FAB-A, so there is always a quotable state.
- Labels in English and German from the start.

---

## 7. Supplier data (`docs/CADLETE_PCB_Supplier_Capability_Form.xlsx`)

Question IDs are the schema of Cadlete's capability data:

| Sheet | Content |
|---|---|
| `4_PCB_Fabrication` | FAB-001..127: layers, materials, size, thickness, copper, trace/space, drilling, vias/HDI, finish, mask/silkscreen, impedance, thermal, flex, panels, quality, MOQ and quantity ranges, lead-time tiers |
| `5_PCB_Assembly`, `6_Sourcing_BOM`, `7_Firmware_Testing`, `8_Testing_QA` | Assembly and test capability (later phase) |
| `3_NRE_Stencil`, `9_Lead_Times`, `10_Rate_Card` | NRE, stencil, lead times (LT-*), surcharges and unit rates (ADD-*) |
| `11_Quote_Cases` | Test boards the suppliers quote (FAB-A 2-layer standard, FAB-B 4-layer ENIG, FAB-C 6-layer impedance, FAB-D aluminium LED, ASM-E/F assembly, TURN-G turnkey). Its columns (qty, board type, size, layers, material, thickness, outer copper, finish, mask colour...) mirror the spec form |

Suppliers should fill sheet 11 for the standard boards before launch to seed the quote ledger (section 11).

---

## 8. Viewer and analysis: what to adopt, what to build

### 8.1 Open-source parsers and viewers

| Option | Licence | Status (checked Oct 2026) | Verdict |
|---|---|---|---|
| **gerbonara** (Python) | Apache-2.0 | Active; last commit Apr 2026, v1.6.3 | **Core parser and analysis library.** Reads Gerber RS-274X and Excellon, detects layer stacks from filenames, renders SVG, exposes geometry |
| **GRX** (hpcreery/GRX, WebGL, TypeScript/React) | MIT | Active (Sep 2026). Single maintainer, about 35 stars | **Primary in-browser viewer, self-hosted.** Gerber X1/X2/X3, Excellon/XNC, DXF, GDSII. No ODB++/IPC-2581 yet |
| tracespace (`pcb-stackup`, `gerber-to-svg`) | MIT | **Stale**: stable releases from 2022, v5 stuck in alpha, last commit Jan 2025 | Fallback or reference only. viewer.tracespace.io is a useful UI reference |
| gerbv / libgerbv | GPL-2.0 | Active | Reference only (GPL, desktop) |
| pygerber | MIT | v2.4.3, Mar 2025 | Alternate parser if gerbonara has gaps |
| KiCad (`kicad-cli`) | GPL-3.0 | Very active | Generate test fixtures and cross-check, as a separate process. Not a Gerber rule checker |
| KiCanvas | MIT-style | Active | Viewer for KiCad *source* files; possible later |
| OdbDesign | AGPL-3.0 | Active | ODB++ later; AGPL is a licensing concern |

Avoid GPL and AGPL code as linked dependencies.

**GRX licence (read from the repo):** `LICENSE` is MIT, (c) 2026 Hunter Creery; importer packages declare MIT; `engine` and `viewer` fall under the repo licence. Commercial use, modification and redistribution are allowed. Caveats: bus factor (about 791 commits by one maintainer, so vendor a pinned copy and review it); an open bug about rendering precision away from board centre in Chrome; no ODB++/IPC-2581; third-party dependencies (React, regl, Mantine, chevrotain, comlink, earcut, gl-matrix) need an automated licence audit in the spike; it is a viewer only, with no DFM or quote facts.

### 8.2 Altium 365 Embeddable Viewer

Plug and play (`embed.js`, about 5 lines, builds an iframe), free, 2D view of Gerber RS-274X/X2, NC drill and ODB++, layer toggles, measurement, Gerber Compare, 200 MB upload.

Catches: the licence stores a **visualized image of uploaded designs** and may retain it; the ZIP must be at a **public URL**; no modification, no charging users for the viewer, Altium branding stays; "as is" with no SLA; the embed script uses undocumented `postMessage` with target origin `*`; there is no documented way to read measurements out of it. Altium's own security certifications are unverified.

Decision: use it only for sample boards and demos, or for customer files with explicit consent (with short-lived signed URLs, deletion after the session, script loaded only on the viewer page, isolated subdomain with a strict Content-Security-Policy, and Altium's data-handling answers in writing). The Altium 365 GraphQL API is not a fit (workspace-based, gated, no Gerber-specific mutation).

### 8.3 Other viewers and DFM tools (manual benchmarks only)

Ucamco Reference Gerber Viewer (gerber.ucamco.com): format-accurate; the **accuracy benchmark** for every fixture; no embed API found. JLCDFM, NextPCB HQDFM, AdvancedPCB FreeDFM, Sierra Better DFM, JHDPCB, PentaLogix ViewMate (DFM from about $195), Siemens PCBflow (Valor NPI, 1000+ checks, free sign-up, no public API or embed found), QueenEMS, GerbLook, ZofzPCB, PCBWay's viewer: websites, not embeddable, free to use manually.

**No mature open-source DFM checker for arbitrary third-party Gerbers exists.** We build the rule checks ourselves on a parser. That is also where Cadlete differentiates.

### 8.4 Engines and APIs we could buy

| Option | What it does | Terms | Verdict |
|---|---|---|---|
| **Boardera DECODE API** (Siemens ecosystem) | Gerber/ODB++ in, JSON out: stack-up, dimensions, drill data, DFM (SpeedDFM), BOM analysis, assembly planning and pricing. Built for quoting | Pay per use; no public price, docs or trial found | **Top candidate for analysis + DFM.** Contact first |
| Boardera QuickPrice (also in PCBflow) | Manufacturers define pricing models; instant estimates | Unpublished | Candidate for the instant quote |
| Boardera PCBSalesCenter | Full fabricator storefront | Unpublished | Compare against building the web flow |
| **Luminovo PCB Pricing** | Pricing matrices to API-ready instant pricing | Unpublished | Candidate for the quote engine. Supplier rate cards are pricing matrices |
| JLCPCB API, PCBWay Partner API | Real fab pricing and ordering | Gated: approval, order history, business profile | Apply; price benchmark and supplier channels |
| OSH Park API | Upload, project and order creation | Request access | Minor |
| DFM Now!, Valor DFMStream, Ucamco UcamX | Desktop CAM/DFM | No SDK or terms found | Ask only if Boardera fails |
| AISLER, Seeed Fusion, ALLPCB | Web quote only | No public API | Not usable |

### 8.5 Strategy

1. Viewer: GRX self-hosted. Altium embed only for samples or with consent.
2. Analysis and DFM: a time-boxed vendor evaluation (1 to 2 weeks, in parallel with the viewer spike): Boardera DECODE first, then Luminovo. Fallback: gerbonara measurements plus our question bank.
3. Quote: compare Boardera QuickPrice and Luminovo against our own engine fed by the supplier forms. Apply for JLCPCB and PCBWay API access.
4. Build only what no vendor gives us: supplier capability database, the confirmation form and question bank, capability matching and shortlisting, RFQ automation, quote ledger and learning loop, website integration.
5. One swappable `AnalysisProvider` interface (design facts plus DFM findings). Implementations: Boardera, gerbonara. The app does not care which one runs.

### 8.6 Vendor evaluation criteria (score each)
- Price per analysis or seat, free tier, minimums, rate limits.
- Accepts a plain Gerber zip from any EDA tool (KiCad, Altium, Eagle, OrCAD) without renaming.
- Accuracy on our fixtures vs. known values and vs. PCBflow.
- Speed (seconds per board), uptime, SLA.
- Per-supplier rule sets, so DFM follows *our* suppliers' capabilities.
- White-label and embed rights; hosted vs. self-hosted.
- **Confidentiality:** customer designs would go to a third party. Needs a DPA and must fit ISO 27001. This may rule some vendors out.
- Time to integrate vs. time to build the same ourselves.

---

## 9. Architecture and data model

```
mfg-tools/
  docs/                     supplier form (exists), this plan, research notes
  data/suppliers/           imported supplier capability JSON
  services/analysis/        Python (FastAPI): gerbonara parsing, layer detection, per-layer SVG,
                            measurements, BOM/PnP parsing, DFM engine, quote engine
  apps/web/                 Next.js/React: upload, GRX viewer wrapper, spec confirmation,
                            DFM questions, quote, submit
  packages/schema/          shared types (FieldValue, BoardSpec, DesignFacts, SupplierCapability,
                            Question, Quote)
  fixtures/                 real Gerber sets from KiCad, Altium, Eagle, EasyEDA, Fusion
```

Core types:
- `ManufacturingPackage`: normalised bundle with identified layers (copper, mask, silk, paste, outline, drill), stack-up, BOM, pick-and-place, fab notes, and flags for what is missing.
- `DesignFacts`: raw measurements from the parser (board size, layers, min trace/space, drills, vias, SMD/THT/BGA counts). Advisory.
- `FieldValue` / `BoardSpec`: provenance-tagged fields (section 4) and the confirmed, immutable, versioned snapshot. **Authoritative for quoting and production.**
- `SupplierCapability`: from the Excel form, keyed by FAB/ASM/LT/ADD IDs.
- `Submission`: package, facts, confirmed spec, DFM answers, quote, status.

### Upload and analysis flow
1. The customer uploads the zip **to our server**, not into a third party's box. We need the file to analyse and quote it.
2. The analysis service unpacks it safely, identifies layers, measures it and returns `DesignFacts` plus `FieldValue` proposals.
3. The viewer (GRX, or Altium's embed for samples) only *displays* the file. It is swappable. The analysis is what feeds the form and the quote.

### Safe handling (applies to every option)
Untrusted zips mean zip bombs, path traversal ("zip slip"), oversized files, malware and hostile parser input. Controls: upload size and file-count limits; extension and content-type checks; safe extraction into an isolated temp dir with total-size and ratio limits; virus scan; parsers in a sandboxed container with CPU, memory and time limits and no network; random per-upload IDs; encryption at rest and in transit; access control so one customer cannot read another's files; retention policy with automatic deletion; rate limiting and bot protection on upload; audit logging; a penetration test before launch.

GRX specifics: parsing and rendering run in the visitor's browser (Web Workers), so designs stay on our servers. Supply-chain risk is npm: pin versions, commit the lockfile, run `npm audit` and a licence scan, review the vendored code.

Compliance: Cadlete advertises ISO 27001, so uploaded designs are confidential. Any vendor that receives designs (Altium embed, Boardera, Luminovo) needs a signed data-processing agreement, a stated retention period and a stated processing location (EU, India or US). This section is a design review from documentation, not a security audit.

---

## 10. Phases (first direction of development)

### Phase 0: Spike (first, 1 to 2 days, vendor work in parallel for 1 to 2 weeks)

Goal: de-risk the whole project against real files.

- **Fixtures.** No customer files exist yet, so collect 8 to 10 packages from public open-hardware repos, covering KiCad, Altium, Eagle/Fusion, EasyEDA and OrCAD, and awkward cases: odd filenames, X2 attributes, aperture macros, slots, 8+ layers, board cutouts, nested zip folders, mixed-case names, extra files (readme, assembly drawings), drill as Excellon or Gerber X2. Check each licence before committing a file to `fixtures/`; add real customer files later. Keep a manifest (source URL, EDA tool, licence, expected facts: size, layers, drill count).
  - Candidate sources (public GitHub; confirm each actually contains Gerbers and re-check licences): `espressif/esp-dev-kits` and `espressif/esp-hardware-design-guidelines` (Apache-2.0), `OLIMEX/ESP32-DevKit-LiPo` (Apache-2.0), `adafruit/Adafruit-Metro-ESP32-S2-PCB` and other Adafruit `*-PCB` repos (Eagle), `opulo-inc/lumenpnp` (KiCad, multi-board), Arduino and SparkFun open-hardware boards, KiCad official demo projects, KiCad forum "released Gerbers" threads, JLCPCB and PCBWay public sample pages (check terms first).
- **Format matrix.** KiCad (X2 attributes; `.gtl/.gbl` or `-F_Cu.gbr`), Altium (`.GTL/.GBL/.GKO/.GM1`, `.TXT` drills), Eagle/Fusion (`.cmp/.sol/.plc`, `.drd`), OrCAD/Allegro (`.art`), EasyEDA. Layer detection uses filename, extension and X2 attribute together.
- **Run GRX (viewer) and gerbonara (measurements) on every fixture.** Record what breaks. Decide whether gerbonara alone is enough or needs patches, pygerber or tracespace as backup.
- **Real-browser tests of every viewer** (Playwright or similar): GRX (self-hosted and iframe), Altium embed (does it render our fixtures, behaviour with a signed expiring URL, what leaves the browser in the network tab), Ucamco as the accuracy reference. Record rendering errors, load time and layer handling per fixture.
- **Confidence table.** Per fixture, record which spec fields came out green, yellow or red and whether values matched the EDA tool. This sets the real confidence thresholds for section 5.
- **Manual benchmark.** Run each fixture through PCBflow and enter the same spec on pcbway.com.
- **Vendor evaluation** (section 8.6): contact Boardera (DECODE, QuickPrice, PCBSalesCenter) and Luminovo; apply for JLCPCB and PCBWay APIs. Output: a cost/time/accuracy comparison and a recommendation per layer (viewer, analysis plus DFM, quote).
- **Licence scan** of GRX's dependency tree.

### Phase 1: Schema, supplier data and the manual spec form

1. `packages/schema/`: `FieldValue`, `BoardSpec`, status rules and gate logic.
2. Import the supplier xlsx to `data/suppliers/` JSON. Generate option lists and a coverage report listing options with no supplier.
3. The PCBWay-style spec form with every field red/manual (no parser yet): dependent options, defaults from case FAB-A, confirm/edit controls, the final "I confirm" step and the gate. This is also the permanent fallback when parsing fails.

### Phase 2: Package ingest and viewer (the core deliverable)

- Zip or loose-file upload with its own size limit.
- Safe extraction (section 9).
- Layer identification from names, extensions and X2 attributes, with a manual "assign layer" fallback (which marks layer-derived fields yellow).
- Completeness check: flags missing outline, drill, mask and so on.
- GRX-based viewer: top/bottom view, per-layer toggles, pan/zoom, measurement ruler, drill overlay, board size readout. Where GRX lacks something (layer auto-detection from a zip, side flip, theming), add a thin wrapper, not a fork.
- BOM and pick-and-place upload: table view, column mapping, component overlay on the board. Cross-check BOM vs. pick-and-place and fail loudly on missing designators.
- "Manufacturing package" export: a clean, consistently named zip plus a JSON summary that can be forwarded to a design house or supplier.
- "Use our sample" board.

### Phase 3: Parser detection with confidence

- gerbonara (or the chosen vendor behind `AnalysisProvider`) produces `DesignFacts` and `FieldValue` proposals: layers, size, drills, job file, X2 attributes, via process heuristics, trace/space measurement.
- Fields turn green or yellow per section 5. Conflicts between sources or with customer edits are surfaced.
- BOM/pick-and-place analysis: SMD vs. THT vs. BGA/QFP counts, unique parts, populated sides, mismatches.

### Phase 4: DFM questions

- **Baseline: a deterministic question bank** with trigger conditions on the confirmed `BoardSpec` and `DesignFacts` (examples: min via drill under 0.2 mm, BGA present, quantity of 1,000 or more, ENIG selected). Each question is a Yes/No checkbox plus an optional note. Testable, and the safety net.
- Capability warnings compare the spec to the supplier envelope (for example board exceeds max size), with the message "If this is your final design, we'll review it and match you with the right supplier."
- **AI layer, added after the baseline works** (Claude or Cadlete's own models): (a) generate extra design-specific questions, (b) match free-text requirements and fab notes to supplier capabilities, (c) explain findings in plain language, (d) review the BOM for supply risk. Each AI question must cite the measured fact it is based on. The user said this cannot be only a hard-coded lookup, so AI is wanted; it proposes, and deterministic checks stay as guardrails.
- Downloadable DFM/verification report combining the render, measured facts, the confirmed spec and the customer's DFM answers (JLCPCB and Eurocircuits both do this).

### Phase 5: Quote

Staged approach.

**5a. Fast human-in-the-loop quote (launch early).**
1. The tool builds an **RFQ package** from the confirmed spec: cleaned manufacturing package, spec sheet (size, layers, material, finish, quantity, special options) and the customer's DFM answers.
2. It emails shortlisted suppliers with a structured reply link or form that matches sheet 11 (fabrication, NRE, stencil, assembly, components, shipping, lead time, validity). Replies by email, PDF or Excel are also accepted.
3. Replies become **quote records**. AI extracts line items from free-form emails and PDFs; a Cadlete person confirms the extraction in an internal screen.
4. Cadlete adds margin and sends the customer a quote page and email within hours, not days. The customer can accept and pay or order from that page.

**5b. Rule-based instant estimator** (ships alongside). Estimate from the rate card (ADD-*), lead times (LT-*), NRE/stencil data and quantity breaks. Output mirrors sheet 11 and is labelled indicative. Location and currency (USD, INR, EUR, GBP) drive currency, shipping and transit time. Per D4, the quote is requested on the confirmed spec; an optional non-binding live price preview while editing is a nice-to-have and not part of the gate.

**5c. Learning loop (how the quote gets more precise).**
- *Quote ledger:* every supplier quote and every won order is a training row: spec/facts (area, layers, min trace/space, min drill, finish, material, thickness, copper, quantity, via type, special options, assembly counts) mapped to supplier price components, lead time and the final price paid.
- *Method, in order:* (1) a transparent formula (area x layer count x quantity-break base price, plus multipliers for finish, impedance, via type and so on), parameters seeded from the rate cards; (2) re-fit parameters from the ledger per supplier (regression); (3) after a few hundred rows, add a gradient-boosted model predicting a **range (quantiles), not one number**.
- *Confidence gate:* if the design is close to ones already quoted and the range is tight, show a firm instant price; if it is unusual (rare features, out-of-range values), fall back to 5a. More quotes go fully automatic as confidence grows.
- *Measure it:* predicted vs. actual quote (MAPE), share of quotes served automatically, time-to-quote, with a held-out set of past quotes to test each model change.
- *Feedback:* record accepted and rejected prices and supplier revisions.
- Keep the model small and explainable first, so Cadlete can see why a price came out as it did.

**Quote lifecycle** (from Hubs and Spanflug): quote versions ("duplicate quote" instead of re-uploading), validity period (Hubs 30 days; Spanflug 4 weeks for the PDF and 24 hours for cart price), PDF quote, minimum order value.

### Phase 6: Final design and supplier shortlisting

- "Mark final" sends the confirmed spec snapshot, package, facts, DFM answers and quote to a Cadlete review queue.
- Shortlisting engine: suppliers whose capability covers every requirement, ranked by price, lead time and certifications. The coverage report flags selectable options with no supplier. The platform picks the supplier; the customer sees one counterpart (Spanflug and MakerVerse pattern).

### Phase 7: Full automation (later)
Auto-send RFQs with no human step, auto-accept supplier replies above an extraction-confidence threshold, instant firm quote and order for in-distribution designs.

### Later
Assembly quoting and stencil; flex and rigid-flex; AI reading of fab notes and stack-up with plain-language help; evidence highlighting; native ODB++, IPC-2581 and KiCad input; in-CAD quoting (Xometry offers add-ins for SolidWorks, Fusion and Onshape; a KiCad/Altium equivalent is an idea); the mechanical tool.

---

## 11. Website integration (www.cadletedesigns.com, checked)

- Offices in Ahmedabad, Rajkot and Ludwigsburg (Germany); ISO 9001, 13485 and 27001; English/German switcher.
- Existing "Get Instant Quote" header button, a Request a Quote modal with Mechanical vs. Electronics tracks (10 MB upload limit, too small for Gerbers) and a Free DFM tools section (BOM/Component Risk Checker, DFM Path Advisor).
- Embed from "Get Instant Quote" and the Electronics track; list the tool in the Free DFM tools section. Mechanical is shown as a choice but deferred. Embed method (iframe, web component or hosted subpath) to be agreed with whoever maintains the site.
- Needs English and German UI, USD/INR/EUR/GBP, Germany as a destination, confidential handling of uploads (ISO 27001), and reuse of the existing BOM/Component Risk Checker logic where sensible.

### 11.1 Findings from reading the website repo (github.com/CADLETE/cadlete-web2.0, October 2026)

- **Stack:** Astro 7 static site, Tailwind 4, TypeScript, Node 22.12 or newer. Zero JavaScript by default, no server code. English and German via `src/i18n` and `/de/` pages; `PageLayout.astro` takes a `lang` prop.
- **Hosting:** production cadletedesigns.com runs on **Hostinger** (static files plus `public/.htaccess`); `cadlete-web20.vercel.app` is the Vercel preview alias. A Python backend cannot run on Hostinger's static hosting, so the tool needs its own host, on a subdomain such as `quote.cadletedesigns.com`.
- **CSP** (identical idea in `vercel.json` and `public/.htaccess`): `default-src 'self'`, `connect-src` limited to self, FormSubmit and Google, `frame-src` limited to Google Tag Manager, `frame-ancestors 'none'`, `X-Frame-Options: DENY`, COOP and CORP `same-origin`. To embed the tool later, `frame-src` (iframe) or `connect-src` (island plus API) must name our subdomain in **both** files.
- **Brand tokens:** red `#E8251A`, black `#111111`, white, surface `#F5F5F5`, border `#E8E8E8`; Poppins for headings and buttons, Inter for body; red 11px caps section labels.
- **Existing hooks:** the "Get Instant Quote" button opens `RequestQuoteModal.astro` (`data-open-rfq`), whose Electronics list includes "PCB Fabrication" (`src/content/rfqServices.ts`; attachments capped at 10 MB through FormSubmit.co). A `/tools` section (`src/content/toolkit.ts`, `ToolPageTemplate.astro`) holds pre-launch tool concepts with early-access forms and no backend.
- **Rules of that repo:** never push to `main`; work on `varun_dev2` or a branch the owner names; real imagery only; German copy needs the review caveat. Embedding edits will follow those rules and need the owner's go-ahead.
- **Embed-ready rules for our app:** configurable base path and API URL; usable from 360 px wide with no `100vh` assumptions; URL parameters `lang`, `currency` and `embed=1`; an optional `postMessage` height helper with an origin allow-list, active only when `embed=1`; env-driven `frame-ancestors`; brand tokens kept in one `tokens.css`; EN/DE strings from the first screen; no third-party scripts.

### 11.2 Corrections found while preparing the build

- **gerbonara 1.6.3 requires Python 3.12 or newer.** The development machine has 3.11, so 3.12 must be installed before the analysis service can run.
- **GRX is not published on npm** (the `@grx/*` packages return 404). It is a pnpm/Turborepo monorepo whose engine depends on workspace packages and has no documented embeddable component API. "Adopt GRX" therefore means vendoring a pinned commit and finding an integration seam. Milestone 1 renders per-layer SVG from gerbonara behind a swappable `BoardRenderer` interface; a time-boxed spike decides whether GRX replaces it.

---

## 12. Verification

- **Gate tests:** with any red or unconfirmed field, quote request and "Mark final" are disabled; they enable only when every field is confirmed and the final tick is set; changing a confirmed field re-opens only that field.
- **Provenance tests:** editing a green field sets `source: customer`; a contradiction between a customer value and the files raises a conflict and never overwrites silently; the final snapshot is immutable and carries the audit trail.
- **Parser accuracy per fixture:** a table of fixture vs. detected layers, size, min drill and status colour, compared with the EDA tool's own numbers (size within 0.05 mm, exact layer count). No field may be green until it matches on all fixtures. Visual check against the Ucamco viewer, viewer.tracespace.io and the EDA tool's render.
- **Missing and wrong file paths:** missing outline, missing drill, wrong names, corrupt zip lead to yellow/red fields or the manual form, never an error page.
- **Form:** every PCBWay field in section 6 is present in the same order; dependent-option rules covered by unit tests; a test fails if a selectable option has no supplier and is not marked "Ask us"; the default state equals case FAB-A and produces a price.
- **DFM:** for each fixture, assert the expected questions fire; each AI question must cite a real measured fact.
- **Quote:** reproduce sheet-11 cases and compare totals with supplier quotes; track MAPE once the ledger exists.
- **End to end (browser):** upload a fixture zip plus BOM and pick-and-place, view the board, review pre-filled fields with colours, edit one, accept a suggested value on a red one, confirm the rest and tick the final confirmation, answer DFM questions, get a quote, export the manufacturing package, mark final, inspect the saved snapshot.
- **Benchmark:** upload the same fixture on pcbway.com and JLCPCB and compare pre-filled values and field order.

---

## 12.1 Milestone 1 status (October 2026)

Built and running locally (`npm run dev`), not committed yet:

- **Schema** (`packages/schema`): field catalogue (51 fields in 7 XOR-style cards, EN/DE, supplier-form IDs, picture/"More"/"Ask us" hints), confirmation gate with "use standard options", conflicts, snapshot. 52 tests. A shared vector file (`gate-cases.json`) and a golden session file run the same cases in TypeScript and Python.
- **Fixtures** (`fixtures/`): OLIMEX ESP32-DevKit-LiPo Rev C and D (Apache-2.0, pinned commit) plus four negative packages, with expected values computed independently of the parser.
- **Analysis service** (`services/analysis`, Python 3.12, FastAPI, gerbonara): safe zip extraction, layer detection from X2 attributes then file names, measurements (layers, outline size, drills, narrowest track), proposals with green/yellow/red status, isolated worker with timeout, session API with board geometry for the 3D view, blank sessions, project details, streaming upload limit, rate limit. 104 tests.
- **Web app** (`apps/web`, React, Vite, Tailwind 4, three.js): rebuilt in October 2026 to the XOR/PCBWay/JLCPCB bar (D14). Dark start screen with drop zone, a no-files quick start (layers, size, quantity) and sample boards; a spec page with a sticky board card (rotatable **3D board**, flat Top/Bottom, layers list, progress, "Confirm detected", "Review and confirm") beside seven collapsible cards (Project, Board configuration, Electrical and surface, Vias and drill, Edge and mechanical, Testing and quality, Packaging and delivery) holding 51 fields as chips, swatches and original picture tiles; a review slide-over with the final "I confirm" tick and a locked, downloadable snapshot; EN/DE; embed mode. The 3D board is built in the browser from the real outline, holes and per-layer SVGs, and mask colour and finish chips recolour it instantly. For the Olimex Rev D sample all 38 visible values are confirmed in 10 clicks, plus review, tick and confirm. Checked in a real browser at 1440 px and 390 px (no horizontal scroll) and inside 420 px and 900 px iframes on another origin; the embed check caught and fixed a resize feedback loop caused by viewport-height sizing.

Not done yet: GRX spike (see `docs/research/viewer-spike.md`), via-process detection from mask openings (the field stays red), measurement ruler, evidence highlighting on the board, real product photos instead of our drawn illustrations, the review slide-over inside a tall auto-resized iframe (it covers the iframe, not the visible part of the host page), an accounts area (My Projects, Billing) like XOR's, the price panel, and browser tests in CI (manual `apps/web/e2e/smoke.sh` and `embed-check.sh` exist).

Differences from the plan above worth knowing:
- Files are never rejected for an unknown extension. Kind is decided by sniffing content; unrecognised layers get a "assign layer" menu.
- Board size uses the centre line of the outline strokes, which matches KiCad and the CAM convention (27.94 x 48.26 mm for Olimex Rev D).
- The Olimex PTH drill file includes four routed slots; they count in the smallest-hole tier but are not yet reported separately.

## 12.2 UI and supplier-form alignment (October 2026)

**Layout (D16).** `BoardViewer` (3D / Top / Bottom / Layers, zoom, Fit, full screen), `Essentials` panel, `SpecPage` cards (Material and thickness, Surface and colour, Copper and stack-up, Vias and drilling, Edges and special processes, Quality and delivery), `ActionBar`. Project name is edited in the header. The viewer height follows the window (`100dvh` minus header and bar) except when embedded (`?embed=1`) or on small screens, where it is a fixed pixel height, because viewport-based sizing makes the host iframe loop. Full screen uses the browser Fullscreen API and falls back to filling the page; **the host page iframe needs `allow="fullscreen"`**.

**Supplier-form source of truth (D15).** `packages/schema/tools/make_supplier_form.py` extracts the xlsx into `supplier-form.json`; `make_catalogue.py` links each option to a tick-box (`xl`) and fails if the label is missing; options that are not capabilities (No, None, Standard) are `logical`. 42 fields, 183 options, 162 linked, 21 flow-only. Removed because the form does not ask them: product type, metal-core structure, brand lists, Kelvin test, "Superb" quality, silkscreen technology, paper/box choices, castellated edge count, PCBWay-only copper weights and hole sizes. HDI moved from material to Vias (the form treats it as a via build). Gold fingers, castellated holes and impedance stay as their own rows; plated edges, blind slots, press-fit and back-drilling moved into the special-processes list. Thickness for aluminium and copper core reuses the general list and is flagged provisional. Run `npm run capabilities:build` after editing the xlsx or the generator.

**Go-live gate.** The preview banner (yellow bar, "Show form references" turns on `?audit=1`, which tags every row and option with its FAB ID) stays until `VITE_GO_LIVE=1`. `npm run golive:check` exits 1 until `packages/schema/supplier-coverage.json` shows every option answered "we offer this" by at least one supplier; `npm run golive:report` regenerates `docs/CAPABILITY_CROSSCHECK.md` (rules, status, removed items, every option with its form link). Add the missing questions to the next form version if any removed item should come back.

**STEP model.** The API recognises STEP by content (`ISO-10303-21`), exposes `model3d` in the session and serves `GET /api/sessions/{id}/model.step` (sandbox CSP). The browser tessellates it in a worker (`step.worker.ts`, 5 to 10 s for the 5.8 MB Olimex model, longer for big assemblies) and groups triangles by colour. Sample: Olimex Rev D with a KiCad-exported STEP (`fixtures/olimex-esp32-devkit-lipo/rev-d-3d/`). Passives that KiCad ships only as VRML are absent from a KiCad STEP export; that is a CAD-side limit. **Licence flag:** `occt-import-js` is LGPL-2.1 (OpenCascade). It is loaded as a separate unmodified `.wasm` file, the normal compliant use, but our rule was to avoid GPL/AGPL, so confirm LGPL is acceptable. The tool's host needs `worker-src 'self' blob:` and `script-src 'wasm-unsafe-eval'` in its CSP. VRML (`.wrl`) and other formats are not read yet.

Tests: 58 schema, 34 web, 107 API. The browser smoke test (`apps/web/e2e/smoke.sh`) also checks full screen and Esc.

---

## 13. Open questions (none block Phase 0 or 1)

1. Which EDA tools do Cadlete's customers mostly use? (sets fixture priority)
2. (Settled, see D12) Bulk confirmation for green fields, individual for yellow and red.
3. Review queue: admin UI with login, or email to the team for v1?
4. Retention and confidentiality policy for uploaded designs.
5. Which models for the AI layer later: Claude API or Cadlete's own?
6. Altium licence: confirm that a commercial quoting site counts as "offering the viewer's functions to website visitors", that a quote is not "a fee for use of the viewer", and whether stored design images can be excluded for our embeds.
7. Budget ceiling for a paid analysis or pricing API, and whether sending customer designs to a third party is acceptable under Cadlete's confidentiality commitments.
8. v1 panel options: include "single" and "panel by supplier" now and add customer panels later? (recommended)
9. Shipping in v1: destination country only until supplier shipping data exists? (recommended)

---

## Appendix A: Competitor research (as of Oct 2026)

Hubs, Xometry, MakerVerse and Spanflug are all **mechanical** and offer no PCBs. For PCB-specific UX, use JLCPCB, PCBWay and Eurocircuits. Three of the pages (Hubs, Xometry, MakerVerse upload) render with JavaScript and could not be read directly, so some details come from help pages and search summaries. Marketing claims (accuracy, "binding" prices, 90% effort saving) are vendor statements and unverified.

### Patterns to take
1. **Price on upload, live updates** (Hubs, Xometry, Eurocircuits). Eurocircuits also has a no-upload "Fast Price" from parameters.
2. **Detect, then confirm** (JLCPCB detects size and layers from the zip and asks the user to confirm; MakerVerse's AI matches drawings to 3D models and asks for confirmation). This is the basis of D1/D2.
3. **A human reviews behind the "instant" quote** (Xometry sales engineers and QC; Eurocircuits engineers check 100% of data; JLCPCB engineers send a DFM image). Validates Phase 5a.
4. **Pricing is learned, not hand-written** (Xometry neural-net pricing on marketplace jobs; MakerVerse benchmarks against sales history and live capacity with automated sanity checks). Matches the ledger design.
5. **The platform picks the supplier** (Spanflug, MakerVerse).
6. **Quote lifecycle** (Hubs 30-day price lock and "New Version"; Spanflug 4-week PDF, 24-hour cart price, minimum order EUR 250).
7. **DFM as a report** (JLCPCB one-click PDF; Eurocircuits "PCB verification report").
8. **Strict, documented assembly inputs** (JLCPCB BOM: Designator, Footprint, Quantity, Value, LCSC part no.; CPL: Designator, Mid X, Mid Y, Rotation, Layer, in mm; error when BOM designators are missing from CPL). We publish our own template, accept variants through column mapping, and cross-check.
9. **Upload screen basics** (section 3).
10. **In-CAD quoting** (Xometry add-ins).

### Hubs / Protolabs Network
CNC, 3D printing, sheet metal, injection moulding. Inputs: STEP, IGES, SLDPRT, 3DM, SAT, X_T; STL/OBJ for 3D printing (assumed mm); PDF drawings (required for threads and tight tolerances). Price shown immediately and updated live; shipping address up front improves accuracy; "View DFM analysis" in a 3D viewer flags thin walls, hole depth, internal corners. Price lock 30 days, "New Version", card or NET 30. Pricing method not published.

### Xometry
CNC, sheet metal, 3D printing, urethane casting, injection moulding via a marketplace. Multi-file upload; recommended process and material pre-selected; live price and lead time. Neural-net pricing and lead-time prediction trained on marketplace jobs; separate computational-geometry algorithms for DFM and complexity; sales engineers and QC behind each online quote; DFM in an "Analyze" tab; CAD add-ins.

### MakerVerse (Berlin)
CNC, metal and polymer 3D printing, sheet metal, vacuum casting, injection moulding, rapid casting; 270+ material/technology combinations; 1000+ machines; ISO 9001, ISO 27001, AS9100 manufacturers. STEP and STL preferred plus many other 3D formats and drawings; under 100 MB per file; units mm. Upload screen: drag and drop, "Use our sample", batch upload, AI drawing-to-model matching with confirmation, T&C and prohibited-items notices, VAT ID to order. AI pricing from geometry plus OCR of drawings, benchmarked on history and capacity, with consistency checks; quote lines for material, machine time and post-processing.

### Spanflug (Germany)
Turned, milled and sheet-metal parts from EU manufacturers; Spanflug is the single contract partner and picks the manufacturer. STEP, CATPart, IPT, JT, PRT, SLDPRT, PAR plus PDF drawings, ZIP; automatic merge of CAD and drawing. 70+ materials, about 30 post-treatments, express from 5 working days. Algorithm quote in typically under a minute; PDF valid 4 weeks; cart price 24 hours; minimum EUR 250 ex VAT; invoice net 14 days; business customers only. Partners ISO 9001:2015 or equivalent; inspection options; AI supplier matching.

### JLCPCB (PCB reference)
Upload a Gerber zip, the system analyses it and previews the board, detects size and layer count, user confirms and picks options (layers, thickness, mask colour...), adds to cart. DFM on a separate site (dfm.jlcpcb.com): 5 modules (traces, solder mask, drilling, silkscreen, assembly), 30+ checks, one-click PDF report. Free online Gerber viewer with pan, zoom, layers, measurement. Assembly inputs as in pattern 8; stock-shortage warnings with alternatives; EDA plugins and guides for KiCad, Eagle and others.

### PCBWay (PCB reference, form read in section 6)
Product types: Standard PCB, Advanced PCB, FPC/Rigid-Flex, Assembly, SMD Stencil, CNC/3D. Page flow: choose product, optional Gerber upload that pre-fills parameters, set specs, optional stencil and assembly sections, country and shipping method, Calculate, choose lead time, Save to Cart (Gerber uploaded on the cart page), then payment, fabrication, shipment. Stencil section: framework/non-framework, step stencil, size, side, quantity, thickness 0.08 to 0.3 mm, fiducials, electropolishing. Assembly section: turnkey/kitted/combo, board type, side, quantity, sensitive components, alternatives accepted, part counts; advanced services (depanelizing, function test, conformal coating, firmware, press-fit, box build, cable harness, flying probe, X-ray).

### Eurocircuits (PCB reference, Europe)
Fast Price from parameters with no login; PCB Configurator updates price and lead time as options change. Visualizer (login): upload Gerber or Eagle, instant completeness check, true-colour render, 700+ DRC/DFM rules for the chosen service, build-up editor with 970+ predefined builds; PCBA Visualizer for assembly. Engineers check 100% of uploaded data before production or a confirmed quote; on-demand quotes include a "PCB verification report".

### Reference links
- https://www.hubs.com/manufacture/
- https://get.xometry.eu/?locale=de
- https://discover.makerverse.com/3d-printing-brand/
- https://www.makerverse.com/app/quote/upload/
- https://spanflug.de/fertigungsteile-online/
- https://www.pcbway.com/orderonline.aspx
