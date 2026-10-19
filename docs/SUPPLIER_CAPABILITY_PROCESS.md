# Supplier capability process

How Cadlete learns what each manufacturer can build, and keeps it current. Decisions (owner, 18 October 2026): **no pre-filled forms or outreach; every supplier is scraped from its own website; the supplier's own current website wins over anything older or third-party.**

**The common language is the supplier form** (`docs/CADLETE_PCB_Supplier_Capability_Form.xlsx`): question IDs (FAB-001, ASM-016, NRE-012, ...) and tick-box labels. Everything below produces answers in those terms.

```
docs/PCB_Vendor_List_PanIndia.xlsx (243 vendors)
   │ import_vendor_list.py            + data/suppliers/vendor-websites.json (own sites found for vendors that only have a marketplace link)
   ▼
data/suppliers/registry.json ──► scrape_capabilities.py ──► sources/<id>/*.txt (whole site: pages, PDFs)
                              render_sites.py (JavaScript sites, in a browser) ──► sources/<id>/r-*.txt
                              ocr_images.py (spec tables published as pictures / scanned PDFs) ──► sources/<id>/img-*.txt
                                                              │
                      hand-written mappings/<id>.json ◄──┐    ▼
                      (reviewed, quote per answer)       └─ extract_capabilities.py ──► mappings-auto/<id>.json (rules, unreviewed)
                                                              ├─ facts.py: every spec row, figure-bearing statement and equipment mention
                                                              │    ──► facts/<id>.json ──► facts_report.py ──► docs/FORM_V2_CANDIDATES.md
                                                              │
returned Excel form ─► import_supplier_form.py ─► forms/<id>.json ─┐
                                                                   ▼
                                                    build_suppliers.py ──► data/suppliers/<id>.json
                                                                           network.json · supplier-coverage.json
                                                                           docs/SUPPLIER_CAPABILITY_COMPARISON.md (reference suppliers)
                                                                           docs/SUPPLIER_VENDOR_INDEX.md (every vendor)
```

## Trust levels

| Basis | Where it comes from | Counts for the go-live gate |
|---|---|---|
| `supplier-form` | The supplier ticked our form (or an owner decision) | Yes |
| `supplier-form+website` | Both (Lion Circuits); each answer records its `source` | Only the form and owner answers |
| `website` | Hand-mapped from the supplier's pages; every answer has a verified quote | No ("website says") |
| `extracted` | The rules in `extract_capabilities.py` read the vendor's own site; every answer has a verified quote | No. Unreviewed; shown separately everywhere |

Precedence on disagreement: owner decision > the supplier's own current website > a returned form (older) > anything third-party. A blank means **unknown, not no**.

## The routine for the whole vendor list

