#!/usr/bin/env python3
"""Fetches the public capability pages of every supplier in data/suppliers/registry.json and stores them as plain text.

Run from the repo root:
  python3 -I packages/schema/tools/scrape_capabilities.py [supplier-id | supplier-id/page-key ...] [--workers N] [--max-pages N]
Needs beautifulsoup4 and lxml (pip install beautifulsoup4 lxml); certifi, pdftotext (poppler) and agent-browser are used if present.

Which suppliers to fetch is listed in data/suppliers/registry.json.
  curated supplier   lists its pages; a page's `mode` is `html` (all visible text), `html-body` (only the article between the
                     first heading and the footer) or `nextjs` (tables that exist only in a Next.js server payload).
  vendor (discover)  the WHOLE website is crawled, breadth first: sitemap.xml (and sitemaps named in robots.txt) plus every
                     same-site link, up to --max-pages pages (default 150) and 25 PDFs, 1 request a second per site.
Marketplace-only vendors (`scrape: false`, e.g. an IndiaMART listing) are never crawled: IndiaMART's robots.txt and terms
forbid automated and AI access. Find the vendor's own website instead and put it in the registry.

Fetching is polite and persistent: robots.txt (and Crawl-delay) are obeyed; 429 / 503 are retried with back-off; DNS, TLS and
www/http variants are tried, then curl; a site that answers 403 or renders only in JavaScript is read with `agent-browser read`.
A page fetched with certificate verification switched off (old servers) is flagged `tlsVerified: false` in sources.json.
No logins, no CAPTCHAs or bot challenges are bypassed: a site that blocks us is recorded as blocked.

Output, for each supplier:
  data/suppliers/sources/<supplier>/<page>.txt   the visible text, tables as "ROW: cell | cell | cell"; PDFs via pdftotext
  data/suppliers/sources/sources.json            URL, fetch date, HTTP status, SHA-256, how it was fetched
The text files are what build_suppliers.py checks every quoted capability against, so a mapping can never cite words the
page did not say. Lines that repeat on most pages of one site (menus, footers) are removed from all but the home page.
Re-run to refresh; `git diff data/suppliers/sources` shows exactly what a supplier changed on its site.
"""
import datetime
import hashlib
import json
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import urllib.robotparser
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import parse_qsl, quote, urldefrag, urlencode, urljoin, urlparse, urlunparse

from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent))
import source_index  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "data" / "suppliers" / "sources"
UA = "Mozilla/5.0 (compatible; CadleteMfgTools/0.1; capability research; contact varunvjg@gmail.com)"
KEEP_PREFIXES = ("img-", "r-")
SITE_BUDGET_S = 20 * 60  # per site; --budget-min overrides


class Gone(Exception):
    """The page does not exist (404 / 410): not worth retrying."""


def tls_context(verify=True):
    """Verified TLS. Some Python builds (python.org, PlatformIO) ship no CA bundle; certifi supplies one."""
    try:
        import certifi
        ctx = ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        ctx = ssl.create_default_context()
    if not verify:
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    return ctx


