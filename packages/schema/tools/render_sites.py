#!/usr/bin/env python3
"""Reads vendor websites that need a real browser (JavaScript-rendered pages, pages the plain crawler could not fetch).

Run from the repo root:  python3 -I packages/schema/tools/render_sites.py [supplier-id ...] [--max-pages N] [--workers N]
With no ids it takes every registered vendor whose saved text is thin (under 150 lines in total) or whose crawl failed.
Needs agent-browser (headless Chromium). Pages are saved as data/suppliers/sources/<id>/r-<page>.txt next to the plain-crawl
pages (a later plain re-crawl keeps them), tables as "ROW: a | b | c". Every same-site link of every page is followed
(breadth first, capability-looking pages first). Images found on rendered pages are listed for OCR by ocr_images.py.

Respects robots.txt, 1.5 s between pages, no logins, and gives up on a bot challenge instead of working around it.
"""
import datetime
import json
import re
import subprocess
import sys
import time
import urllib.robotparser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urljoin, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scrape_capabilities as sc  # noqa: E402
import source_index  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "data" / "suppliers" / "sources"
IMAGES = ROOT / "data" / "suppliers" / "images"

# Runs inside the page: text with tables as ROW lines (no nav/footer/scripts), links, and images.
JS = r"""(function(){
  var d=document.body.cloneNode(true);
  [].slice.call(d.querySelectorAll('script,style,noscript,svg,nav,footer,header,form,iframe')).forEach(function(e){e.remove()});
  [].slice.call(d.querySelectorAll('table')).forEach(function(t){
    var rows=[].slice.call(t.querySelectorAll('tr')).map(function(r){return 'ROW: '+[].slice.call(r.children).map(function(c){return c.innerText.replace(/\s+/g,' ').trim()}).join(' | ')});
    var p=document.createElement('div'); p.textContent='\n'+rows.join('\n')+'\n'; t.replaceWith(p);});
  var text=(d.innerText||d.textContent||'');
  var links=[].slice.call(document.querySelectorAll('a[href]')).map(function(a){return [a.href,(a.innerText||'').trim().slice(0,80)]});
  var imgs=[].slice.call(document.images).map(function(i){return [i.currentSrc||i.src,i.naturalWidth,i.naturalHeight,(i.alt||'').slice(0,120)]});
  return JSON.stringify({title:document.title,text:text,links:links,imgs:imgs,url:location.href});
})()"""


def ab(session, *args, timeout=60):
    r = subprocess.run(["agent-browser", "--session", session, *args], capture_output=True, timeout=timeout)
    return r.stdout.decode("utf-8", "replace")


def render(session, url):
    try:
        out = ab(session, "open", url, timeout=75)
        if "failed" in out.lower() and "✗" in out:
            return None
        ab(session, "wait", "--load", "networkidle", timeout=40)
        time.sleep(0.8)
        raw = ab(session, "eval", JS, timeout=60).strip()
        data = json.loads(json.loads(raw)) if raw.startswith('"') else json.loads(raw)
    except Exception:  # noqa: BLE001
        return None
    t = data.get("text", "")
    if re.search(r"Just a moment|Performing security verification|Verify you are human|Access denied", t[:400], re.I):
        return {"blocked": True}
    return data


