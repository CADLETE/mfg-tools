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

**Beyond the quote (added October 2026):** the product is a complete manufacturing lifecycle tool, not only a viewer and quoting tool. Customers get a free account, save designs and track every order; suppliers get a portal (or one-tap email links) to acknowledge, update milestones and upload reports and photos; Cadlete admins can do everything on a supplier's behalf. Every order becomes a traceable dossier. See section 14.

**Positioning (owner, October 2026).** Cadlete is not a fabrication-only shop. The promise is a board that arrives working: fabricated, assembled, firmware flashed, fully QA/QC tested and delivered DDP to the customer's door, in an enclosure or complete box build where needed, by an in-house engineering team with IP protection. Anyone can sell cheap, quick bare boards; Cadlete sells reliable, validated, working product. The tool is also positioned as an **AI-powered PCB quote and DFM tool**, not just a viewer or a fabrication order form. The landing page leads with both messages (decision D23). Note: the AI backend (quote model, DFM model, supplier-data reference set) is not built yet; until it is, the AI claim is a promise about the product direction and should be released with the preview banner.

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
| D18 | **One order, one append-only timeline** shared by customer, supplier and Cadlete admin, each with its own view. | Single source of truth and traceability, no double entry. |
| D19 | **Cadlete can act on behalf of a supplier** (portal, email or phone updates entered by an admin, channel recorded). | Small shops will not always log in. |
| D20 | **Suppliers can update without a password** via signed one-tap email links scoped to one order. | Lowest possible effort for the supplier. |
| D21 | **Release sends the same frozen, hashed package by email and in the portal**, after a recorded payment-received gate. | Both sides can prove they hold the same version. |
| D22 | **Milestones are templates and generic**, so the mechanical tool reuses the engine. | Avoids a rewrite later. |
| D23 | **The landing page leads with the end-to-end promise** (fabricate, assemble, flash firmware, QA/QC test, box build, deliver DDP, working) and with an AI-powered quote and DFM tool, and contrasts itself with fabrication-only shops without naming them. | This is Cadlete's difference. Price and speed alone is a race against bare-board sellers. |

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

After step 4 the order continues in the lifecycle described in section 14 (payment, release to the supplier, production tracking, delivery, dossier).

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

### Phases 8 to 12: accounts, orders, supplier portal
See section 14.14.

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

## 12.3 Sample boards, competitor check and what to build next (October 2026)

**Ten complex sample boards** (`fixtures/samples/`, listed on the landing page under one "Try Sample Boards" button, with the three Olimex boards): chosen from `docs/Quote_Dataset_Index.xlsx` for clear open licences and real complexity, 4 to 8 layers, up to about 3,000 holes. ULX3S (QC-15), OrangeCrab (QC-16, BGA and DDR3), LibreVNA (QC-17, RF, 2,972 holes), ButterStick (QC-18, 8 layers), LuckFox Core3506 (QC-14), i.MX6ULL (QC-21), Olimex i.MX8M Plus SOM (QC-22) and SOM-EVB (QC-20), Raspberry Pi CM5 carrier (QC-24, odd layer names), Easyduino ESP32-S3 (QC-07, with a 20 MB STEP model). `QC-nn` is the case ID in sheet 11 of the Quotetracker form, so a quote recorded for a case can be reproduced in the tool. Packs are built from pinned upstream commits by `npm run samples:build` and licences are kept next to them (GPL-3.0, MIT, Apache-2.0, CERN-OHL variants). The tests load every pack through the real pipeline and compare layers, board size and smallest drill with the dataset; they agree, except OrangeCrab's size, where the dataset reports the whole stack (50.5 x 25.2 mm) and the outline is 50.8 x 22.86 mm. Two parser gaps found by this work are fixed: documentation layers (`Drawing`, `Assembly`) and numbered inner layers by extension (`.G2L`, `.G5`). Not in the dataset: heavy copper, flex, aluminium or Rogers boards, and no BOM with MPNs for several boards.

`CADLETE_PCB_Supplier_Capability_Form_Quotetracker.xlsx` (Downloads) is the same supplier form plus a quote log, a price comparison and the 24 quote cases. It is the human-side version of the Phase 5c quote ledger. Decision needed: make it the form in `docs/` when it is final.

**Competitor check** (JLCPCB, PCBWay, Lion Circuits, Microplacer): see `docs/research/competitor-capability-gap-check.md`. Short version: no core option is missing; the gaps are services (price, assembly quote, DFM report, cart) and a list of limits to add to form version 2, with Lion Circuits' multiple service tiers as the new concept. Lion Circuits' filled form is expected next and should be the first one imported.

