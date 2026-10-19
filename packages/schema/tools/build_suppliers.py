#!/usr/bin/env python3
"""Builds the supplier capability data from website mappings and returned forms.

Run from the repo root:  python3 -I packages/schema/tools/build_suppliers.py [--check | --todo <supplier-id>]

Inputs
  data/suppliers/registry.json              suppliers and their capability pages
  data/suppliers/sources/<id>/<page>.txt    page text saved by scrape_capabilities.py
  data/suppliers/mappings/<id>.json         what each page says, in the language of the supplier form (see below)
  data/suppliers/forms/<id>.json            a returned form, written by import_supplier_form.py. If the supplier is also in
                                            the registry, the website mapping is merged on top (website wins, owner entries win over both)

Outputs
  data/suppliers/<id>.json                  one file per website supplier, same shape as an imported form
  data/suppliers/network.json               the Cadlete capability envelope: for every form question, what the
                                            network as a whole can do and which supplier does it
  packages/schema/supplier-coverage.json    feeds `npm run golive:check`
  docs/SUPPLIER_CAPABILITY_COMPARISON.md    human-readable side-by-side

A mapping entry answers ONE form question, in the form's own words:
  {"id": "FAB-002", "value": 32, "evidence": [{"src": "rigid", "quote": "1-32 Layers"}], "basis": "stated"}
  {"id": "FAB-055", "selected": ["OSP", ...], "notOffered": ["ENEPIG"], "evidence": [...], "basis": "derived", "note": "..."}
`selected` and `notOffered` must be tick-box labels that exist in the form; `value` is a number or short text in the
unit the form asks for. `basis` is "stated" (the page says it) or "derived" (read off a range or rule on the page).
Every evidence quote must occur in the saved page text: a quote that is not there fails the build, so a mapping cannot
cite words the page did not say, and a page that changed under a mapping is caught by `--check`.
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import supplier_form as sf  # noqa: E402

DATA = sf.DATA
SOURCES = DATA / "sources"
PKG = Path(__file__).resolve().parents[1]
REPORT = sf.ROOT / "docs" / "SUPPLIER_CAPABILITY_COMPARISON.md"


def norm(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", s)).strip().lower()


def load_sources(sid):
    out = {}
    for p in sorted((SOURCES / sid).glob("*.txt")):
        out[p.stem] = norm(p.read_text(encoding="utf-8"))
    return out


def build_website_supplier(sup, questions, index):
    sid = sup["id"]
    mapping_file = DATA / "mappings" / f"{sid}.json"
    extracted = False
    if not mapping_file.exists():
        mapping_file = DATA / "mappings-auto" / f"{sid}.json"
        extracted = True
        if not mapping_file.exists():
            # Nothing mapped yet. A curated supplier without a mapping is a mistake; a crawled vendor simply has no answers yet.
            return None, ([f"{sid}: no mapping file"] if sup.get("pages") else [])
    entries = json.loads(mapping_file.read_text(encoding="utf-8"))["answers"]
    texts = load_sources(sid)
    problems, answers, detail = [], {}, {}
    for e in entries:
        qid = e.get("id")
        q = questions.get(qid)
        where = f"{sid} {qid}"
        if q is None:
            problems.append(f"{where}: not a question in the form")
            continue
        if qid in answers or qid in detail:
            problems.append(f"{where}: answered twice")
        has_sel = "selected" in e or "notOffered" in e
        if q["kind"] == "select":
            for key in ("selected", "notOffered"):
                for lab in e.get(key, []):
                    if lab not in q["options"]:
                        problems.append(f"{where}: '{lab}' is not a tick-box of '{q['text']}'. Options: {q['options']}")
            clash = set(e.get("selected", [])) & set(e.get("notOffered", []))
            if clash:
                problems.append(f"{where}: {sorted(clash)} are both offered and not offered")
        elif has_sel or "value" not in e:
            problems.append(f"{where}: '{q['text']}' takes a single value, not tick-boxes")
        if q["kind"] == "select" and not has_sel:
            problems.append(f"{where}: '{q['text']}' needs selected/notOffered")
        ev = e.get("evidence") or ([{"src": e["src"], "quote": e["quote"]}] if "src" in e else [])
        if e.get("owner"):  # a decision by the Cadlete owner, not a page: needs a note saying what was decided
            if not e.get("note"):
                problems.append(f"{where}: an owner decision needs a note")
        elif not ev:
            problems.append(f"{where}: no evidence")
        for x in ev:
            t = texts.get(x["src"])
            if t is None:
                problems.append(f"{where}: unknown source page '{x['src']}' (have {sorted(texts)})")
            elif norm(x["quote"]) not in t:
                problems.append(f"{where}: quote not found on {sid}/{x['src']}: \"{x['quote'][:80]}\"")
        if e.get("basis") not in (("owner",) if e.get("owner") else ("extracted",) if extracted else ("stated", "derived")):
            problems.append(f"{where}: basis must be 'stated' or 'derived' (or 'owner' with owner: true; 'extracted' only in mappings-auto)")
        if "value" in e:
            answers[qid] = e["value"]
        elif e.get("selected"):
            answers[qid] = list(e["selected"])
        d = {"basis": e.get("basis"), "evidence": ev}
        if e.get("owner"):
            d["owner"] = True
        for k in ("note", "extraCharge", "notOffered"):
            if e.get(k):
                d[k] = e[k]
        detail[qid] = d
    pages = {k: {**index.get(sid, {}).get(k, {})} for k in texts}
    out = {"supplier": {"id": sid, "name": sup["name"], "basis": "extracted" if extracted else "website", "website": sup.get("website"),
                        "comment": sup.get("comment"), "sources": pages,
                        "note": ("Auto-extracted by rules from the vendor's own website pages; unreviewed. " if extracted else "Assumed from the supplier's public website, not confirmed by the supplier. ") + "Unlisted = unknown, not 'no'."},
           "answers": answers, "detail": detail}
    return out, problems


def merge(form, web, questions):
    """A supplier who both returned the form and publishes a website. The form is the base. Where the website
    differs, the website WINS (owner decision, 18 Oct 2026: the scrape is final); explicit `owner` entries win over both.
    Tick-box lists are united unless the website says 'not offered'. Per-answer provenance goes in detail[qid]["source"]:
    form | website | form+website | owner, and detail[qid]["webOnly"] lists labels only the website gave."""
    answers = {k: (list(v) if isinstance(v, list) else v) for k, v in form["answers"].items()}
    detail = {k: {**v, "source": "form"} for k, v in form["detail"].items()}
    for k in answers:
        detail.setdefault(k, {})["source"] = "form"
    for qid in set(web["answers"]) | set(web["detail"]):
        w, wd = web["answers"].get(qid), web["detail"].get(qid, {})
        q = questions[qid]
        had = qid in answers
        d = {**detail.get(qid, {}), **{k: v for k, v in wd.items() if k not in ("source",)}}
        if wd.get("owner"):
            if had and answers[qid] != w:
                d["formValue"] = answers[qid]
            if w is not None:
                answers[qid] = w
            d["source"] = "owner"
        elif q["kind"] == "select":
            have = answers.get(qid, [])
            gone = set(wd.get("notOffered") or [])
            if gone & set(have):
                d["formTickedButWebsiteSaysNot"] = sorted(gone & set(have))
            merged = [o for o in q["options"] if (o in have or o in (w or [])) and o not in gone]
            if merged:
                answers[qid] = merged
            elif qid in answers:
                del answers[qid]
            d["webOnly"] = [o for o in (w or []) if o not in have]
            d["source"] = "form+website" if had else "website"
        else:
            if w is not None:
                if had and answers[qid] != w:
                    d["formValue"] = answers[qid]
                answers[qid] = w
                d["source"] = "form+website" if had else "website"
        detail[qid] = d
    sup = {**web["supplier"], "basis": "supplier-form+website", "received": form["supplier"].get("received"),
           "sourceFile": form["supplier"].get("sourceFile"), "sourceSha256": form["supplier"].get("sourceSha256"),
           "sheetsFinished": form["supplier"].get("sheetsFinished"),
           "note": "Returned the form AND has a scraped website. Website values win where they differ (owner decision 2026-10-18); "
                   "`detail[qid].source` says where each answer came from."}
    return {"supplier": sup, "answers": answers, "detail": detail}


def confirmed_and_assumed(s):
    """Split a supplier's answers into what the supplier itself gave (form, owner decisions) and what we only read on a website."""
    b = s["supplier"]["basis"]
    if b == "supplier-form":
        return dict(s["answers"]), {}
    if b in ("website", "extracted"):
        return {}, dict(s["answers"])
    conf, ass = {}, {}
    for qid, a in s["answers"].items():
        d = s["detail"].get(qid, {})
        src = d.get("source", "form")
        if src in ("form", "owner"):
            conf[qid] = a
        elif src == "website":
            ass[qid] = a
        else:  # form+website
            if isinstance(a, list):
                web = set(d.get("webOnly", []))
                if [o for o in a if o not in web]:
                    conf[qid] = [o for o in a if o not in web]
                if web:
                    ass[qid] = [o for o in a if o in web]
            else:
                conf[qid] = a
    return conf, ass


