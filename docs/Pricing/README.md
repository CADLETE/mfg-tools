# Pricing data

`PCB_Vendor_Quotes_Only_Fabrication.xlsx` is the main pricing sheet. It is the reference data for building the PCB costing and quoting tool. Do not edit it by hand to fix a number; re-quote and add rows.

## Compulsory rules (owner decisions, 21 Nov 2026)

**Anything that fetches, reads or uses this data must follow all of these. They are not optional.**

1. **Tax, shipping and currency are kept exactly as recorded.** Do not normalise, add or strip GST, customs duty, IGST, courier cost or FX. Use the figures as the sheet has them and carry the basis with every price, so a number is never shown without its basis:
   - USD to INR at the rate in `All Quotes` C2 (95). Import prices include courier and **exclude customs duty and IGST**.
   - PCB Power, Zbotic and Microplacer include 18% GST. Lion is a subtotal before checkout (GST and shipping may be added). Robu does not state GST.
   - Where the page did not show the courier cost, the assumed figure stays (JLCPCB DHL $25.31, Seeed about $29.80) and counts as an assumption.
   - NextPCB first-order discounts are ignored. PCBWay, NextPCB and Seeed final prices can change after engineer review.
   - Days are working days as each vendor states them.
2. **The price basis is 5 prototype boards, and 6 to 10 boards use the same price as 5.** Every quote in this workbook is for quantity 5. Quantities 1 to 10 are shown at the 5-board price. Never scale or extrapolate beyond 10.
3. **More than 10 boards (11 and above) is not priced from this sheet.** The team reviews the request and sends a **custom pricing email, sent from the backend**. The customer is told it will be quick, but the email is still sent. The tool must route these requests to that flow instead of showing an instant price.
4. **All Quotes is the source table.** Build from it directly. Vendor Summary and the comparison sheets are views of it.

Scope: **27 open-source test boards, 5 boards each, prototype only.** Quoted 12 to 14 Nov 2026 from vendor instant-quote pages. No volume pricing, no AS9100 / Class 3 information. Layers: 2 (6 boards), 4 (13), 6 (6), 8 (2).

## Sheets

| Sheet | What it holds |
|---|---|
| Quote Comparison | Best landed price at 5-day and 7-day delivery per design: PCB Power, Lion, JLCPCB, PCBWay, NextPCB. Also the best price for 7-15 and up to 20 days. |
| 7-15 Days | Cheapest option with max delivery 15 days or less, for all 10 vendors. Grey = vendor has nothing inside 15 days. |
| 15-20 Days | Same for max 20 days. |
| Assembly Quotes | 5 assembled boards per design. PCBWay and PCB Power are labour only. NextPCB and JLCPCB are turnkey with matched parts only. Lion is setup ₹3,500 plus placement; its component price comes after a BOM review. BOM part counts per design (unique, SMD, THT, BGA/QFN/QFP, sides). Status table for other vendors at the bottom. |
| Quote Status | One row per design and vendor (270): Received (231) or Not received (39), how the quote was taken, the reason, and the next action. |
| All Quotes | **The source table.** 588 option rows: date, design, vendor, India or Import, option as on the site, build min/max, shipping method and min/max, total min/max days, currency, PCB price, shipping, total, total in ₹, whether it fits 5 or 7 days, notes. The other sheets are views of this. |
| Vendor Summary | Per vendor for one design (dropdown): option count, fastest, cheapest, costliest. |
| Vendors | The 10 vendors: quote page, how to get a quote, login need, limits, what to select for 5 or 7 days, shipping notes. |

Vendors: India: Microplacer, PCB Power, Lion Circuits, Robu.in, Zbotic. Import: JLCPCB, PCBWay, NextPCB, ALLPCB (site suspended, no quotes), Seeed Fusion.

## Things that make the numbers not directly comparable

- **FX:** USD to INR is 95 (cell C2 of All Quotes). Import prices include courier but **exclude customs duty and IGST**.
- **Tax basis differs by vendor.** PCB Power, Zbotic and Microplacer prices include 18% GST. Lion's price is a subtotal before checkout (GST and shipping may be added). Robu does not say whether GST is included.
- **Assumed shipping:** JLCPCB DHL is assumed at $25.31 where the page needed a login. Seeed DHL is $29.78 or $29.80 where it did not load. These are marked as assumptions in the notes.
- **NextPCB** first-order discounts are ignored; the regular price is used.
- **PCBWay, NextPCB and Seeed** final prices change after an engineer review. Seeed 3.5 mil quotes are "send quotation request" estimates.
- **Days** are working days as each vendor states them (build plus shipping). PCB Power's dispatch date field is unreliable: it often shows the same date for 3, 5 and 7 working days.
- **Layer limits for instant quotes:** Microplacer 1/2/4 layers only (but it did quote 4-layer on 14 Nov). Lion 2/4/6 only, so no 8-layer. Robu up to 6. PCB Power has no 3 or 5 day option at 6 layers.
- **Spec traps:** boards with 3.2 to 3.5 mil traces or 0.15 to 0.2 mm vias push JLCPCB, PCBWay and NextPCB into slower and costlier tiers (for example Olimex i.MX8M Plus SOM, ButterStick, OrangeCrab, LimeSDR). PCB Power and Lion have no trace/space or via fields, so capability is unconfirmed for those.
- **Site mis-reads:** Robu read most boards as 2 layers and was corrected by hand. Lion's parser rejected the Olimex KiCad 5 Gerbers, so those were quoted by specs.
- **Assembly:** NextPCB and JLCPCB totals are partial where parts did not match their stock (for example LibreVNA matched 10 of 75). LimeSDR on NextPCB shows 431-444 working days because of one long-lead part. JLCPCB did not run the Olimex SOM and SOM-EVB, the A64 and the CM5 (BOMs without part numbers).

## Workbook mechanics and known issues

The workbook is formula-driven. All Quotes calculates MIN/MAX days, Total ₹ and the Fits columns from the typed values. The comparison sheets link to **fixed cells** in All Quotes (for example `'All Quotes'!R517`), not by lookup, so a new row in All Quotes does **not** reach them automatically.

**Fixed 21 Nov 2026:** Vendor Summary's formulas used to read `'All Quotes'!...$500` while the data runs to row 593, so it ignored the 93 re-quote rows after row 500 (most Microplacer and Seeed options, and later rows for Olimex ESP32-GATEWAY and OrangeCrab). The 70 formula cells now read to row 2000, the same limit the 7-15 and 15-20 Days sheets use. Only that formula text changed (`500` to `2000`); no value, comment, format or other sheet was touched. Checked by recalculating and comparing against All Quotes for four designs and all 10 vendors. The saved values in Vendor Summary refresh when the file is opened in Excel or LibreOffice (the workbook recalculates on open); a script reading the cached values without opening it will still see the old numbers there, so read All Quotes.

To add the next design: copy a row in All Quotes and change design, option, days and prices (note under the table). Then add the matching rows in the comparison sheets by hand.