1. **Import the list.** `npm run suppliers:import-vendors`. Each row becomes a registry entry with its city, speciality and website. Contact details are not copied. Rows with only a marketplace link (IndiaMART) stay in the registry as `siteKind: marketplace` and are **not crawled** (IndiaMART's robots.txt and terms forbid automated and AI access; its data is also the likeliest to be stale).
2. **Find the vendor's own website** when the list has none: `data/suppliers/vendor-websites.json` (id, url, how it was found: web search, or a domain-name check that the page names the company). Re-run the import to apply it. A guessed domain is only trusted after the pages are crawled and show an India signal (see step 4).
3. **Crawl.** `npm run suppliers:scrape` (all) or `... -- <id>` / `<id>/<page-key>`. A vendor with `discover: true` has its **whole site** crawled breadth-first: sitemap.xml plus every same-site link, up to 150 pages and 25 PDFs (`--max-pages`), 1 request/second/site, robots.txt and Crawl-delay obeyed. 429/503 are retried with back-off; DNS, TLS and www/http variants are tried, then curl; a site that answers 403 or renders only in JavaScript is picked up by the render step (4). Bot challenges are not bypassed: a blocked site is recorded as blocked. PDFs go through pdftotext. Lines repeated on most pages (menus, footers) are removed. The home page is always crawled first (a sitemap's first entry is not treated as the home page). Large sites need `--max-pages 1200 --budget-min 70`.
4. **Fill the gaps the plain crawl leaves.** A vendor whose saved text is thin (under 150 lines) or whose crawl failed is the JavaScript or picture-only case. `npm run suppliers:render` opens those sites in headless Chromium (agent-browser), follows every same-site link, and saves the rendered text and tables as `r-*.txt`. `npm run suppliers:ocr` then lists the large images on every crawled page, reads spec tables that are pictures with offline OCR (Apple Vision, nothing leaves the machine), and reads scanned PDFs page by page; the text is saved as `img-*.txt`. OCR can misread a digit, so each such answer quotes the OCR text and the explorer links to the original image for a person to check. A later plain re-crawl keeps `r-*` and `img-*` files.
5. **Extract.** `npm run suppliers:extract`. Rules read each vendor's saved pages and write `mappings-auto/<id>.json`: tick-boxes (finishes, materials, mask colours, assembly types, inspection, certifications), numbers (layers, copper, trace/space, drill), each with a verbatim quote. It also harvests **facts** for every vendor into `data/suppliers/facts/<id>.json`: each `label | value` spec row, each statement with a figure, each equipment/material/standard mention, all with the line they came from. Spec rows that map to a form question (board size, thickness, trace/space, drill, annular ring, finish, material, colour, ...) fill that answer as well. A vendor whose pages show no India signal and whose website came from a domain guess is skipped (`mappings-auto/_skipped.json`). A hand-written `mappings/<id>.json` always replaces the auto one.
6. **See what we do not ask.** `npm run suppliers:facts` groups the harvested labels and phrases across vendors and writes `docs/FORM_V2_CANDIDATES.md` (and the data for the explorer's "Not in our form" tab): labels many vendors publish that no form question covers, and wording many vendors use that the form has no tick-box for. This is how the next form version gets chosen from what the websites say, not from what we guess.
7. **Build.** `npm run suppliers:check` fails if a form ID, tick-box label or quote is not real; `npm run suppliers:build` writes the per-vendor JSON, the network envelope, coverage, and both reports.
8. **Review, then promote.** The vendors that matter (those the shortlist will actually use) should be reviewed: copy `mappings-auto/<id>.json` to `mappings/<id>.json`, correct it against the pages, mark answers `stated` or `derived`. Hand-written mappings feed the "best any supplier offers" values; auto ones do not.

`npm run suppliers:test` runs the extractor's unit tests. `npm run suppliers:explorer` (after the build) regenerates `docs/vendor-capability-explorer.html`: open it in a browser, pick a vendor and read the supplier form filled in from its website (same IDs, units and tick-boxes), each answer with its source quote and page link; each vendor page also lists, under "Also on this website, not in our form", every other spec row, statement and equipment mention found on its site; the second tab shows one question across all vendors; the third ("Not in our form") shows the labels and phrases many vendors publish that our form does not ask.

## Add one supplier by hand (curated)

1. **Register it** in `data/suppliers/registry.json` with its pages (`mode`: `html`, `html-body`, `nextjs`). 2. `npm run suppliers:scrape <id>`. 3. `build_suppliers.py --todo <id>` lists what is still unanswered. 4. Write `mappings/<id>.json`:
   ```json
   {"id": "FAB-002", "value": 32, "basis": "stated",
    "evidence": [{"src": "rigid", "quote": "Layer count | 1-32 Layers"}], "note": "optional caveat"}
   {"id": "FAB-055", "selected": ["OSP", "ENIG (immersion gold)"], "notOffered": ["ENEPIG"], "basis": "derived",
    "evidence": [{"src": "rigid", "quote": "HASL (leaded / lead-free), ENIG, OSP"}]}
   ```
   `stated` = the page says it; `derived` = read off a range or rule (say how in `note`); put the page's other number in `note`; never tick a box the page does not support; when pages disagree use the newer and note the other. 5. `npm run suppliers:check`, `npm run suppliers:build`.

## A supplier with both a form and a website

Keep both. The form goes in `data/suppliers/forms/<id>.json`, the supplier is also in `registry.json`, and `mappings/<id>.json` holds the website answers. The builder merges them:

- **Website wins on conflicts** (owner decision, 18 Oct 2026). The form value is kept in `detail[qid].formValue`.
- **Tick-box lists are united**, unless the website says "not offered" for a box the form ticked (kept in `formTickedButWebsiteSaysNot`).
- **Owner decisions** are mapping entries with `"owner": true`, `"basis": "owner"` and a `note` (no page quote). They win over both. Example: Lion's layers, min 2, max 32 and 2 to 24 plus "26 to 32" offered, although its website says 22 or 12.
- Each merged answer records `source`: `form`, `website`, `form+website` or `owner`. Only form and owner answers count as supplier-confirmed for the go-live gate; website-only boxes appear under "Lion Circuits (website)".

## Add a supplier who returns the Excel form

`npm run suppliers:import-form -- <returned.xlsx> <id> --name "Name"` (writes `data/suppliers/forms/<id>.json`). The importer reads sheets 1 to 10, fails if the file does not match the template, expands a ticked "All of the above", reads date-formatted cells back as the number typed, and records whether the supplier marked each sheet "Finished". **On an unfinished sheet an unticked box means "not answered", not "no".** Then `npm run suppliers:build`.

## Keep it current

- `npm run suppliers:scrape` again (monthly, or before a quote round). `git diff data/suppliers/sources` shows exactly what a supplier changed on its site.
- `npm run suppliers:check` then tells you which mapped answers no longer match their page (the quote vanished) and need re-reading.
- Never edit `data/suppliers/<id>.json` for website suppliers by hand: it is generated from the mapping.

## What the outputs are for

- **`data/suppliers/network.json`** is Cadlete's own capability envelope: for each form question, the best any supplier offers and who, and for each tick-box which suppliers cover it. This is what the quote logic and the customer options are matched against.
- **`docs/SUPPLIER_CAPABILITY_COMPARISON.md`** is the same, side by side, for people.
- **`npm run golive:report`** shows each customer option with who has confirmed it and who is only "website says".
- Capability a customer asks for that no supplier covers shows up as a blank row; that is the list to put to suppliers (or to add to the next form version).

## Known limits

- Website pages describe *capability*, not what a given factory does in routine production. Several suppliers publish a standard table and an "advanced / on request" table that disagree (PCBWay max layers 14 vs 64). The mapping records the headline number and puts the other in `note`.
- Sites that cannot be read from here are recorded, not hidden: lapsed domains (DNS fails), sites that answer 403/409/429/500 to every request, bot challenges (not bypassed), and vendors that only have an IndiaMART listing (not crawled by policy). `docs/SUPPLIER_VENDOR_INDEX.md` lists each with the reason. For marketplace-only vendors the fix is to find their own website and add it to `data/suppliers/vendor-websites.json`.
- OCR and rule extraction are not infallible: anything with basis `extracted` is "website says" until a person reviews it.
- Only specs are collected. Prices, lead times and shipping are not on these pages (sheets 9 and 10 stay empty until a supplier fills them or we log quotes).
- Microplacer's tables are a copy of an older JLCPCB page; treat it as a JLCPCB reseller until they say otherwise.
