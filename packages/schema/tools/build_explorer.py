#!/usr/bin/env python3
"""Builds docs/vendor-capability-explorer.html: pick a vendor and see the supplier form filled in from its website.

Run from the repo root (after build_suppliers.py):  python3 -I packages/schema/tools/build_explorer.py [--fragment out.html]

The page is one self-contained file (data embedded, no server). It shows, for any vendor, every question of the supplier
form with the same IDs, units and tick-box labels, the answer, who/what it came from (supplier form, owner decision,
hand-reviewed website, or auto-read website), the verbatim source quote with a link to the page, and the list of crawled
pages. A second tab shows one question across all vendors ("who offers aluminium PCB?").
--fragment writes the same page without the <html> wrapper, for publishing as an Artifact.
"""
import datetime
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_suppliers as bs  # noqa: E402
import supplier_form as sf  # noqa: E402

TEMPLATE = Path(__file__).resolve().parent / "explorer_template.html"
OUT = sf.ROOT / "docs" / "vendor-capability-explorer.html"
SHEETS = {
    "1_Company_Profile": "1 Company profile", "2_Quote_Process": "2 Quote process", "3_NRE_Stencil": "3 One-time charges and stencil",
    "4_PCB_Fabrication": "4 PCB fabrication", "5_PCB_Assembly": "5 PCB assembly", "6_Sourcing_BOM": "6 Sourcing and BOM",
    "7_Firmware_Testing": "7 Firmware and testing", "8_Testing_QA": "8 Testing and quality", "9_Lead_Times": "9 Lead times", "10_Rate_Card": "10 Rate card",
}
NO_DATA = {"9_Lead_Times": "Not published on websites (lead times come from quotes)", "10_Rate_Card": "Not published on websites (prices come from quotes)"}


def basis_of(supplier_basis, d):
    if d.get("owner") or d.get("source") == "owner":
        return "owner"
    if supplier_basis == "supplier-form":
        return "form"
    if supplier_basis == "extracted":
        return "extracted"
    if supplier_basis == "supplier-form+website":
        return "form" if d.get("source", "form") == "form" else "reviewed"
    return "reviewed"


