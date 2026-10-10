#!/usr/bin/env bash
# Browser smoke test with agent-browser. Needs `npm run dev` running.
# Walks the whole flow on the Olimex sample: start screen, load sample, confirm everything, review sheet, tick, confirm.
set -euo pipefail
URL="${1:-http://localhost:5173/?lang=en}"
HERE="$(cd "$(dirname "$0")" && pwd)"
ab() { agent-browser "$@"; }

ab open "$URL" >/dev/null
sleep 2
ab eval "(async()=>{const b=[...document.querySelectorAll('button')].find(x=>/Rev D/.test(x.textContent));b.click();await new Promise(r=>setTimeout(r,7000));return document.querySelectorAll('section h3').length})()" | grep -q 6 || { echo "FAIL: spec page did not open (expected the 6 cards)"; exit 1; }
# the viewer can be maximised and Esc brings it back
ab eval "document.querySelector('button[aria-label=\"Full screen\"]').click()" >/dev/null
sleep 1
ab eval "!!document.querySelector('button[aria-label=\"Exit full screen\"]')" | grep -q true || { echo "FAIL: viewer did not maximise"; exit 1; }
ab press Escape >/dev/null
sleep 1
ab eval "!!document.querySelector('button[aria-label=\"Full screen\"]')" | grep -q true || { echo "FAIL: Esc did not restore the viewer"; exit 1; }
echo "PASS: viewer maximises and Esc restores it"
RESULT=$(ab eval "$(cat "$HERE/confirm-flow.js")")
echo "confirm flow: $RESULT"
DONE=$(echo "$RESULT" | sed -E 's/.*progress[^0-9]+([0-9]+)\/([0-9]+).*/\1 \2/')
set -- $DONE
[ "$1" = "$2" ] || { echo "FAIL: only $1 of $2 values confirmed"; exit 1; }
OUT=$(ab eval "(async()=>{const s=m=>new Promise(r=>setTimeout(r,m));[...document.querySelectorAll('button')].find(b=>/^Review and confirm/.test(b.textContent.trim())).click();await s(400);const btn=()=>[...document.querySelectorAll('button')].find(b=>/^Confirm specification/.test(b.textContent.trim()));if(!btn().disabled)throw new Error('final button must be disabled until ticked');document.querySelector('[role=dialog] input[type=checkbox]').click();await s(200);btn().click();await s(900);return document.querySelector('[role=dialog] h2').textContent})()")
echo "$OUT" | grep -q "Specification confirmed" && echo "PASS: specification confirmed" || { echo "FAIL: $OUT"; exit 1; }
