#!/usr/bin/env python3
"""Reads capability tables that vendor sites publish as pictures (and scanned PDFs) with offline OCR.

Run from the repo root:  python3 -I packages/schema/tools/ocr_images.py [supplier-id ...] [--stage collect|ocr|pdf|all] [--workers N]
Needs macOS (Apple Vision via packages/schema/tools/ocr/ocr.swift, compiled on first use), Pillow, poppler (pdftoppm).

collect  re-reads every crawled page of the vendor and lists its large images (data/suppliers/images/<id>.json)
ocr      downloads each image (not logos: skipped when it repeats on 5+ pages), OCRs it, and saves the text as
         data/suppliers/sources/<id>/img-<hash>.txt (SOURCE: image URL). Table rows become "a | b | c" lines.
pdf      PDFs whose text layer is empty are rendered page by page and OCR'd the same way (img-pdf-*.txt).
OCR text can contain misreads, so it is a source like any other page: an extracted answer quotes it, build_suppliers.py checks
the quote against it, and the explorer shows the quote with a link to the image so a person can look at the original.
"""
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scrape_capabilities as sc  # noqa: E402
import source_index  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "data" / "suppliers" / "sources"
IMAGES = ROOT / "data" / "suppliers" / "images"
OCR_DIR = Path(__file__).resolve().parent / "ocr"
OCR_BIN = OCR_DIR / "ocr"
BAD_EXT = re.compile(r"\.(svg|gif|ico|webp)(\?|$)", re.I)  # webp is skipped: Vision cannot read it through NSImage on every macOS
LOGO = re.compile(r"logo|icon|sprite|banner-bg|favicon|avatar|flag|arrow|social|whatsapp|facebook|twitter|linkedin|youtube|instagram", re.I)


def ocr_bin():
    if not OCR_BIN.exists():
        subprocess.run(["swiftc", "-O", str(OCR_DIR / "ocr.swift"), "-o", str(OCR_BIN)], check=True)
    return str(OCR_BIN)


def img_urls(html, page_url):
    soup = BeautifulSoup(html, "lxml")
    out = []
    for im in soup.find_all("img"):
        cands = [im.get(a) for a in ("src", "data-src", "data-lazy-src", "data-original")]
        ss = im.get("srcset") or im.get("data-srcset")
        if ss:
            parts = [p.strip().split(" ") for p in ss.split(",") if p.strip()]
            cands += [max(parts, key=lambda p: int(re.sub(r"\D", "", p[1]) or 0) if len(p) > 1 else 0)[0]]
        for c in cands:
            if c and not c.startswith("data:"):
                out.append({"url": urljoin(page_url, c.strip()), "page": page_url, "alt": (im.get("alt") or "")[:120],
                            "w": int(re.sub(r"\D", "", str(im.get("width") or "")) or 0), "h": int(re.sub(r"\D", "", str(im.get("height") or "")) or 0)})
    for a in soup.find_all("a", href=True):  # linked full-size images (galleries)
        if re.search(r"\.(jpe?g|png)(\?|$)", a["href"], re.I):
            out.append({"url": urljoin(page_url, a["href"]), "page": page_url, "alt": a.get_text(" ", strip=True)[:120], "w": 0, "h": 0})
    return out


def collect(sid, idx):
    pages = [(k, v["url"]) for k, v in idx.get(sid, {}).items() if not k.startswith(("_", "img-", "pdf-", "r-"))]
    found = {}
    for key, url in pages:
        try:
            st, body, final, ctype, how = sc.fetch_robust(url, 3_000_000)
        except Exception:  # noqa: BLE001
            continue
        if "html" not in ctype.lower():
            continue
        for im in img_urls(body, final):
            if not BAD_EXT.search(im["url"]) and not LOGO.search(im["url"]):
                found.setdefault((im["url"], im["page"]), im)
        import time
        time.sleep(0.6)
    old = json.loads((IMAGES / f"{sid}.json").read_text()) if (IMAGES / f"{sid}.json").exists() else []
    seen = {(x["url"], x["page"]) for x in old}
    allimgs = old + [v for k, v in found.items() if k not in seen]
    IMAGES.mkdir(parents=True, exist_ok=True)
    (IMAGES / f"{sid}.json").write_text(json.dumps(allimgs, indent=1) + "\n", encoding="utf-8")
    return sid, len(allimgs)


def run_ocr(paths):
    if not paths:
        return {}
    out, cur = {}, None
    r = subprocess.run([ocr_bin(), *map(str, paths)], capture_output=True, timeout=600)
    for line in r.stdout.decode("utf-8", "replace").split("\n"):
        if line.startswith("@@@ "):
            cur = line[4:]
            out[cur] = []
        elif cur is not None and line.strip():
            out[cur].append(line.strip())
    return out


def useful(lines):
    text = " ".join(lines)
    return len(text) >= 60 and len(lines) >= 3


