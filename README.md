# mfg-tools

Cadlete Designs manufacturing tools for customer-facing flows. First tool: PCB package upload, board preview, and a specification the customer confirms field by field before anything is quoted or built.

Plan and decisions: [docs/DEVELOPMENT_PLAN.md](docs/DEVELOPMENT_PLAN.md). Supplier capability form: `docs/CADLETE_PCB_Supplier_Capability_Form.xlsx`. How supplier capabilities are collected (form or website) and kept current: [docs/SUPPLIER_CAPABILITY_PROCESS.md](docs/SUPPLIER_CAPABILITY_PROCESS.md).

## Layout
```
apps/web/            React + Vite + Tailwind 4 + three.js UI (start screen, 3D board, spec cards, review sheet)
services/analysis/   Python 3.12 FastAPI service (safe unzip, layer detection, measurements, sessions)
packages/schema/     Field catalogue, confirmation gate and API types shared by both sides
fixtures/            Real open-source boards (Apache-2.0) and broken packages for tests
data/suppliers/      Supplier capability data in form-question terms (Lion form, JLCPCB, PCBWay, Microplacer), saved source pages, Cadlete network envelope
docs/                Plan, research notes (incl. UI references with screenshots), supplier form
scripts/dev.mjs      Starts API and web together
```

## Run it locally
Needs Node 22.12+ and Python 3.12+.

```bash
npm install
cd services/analysis && python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt && cd ../..
npm run dev            # API on :8000, web on http://localhost:5173
```
Open http://localhost:5173 and press "Use this sample", or drop your own Gerber zip.

## Test
```bash
npm run test:all       # schema + web (vitest) and API (pytest)
npm run test:api       # API only
npm run samples:build    # rebuild the 10 complex sample boards from the pinned upstream commits (network)
npm run capabilities:build   # re-read the supplier xlsx and regenerate the option catalogue
npm run suppliers:import-vendors # docs/PCB_Vendor_List_PanIndia.xlsx -> registry (+ websites found in data/suppliers/vendor-websites.json)
npm run suppliers:scrape      # crawl every registered supplier website, whole site, into data/suppliers/sources (network, slow)
npm run suppliers:render      # JavaScript-only / thin sites read in a headless browser
npm run suppliers:ocr         # spec tables published as pictures / scanned PDFs, read with offline OCR
npm run suppliers:extract     # rules read the saved pages into mappings-auto/ (every answer has a verified quote)
npm run suppliers:facts       # what vendor sites publish that our form does not ask -> docs/FORM_V2_CANDIDATES.md
npm run suppliers:test        # extractor unit tests
npm run suppliers:explorer    # docs/vendor-capability-explorer.html: pick a vendor, see the form filled in
npm run suppliers:check       # every mapped answer still matches its saved page and the form
npm run suppliers:build       # regenerate supplier JSON, network envelope, coverage, comparison doc
npm run golive:check   # exits 1 until suppliers have confirmed every customer option
npm run golive:report  # rewrites docs/CAPABILITY_CROSSCHECK.md
apps/web/e2e/smoke.sh        # browser walk-through of the whole flow, needs `npm run dev` and agent-browser
apps/web/e2e/embed-check.sh  # iframe host page check (see the header of that script)
```

## Embedding in cadletedesigns.com (later)
The tool is standalone and embed-ready: open it with `?embed=1&lang=de` to hide the header; set `VITE_EMBED_PARENT_ORIGINS` so it reports its height to the host page (`apps/web/e2e/embed-host.html` shows the host side); set `MFG_FRAME_ANCESTORS` on the API. The website's CSP (`vercel.json` and `public/.htaccess` in cadlete-web2.0) will need our domain added to `frame-src`. See section 11.1 of the plan.

## Safety notes
Uploaded files are untrusted: zips are extracted with path, symlink, size, count and ratio checks, and parsed in a separate process with a time limit. Sessions live in memory and on a temporary folder that is wiped on start and after 24 hours. Container sandboxing, virus scanning, accounts and a database are not part of Milestone 1.

**Landing-page boards.** The rotating 3D boards on the start screen are real sample designs drawn from their own Gerbers into `apps/web/public/showcase/` (WebP textures + `manifest.json`, about 2.5 MB). To change the set, edit `SHOWCASE` in `apps/web/src/lib/showcase.ts`, run `npm run dev`, open `http://localhost:5173/?export=showcase` once, and commit the result. The exporter exists in development only.