def main(argv):
    questions = sf.template_questions()
    suppliers, problems = bs.load_all(questions)
    if problems:
        sys.exit("build_suppliers.py --check must pass first:\n  " + "\n  ".join(problems[:10]))
    by_id = {s["supplier"]["id"]: s for s in suppliers}
    reg = json.loads((sf.DATA / "registry.json").read_text(encoding="utf-8"))["suppliers"]
    index = json.loads((bs.SOURCES / "sources.json").read_text(encoding="utf-8"))
    skipped = set(json.loads((sf.DATA / "mappings-auto" / "_skipped.json").read_text())["notIndia"]) if (sf.DATA / "mappings-auto" / "_skipped.json").exists() else set()

    qs = [{"id": qid, "sheet": q["sheet"], "sheetLabel": SHEETS.get(q["sheet"], q["sheet"]), "section": q["section"] or "", "text": q["text"],
           "unit": q["unit"] if q["kind"] != "select" else "", "kind": q["kind"], "options": q["options"]} for qid, q in questions.items()]
    sheets = []
    for q in qs:
        if q["sheet"] not in [s["id"] for s in sheets]:
            sheets.append({"id": q["sheet"], "label": SHEETS.get(q["sheet"], q["sheet"]), "noData": NO_DATA.get(q["sheet"])})

    def norm(t):
        return " ".join(t.lower().split())

    agg_file = sf.DATA / "facts" / "_aggregate.json"
    agg = json.loads(agg_file.read_text(encoding="utf-8")) if agg_file.exists() else {"labels": [], "phrases": []}
    vendors = []
    for sup in reg:
        sid = sup["id"]
        idx = {k: v for k, v in index.get(sid, {}).items() if not k.startswith("_")}
        err = (index.get(sid, {}).get("_crawl") or {}).get("error")
        s = by_id.get(sid)
        answers = {}
        if s:
            sb = s["supplier"]["basis"]
            for qid in set(s["answers"]) | {k for k, d in s["detail"].items() if d.get("notOffered")}:
                a, d = s["answers"].get(qid), s["detail"].get(qid, {})
                e = [[x["src"], x["quote"][:400]] for x in (d.get("evidence") or [])[:6]]
                row = {"v": a if a is not None else [], "b": basis_of(sb, d)}
                if e:
                    row["e"] = e
                if d.get("note") and not d["note"].startswith("auto-extracted"):  # the "auto-read" chip already says so
                    row["n"] = d["note"]
                if d.get("notOffered"):
                    row["no"] = d["notOffered"]
                if d.get("formValue") is not None:
                    row["fv"] = d["formValue"]
                if d.get("other") and d["other"] != "(ticked, not described)":
                    row["other"] = d["other"]
                answers[qid] = row
        ff = sf.DATA / "facts" / f"{sid}.json"
        extra = {"rows": [], "stmts": [], "equip": []}
        if ff.exists():
            fx = json.loads(ff.read_text(encoding="utf-8"))
            used = [norm(x[1]) for a in answers.values() for x in a.get("e", [])]
            def mapped(line):
                n = norm(line)
                return any(n in u or u in n for u in used if len(u) > 12)
            extra["rows"] = [[r["label"][:80], r["value"][:240], r["src"]] for r in fx["rows"] if not mapped(r["line"])][:350]
            extra["stmts"] = [[x["text"][:240], x["src"]] for x in fx["statements"] if not mapped(x["text"])][:200]
            extra["equip"] = [[x["text"][:240], x["src"]] for x in fx["equipment"] if not mapped(x["text"])][:150]
        kind = sup.get("siteKind", "curated")
        if idx and s:
            status = "Crawled"
        elif idx:
            status = "Crawled, nothing recognised"
        elif sid in skipped:
            status = "Skipped: site does not look Indian"
        elif kind == "marketplace":
            status = "Marketplace listing only"
        elif kind == "none":
            status = "No website known"
        elif err:
            status = "Website unreachable"
        else:
            status = "Not crawled"
        sb = s["supplier"]["basis"] if s else None
        note = {
            "extracted": "Read by rules from this vendor's own website. Each answer quotes the page it came from, but nobody has reviewed it yet, so treat it as a lead to confirm, not as a guarantee. Blank means not found, not no.",
            "website": "Hand-reviewed against the saved pages of the supplier's website. Blank means not found, not no.",
            "supplier-form": "Answered by the supplier on the Cadlete form.",
            "supplier-form+website": "Returned the form and has a website. The website value wins where they differ; your decisions win over both.",
        }.get(sb, "")
        if status == "Marketplace listing only":
            note = "This vendor is only listed on a marketplace (IndiaMART), which forbids automated and AI access, so it was not crawled. Its own website has not been found."
        elif status == "Website unreachable":
            note = "The website could not be fetched: " + (err or "")[:120]
        vl = sup.get("vendorList", {})
        vendors.append({
            "id": sid, "name": sup["name"], "row": vl.get("row"), "city": (sup.get("location") or "").strip(), "speciality": (sup.get("speciality") or "").strip(),
            "website": sup.get("website") if kind != "marketplace" else None, "status": status, "note": note,
            "tier": "reference" if sb in ("website", "supplier-form", "supplier-form+website") else "vendor",
            "basisLabel": {"extracted": "Auto-read from website", "website": "Reviewed website data", "supplier-form": "Supplier form",
                           "supplier-form+website": "Supplier form + website"}.get(sb, "No capability data"),
            "answered": len(answers),
            "crawl": {"pages": len(idx), "pdfs": sum(1 for k in idx if k.startswith("pdf-")), "fetched": max((v.get("fetched", "") for v in idx.values()), default="")},
            "pages": [[k, v["url"]] for k, v in sorted(idx.items())],
            "answers": answers, "extra": extra,
        })
    data = {"generated": "Built " + datetime.date.today().isoformat(), "stats": {"questions": len(qs), "withData": sum(1 for v in vendors if v["answered"])},
            "sheets": sheets, "questions": qs, "vendors": vendors,
            "agg": {"labels": [{"l": r["label"], "n": r["vendors"], "x": r["examples"][:3], "f": r["form"], "v": r["vendorIds"]} for r in agg["labels"] if r["vendors"] >= 3][:300],
                    "phrases": [{"p": x["phrase"], "n": x["vendors"], "v": x["vendorIds"]} for x in agg["phrases"][:250]]}}
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("\ufffd", "").replace("</", "<\\/").replace("<!--", "<\\!--")  # U+FFFD = a mis-decoded character on a crawled page
    body = TEMPLATE.read_text(encoding="utf-8").replace("/*DATA*/", blob)
    if "--fragment" in argv:
        Path(argv[argv.index("--fragment") + 1]).write_text(body, encoding="utf-8")
    OUT.write_text('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n</head>\n<body>\n'
                   + body + "\n</body>\n</html>\n", encoding="utf-8")
    print(f"{OUT.relative_to(sf.ROOT)}: {OUT.stat().st_size // 1024} KB, {len(vendors)} vendors ({data['stats']['withData']} with data), {len(qs)} form questions")


if __name__ == "__main__":
    main(sys.argv[1:])