def ocr_vendor(sid):
    from PIL import Image
    f = IMAGES / f"{sid}.json"
    if not f.exists():
        return sid, 0
    imgs = json.loads(f.read_text())
    pages_per = Counter(x["url"] for x in imgs)
    uniq = {}
    for x in imgs:
        if pages_per[x["url"]] <= 4:  # an image on 5+ pages is a logo or banner
            uniq.setdefault(x["url"], x)
    done, found = 0, {}
    tmp = Path(tempfile.mkdtemp(prefix="ocr-"))
    batch = []
    try:
        for url, im in list(uniq.items())[:120]:
            key = "img-" + hashlib.md5(url.encode()).hexdigest()[:10]
            if (OUT / sid / f"{key}.txt").exists():
                continue
            try:
                st, body, final, ctype, how = sc.fetch_robust(url, 4_000_000)
                if "image" not in ctype.lower() or len(body) < 25_000:
                    continue
                pil = Image.open(io.BytesIO(body))
                if pil.width < 450 or pil.height < 180:
                    continue
                p = tmp / f"{key}.png"
                pil.convert("RGB").save(p)
                batch.append((key, url, im, p))
            except Exception:  # noqa: BLE001
                continue
            import time
            time.sleep(0.3)
        for i in range(0, len(batch), 15):
            chunk = batch[i:i + 15]
            res = run_ocr([c[3] for c in chunk])
            for key, url, im, p in chunk:
                lines = res.get(str(p), [])
                if useful(lines):
                    (OUT / sid).mkdir(parents=True, exist_ok=True)
                    (OUT / sid / f"{key}.txt").write_text(f"SOURCE: {url}\nFETCHED: {__import__('datetime').date.today().isoformat()}\n\n"
                                                         f"(OCR of an image on {im['page']})\n" + "\n".join(lines) + "\n", encoding="utf-8")
                    found[key] = {"url": url, "fetched": __import__("datetime").date.today().isoformat(), "status": 200, "textLines": len(lines), "how": "ocr", "onPage": im["page"]}
                    done += 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if found:
        source_index.update(sid, found)
    return sid, done


def ocr_pdfs(sid, idx):
    n = 0
    found = {}
    for key, rec in list(idx.get(sid, {}).items()):
        if not key.startswith("pdf-") or rec.get("textLines", 99) > 6:
            continue
        out = OUT / sid / f"img-{key}.txt"
        if out.exists():
            continue
        tmp = Path(tempfile.mkdtemp(prefix="pdf-"))
        try:
            st, body, final, ctype, how = sc.fetch_robust(rec["url"], 25_000_000)
            (tmp / "x.pdf").write_bytes(body)
            subprocess.run(["pdftoppm", "-r", "130", "-l", "15", "-png", str(tmp / "x.pdf"), str(tmp / "p")], capture_output=True, timeout=180)
            pngs = sorted(tmp.glob("p*.png"))
            res = run_ocr(pngs)
            lines = [ln for p in pngs for ln in res.get(str(p), [])]
            if useful(lines):
                out.write_text(f"SOURCE: {rec['url']}\nFETCHED: {__import__('datetime').date.today().isoformat()}\n\n(OCR of a scanned PDF)\n" + "\n".join(lines) + "\n", encoding="utf-8")
                found[f"img-{key}"] = {"url": rec["url"], "fetched": __import__("datetime").date.today().isoformat(), "status": 200, "textLines": len(lines), "how": "ocr-pdf"}
                n += 1
        except Exception:  # noqa: BLE001
            pass
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    if found:
        source_index.update(sid, found)
    return sid, n


def main(argv):
    stage, workers = "all", 6
    if "--stage" in argv:
        i = argv.index("--stage"); stage = argv[i + 1]; argv = argv[:i] + argv[i + 2:]
    if "--workers" in argv:
        i = argv.index("--workers"); workers = int(argv[i + 1]); argv = argv[:i] + argv[i + 2:]
    idx = source_index.load()
    reg = {s["id"]: s for s in json.loads((ROOT / "data" / "suppliers" / "registry.json").read_text(encoding="utf-8"))["suppliers"]}
    ids = argv or [k for k in idx if k in reg and reg[k].get("vendorList") and any(not x.startswith("_") for x in idx[k])]
    if stage in ("collect", "all"):
        with ThreadPoolExecutor(workers) as ex:
            for sid, n in ex.map(lambda s: collect(s, idx), ids):
                print(f"collect {sid}: {n} images", flush=True)
    if stage in ("ocr", "all"):
        ocr_bin()
        with ThreadPoolExecutor(max(2, workers // 2)) as ex:
            for sid, n in ex.map(ocr_vendor, ids):
                print(f"ocr {sid}: {n} images read", flush=True)
    if stage in ("pdf", "all"):
        for sid in ids:
            s, n = ocr_pdfs(sid, source_index.load())
            if n:
                print(f"pdf {sid}: {n} scanned PDFs read", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
