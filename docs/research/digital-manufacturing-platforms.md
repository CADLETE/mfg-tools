# Digital manufacturing platforms: research notes

Research date: October 2026. Purpose: understand how the leading digital manufacturing platforms take design files, run DFM checks and produce instant quotes, so the Cadlete PCB tool can borrow what works.

How this was gathered: public pages, help-centre articles and search summaries. Hubs, Xometry and the MakerVerse upload page render with JavaScript, so parts of those notes come from help-centre pages and search results rather than the live app. Marketing claims (accuracy, "binding" prices, effort savings) are vendor statements and are not verified. Pricing formulas are not public for any of them.

Hubs, Xometry, MakerVerse and Spanflug are all mechanical-only (CNC, sheet metal, 3D printing, moulding). None offers PCBs. JLCPCB and Eurocircuits are included as the PCB-specific references.

## Patterns we take from them
Patterns that repeat across them, and what we take:
1. **Price on upload, live updates.** Price appears as soon as files are uploaded and changes as options change (Hubs, Xometry, Eurocircuits). Eurocircuits also offers a no-upload "fast price" from parameters alone. We do both: parameter-only estimate and upload-based estimate.
2. **Detect, then confirm.** JLCPCB auto-detects size and layer count from the Gerber zip and asks the user to confirm. MakerVerse's AI matches drawings to 3D models and asks the user to confirm. We detect from the package and show every detected value for correction.
3. **A human reviews behind the "instant" quote.** Xometry (sales engineers and QC), Eurocircuits (engineers check 100% of data before a confirmed quote) and JLCPCB (engineers produce a DFM image to confirm). This validates our Phase 4 human-in-the-loop quote with a learning loop.
4. **Pricing is learned, not hand-written.** Xometry: neural-net pricing trained on marketplace jobs, with geometry algorithms for DFM and complexity. MakerVerse: benchmarks against historical sales and live capacity, with automated sanity checks on the final quote. Exact formulas are not public. This matches our ledger and confidence-gate design (Phase 4c).
5. **The platform picks the supplier.** Spanflug (AI supplier matching) and MakerVerse: the customer sees one counterpart and never chooses the supplier. This matches our internal shortlisting.
6. **Quote lifecycle.** Hubs: price lock for 30 days and "New Version" to duplicate a quote instead of re-uploading. Spanflug: quote PDF valid 4 weeks, cart price 24 hours, minimum order value, invoice terms, business customers only. We need quote versions, a validity period, a PDF quote and a minimum order.
7. **DFM as a report.** JLCPCB: separate DFM module, 30+ checks, one-click PDF report. Eurocircuits: 700+ DRC/DFM rules plus a "PCB verification report" with a true-colour board picture and a parameter overview. We produce a downloadable report that combines the render, measured facts and the customer's DFM answers.
8. **Strict, documented assembly inputs.** JLCPCB publishes exact BOM/CPL columns (BOM: Designator, Footprint, Quantity, Value, LCSC part no.; CPL: Designator, Mid X, Mid Y, Rotation, Layer, in mm) and fails loudly when BOM designators are missing from the CPL. We publish our own template, accept common variants through column mapping, and cross-check BOM vs. PnP.
9. **Upload screen basics** (from the MakerVerse screenshot): drag-and-drop, "Use our sample", accepted formats and size guidance, batch upload, units note, T&C and prohibited-items notice, VAT ID for EU orders.
10. **In-CAD quoting.** Xometry offers add-ins for SolidWorks, Fusion and Onshape. An equivalent for KiCad/Altium is a possible later idea.

# Per-provider notes

## Hubs / Protolabs Network (hubs.com/manufacture)
- **Offers:** CNC machining, 3D printing, sheet metal, injection moulding via a global supplier network. No PCB.
- **Inputs:** CAD: STEP, IGES, SLDPRT, 3DM, SAT, X_T. STL and OBJ only for 3D printing (no units, assumed mm, can switch to cm/inch). 2D drawing as PDF. A drawing is required for threads or tolerances beyond standard. Legacy platform: .prt, .ipt, .CatPart, .dwg, ZIP, 150 MB max.
- **Flow:** drag/drop on the page, price shown immediately, updates live as material/finish change. Shipping address up front improves price and lead-time accuracy. User states whether the part has threads and the tightest tolerance. Platform-entered specs take precedence at production.
- **DFM:** "View DFM analysis" opens a 3D viewer with rulers and solid/wireframe/x-ray views, flagging hard-to-remove volume, hole depth, internal corners, thin walls.
- **Quote lifecycle:** "New Version" duplicates a quote. Price lock for 30 days (prices otherwise move with supply availability). Card payment or NET 30 by PO.
- **Pricing method:** not published.

