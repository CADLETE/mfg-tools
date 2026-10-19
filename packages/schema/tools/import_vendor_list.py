#!/usr/bin/env python3
"""Imports the Pan-India PCB vendor list (docs/PCB_Vendor_List_PanIndia.xlsx) into data/suppliers/registry.json.

Run from the repo root:  python3 -I packages/schema/tools/import_vendor_list.py

The vendor list is the master list of suppliers Cadlete scrapes (owner decision, 18 Oct 2026: no pre-filled forms are
sent; capabilities always come from the suppliers' own websites). Each row becomes a registry entry:
  siteKind "own"          the vendor has its own website: crawled for capability pages by scrape_capabilities.py
  siteKind "marketplace"  only an IndiaMART / similar listing: kept in the registry, NOT scraped (third-party terms; see
                          docs/SUPPLIER_CAPABILITY_PROCESS.md)
  siteKind "none"         no website known
data/suppliers/vendor-websites.json holds own websites found for vendors whose list row only has a marketplace link (or a dead domain).
Contact details (emails, phones) are deliberately not copied into the registry. Hand-curated entries (JLCPCB, PCBWay,
Microplacer, Lion Circuits) keep their pages; a vendor-list row that matches one is linked to it instead of duplicated.
Needs openpyxl.
"""
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import supplier_form as sf  # noqa: E402

XLSX = sf.ROOT / "docs" / "PCB_Vendor_List_PanIndia.xlsx"
REGISTRY = sf.DATA / "registry.json"
MARKETPLACES = re.compile(r"indiamart|tradeindia|justdial|exportersindia|alibaba|made-in-china|linkedin|facebook|instagram|youtube", re.I)
# vendor-list name fragment -> curated registry id (their own pages are already registered by hand)
CURATED = {"lion circuits": "lion-circuits", "microplacer": "microplacer"}


def slug(name):
    s = re.sub(r"\b(pvt|private|ltd|limited|llp|india|technologies|technology|industries|systems|solutions)\b\.?", " ", name.lower())
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    full = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s if len(s) >= 4 else full


def site(raw):
    raw = (raw or "").strip()
    if not raw:
        return "none", None
    url = raw if raw.startswith("http") else "https://" + raw
    host = urlparse(url).netloc.lower()
    if MARKETPLACES.search(host + urlparse(url).path):
        return "marketplace", url
    return "own", url.rstrip("/")


def main():
    wb = sf.load(XLSX)
    rows = list(wb["PCB Vendor_List"].iter_rows(min_row=2, values_only=True))
    notes = {str(r[0]): r for r in wb["Sources & Notes"].iter_rows(min_row=2, values_only=True) if r[0]}
    reg = json.loads(REGISTRY.read_text(encoding="utf-8"))
    # re-importing rebuilds the vendor entries; curated ones (hand-listed pages) are kept as they are
    reg["suppliers"] = [s for s in reg["suppliers"] if s["id"] in CURATED.values() or "vendorList" not in s or s["id"] in ("jlcpcb", "pcbway")]
    by_id = {s["id"]: s for s in reg["suppliers"]}
    used = set(by_id)
    added = linked = 0
    for r in rows:
        if not r[1]:
            continue
        n, name, loc, spec, website = str(r[0]).strip(), str(r[1]).strip(), (r[2] or "").strip(), (r[3] or "").strip(), r[5]
        kind, url = site(website)
        src = notes.get(n)
        meta = {"row": int(float(n)), "sourceOfRecord": (src[2] if src else None), "confidence": (src[4] if src else None)}
        cur = next((cid for frag, cid in CURATED.items() if frag in name.lower()), None)
        if cur and cur in by_id:
            by_id[cur].update({"location": loc, "speciality": spec, "vendorList": meta})
            linked += 1
            continue
        sid = slug(name)
        base, i = sid, 2
        while sid in used and by_id.get(sid, {}).get("vendorList", {}).get("row") != meta["row"]:
            sid, i = f"{base}-{i}", i + 1
        used.add(sid)
        entry = by_id.get(sid, {})
        entry.update({"id": sid, "name": name, "website": url, "basis": "website", "siteKind": kind, "location": loc, "speciality": spec,
                      "vendorList": meta, "discover": kind == "own", "scrape": kind == "own"})
        entry.setdefault("pages", [])
        if sid not in by_id:
            reg["suppliers"].append(entry)
            by_id[sid] = entry
            added += 1
    # Websites found outside the list (web search / domain check, see docs/SUPPLIER_CAPABILITY_PROCESS.md): the vendor list often
    # only has a marketplace link. A found site replaces it, because the vendor's own website is the source of truth.
    found_file = sf.DATA / "vendor-websites.json"
    found = json.loads(found_file.read_text(encoding="utf-8")) if found_file.exists() else {}
    for sid, f in found.items():
        e = by_id.get(sid)
        if e:
            e.update({"website": f["url"], "siteKind": "own", "discover": True, "scrape": True, "websiteSource": f.get("source")})
    reg["_readme"] = "Supplier registry. Curated suppliers list their pages; vendors imported from the vendor list use `discover` (the crawler finds their capability pages). See docs/SUPPLIER_CAPABILITY_PROCESS.md."
    REGISTRY.write_text(json.dumps(reg, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    kinds = {}
    for s in reg["suppliers"]:
        kinds[s.get("siteKind", "curated")] = kinds.get(s.get("siteKind", "curated"), 0) + 1
    print(f"{added} vendors added, {linked} linked to curated entries; registry now {len(reg['suppliers'])}: {kinds}")


if __name__ == "__main__":
    sys.exit(main())