def load_all(questions):
    reg = json.loads((DATA / "registry.json").read_text(encoding="utf-8"))["suppliers"]
    index = json.loads((SOURCES / "sources.json").read_text(encoding="utf-8")) if (SOURCES / "sources.json").exists() else {}
    forms = {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in sorted((DATA / "forms").glob("*.json"))} if (DATA / "forms").exists() else {}
    problems, suppliers = [], []
    for sup in reg:
        data, p = build_website_supplier(sup, questions, index)
        problems += p
        if not data:
            continue
        form = forms.pop(sup["id"], None)
        if form:
            problems += [f"{sup['id']} form: {x}" for x in sf.validate(form["answers"], questions)]
            data = merge(form, data, questions)
        suppliers.append(data)
    for sid, d in forms.items():  # returned the form, no website entry
        problems += [f"{sid}: {x}" for x in sf.validate(d["answers"], questions)]
        suppliers.append(d)
    return suppliers, problems


def fmt(v):
    if isinstance(v, dict):
        return ", ".join(f"{k} {x}" for k, x in v.items())
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).replace("|", "/").replace("\n", " ")


def direction(text):
    t = text.lower()
    if t.startswith(("minimum", "min.")) or " minimum" in t:
        return "min"
    if t.startswith(("maximum", "max.", "largest")) or " maximum" in t or "highest" in t:
        return "max"
    return None