## Xometry (xometry.eu / xometry.com, Instant Quoting Engine)
- **Offers:** CNC, sheet metal, 3D printing, urethane casting, injection moulding and more via a marketplace.
- **Inputs:** most CAD types, multi-file upload, technical drawings. Listed formats include STEP, STP, SLDPRT, STL, IPT, 3DXML, CATPART, PRT, SAT, DXF.
- **Flow:** upload, recommended process and material pre-selected, user changes process, material, finish, quantity, inspection reports, tolerances, threads, tapped holes, inserts, part marking. Price and lead time update live.
- **AI:** neural-net/deep-learning pricing and lead-time prediction trained on marketplace jobs, improving as more jobs flow. Separate computational-geometry algorithms produce DFM feedback and part-complexity scores, built from machinists' rules. Sales engineers and QC specialists review behind each online quote.
- **DFM:** runs automatically in the "Analyze" tab with a 3D viewer.
- **Extras:** CAD add-ins for SolidWorks, Fusion, Onshape give quotes and DFM inside the CAD tool.

## MakerVerse (makerverse.com, Berlin)
- **Offers:** CNC (mill, turn, drill), metal and polymer 3D printing (LPBF, WAAM, binder jetting, SLS, MJF, FDM, SLA, DLP, PolyJet), sheet metal, vacuum casting, injection moulding, rapid casting. 270+ material/technology combinations, about 30 finishes. 1000+ machines in a vetted network. ISO 9001, ISO 27001, AS9100 manufacturers.
- **Inputs:** STEP and STL preferred. Also 3DXML, 3MF, ACIS, CATIA V4/V5, IGES, Inventor/IPT, JT, NX, OBJ, Rhino, Solid Edge, SolidWorks, XCGM, WRL, CTM, Draco, PLY, DXF. Technical drawings: DWG, VDA, 3DS, PDF, PNG, JPG, JPEG, TIF, TIFF. Suggested size under 100 MB per file. Units: mm.
- **Flow (screenshot):** drag/drop or upload, "Use our sample", batch upload of several 3D and drawing files at once. An AI tool matches drawings to their 3D models and asks the user to confirm.
- **AI pricing engine:** uses geometric metadata from the 3D file plus features, tolerances and finishes read from drawings via OCR. Benchmarks against historical sales and real-time market and capacity data. Automated checks flag inconsistencies, miscalculations and material mismatches before the quote is finalised. Quote has separate lines for material, machine time and post-processing.
- **Claims:** binding price and fixed delivery date within minutes, real-time DFM checks.
- **Compliance on the upload page:** T&C acceptance, prohibited items (IP infringement, export-controlled items, weapons), valid VAT ID required to order.

## Spanflug (spanflug.de, Germany)
- **Offers:** turned, milled and sheet-metal parts from EU contract manufacturers. No PCB. Spanflug is the single contract partner and picks the manufacturer per job.
- **Inputs:** CAD: STEP, CATPart, IPT, JT, PRT, SLDPRT, PAR. Drawings: PDF only. Multiple files and ZIP. CAD data and drawings are merged automatically. One part per CAD file.
- **Limits:** turned up to 500 mm diameter x 3,000 mm; milled up to 3,000 x 2,000 x 200 mm; sheet up to 3,000 x 1,500 mm, thickness up to 30 mm.
- **Config:** 70+ materials, about 30 post-treatments, standard or chosen delivery date (express from 5 working days with surcharge).
- **Quote:** algorithm price and delivery dates in typically under a minute. Quote PDF valid 4 weeks. Cart price valid 24 hours. Minimum order EUR 250 ex VAT. Invoice, net 14 days. Business customers only. Order online, or by email quoting the quote number. Order confirmation immediate, formal acknowledgment within 48 hours.
- **AI:** automated data extraction, algorithmic pricing, AI supplier matching. Vendor claims up to 90% less procurement effort and 35% lower cost (unverified).
- **Quality:** partners ISO 9001:2015 or equivalent, regularly audited. Inspection: full for single parts and small batches, at least 10% over 100 pieces. Options: measurement report, premium inspection, material certificate per DIN EN 10204.

## JLCPCB (PCB reference)
- **Flow:** upload Gerber zip, system analyses it and generates a board preview, auto-detects size and layer count, user confirms and picks options (layers, thickness, mask colour...), adds to cart.
- **DFM:** separate site (dfm.jlcpcb.com), 5 modules (traces, solder mask, drilling, silkscreen, assembly), 30+ checks, one-click PDF report. Free online Gerber viewer with pan, zoom, layer toggles, measurement.
- **Assembly:** BOM columns Designator, Footprint, Quantity, Value, LCSC part no. CPL columns Designator, Mid X, Mid Y, Rotation, Layer (mm). Error if BOM designators are not in the CPL. Stock-shortage warnings with alternative parts. Placement preview is approximate, and engineers send a high-resolution DFM image to confirm.
- **EDA helpers:** published guides and plugins for KiCad, Eagle and others to export correct BOM/CPL.

## Eurocircuits (PCB reference, Europe)
- **Price without data:** Fast Price from parameters on the home page or PCB Calculator, no login needed. Changing technology, build, material or mask colour in the PCB Configurator updates price and lead time.
- **Visualizer (login):** upload Gerber or Eagle files, instant check that the data is complete and interpreted correctly, true-colour layer render with pan/zoom, 700+ DRC/DFM rules for the chosen service, build-up editor with 970+ predefined builds. A PCBA Visualizer exists for assembly.
- **Human review:** engineers check 100% of uploaded data before production or a confirmed quote. On-demand price requests get a full data analysis and a "PCB verification report" (true-colour picture plus technical parameter overview).
