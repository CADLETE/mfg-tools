#!/usr/bin/env bash
# Checks the embed: the host page resizes the iframe from the tool's height messages, and the heights settle
# (a loop of ever-growing heights means something in the tool is sized to the viewport).
# Needs: `VITE_EMBED_PARENT_ORIGINS=http://127.0.0.1:4390 npm run dev` and
#        `python3 -m http.server 4390 --bind 127.0.0.1 --directory apps/web/e2e`
set -euo pipefail
ab() { agent-browser "$@"; }
ab set viewport 1280 900 >/dev/null
ab open "http://127.0.0.1:4390/embed-host.html" >/dev/null
sleep 5
OUT=$(ab eval "JSON.stringify({n:(window.__heights||[]).length,a:document.getElementById('a').style.height,b:document.getElementById('b').style.height,sw:document.documentElement.scrollWidth,cw:document.documentElement.clientWidth})")
echo "embed: $OUT"
N=$(echo "$OUT" | sed -E 's/.*n[^0-9]+([0-9]+).*/\1/')
[ "$N" -ge 2 ] && [ "$N" -le 14 ] || { echo "FAIL: height messages did not settle ($N messages)"; exit 1; }
echo "$OUT" | grep -q '"sw\\":1280' && echo "PASS: embed settles, no horizontal scroll" || { echo "FAIL: horizontal overflow"; exit 1; }