def network(questions, suppliers):
    net = {}
    auto = {s["supplier"]["id"] for s in suppliers if s["supplier"]["basis"] == "extracted"}
    for qid, q in questions.items():
        per = {s["supplier"]["id"]: s["answers"][qid] for s in suppliers if qid in s["answers"]}
        refused = {s["supplier"]["id"]: s["detail"][qid]["notOffered"] for s in suppliers
                   if s["detail"].get(qid, {}).get("notOffered")}
        if not per and not refused:
            continue
        row = {"text": q["text"], "unit": q["unit"], "sheet": q["sheet"]}
        if q["kind"] == "select":
            row["options"] = {o: [sid for sid, a in per.items() if o in a] for o in q["options"] if any(o in a for a in per.values())}
            if refused:
                row["notOffered"] = {o: [sid for sid, r in refused.items() if o in r] for o in q["options"] if any(o in r for r in refused.values())}
        else:
            row["bySupplier"] = per
            allnums = {k: v for k, v in per.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}
            nums = {k: v for k, v in allnums.items() if k not in auto}  # best-of is taken over reviewed suppliers only
            if allnums and len(allnums) != len(nums):
                xs = {k: v for k, v in allnums.items() if k in auto}
                row["extractedRange"] = {"min": min(xs.values()), "max": max(xs.values()), "suppliers": len(xs)} if xs else None
            if nums:
                d = direction(q["text"])
                lo, hi = min(nums, key=nums.get), max(nums, key=nums.get)
                row["range"] = {"min": nums[lo], "minBy": lo, "max": nums[hi], "maxBy": hi}
                if d:
                    best = lo if d == "min" else hi
                    row["network"] = {"value": nums[best], "by": best, "reading": "lowest any supplier offers" if d == "min" else "highest any supplier offers"}
        net[qid] = row
    return net