**What to build next, in order**

1. **Supplier data layer.** Importer from the filled form (xlsx to `SupplierCapability` JSON), the coverage report that feeds `golive:check`, service tiers per supplier, and the quote ledger seeded from the Quotetracker. Everything else leans on it: the go-live gate, shortlisting, the price. First input: Lion Circuits' form.
2. **Indicative price and lead-time panel (Phase 5b).** Formula from the rate card and lead-time sheet, quantity breaks, currency and country selector, Standard and Express, shown beside the viewer; clearly labelled indicative; falls back to "we will quote within hours" for unusual designs. Test against the 24 quote cases. Depends on step 1 for its numbers (rate card, lead times, real quotes), but the engine and the panel can be built in parallel against placeholder data and the quotes logged in the Quotetracker; they only become trustworthy once at least one filled supplier form (Lion Circuits first) and some logged quotes are in.
3. **DFM v1 (Phase 4).** Measured checks from the Gerbers (smallest track and space, drill aspect ratio, annular ring, copper to edge, via-in-pad candidates, impedance hints) plus the Yes/No question bank shown with the price. The 10 sample boards are the validation set.
4. **Accounts and persistence (Phase 8).** Free login, saved designs and versions, drafts; needs the hosting, database and login decision, so decide soon even though the build can follow step 2.
5. **Orders, release and admin console (Phase 9)**, then the **supplier portal (Phase 10)** and the customer tracker (Phase 11), as in section 14.
6. **Assembly path.** BOM and placement-file ingest and viewer, assembly and stencil quote. All four competitors lead with it and the dataset has BOMs for every board and placement files for most. After fabrication quoting works (D11).
7. **Viewer polish and GRX spike.** Still outstanding from Milestone 1: the GRX comparison, a measuring ruler, highlight-on-click for evidence, and real product photos.
8. **Housekeeping.** Native German review, CI for the browser smoke test, a penetration test before any public launch.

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
10. Order lifecycle and supplier portal: seven decisions were made in October 2026 (section 14.12). Still open: reminder cadence, delivery address with a blind supplier, and which suppliers are on credit terms.

---

## 14. Order lifecycle, customer accounts and the supplier portal

Added October 2026 at the owner's request. This extends the product from "viewer and quote" to **one end-to-end manufacturing record**: a customer uploads and saves a design, we quote it, release it to a supplier, and everyone sees the same live, traceable order until the boards are delivered and the test evidence is on file. PCB first; the same engine is meant to carry mechanical parts later (so milestones are templates, not hard-coded PCB steps).

### 14.1 Principles

1. **One order, one timeline.** Every fact about a build (release, payment events, each production step, photo, report, approval, message) is an event on a single append-only timeline. Customer, supplier and Cadlete see different *views* of the same data; nothing is typed twice.
2. **Simple for the person who has the least time.** A small shop must be able to answer "where is order X?" in two taps from an email, without a password. Everything beyond that is optional.
3. **Cadlete can do everything the supplier can.** Cadlete admins can update any milestone, upload any document and approve any gate *on behalf of* a supplier (after a phone call or email). Every entry records who, through which channel (portal, email, phone, admin) and when.
4. **Evidence beats status.** A milestone can carry a photo, a report or a note. Reports we find in competitor forums say status labels can lag reality, so key milestones can require a photo or document, and timestamps are the supplier's confirmed times.
5. **Visibility is a flag on each item, not a separate system.** Each milestone, document and photo has a "visible to customer" flag with a sensible default per type. Cadlete flips it where needed.
6. **Traceability is the by-product, not extra work.** The order record is the device history record: design version, spec snapshot, package hash, BOM, supplier, dates, test results, firmware, deviations.

### 14.2 Three roles and what each sees

| | Customer | Supplier | Cadlete admin |
|---|---|---|---|
| Account | Free login, free saving (email link or Google, no password needed) | Invited by Cadlete, MFA | Staff SSO |
| Designs | Own designs, versions, specs, quotes | Only the package of orders released to them | All |
| Orders | Own orders, milestone timeline, photos and reports marked visible | Only orders released to them: package download, spec, payment status, checklist, messages | All orders, all suppliers, all quotes, margins |
| Can write | Approve or reject a quote, answer questions, request a change | Update milestones, upload documents and photos, add notes, request approvals, mark counts (passed X of N) | Everything, on behalf of anyone; set visibility; hold or cancel |
| Never sees | Supplier identity, cost, margin, internal notes, other suppliers' quotes | Customer identity (never), price Cadlete charges, other suppliers | n/a |