def fetch_once(url, limit, verify=True):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en", "Accept": "text/html,application/xhtml+xml,application/pdf;q=0.9,*/*;q=0.5"})
    with urllib.request.urlopen(req, timeout=25, context=tls_context(verify)) as r:
        return r.status, r.read(limit), r.geturl(), r.headers.get("Content-Type", "")


def curl_fetch(url, limit, verify=True):
    cmd = ["curl", "-sL", "--compressed", "--max-time", "35", "--max-filesize", str(limit), "-A", UA, "-w", "\n%{http_code}\n%{url_effective}\n%{content_type}"] + ([] if verify else ["-k"]) + [url]
    r = subprocess.run(cmd, capture_output=True, timeout=60)
    parts = r.stdout.rsplit(b"\n", 3)
    if len(parts) != 4 or not parts[1].isdigit():
        raise urllib.error.URLError(f"curl failed ({r.returncode})")
    status = int(parts[1])
    if status == 0:
        raise urllib.error.URLError(f"curl exit {r.returncode}")
    if status >= 400:
        raise urllib.error.HTTPError(url, status, "curl", {}, None)
    return status, parts[0][:limit], parts[2].decode(), parts[3].decode()


def variants(url):
    u = urlparse(url)
    host = u.netloc
    alt_host = host[4:] if host.startswith("www.") else "www." + host
    out = [url, urlunparse(u._replace(netloc=alt_host))]
    if u.scheme == "https":
        out += [urlunparse(u._replace(scheme="http")), urlunparse(u._replace(scheme="http", netloc=alt_host))]
    return out


def fetch_robust(url, limit=5_000_000, try_variants=False):
    """-> (status, body, final url, content type, how). how: 'http' | 'curl' | 'http-noverify' | 'curl-noverify' | 'browser'.
    Raises Gone for a missing page, or the last network error."""
    last = None
    for u in (variants(url) if try_variants else [url]):
        for verify in (True, False):
            for attempt in range(4):
                try:
                    st, body, final, ctype = fetch_once(u, limit, verify)
                    return st, body, final, ctype, "http" if verify else "http-noverify"
                except urllib.error.HTTPError as e:
                    if e.code in (404, 410):
                        raise Gone(str(e))
                    if e.code in (429, 503) and attempt < 3:
                        wait = int(e.headers.get("Retry-After", 0) or 0) if e.headers else 0
                        time.sleep(min(90, wait or 6 * (attempt + 1) ** 2))
                        continue
                    last = e
                    break
                except (urllib.error.URLError, ssl.SSLError, ConnectionError, TimeoutError, OSError) as e:
                    last = e
                    break
            if isinstance(last, urllib.error.HTTPError) or not (isinstance(last, ssl.SSLError) or "SSL" in str(last) or "CERTIFICATE" in str(last).upper() or "handshake" in str(last).lower()):
                break  # only an SSL problem justifies retrying without verification
        try:
            st, body, final, ctype = curl_fetch(u, limit, True)
            return st, body, final, ctype, "curl"
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                raise Gone(str(e))
            last = e
        except Exception as e:  # noqa: BLE001
            last = e
    for u in (variants(url) if try_variants else [url]):
        try:
            st, body, final, ctype = curl_fetch(u, limit, False)
            return st, body, final, ctype, "curl-noverify"
        except Exception as e:  # noqa: BLE001
            last = e
    raise last or urllib.error.URLError("unreachable")


def browser_read(url):
    """Readable page text via `agent-browser read` (for 403 and JavaScript-only pages). None if the tool is missing or fails."""
    if not shutil.which("agent-browser"):
        return None
    try:
        r = subprocess.run(["agent-browser", "read", url], capture_output=True, timeout=90)
    except Exception:  # noqa: BLE001
        return None
    txt = r.stdout.decode("utf-8", "replace").strip()
    return txt if r.returncode == 0 and len(txt) > 80 and "Just a moment" not in txt[:200] else None


def pdf_text(raw):
    if not shutil.which("pdftotext"):
        return ""
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(raw)
        f.flush()
        r = subprocess.run(["pdftotext", "-layout", "-q", f.name, "-"], capture_output=True, timeout=90)
    return "\n".join(re.sub(r"[ \t]{2,}", " | ", ln).strip() for ln in r.stdout.decode("utf-8", "replace").split("\n") if ln.strip())


def clean(s):
    return re.sub(r"\s+", " ", s or "").strip()


def html_text(raw, mode):
    """Visible text. Tables become ROW lines. `pcbway` keeps only the page body (its menu is thousands of lines)."""
    soup = BeautifulSoup(raw, "lxml")
    for t in soup(["script", "style", "noscript", "svg", "nav", "footer", "header", "form"]):
        t.decompose()
    for tb in soup.find_all("table"):
        rows = []
        for tr in tb.find_all("tr"):
            cells = [clean(c.get_text(" ", strip=True)) for c in tr.find_all(["th", "td"])]
            if any(cells):
                rows.append("ROW: " + " | ".join(cells))
        tb.replace_with(soup.new_string("\n" + "\n".join(rows) + "\n"))
    text = "\n".join(clean(x) for x in soup.get_text("\n").split("\n") if clean(x))
    if mode == "html-body":
        # The page body runs from its <h1> to the comment box or the footer block, whichever comes first.
        h1 = soup.find("h1")
        title = clean(h1.get_text(" ")) if h1 else ""
        ends = [i for i in (text.find("\n" + m + "\n") for m in ("Comments", "Contact Us!", "Our customer service", "Testing and Inspection Equipment", "Get Coupon >", "Live Chat >")) if i > 0]
        end = min(ends) if ends else len(text)
        start = text.rfind("\n" + title + "\n", 0, end) if title else -1
        text = text[max(start, 0):end].strip()
    return text


def nextjs_text(raw):
    """Microplacer is a Next.js app: the tables live in the React server payload, not in visible HTML."""
    html = raw.decode("utf-8", "replace")
    chunks = re.findall(r'self\.__next_f\.push\(\[1,(".*?")\]\)</script>', html, re.S)
    payload = "".join(json.loads(c) for c in chunks)
    out = []

    def texts(n):
        if isinstance(n, str):
            return [] if n.startswith("$") and len(n) < 12 else [n]
        res = []
        if isinstance(n, list):
            if len(n) >= 4 and n[0] == "$" and isinstance(n[3], dict):
                return texts(n[3].get("children"))
            for x in n:
                res += texts(x)
        return res

    def walk(n):
        if isinstance(n, list):
            if len(n) >= 4 and n[0] == "$" and isinstance(n[1], str):
                tag, props = n[1], n[3] if isinstance(n[3], dict) else {}
                if tag == "tr":
                    cells = [clean(" ".join(texts(c[3].get("children")))) for c in props.get("children") or []
                             if isinstance(c, list) and len(c) >= 4 and c[1] in ("td", "th")]
                    out.append("ROW: " + " | ".join(cells))
                    return
                if tag in ("h1", "h2", "h3", "h4", "p"):
                    t = clean(" ".join(texts(n)))
                    if t:
                        out.append(t)
                    return
                walk(list(props.values()))
                return
            for x in n:
                walk(x)
        elif isinstance(n, dict):
            for v in n.values():
                walk(v)

    for line in payload.split("\n"):
        m = re.match(r"^[0-9a-f]+:([\[{].*)$", line)
        if m:
            try:
                walk(json.loads(m.group(1)))
            except ValueError:
                pass
    return "\n".join(out)


# ---- site crawl -----------------------------------------------------------------------------------------------------
GOOD = [(re.compile(r"capabilit|specification|technolog"), 3), (re.compile(r"fabricat|manufactur|assembl|smt|pcb|multilayer|flex|rigid|hdi|metal|alumin|stencil"), 2),
        (re.compile(r"facilit|infrastruct|equipment|machin|quality|certif|service|product|sourc|ems|turnkey|solution|process|about"), 1)]
SKIP = re.compile(r"\.(jpe?g|png|gif|svg|webp|ico|zip|rar|docx?|xlsx?|pptx?|mp[34]|avi|mov|woff2?|ttf|css|js|xml|json)(\?|$)|^(tel|mailto|javascript|whatsapp|sms):|"
                  r"/(login|signin|sign-in|register|cart|checkout|my-account|account|wp-json|wp-admin|xmlrpc|feed|privacy|terms|cookie)\b|/(tag|author|category)/|facebook\.|twitter\.|linkedin\.|instagram\.|youtube\.|wa\.me", re.I)
TRACKING = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "fbclid", "gclid", "ref", "sessionid", "phpsessid"}


def host_key(url):
    return urlparse(url).netloc.lower().removeprefix("www.")


def same_site(url, home):
    h, k = urlparse(url).netloc.lower().removeprefix("www."), host_key(home)
    return h == k or h.endswith("." + k)


def norm_url(url):
    u = urlparse(urldefrag(url)[0])
    q = urlencode(sorted((k, v) for k, v in parse_qsl(u.query) if k.lower() not in TRACKING))
    path = quote(u.path or "/", safe="/%:@!$&'()*+,;=~-._")  # spaces and non-ASCII in paths are percent-encoded
    if len(path) > 1:
        path = path.rstrip("/")
    return urlunparse((u.scheme, u.netloc.lower(), path, "", q, ""))


def page_key(url, used):
    u = urlparse(url)
    path = (u.path.strip("/") or "home") + (("-" + u.query) if u.query else "")
    key = re.sub(r"[^a-z0-9]+", "-", path.lower()).strip("-")[:70] or "home"
    base, i = key, 2
    while key in used:
        key, i = f"{base}-{i}", i + 1
    return key


def score(url, label=""):
    t = (urlparse(url).path + " " + label).lower()
    return sum(w for rx, w in GOOD if rx.search(t))


def sitemap_urls(home, rp, ua_budget=400):
    """URLs from robots.txt Sitemap: lines and /sitemap.xml (one level of index files)."""
    found, queue, seen = [], [], set()
    for sm in (rp.site_maps() or []) + [urljoin(home, "/sitemap.xml"), urljoin(home, "/sitemap_index.xml"), urljoin(home, "/wp-sitemap.xml")]:
        if sm not in seen:
            queue.append(sm)
            seen.add(sm)
    while queue and len(found) < ua_budget and len(seen) < 12:
        sm = queue.pop(0)
        try:
            st, body, _, ctype, _ = fetch_robust(sm, 3_000_000)
        except Exception:  # noqa: BLE001
            continue
        soup = BeautifulSoup(body, "xml") if b"<" in body[:200] else None
        if not soup:
            continue
        for loc in soup.find_all("loc"):
            u = loc.get_text().strip()
            if u.endswith(".xml") and u not in seen:
                queue.append(u)
                seen.add(u)
            elif u.startswith("http"):
                found.append(u)
        time.sleep(0.5)
    return found


def strip_boilerplate(pages):
    """Drop lines that repeat on at least 40% of a site's pages (menus, footers, banners), except on the home page."""
    if len(pages) < 6:
        return pages
    counts = Counter(ln for t in pages.values() for ln in set(t.split("\n")[3:]))
    common = {ln for ln, c in counts.items() if c >= max(4, 0.4 * len(pages)) and len(ln) < 400}
    return {k: (t if k == "home" else "\n".join(t.split("\n")[:3] + [ln for ln in t.split("\n")[3:] if ln not in common])) for k, t in pages.items()}


def scrape_entry(sup, only_keys, today, max_pages):
    """Fetch one supplier. -> (id, {page key: index record}, error or None, log lines). Runs in a worker thread."""
    sid, log, found, texts = sup["id"], [], {}, {}
    d = OUT / sid
    d.mkdir(parents=True, exist_ok=True)

    def record(key, url, status, raw, how, text):
        texts[key] = f"SOURCE: {url}\nFETCHED: {today}\n\n{text}"
        found[key] = {"url": url, "fetched": today, "status": status, "rawSha256": hashlib.sha256(raw).hexdigest(), "textLines": text.count("\n") + 1, "how": how}
        if how.endswith("noverify"):
            found[key]["tlsVerified"] = False

    if sup.get("pages"):  # curated: exactly these pages
        for pg in sup["pages"]:
            if only_keys and pg["key"] not in only_keys:
                continue
            try:
                st, raw, final, ctype, how = fetch_robust(pg["url"])
                mode = pg.get("mode", "html")
                text = nextjs_text(raw) if mode == "nextjs" else html_text(raw, mode)
                record(pg["key"], final, st, raw, how, text)
                (d / f"{pg['key']}.txt").write_text(texts[pg["key"]] + "\n", encoding="utf-8")
                log.append(f"{sid}/{pg['key']}: {st}, {found[pg['key']]['textLines']} lines")
            except Exception as e:  # noqa: BLE001
                log.append(f"FAIL {sid}/{pg['key']}: {e}")
            time.sleep(1)
        return sid, found, None, log
    if not sup.get("discover") or not sup.get("website"):
        return sid, found, "nothing to scrape", log

    t0 = time.time()
    try:
        st, raw, final, ctype, how = fetch_robust(sup["website"], try_variants=True)
        home_html = raw
    except Exception as e:  # noqa: BLE001
        text = browser_read(sup["website"])
        if not text:
            return sid, found, f"home page unreachable: {type(e).__name__}: {str(e)[:90]}", log
        st, raw, final, ctype, how, home_html = 200, text.encode(), sup["website"], "text/html", "browser", b""
    rp = urllib.robotparser.RobotFileParser()
    try:
        rst, rbody, _, _, _ = fetch_robust(urljoin(final, "/robots.txt"), 300_000)
        rp.parse(rbody.decode("utf-8", "replace").splitlines())
    except Exception:  # noqa: BLE001 - nothing readable published = nothing forbidden
        rp.parse([])
    if rp.disallow_all if hasattr(rp, "disallow_all") else False:
        return sid, found, "robots.txt disallows crawling", log
    delay = max(1.0, float(rp.crawl_delay(UA) or 0))
    root = norm_url(final)
    used, seen_text, queued = set(), set(), {root}
    frontier = [(-10**6, 0, final)]  # (-priority, depth, url): the home page always goes first (its HTML is already in hand)
    for u in sitemap_urls(final, rp):
        n = norm_url(u)
        if same_site(n, final) and n not in queued and not SKIP.search(n):
            queued.add(n)
            frontier.append((-score(n) - 1, 1, n))
    pdfs = queries = fetched = browsers = 0
    first = True
    while frontier and fetched < max_pages and time.time() - t0 < SITE_BUDGET_S:
        frontier.sort()
        _, depth, url = frontier.pop(0)
        if not rp.can_fetch(UA, url):
            continue
        try:
            if first:
                first, body, ctype = False, raw, ctype
                key, how_p, status = "home", how, st
                if how == "browser":
                    text = raw.decode()
            else:
                time.sleep(delay)
                status, body, url2, ctype, how_p = fetch_robust(url)
                url = url2 if same_site(url2, final) else url
                key = page_key(url, used | {"home"})
        except Gone:
            continue
        except Exception as e:  # noqa: BLE001
            if "403" in str(e) and browsers < 15:
                text = browser_read(url)
                if text:
                    browsers += 1
                    body, ctype, status, how_p = text.encode(), "text/html", 200, "browser"
                    key = page_key(url, used | {"home"})
                else:
                    log.append(f"BLOCKED {sid} {url}: {str(e)[:60]}")
                    continue
            else:
                log.append(f"FAIL {sid} {url}: {type(e).__name__}")
                continue
        is_pdf = "pdf" in ctype.lower() or url.lower().split("?")[0].endswith(".pdf")
        if is_pdf:
            if pdfs >= 25:
                continue
            pdfs += 1
            text = pdf_text(body)
            key = "pdf-" + page_key(url, used | {"home"})
        elif how_p == "browser":
            text = body.decode()
        elif "html" in ctype.lower() or key == "home":
            text = html_text(body, "html")
            if len(text) < 300 and body.count(b"<script") >= 4 and browsers < 15:  # JavaScript-rendered shell
                bt = browser_read(url)
                if bt:
                    browsers += 1
                    text, how_p = bt, "browser"
        else:
            continue
        sig = hashlib.sha1(re.sub(r"\W+", " ", text).encode()).hexdigest()
        if not text.strip() or sig in seen_text:
            continue
        seen_text.add(sig)
        used.add(key)
        record(key, url, status, body, how_p, text)
        fetched += 1
        if not is_pdf and how_p != "browser" and depth < 5:
            for a in BeautifulSoup(body, "lxml").find_all("a", href=True):
                n = norm_url(urljoin(url, a["href"].strip()))
                if n in queued or not n.startswith("http") or not same_site(n, final) or SKIP.search(n):
                    continue
                if "?" in n:
                    queries += 1
                    if queries > 15:
                        continue
                queued.add(n)
                frontier.append((-score(n, a.get_text(" ")), depth + 1, n))
    texts = strip_boilerplate({k: v for k, v in texts.items()})
    for old in d.glob("*.txt"):
        if not old.name.startswith(KEEP_PREFIXES):  # OCR'd images and browser-rendered pages come from other tools
            old.unlink()
    for k, t in texts.items():
        (d / f"{k}.txt").write_text(t + "\n", encoding="utf-8")
        found[k]["textLines"] = t.count("\n") + 1
    log.append(f"{sid}: {len(found)} pages, {pdfs} PDFs, {browsers} via browser, {int(time.time() - t0)}s" + ("" if len(queued) <= max_pages else f" (stopped at the {max_pages}-page cap; {len(queued)} URLs known)"))
    return sid, found, None if found else "no pages saved", log


def registry():
    reg = json.loads((ROOT / "data" / "suppliers" / "registry.json").read_text(encoding="utf-8"))
    return {x["id"]: x for x in reg["suppliers"]}


def main(argv):
    reg = registry()
    global SITE_BUDGET_S
    opts = {"--workers": 8, "--max-pages": 150, "--budget-min": 20}
    for o in list(opts):
        if o in argv:
            i = argv.index(o)
            opts[o] = int(argv[i + 1])
            argv = argv[:i] + argv[i + 2:]
    only = {}  # "pcbway/flex" -> fetch just that page
    for a in argv:
        if "/" in a:
            sid, key = a.split("/", 1)
            only.setdefault(sid, set()).add(key)
    wanted = [a for a in argv if "/" not in a] + [w for w in only if w not in argv]
    if not wanted:
        wanted = [k for k, v in reg.items() if v.get("scrape", True) and (v.get("pages") or (v.get("discover") and v.get("website")))]
    unknown = [w for w in wanted if w not in reg]
    if unknown:
        sys.exit(f"Not in data/suppliers/registry.json: {unknown}")
    SITE_BUDGET_S = opts["--budget-min"] * 60
    today = datetime.date.today().isoformat()
    ok = failed = 0
    with ThreadPoolExecutor(max_workers=opts["--workers"]) as pool:
        futures = [pool.submit(scrape_entry, reg[w], only.get(w) if w not in argv else None, today, opts["--max-pages"]) for w in wanted]
        for f in futures:
            sid, found, err, log = f.result()
            print("\n".join(log[-4:]), flush=True)
            if found:
                source_index.update(sid, found, error=None if not err else err, replace=bool(reg[sid].get("discover")) and not only.get(sid))
                ok += 1
            elif err:
                source_index.update(sid, {}, error=err)
            if err:
                failed += 1
                print(f"SKIP {sid}: {err}", flush=True)
    print(f"\n{ok} suppliers scraped, {failed} skipped or failed")


if __name__ == "__main__":
    main(sys.argv[1:])
