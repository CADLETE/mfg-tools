# Viewer spike: GRX vs. server-rendered SVG (status: Milestone 1 uses SVG, GRX not yet tried)

Written October 2026 during Milestone 1. This records what is known and what is still to do. It does not claim a GRX result.

## What Milestone 1 ships
Per-layer SVG rendered on the server by gerbonara (`services/analysis/app/geometry.py: render_svg`), shown in the browser as stacked images with pan, zoom, top/bottom flip and layer toggles (`apps/web/src/components/Viewer.tsx`). Layer roles come from our own detection (`detect.py`), not from gerbonara's file-name guessing.

Measured on OLIMEX ESP32-DevKit-LiPo Rev D (2 layers, 11 files): analysis plus rendering of all layers takes about 1 second in the isolated worker; the top copper SVG is about 230 KB. Rendering looked right against the board's silkscreen text and outline at normal zoom.

Known limits of this approach: SVG size grows with board complexity (large multilayer boards may need simplification or tiling); mask and paste layers show openings, not the coated area; no accuracy claim at extreme zoom; no measurement tool yet.

## What we know about GRX (hpcreery/GRX, MIT)
- Not published to npm: `@grx/*` returns 404. It is a pnpm and Turborepo monorepo with `apps/viewer` (a full React and Mantine web app) and `packages/engine`, `importer-gerber`, `importer-nc`, ... whose dependencies use `workspace:*`.
- `@grx/engine` has an `exports` entry and a demo config, but there is no documented embeddable component API.
- Last push 2026-09-19; one main maintainer; 35 stars.

## Spike still to do (time-box 1 to 2 days)
1. Vendor a pinned commit into `vendor/grx/` with its licence, install with pnpm in that folder only.
2. Try `@grx/engine` as a library inside our Vite app: load a layer from a Blob, render to a canvas, toggle layers, flip, measure.
3. Fallback if the engine cannot be used cleanly: host the GRX viewer app on a sub-path and iframe it, accepting less control over styling.
4. Compare on the Olimex Revs A1 to D and on larger boards: render accuracy against the Ucamco reference viewer and KiCad's own render, load time, memory, and behaviour at high zoom.
5. Run a licence audit on GRX's dependency tree (React, regl, Mantine, chevrotain, comlink, earcut, gl-matrix).

Decision rule: adopt GRX only if the engine works as a library with little glue; otherwise keep the SVG renderer behind the `BoardRenderer` seam and revisit when boards outgrow SVG.