The customer sees one counterpart (Cadlete), as on Spanflug and MakerVerse. **Decided: the supplier never sees the customer's identity** (name, company, contact, address on any supplier-facing screen, email or file). Cadlete is the only counterpart. Supplier-facing documents (spec sheet, package, labels, packing list) carry the Cadlete order number and no customer details; metadata in files is stripped on release. Practical follow-up: goods ship to Cadlete (or to a consignee we name), not straight to the customer, unless a case is agreed otherwise.

### 14.3 The journey: order states

Coarse **order states** (shown as one progress bar to the customer):

`Draft` (saved design) → `Spec confirmed` → `Quote requested` → `Quoted` → `Accepted` → `Payment received` → `Released to supplier` → `In production` → `Shipped` → `Delivered` → `Closed`.
Side states: `On hold`, `Cancelled`, `Disputed`, `Rework`.

1. **Match.** Cadlete shortlists suppliers whose capability form covers the confirmed spec (Phase 6) and sends each an **RFQ** (spec, package, quantity, lead-time and price request, reply by portal, link or email).
2. **Quote.** Supplier replies with price, lead time and validity. Cadlete picks one, adds margin, and quotes the customer (Phase 5).
3. **Two payment gates, both must be passed before release** (decided October 2026). Both are events on the order and the supplier sees both on the portal:
   - *Gate 1, customer to Cadlete:* `Payment sent` (customer or admin) → `Payment received` (admin confirms).
   - *Gate 2, Cadlete to supplier:* `Payment sent` (admin, with reference), after gate 1; the supplier can confirm `Payment received` in one tap, which is informational and does not block anything. If an order is on credit terms with a given supplier, an admin marks gate 2 `Waived per terms` with a logged reason, so no order is ever stuck.
   Only when **both gates are passed** is the manufacturing order released and does production start. (The earlier RFQ package for quoting is separate and is not the release package.)
   **Payments are recorded manually by a Cadlete admin at first** (status, reference, date); a payment provider comes later.
4. **Release** (only after both gates). The day the order is released, the supplier receives the **same package twice**: a zip by email and in the portal. The package is frozen: Gerbers, drill, BOM, pick-and-place, stack-up, spec sheet PDF, DFM answers, assembly notes, plus a manifest with a SHA-256 hash of every file and of the zip. The portal and the email carry the same hash so both sides can prove they hold the same version. Release records who, when, the email message ID and the supplier's acknowledgement.
5. **Acknowledge.** Supplier clicks "Order received" (or replies to the email; Cadlete logs it). Order becomes `In production`.
6. **Build.** Supplier works through the milestone checklist (14.4), with approvals where needed (14.5).
7. **Ship, deliver, close.** Tracking number and carrier on the order; customer is notified; final documents are filed; order closes into the archive.

### 14.4 Production milestones (templates, not code)

A milestone has: name, status (`To do`, `In progress`, `Done`, `Blocked`, `Not needed`), timestamp, actor, channel, optional note, optional attachments, optional counts, `visible to customer`. Templates are chosen when the order is created from its content (fabrication only, with assembly, turnkey) and can be edited per order. The supplier sees every step. **The customer sees only 3 to 4 basic milestones by default, whichever apply to that order** (decided October 2026): *PCB fabrication started*, *PCB assembly started*, *PCB firmware flashing / testing started*. The overall order state bar (14.3) also shows Shipped and Delivered. Cadlete can switch any other milestone, photo or document to visible per order.

**Fabrication**
- Files received and checked (CAM review done, engineering questions raised and answered)
- Material and jobs loaded → **PCB fabrication started** (customer-visible). Detail steps (inner layers, drilling, plating, imaging and etch) are supplier-only
- Stencil made (if ordered)
- Solder mask, silkscreen and surface finish done
- Routing / V-score done; electrical test done (passed X of N)
- Final inspection done; photos uploaded (bare boards, top and bottom)
- Packed

**Components (if turnkey or kitted)**
- BOM parts ordered; BOM parts arrived at the assembler (shortages and substitutions raised as approvals, 14.5)

**Assembly (if ordered)**
- Reels and feeders loaded
- SMT assembly started → **PCB assembly started** (customer-visible); SMT assembly complete
- Reflow, through-hole, rework (supplier-only detail)
- AOI done; X-ray done (if BGA/QFN; report attached)
- Assembly photos uploaded