def crawl_one(sup, max_pages):
    sid, home = sup["id"], sup.get("website")
    log, found, images = [], {}, []
    session = "render-" + re.sub(r"[^a-z0-9]+", "-", sid)[:40]
    today = datetime.date.today().isoformat()
    if not home:
        return sid, found, "no website", log
    rp = urllib.robotparser.RobotFileParser()
    try:
        _, body, _, _, _ = sc.fetch_robust(urljoin(home, "/robots.txt"), 200_000)
        rp.parse(body.decode("utf-8", "replace").splitlines())
    except Exception:  # noqa: BLE001
        rp.parse([])
    queued, frontier, seen_text, used = {sc.norm_url(home)}, [(0, 0, home)], set(), set()
    t0 = time.time()
    first = True
    while frontier and len(found) < max_pages and time.time() - t0 < 25 * 60:
        frontier.sort()
        _, depth, url = frontier.pop(0)
        if not first and not rp.can_fetch(sc.UA, url):
            continue
        data = render(session, url)
        if first:
            first = False
            if not data:
                ab(session, "close")
                return sid, found, "browser could not load the home page", log
            if data.get("blocked"):
                ab(session, "close")
                return sid, found, "blocked by a bot challenge (not bypassed)", log
        if not data or data.get("blocked"):
            continue
        text = "\n".join(ln.strip() for ln in data["text"].split("\n") if ln.strip())
        final = data.get("url") or url
        sig = hash(re.sub(r"\W+", " ", text))
        if len(text) < 80 or sig in seen_text:
            continue
        seen_text.add(sig)
        key = "r-" + sc.page_key(final, set())
        base, i = key, 2
        while key in used:
            key, i = f"{base}-{i}", i + 1
        used.add(key)
        (OUT / sid).mkdir(parents=True, exist_ok=True)
        (OUT / sid / f"{key}.txt").write_text(f"SOURCE: {final}\nFETCHED: {today}\n\n{text}\n", encoding="utf-8")
        found[key] = {"url": final, "fetched": today, "status": 200, "textLines": text.count("\n") + 1, "how": "browser-render"}
        for src, w, h, alt in data.get("imgs", []):
            if src and w and h and w >= 400 and h >= 150:
                images.append({"url": src, "page": final, "w": w, "h": h, "alt": alt})
        for href, label in data.get("links", []):
            n = sc.norm_url(href)
            if n in queued or not n.startswith("http") or not sc.same_site(n, home) or sc.SKIP.search(n):
                continue
            queued.add(n)
            frontier.append((-sc.score(n, label), depth + 1, n))
        time.sleep(1.5)
    ab(session, "close")
    if images:
        IMAGES.mkdir(parents=True, exist_ok=True)
        f = IMAGES / f"{sid}.json"
        old = json.loads(f.read_text()) if f.exists() else []
        have = {(x["url"], x["page"]) for x in old}
        f.write_text(json.dumps(old + [x for x in images if (x["url"], x["page"]) not in have], indent=1) + "\n", encoding="utf-8")
    log.append(f"{sid}: rendered {len(found)} pages, {len(images)} large images, {int(time.time() - t0)}s")
    return sid, found, None if found else "rendered nothing", log


def main(argv):
    max_pages, workers = 60, 4
    if "--max-pages" in argv:
        i = argv.index("--max-pages"); max_pages = int(argv[i + 1]); argv = argv[:i] + argv[i + 2:]
    if "--workers" in argv:
        i = argv.index("--workers"); workers = int(argv[i + 1]); argv = argv[:i] + argv[i + 2:]
    reg = {s["id"]: s for s in json.loads((ROOT / "data" / "suppliers" / "registry.json").read_text(encoding="utf-8"))["suppliers"]}
    idx = source_index.load()
    if argv:
        todo = argv
    else:
        todo = []
        for sid, s in reg.items():
            if not (s.get("discover") and s.get("website")):
                continue
            pages = {k: v for k, v in idx.get(sid, {}).items() if not k.startswith("_")}
            lines = sum(p.get("textLines", 0) for k, p in pages.items() if not k.startswith("r-"))
            if lines < 150 or (idx.get(sid, {}).get("_crawl") or {}).get("error"):
                todo.append(sid)
    print(f"{len(todo)} vendors to render: {' '.join(todo)}", flush=True)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for sid, found, err, log in pool.map(lambda s: crawl_one(reg[s], max_pages), todo):
            print("\n".join(log) or f"{sid}: nothing", flush=True)
            if found:
                source_index.update(sid, found, drop_prefix="r-")
                source_index.update(sid, {}, error=None)
            if err:
                print(f"SKIP {sid}: {err}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
