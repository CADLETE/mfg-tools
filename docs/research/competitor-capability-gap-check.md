# Competitor capability and quote-form gap check

Checked 14 October 2026 against JLCPCB, PCBWay, Lion Circuits and Microplacer. Compared with the supplier capability form (`docs/CADLETE_PCB_Supplier_Capability_Form.xlsx`, FAB-001..127) and with the options the tool shows today (`packages/schema/catalogue.json`, 42 fields).

**What was and was not read.** The static capability pages of JLCPCB, PCBWay and Lion Circuits were read in full, and Microplacer's home page (it has no capability table). The instant-quote forms themselves sit behind scripts and logins, so quote-form findings for JLCPCB and PCBWay come from the earlier crawl in `ui-references.md` and the form's own "crawl" sections (FAB-097..127), not from a fresh walkthrough. To be complete, someone should click through each quote form once and send screenshots. Pricing was not collected.

Sources: [JLCPCB capabilities](https://jlcpcb.com/capabilities/pcb-capabilities), [PCBWay capabilities](https://www.pcbway.com/capabilities.html), [Lion Circuits capabilities](https://lioncircuits.com/pcb-manufacturing-capabilities), [Lion Circuits FAQ](https://lioncircuits.com/faq/general/do-we-provide-quotation-without-the-gerber-file), [Microplacer](https://www.microplacer.com).

## 1. Headline

1. **Nothing the customer picks today is missing from the competitors' common core.** Layers, material, thickness, copper, finish, mask and silk colours, via covering, impedance, gold fingers, castellated holes, edge plating, press-fit, back-drill, panel options and the like are all covered, and each is backed by the supplier form.
2. **The biggest gaps are not fields, they are services:** a live price with lead time and shipping, assembly quoting from a BOM, an automatic DFM report, and a cart. All four platforms lead with these. See section 5 and the roadmap in `DEVELOPMENT_PLAN.md` section 12.3.
3. **Our own form already asks about more than the tool shows** (section 2). These are the cheapest additions.
4. **Competitor pages list limits our form does not ask suppliers** (section 3). These go into version 2 of the form, which suppliers (starting with Lion Circuits) will fill.
5. **Two parser gaps found and fixed:** Lion Circuits' standard file names (`TOP.GTL`, `INNER_2.G2L`) and documentation layers such as `OrangeCrab-Drawing.gbr`.

## 2. In our own form, not yet in the tool

Customer-relevant tick-boxes that suppliers will answer but the tool does not offer yet. Ordered by how often a customer would need them.

| Form item | Seen on | Why add |
|---|---|---|
| FAB-126 extra thicknesses (0.1 to 0.7 mm, 2.8 to 8.0 mm) | PCBWay (0.2 mm, 2.6, 2.8, 3.0) | Thin and thick boards; the tool stops at 0.4 and 3.2 mm |
| FAB-127 more mask colours (matte blue, matte red, orange, pink, grey, clear) | PCBWay (matte green/black/purple), JLCPCB colours | The sample dataset's OrangeCrab and ButterStick use orange and blue |
| FAB-056/057/112 finish thickness (ENIG gold and nickel, hard-gold tab) | PCBWay (ENIG nickel 100 to 150 µin, gold 1 to 8 µin; gold finger up to 30 µin) | Needed when the finish is ENIG or hard gold |
| FAB-101/102 hole-wall copper (20 to 70 µm) | PCBWay (18 to 25 / 30 to 50 / over 50 µm) | IPC Class 3 and reliability customers |
| FAB-068 impedance details (single-ended, differential, coplanar, stack-up by us or supplied, coupon, TDR report) | JLCPCB (stack-up choice and Dk table), Lion (stack-ups 4L 1.0/1.6, 6L 1.6) | Today we ask only "impedance yes/no and ohms" |
| FAB-024 plated vs non-plated countersink and depth routing; heavy copper flag | JLCPCB, PCBWay | Rare, but the form lists them |
| FAB-049/050: copper-filled vias, buried, stacked and staggered microvias | JLCPCB (HDI 1, 2, 3 step), PCBWay | The HDI customers |
| FAB-055 flash gold, selective (two finishes on one board) | PCBWay says two finishes on one board is not allowed | Keep off until a supplier confirms |
| FAB-061/062 serial number or QR on board, customer date code, customer logo | PCBWay | Traceability customers |
| FAB-087 V-score angle (20, 30, 45, 60) | PCBWay | Panel customers |
| FAB-096 more quality standards (IPC-A-600, IATF 16949, ISO 13485) and FAB-090 UL 94V-0 | PCBWay (IPC Class 3), Microplacer (IPC-6012E) | Medical and automotive buyers |
| FAB-093 lead-time tiers; FAB-094 quantity ranges; prototype quantity of 1 | All four | The tool has only Standard and Express; tiers drive the price panel |
| FAB-083/084/098 panel border widths and board gaps | JLCPCB (5 to 8 mm rails, 1.6 to 2 mm gaps), Lion (5 mm rails) | Panel by customer |
| FAB-003 more than 24 layers; FAB-005 rigid-flex, ceramic, PET flex; FAB-071..081, 113..116, 122..124 (whole flex block) | PCBWay (flex pages), JLCPCB (flex page), Microplacer (claims 1 to 32 layers) | Flex and rigid-flex is a separate path (deferred) |

## 3. On a competitor page, not in our form (candidates for form version 2)

Do not show these to customers until a supplier has been asked and has answered (D15).

**JLCPCB** (limits to ask suppliers, mostly numeric):
- Minimum via hole / via diameter pair (0.15 / 0.25 mm, 0.1 / 0.2 mm on thin boards with ENIG or OSP) and which combinations cost extra.
- Maximum board size by construction (FR-4 by layer count, Rogers/PTFE, aluminium, copper core, HDI). Our form has this only for Rogers (FAB-109), aluminium (FAB-110) and flex (FAB-116).
- Same-net spacing, pad-to-track, SMD pad minimum, BGA pad and fan-out limits, mask opening and dam by copper weight, silkscreen-to-pad.
- Edge plating and castellated holes: minimum board size (10 × 10 mm) and thickness (0.6 mm), ENIG only for edge plating.
- Blind slot rules, back-drill depth rules, precision-routing minimums (50 × 50 mm, 3 tooling holes).
- Panelization: V-cut panel size range, remaining thickness, mouse-bite geometry, tooling and fiducial specs.
- Constraints we should encode: HASL not allowed on 6+ layers, HDI, boards 0.4 mm or less; OSP not for single-sided, flex or aluminium.

**PCBWay**:
- Materials: CEM-3, IT158, IT180A, aluminium + FR-4 and PTFE + FR-4 hybrids, Rogers with FR-4 mixes. Our FAB-004/005 do not name these.
- Difficulty tiers (normal / medium / high) for layers, size, thickness, copper, drill and spacing. Worth mirroring as "standard / extended / ask" per supplier.
- Aspect-ratio and thickness-by-hole-size limits (maximum board thickness 1.6 mm for a 0.2 mm hole, 3.2 mm for 0.3 to 0.35, and so on), via plug fill percentage by hole size, countersink hole range (3.0 to 6.5 mm, 90°).
- Fixture and 4-wire Kelvin test; partial immersion gold; etched silkscreen.

**Lion Circuits**:
- **Service tiers with different capability tables**: Make in India (2 and 4 layers, 1 oz, 6/6 mil, no castellation), Custom (1 to 12 layers, up to 3 oz, castellation, 10/10 mil at 2 oz) and Rush (1 to 12 layers, 8/8 mil at 1 oz). Multilayer beyond 4 layers goes through sales. This is a supplier-level concept our form lacks: a supplier can have several service tiers, each with its own limits and lead times. Add it before Lion's filled form arrives.
- Prepreg and core lists (7628, 2116, 2113, 1080, 106; NP-140, NP-170, 185HR, 370HR) and listed stack-ups.
- Assembly: minimum board 50 × 100 mm for machine assembly, panelise smaller boards, 5 mm side rails, framed and frameless stencils, reel / cut tape / tray, ML visual inspection, X-ray for BGA and QFN, DFU firmware upgrade, custom test procedure for batches of 50 or more, "quote without Gerber".
- File naming: `TOP.GTL`, `INNER_2.G2L` to `INNER_5.G5L`, `BOTTOM.GBL` (parser now handles it).
- Not stated on the page: surface finishes, mask colours, via types, impedance values, gold fingers, lead times. Expect these in the filled form.

**Microplacer**:
- Its instant quote asks only for the file, layer count (1 to 4), one dimension and quantity, then refines later. It also sells a bundled "5 boards assembled with component sourcing" offer. This supports a **three-input first price** (layers, size, quantity), then refinement, which our "start with the basics" box already mirrors.
- Services: fabrication, stencils, assembly (SMT and through-hole), turnkey. Certifications ISO 9001, ISO 14001, IPC-6012E. No layout-guideline or capability tables published.

## 4. Where our tool is already ahead or level

- Spec confirmation with green, yellow, red provenance (none of the four does this).
- 3D view from the customer's own STEP model.
- Supplier-form provenance on every option and a go-live gate.
- Consistent one-line option rows, the XOR/JLCPCB look.

## 5. Services the tool does not have yet (not fields)

| Service | JLCPCB | PCBWay | Lion | Microplacer |
|---|---|---|---|---|
| Live price and lead time on the page | yes | yes | yes (1 to 2 layers; 4 per FAQ) | yes (basic) |
| Assembly quote from a BOM and placement file | yes | yes | yes | yes |
| Stencil ordering | yes | yes | yes | yes |
| Automatic DFM / design-rule report | yes | yes | DFM review | not stated |
| Cart, payment, shipping choice | yes | yes | yes | not stated |
| Order tracking by production step | yes (Production Progress) | yes (dashboard) | not stated | not stated |
| Accounts and saved projects | yes | yes | yes ("create a project") | not stated |

## 6. Recommendations

1. **Form version 2** (owner and Lion): add service tiers per supplier, the section 3 limits, and the section 2 items that are not yet in the form (material names, finish thickness already there). Lion Circuits' filled form should be the first one imported (importer in the roadmap).
2. **Tool**: add the section 2 items in this order: thickness extras, mask colours, finish thickness, impedance detail, hole-wall copper, lead-time tiers. Each only after at least one supplier has answered it (D15).
3. **Parser**: keep widening file-naming coverage with real packs from each platform's own export style; the 10 sample boards (`fixtures/samples/`) are the regression set.
4. **Walkthrough**: one manual click-through of each quote form with screenshots, to close the gap noted at the top.