**Test, firmware, QA/QC**
- **PCB firmware flashing / testing started** (customer-visible; whichever applies to the order starts first)
- Firmware programmed on sample → *Cadlete approval gate* → firmware programmed on all (programmed X of N)
- Functional test done (passed X of N, failed Y)
- QA/QC passed or failed with the failure report, RCA if failed, and certificate of conformity

**Shipping**
- Shipped (carrier, tracking, ship date) → Delivered

Counts (X of N passed) are a first-class field on any milestone, because "12 of 20 tested" is the most-asked question. Each milestone can carry an **expected date** set at release; the system compares it with reality to drive reminders and on-time statistics.

Keep it small: a template should stay under about 15 lines for the supplier. Detail steps are optional and hidden behind "Show detail".

### 14.5 Approval gates and questions

- **Approval request:** a supplier sends Cadlete an item to validate before they continue (a CAM question, the first assembled board, a firmware sample, a part substitution, a deviation). It is a request with attachments; Cadlete answers `Approved`, `Rejected` or `Needs change` with a note; the answer is on the timeline. **Approvals are between supplier and Cadlete only; the customer takes no part in them** (decided October 2026) and only gets the visibility described in 14.4.
- **Hold points:** a template can mark a milestone as "cannot start until the earlier approval is approved". Example: firmware flashing on all boards waits for the sample approval. Default is a soft warning, not a hard block, so a phone-approved case is never stuck; an admin can override and the override is logged.
- **Questions and messages:** a message thread per order (supplier and Cadlete only; never shown to the customer). Email replies to the notification address are appended to the thread.

### 14.6 Documents and photos

Attached to an order or to a specific milestone; supplier, customer and admin uploads are all kept.

- **Types:** test report, AOI report, X-ray report, ICT/functional test log, failure report, **RCA**, certificate of conformity, material certificate, IPC class report, microsection report, ionic contamination report, firmware image and its checksum, inspection report, packing list, other.
- **Photos:** completed bare boards, assembled boards, labelled packaging, defects. A suggested shot list per template (for example "bare board top", "bare board bottom", "assembled top", "defect close-up").
- **Formats:** PDF, Word, Excel, CSV, images, zip, firmware binaries; size and count limits; malware scan on every upload; originals kept, previews generated.
- **Rules:** versioned (a re-upload keeps the old one), never deleted by a supplier (they can mark one superseded), each file has a hash, uploader, time and a visibility flag. Everything is **internal by default**; Cadlete flips the visibility flag on the photos, test summaries, certificates and reports it wants the customer to see (decided October 2026: share only what is useful, case by case).

### 14.7 Traceability: the order dossier

Opening an order (or a design version) shows one page with everything needed years later:

- **What was built:** design name and version, the confirmed `BoardSpec` snapshot, the frozen package with hashes, BOM revision and the BOM actually used (substitutions approved), assembly drawing and notes.
- **Who and when:** supplier, release date, milestone dates, ship and delivery dates.
- **Evidence:** every test result, AOI/X-ray report, RCA, certificate and photo, grouped by milestone.
- **Changes:** deviations and approvals; for a new version of the same design, a **what changed** summary (files added or changed by hash, spec fields that differ, BOM lines that differ).
- **Search:** by customer, design, version, date, supplier, status, serial or lot, text in notes. "Show me every build of design X" and "everything we ever built with supplier Y with a failed test" are one query each.

Designs are saved in the customer's account with **versions**: each upload creates a version; a version links to its spec snapshot, quotes and orders. Saving is free. A customer can reorder an earlier version in two clicks, which re-runs quote and release with the same frozen package.

### 14.8 Update channels (the supplier may never log in)

| Channel | How it works |
|---|---|
| Portal | Supplier logs in, ticks milestones, uploads files |
| **One-tap email link** | Every reminder email has a signed, single-order link ("Mark: stencil made / in fabrication / shipped") that opens a page with big buttons and an upload box, no password. Links expire and are scoped to one order and one supplier user |
| Reply by email | Replies and attachments to the order's address land in an **inbound queue**. AI proposes the update ("fabrication in progress, 3 of 5 boards passed test, attached report") and a Cadlete person confirms with one click. Unconfirmed mail is never applied automatically at first |
| Phone or message | A Cadlete admin enters it on the order, channel `phone`, with a note |
| Admin edit | Cadlete updates the order directly (`updated by Cadlete on behalf of <supplier>`) |

Everything lands in the same append-only event log. The customer view and the dossier show the confirmed result, not the channel.