def coverage(suppliers):
    out = []
    for s in suppliers:
        conf, ass = confirmed_and_assumed(s)
        sid, name = s["supplier"]["id"], s["supplier"]["name"]
        if conf:
            out.append({"name": name, "id": sid, "basis": "supplier-form", "answers": conf})
        if ass:
            kind = "extracted" if s["supplier"]["basis"] == "extracted" else "website"
            out.append({"name": name + (" (website)" if conf else ""), "id": sid + ("-website" if conf else ""), "basis": kind, "answers": ass})
    return {"note": "Generated by build_suppliers.py. basis 'website' = assumed from public pages; 'supplier-form' = the supplier (or the owner) answered.",
            "suppliers": out}


def report(questions, suppliers, net):
    names = [s["supplier"]["name"] for s in suppliers]
    mark = {"supplier-form": "form", "website": "web", "supplier-form+website": "form+web"}
    L = ["# Supplier capability comparison", "",
         "Generated by `npm run suppliers:build`. Do not edit by hand.", "",
         "Columns are the suppliers we hold data for. **web** = assumed from the supplier's public website (not confirmed by them); "
         "**form** = the supplier returned the Cadlete form. A blank cell means *unknown*, not *no*. "
         "✖ = the page says it is not offered. The last column is the Cadlete network: the best any one supplier offers.", ""]
    L.append("## Coverage by supplier")
    L.append("")
    L.append("| Supplier | Source | Questions answered | of which fabrication (FAB) | assembly (ASM) | stencil/NRE |")
    L.append("|---|---|---|---|---|---|")
    for s in suppliers:
        a = s["answers"]
        L.append(f"| {s['supplier']['name']} | {mark.get(s['supplier']['basis'])} | {len(a)} | {sum(k.startswith('FAB') for k in a)} | {sum(k.startswith('ASM') for k in a)} | {sum(k.startswith('NRE') for k in a)} |")
    L.append("")
    L.append(f"Form questions: {len(questions)} (FAB {sum(k.startswith('FAB') for k in questions)}, ASM {sum(k.startswith('ASM') for k in questions)}, NRE {sum(k.startswith('NRE') for k in questions)}).")
    L.append("")
    cols = " | ".join(f"{n} ({mark.get(s['supplier']['basis'])})" for n, s in zip(names, suppliers))
    for sheet in ("4_PCB_Fabrication", "5_PCB_Assembly", "3_NRE_Stencil", "6_Sourcing_BOM", "8_Testing_QA"):
        qs = {k: v for k, v in questions.items() if v["sheet"] == sheet and k in net}
        if not qs:
            continue
        L += ["", f"## {sheet.split('_', 1)[1].replace('_', ' ')}", ""]
        sec = None
        for qid, q in qs.items():
            if q["section"] != sec:
                sec = q["section"]
                L += ["", f"### {sec}", "", f"| ID | Question | {cols} | Cadlete network |", "|---|---|" + "---|" * (len(suppliers) + 1)]
            n = net[qid]
            cells = []
            for s in suppliers:
                sid = s["supplier"]["id"]
                if q["kind"] == "select":
                    a = s["answers"].get(qid)
                    no = s["detail"].get(qid, {}).get("notOffered") or []
                    cells.append(("✔ " + str(len(a)) if a else "") + (f" ✖ {len(no)}" if no else ""))
                else:
                    v = s["answers"].get(qid)
                    cells.append(fmt(v) if v is not None else "")
            if q["kind"] == "select":
                net_cell = f"{len(n['options'])} of {len(q['options'])} options"
            else:
                nv = n.get("network")
                net_cell = f"{fmt(nv['value'])} ({nv['by']})" if nv else (f"{fmt(n['range']['min'])} to {fmt(n['range']['max'])}" if "range" in n else "")
            unit = f" ({q['unit']})" if q["unit"] and q["kind"] != "select" else ""
            L.append(f"| {qid} | {q['text']}{unit} | " + " | ".join(cells) + f" | {net_cell} |")
        # per-option matrices for the tick-box questions of this sheet
        for qid, q in qs.items():
            if q["kind"] != "select":
                continue
            n = net[qid]
            L += ["", f"<details><summary>{qid} {q['text']}: option by supplier</summary>", "",
                  "| Option | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
            for o in q["options"]:
                row = []
                for s in suppliers:
                    on = o in s["answers"].get(qid, [])
                    off = o in (s["detail"].get(qid, {}).get("notOffered") or [])
                    row.append("✔" if on else "✖" if off else "")
                L.append(f"| {o} | " + " | ".join(row) + " |")
            L += ["", "</details>"]
    return "\n".join(L) + "\n"


def todo(sid, questions, suppliers):
    """Checklist of form questions this supplier has not answered yet, to work through against its saved pages."""
    have = next((s for s in suppliers if s["supplier"]["id"] == sid), None)
    done = set(have["answers"]) | set(have["detail"]) if have else set()
    pages = sorted(p.stem for p in (SOURCES / sid).glob("*.txt"))
    L = [f"# Unanswered form questions for {sid}", "", f"Saved pages to search: {', '.join(pages) or '(none yet: add pages to registry.json and run suppliers:scrape)'}", "",
         "Answer each in data/suppliers/mappings/" + sid + ".json (see build_suppliers.py for the format). Skip what the pages do not say.", ""]
    for sheet in ("4_PCB_Fabrication", "5_PCB_Assembly", "3_NRE_Stencil", "6_Sourcing_BOM", "8_Testing_QA"):
        L += ["", f"## {sheet}", ""]
        for qid, q in questions.items():
            if q["sheet"] == sheet and qid not in done:
                opts = f"  [{'; '.join(q['options'])}]" if q["options"] else ""
                L.append(f"- {qid} {q['text']}" + (f" ({q['unit']})" if q["unit"] and q["kind"] != "select" else "") + opts)
    return "\n".join(L)


def vendor_index(suppliers, registry, index):
    """One row per vendor in the registry: what was crawled and the headline facts the rules found."""
    by_id = {s["supplier"]["id"]: s for s in suppliers}
    L = ["# Vendor index", "", "Generated by `npm run suppliers:build`. Do not edit by hand.", "",
         "Every vendor in `docs/PCB_Vendor_List_PanIndia.xlsx`, what the crawler found on its own website and the headline facts the extraction rules read from it. "
         "**Extracted facts are unreviewed**: a rule found a mention on the vendor's pages, which is not a guarantee. Reference suppliers (hand-mapped or form-confirmed) are in "
         "`SUPPLIER_CAPABILITY_COMPARISON.md`. A blank means unknown. Marketplace-only vendors (IndiaMART listings) are not crawled; their row says so.", ""]
    stat = {"crawled": 0, "marketplace": 0, "nosite": 0, "failed": 0}
    rows = []
    for sup in registry:
        sid = sup["id"]
        vl = sup.get("vendorList", {})
        pages = {k: v for k, v in index.get(sid, {}).items() if not k.startswith("_")}
        err = (index.get(sid, {}).get("_crawl") or {}).get("error")
        s = by_id.get(sid)
        a = s["answers"] if s else {}
        kind = sup.get("siteKind", "curated")
        if kind == "marketplace":
            status = "marketplace listing only: not crawled"
            stat["marketplace"] += 1
        elif kind == "none":
            status = "no website known"
            stat["nosite"] += 1
        elif err and not pages:
            status = "crawl failed: " + err[:60]
            stat["failed"] += 1
        else:
            status = f"{len(pages)} pages"
            stat["crawled"] += 1
        def lst(q, n=4):
            v = a.get(q)
            return ", ".join(v[:n]) + (" +%d" % (len(v) - n) if isinstance(v, list) and len(v) > n else "") if isinstance(v, list) else ""
        rows.append((vl.get("row", 0), f"| {vl.get('row', '')} | {sup['name']} | {(sup.get('location') or '').split(',')[0]} | {sup.get('website') or ''} | {status} | {len(a)} | "
                                     f"{a.get('FAB-002', '')} | {lst('FAB-005')} | {lst('FAB-055')} | {'yes' if a.get('ASM-001') or a.get('ASM-002') else ''} | {lst('CO-021', 3)} |"))
    L += [f"Crawled: **{stat['crawled']}**; failed: {stat['failed']}; marketplace only (not crawled): {stat['marketplace']}; no website: {stat['nosite']}.", "",
          "| # | Vendor | City | Website | Crawl | Answers | Max layers | Special materials | Finishes | Assembly | Certifications |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    L += [r for _, r in sorted(rows)]
    return "\n".join(L) + "\n"


def main(argv):
    questions = sf.template_questions()
    suppliers, problems = load_all(questions)
    if "--todo" in argv:
        print(todo(argv[argv.index("--todo") + 1], questions, suppliers))
        return 0
    if problems:
        print(f"{len(problems)} problem(s):", *problems[:60], sep="\n  ")
        if len(problems) > 60:
            print(f"  ... and {len(problems) - 60} more")
        return 1
    if "--check" in argv:
        print(f"OK: {len(suppliers)} suppliers, all mappings valid, every quote found on its saved page.")
        return 0
    for s in suppliers:
        if s["supplier"]["basis"] != "supplier-form":
            (DATA / f"{s['supplier']['id']}.json").write_text(json.dumps(s, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    net = network(questions, suppliers)
    (DATA / "network.json").write_text(json.dumps({"note": "Cadlete capability envelope across all suppliers. Best-of values are taken over reviewed suppliers only (hand-mapped or form); "
                                                           "`extractedRange` and option lists also include auto-extracted vendors, whose basis is 'extracted' (unreviewed).",
                                                    "suppliers": {s["supplier"]["id"]: {"name": s["supplier"]["name"], "basis": s["supplier"]["basis"]} for s in suppliers},
                                                    "questions": net}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (PKG / "supplier-coverage.json").write_text(json.dumps(coverage(suppliers), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    reference = [s for s in suppliers if s["supplier"]["basis"] != "extracted"]
    REPORT.write_text(report(questions, reference, net), encoding="utf-8")
    reg = json.loads((DATA / "registry.json").read_text(encoding="utf-8"))["suppliers"]
    index = json.loads((SOURCES / "sources.json").read_text(encoding="utf-8")) if (SOURCES / "sources.json").exists() else {}
    (sf.ROOT / "docs" / "SUPPLIER_VENDOR_INDEX.md").write_text(vendor_index(suppliers, reg, index), encoding="utf-8")
    for s in reference:
        print(f"{s['supplier']['name']:14} {s['supplier']['basis']:22} {len(s['answers'])} answers")
    ex = [s for s in suppliers if s["supplier"]["basis"] == "extracted"]
    print(f"{len(ex)} auto-extracted vendors, {sum(len(s['answers']) for s in ex)} answers in total")
    print(f"network: {len(net)} questions covered -> data/suppliers/network.json, docs/SUPPLIER_CAPABILITY_COMPARISON.md, docs/SUPPLIER_VENDOR_INDEX.md")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