**Reminders:** while an order is `In production`, the system sends the supplier a status request on a schedule (default every 4 days, configurable per order and supplier) and also when an expected date passes. A reminder says exactly what is open ("Stencil: due 12 Oct. Fabrication: due 15 Oct.") and links to the one-tap page. If there is no response after two reminders, it is flagged for a Cadlete admin to phone. Customers get a notification only when one of their 3 to 4 visible milestones changes, and no reminders. Cadlete admins are alerted when a supplier is silent after two reminders or an expected date has passed.

### 14.9 Screens (kept to the minimum)

**Supplier portal**
1. **Orders inbox:** "Needs your action" first (new release to acknowledge, payment to confirm, approval answered, reminder due), then in progress, then done. Big status chips; works on a phone.
2. **Order page:** top: order number, quantity, spec summary, due date, payment status (customer-paid and Cadlete-paid, with "Confirm received"). Left: package download (and "emailed on <date>"). Centre: the milestone checklist with notes, counts, photo and file buttons. Right: approval requests and the message thread.
3. **RFQ page:** the quote request with the spec and files and a form that matches sheet 11 of the capability form (price, lead time, validity).
4. **Profile:** capability form answers (sheet data) kept current, contacts, reminder preferences.

**Customer**
1. **My designs:** saved designs with thumbnails, versions, last quote and order status. Free to save.
2. **Design page:** viewer, spec, versions and "what changed", quotes, orders, reorder.
3. **Order tracker:** the order state bar (Accepted, Payment received, In production, Shipped, Delivered), the 3 to 4 visible milestones that apply, expected delivery, and any photos or reports Cadlete marked visible. Read-only: visibility only, no approvals.

**Cadlete admin**
1. **Orders board:** every order by stage, overdue and silent orders highlighted, filter by supplier, customer, date.
2. **Order console:** edit anything, set visibility, log a phone update, answer approvals, hold, cancel.
3. **Inbound queue:** supplier emails waiting to be turned into updates.
4. **Supplier scorecard:** quote response time, on-time delivery, first-pass yield or reject rate, update responsiveness, price vs. quote. This feeds shortlisting (Phase 6).

### 14.10 Data model (additions to section 9)

`Organization` (customer or supplier) and `User` with role; `Design` and `DesignVersion` (files, package hash); `SpecSnapshot` (exists); `Rfq`, `Quote` (exist in Phase 5); `Order` (links a version, a snapshot, an accepted quote, a supplier, a state); `PaymentEvent` (leg, sent or received, amount, reference, actor); `Release` (package hash, email message ID, portal acknowledgement); `MilestoneTemplate` and `Milestone` (status, expected date, counts, visibility); `StatusEvent` (**append-only log**: actor, channel, time, before and after, note); `Document` and `Photo` (hash, type, visibility, version, milestone link); `ApprovalRequest`; `Message`; `Reminder`; `Notification`; `AuditLog`. State is derived from the event log, and the current view is a projection of it, so nothing can be silently changed. Postgres plus an object store with signed expiring links; no files in the database.

### 14.11 Security and confidentiality

- Strict per-order scoping: a supplier can read only orders released to them; a customer only their own; tests prove it.
- Package and document downloads use signed, expiring links; every download is logged.
- Supplier uploads are malware-scanned; filenames sanitised; previews generated in a sandbox (same rules as section 9).
- MFA for suppliers and staff; magic links are single-use or short-lived and scoped to one order.
- Customer designs stay confidential (ISO 27001 claim, NDA with suppliers). Data location and retention: GDPR for German customers, India's DPDP Act for Indian ones; keep manufacturing records for the agreed retention period and delete designs on request where allowed.
- The audit log is append-only and exportable.

### 14.12 Decisions

**Decided (October 2026, owner):**
1. The supplier never sees the customer's identity.
2. Two payment gates must both pass before release and production start: customer payment received, then Cadlete's payment to the supplier sent (waivable per terms with a logged reason).
3. Payments are recorded manually by a Cadlete admin at first.
4. The customer sees 3 to 4 basic milestones, whichever apply: PCB fabrication started, PCB assembly started, PCB firmware flashing / testing started. Everything else is internal unless Cadlete flips it.
5. The customer takes no part in approvals; they only get visibility.
6. Hold points: soft, with a logged admin override (to be revisited).
7. Hosting, database and login provider: decided later; design for one deployable with role-based access.

**Still open:**
- **Reminder cadence.** Proposed: the *supplier* gets a status request every 4 days while an order is in production, plus one when an expected date passes; the *Cadlete admin* is alerted after two unanswered reminders; the *customer* gets no reminders, only a notification when one of their visible milestones changes. Confirm or change the 4 days (and whether it differs per supplier or per order).
- **Delivery address.** With the supplier blind to the customer, confirm that goods ship to Cadlete (or a named consignee) first.
- **Credit terms.** Which suppliers, if any, are on credit terms (gate 2 waived)?

### 14.13 What the references do (checked October 2026, public pages only)

- **JLCPCB:** Order History with a file-review status and an order status, an order detail page with a **Production Progress** view reported to show a timestamp per production step, and a published definition of "build time" (start of physical production to finished). Shipping tracking arrives by email and in Order History. *Lesson:* time-stamped production steps are valued; forum users also report statuses that stall or lag, so we pair status with supplier-confirmed times, evidence and reminders. ([how to track](https://jlcpcb.com/help/article/How-to-Track-My-Order), [forum report](https://forum.pedalpcb.com/goto/post?id=268976))
- **PCBWay:** reviews describe a dashboard where customers follow board and assembly progress, and sometimes receive photos or a first-panel visual check before the rest is built. Not documented on PCBWay's own pages, so treat it as anecdotal. *Lesson:* our approval gate with photos (first article, firmware sample) is the structured version of this. ([review](https://atadiat.com/en/e-guide-to-pcbways-pcba-part-2/?amp=1))
- **Xometry:** order and per-line-item status on the buyer dashboard, updated automatically when the supplier changes the project status, with revised post-order milestones. A partner guide (unofficial copy) says suppliers update status and upload inspection reports and photos. *Lesson:* supplier status drives the customer view directly, which is our one-timeline principle. ([post-order milestones](https://www.xometry.com/resources/blog/improved-order-statuses/))
- **Fictiv:** order tracker with inspection reports per part once QC is complete, and download of inspection data for a whole order. *Lesson:* test evidence attached to the order, per part, is a selling point. ([help](https://help.fictiv.com/en/articles/2372639-how-do-i-request-inspection-reports))
- **Hubs / Protolabs Network:** nothing usable found in this pass; check separately.

Where we go further: one dossier that spans design version, spec, quote, release hash, build steps, test evidence and approvals; supplier updates that work without logging in; Cadlete able to update on the supplier's behalf; reminders and supplier scorecards that feed shortlisting.

### 14.14 Phases (after the quote phases)

- **Phase 8: Accounts and storage.** Database and object store; customer login (free); saved designs with versions and the viewer attached; "my designs" page. The in-memory sessions of Milestone 1 become persistent designs. Exit: a customer can sign in, find an earlier design and reorder its spec.
- **Phase 9: Orders, release and the admin console.** Order record and states, release package builder (zip, manifest, hashes), email and portal delivery, payment events, admin orders board and order console, milestone templates, event log. Exit: Cadlete can run an order end to end alone, on behalf of the supplier.
- **Phase 10: Supplier portal v1.** Supplier accounts and MFA, orders inbox, order page, one-tap email links, milestone updates, documents and photos, reminders, supplier profile. Exit: a real supplier completes one real order only through the portal or email links.
- **Phase 11: Approvals, counts, customer tracker.** Approval requests and hold points, counts, message threads, customer order tracker and notifications, visibility flags, order dossier and search.
- **Phase 12: Assist and analytics.** Inbound email queue with AI-proposed updates, supplier scorecards feeding shortlisting, on-time and quality reports, then reuse of the engine for mechanical templates.

Phases 8 and 9 can start before the quote phases finish because they only need a confirmed spec and a package. Build the milestone engine generic (templates, events, visibility) from the start so the mechanical tool reuses it without a rewrite.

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

**Supplier data layer, first cut (17 October 2026).** `data/suppliers/` now holds Lion Circuits (imported from the returned form: 111 answers, no sheet marked Finished, sheets 9 to 11 empty) plus JLCPCB, PCBWay and Microplacer read from their public capability pages and mapped to form IDs with a verified quote per answer. `network.json` is the Cadlete capability envelope; `golive:check` now separates supplier-confirmed from website-assumed coverage (website data never satisfies the gate). The repeatable routine is in `docs/SUPPLIER_CAPABILITY_PROCESS.md`; the side-by-side is `docs/SUPPLIER_CAPABILITY_COMPARISON.md`. Still open: price and lead-time data, service tiers per supplier (Lion), quote ledger.
