#!/usr/bin/env python3
"""Finds what vendor websites say that our supplier form does not ask about.

Run from the repo root (after extract_capabilities.py):  python3 -I packages/schema/tools/facts_report.py

Two data-driven lists, so nothing depends on us guessing the right question:
  1. Spec labels: every "label | value" row on every vendor site (data/suppliers/facts/<id>.json), grouped by normalised label,
     with the number of vendors that publish it, example values, and whether a form question already covers it.
  2. Capability phrases: 2 to 3 word phrases that many vendors use on their capability pages and that are not in the form's own vocabulary
     (for example "membrane keypad", "reverse engineering", "wire harness").
Writes docs/FORM_V2_CANDIDATES.md (read by people) and data/suppliers/facts/_aggregate.json (read by the explorer).
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import facts as F  # noqa: E402
import supplier_form as sf  # noqa: E402

FACTS = sf.DATA / "facts"
SOURCES = sf.DATA / "sources"
STOP = set("""a an the and or of for to in on at by with from as is are be we our you your their its it this that these those which who all any more most
can will may also has have had not no yes per via up out into over under between within about than other such using use used provide provides provided offer offers
offering available range wide variety high quality good best well new one two three four five each every both etc including include includes based as well only
company companies customer customers client clients service services solution solutions product products business industry industries market india indian pvt ltd
limited private contact us home page click here read more get quote info email phone mobile address www com http https day days year years time""".split())
MARKETING = set("quality best leading trusted premier reliable affordable competitive excellent expert experts experienced professional team satisfaction delivery".split())
CITY = set("ahmedabad gandhinagar vadodara surat rajkot mumbai pune bengaluru bangalore chennai coimbatore hyderabad delhi noida gurugram gurgaon kolkata gujarat karnataka maharashtra tamil nadu telangana haryana".split())


def words(s):
    return re.findall(r"[a-z][a-z0-9+/-]{1,}", s.lower())


def main():
    questions = sf.template_questions()
    form_vocab = set()
    for q in questions.values():
        form_vocab |= set(words(q["text"]))
        for o in q["options"]:
            form_vocab |= set(words(o))
    vendors = {}
    for f in sorted(FACTS.glob("*.json")):
        if f.stem.startswith("_"):
            continue
        vendors[f.stem] = json.loads(f.read_text(encoding="utf-8"))
    names = {s["id"]: s["name"] for s in json.loads((sf.DATA / "registry.json").read_text(encoding="utf-8"))["suppliers"]}

    # ---- 1. spec labels
    lab = defaultdict(lambda: {"vendors": set(), "labels": Counter(), "examples": {}, "form": Counter()})
    for sid, fx in vendors.items():
        for r in fx["rows"]:
            k = F.label_key(r["label"])
            if not k or len(k) < 3 or k.count(" ") > 6:
                continue
            e = lab[k]
            e["vendors"].add(sid)
            e["labels"][r["label"]] += 1
            e["examples"].setdefault(sid, r["value"][:90])
            lowerlabel = r["label"].lower()
            for rx, ids in F.SEL_ROW_RULES:
                if re.search(rx, lowerlabel.strip()):
                    for q in ids[:1]:
                        e["form"][q] += 1
                    break
            for rx, fn in F.ROW_RULES:
                if re.search(rx, lowerlabel):
                    try:
                        for qid, _ in fn(lowerlabel, r["value"]):
                            e["form"][qid] += 1
                    except Exception:  # noqa: BLE001
                        pass
                    break
    rows = []
    for k, e in lab.items():
        rows.append({"key": k, "label": e["labels"].most_common(1)[0][0], "vendors": len(e["vendors"]), "examples": list(e["examples"].values())[:4],
                     "form": [q for q, _ in e["form"].most_common(3)], "vendorIds": sorted(e["vendors"])})
    rows.sort(key=lambda r: (-r["vendors"], r["key"]))

    # ---- 2. capability phrases, from the pages that describe the vendor (not blogs)
    df = Counter()
    holders = defaultdict(set)
    for sid in vendors:
        seen = set()
        for p in sorted((SOURCES / sid).glob("*.txt")) if (SOURCES / sid).exists() else []:
            text = p.read_text(encoding="utf-8")
            if F.EDU_URL.search(F.source_url(text)):
                continue
            for line in text.split("\n")[3:]:
                if len(line) > 300:
                    continue
                ws = words(line)
                for n in (2, 3):
                    for i in range(len(ws) - n + 1):
                        g = ws[i:i + n]
                        if g[0] in STOP or g[-1] in STOP or any(w in MARKETING or w in CITY for w in g):
                            continue
                        if sum(1 for w in g if w in form_vocab) >= max(1, n - 1):
                            continue  # the form already has this vocabulary
                        seen.add(" ".join(g))
        for g in seen:
            df[g] += 1
            holders[g].add(sid)
    phrases = [(g, c) for g, c in df.items() if c >= 6]
    # drop a shorter phrase that is only a piece of a longer, equally common one
    longer = {g for g, c in phrases if g.count(" ") == 2}
    phrases = [(g, c) for g, c in phrases if g.count(" ") == 2 or not any(g in L and df[L] >= c * 0.8 for L in longer)]
    phrases.sort(key=lambda t: (-t[1], t[0]))

    agg = {"vendors": len(vendors), "labels": [r for r in rows if r["vendors"] >= 2][:600],
           "phrases": [{"phrase": g, "vendors": c, "vendorIds": sorted(holders[g])} for g, c in phrases[:300]]}
    (FACTS / "_aggregate.json").write_text(json.dumps(agg, ensure_ascii=False) + "\n", encoding="utf-8")

    L = ["# Form version 2 candidates", "", "Generated by `python3 -I packages/schema/tools/facts_report.py`. Do not edit by hand.", "",
         f"Computed from the websites of {len(vendors)} vendors. Nothing here was chosen by us: a label or phrase is listed because many vendors publish it.", "",
         "## 1. Spec labels vendors publish", "",
         "Each row is a `label | value` line on vendor sites. **In form** shows the form question that the extractor already fills from it; "
         "**NOT IN FORM** means we have no field for it. Labels are grouped by normalised wording, so near-duplicates (for example \"Min. Hole Size\" and \"Minimum hole diameter\") may appear separately.", "",
         "| Vendors | Label | Examples | In form |", "|---:|---|---|---|"]
    for r in rows:
        if r["vendors"] < 3:
            break
        ex = "; ".join(x.replace("|", "/") for x in r["examples"][:3])
        L.append(f"| {r['vendors']} | {r['label'].replace('|', '/')} | {ex[:140]} | {', '.join(r['form']) if r['form'] else '**NOT IN FORM**'} |")
    L += ["", "## 2. Capability phrases not in the form's vocabulary", "",
          "Phrases used on capability, service and product pages by at least 6 vendors. Read down the list for services, processes or materials the form has no tick-box for.", "",
          "| Vendors | Phrase | Some vendors |", "|---:|---|---|"]
    for g, c in phrases[:200]:
        some = ", ".join(names.get(v, v) for v in sorted(holders[g])[:4])
        L.append(f"| {c} | {g} | {some} |")
    (sf.ROOT / "docs" / "FORM_V2_CANDIDATES.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    notin = sum(1 for r in rows if r["vendors"] >= 3 and not r["form"])
    print(f"{len(vendors)} vendors; {sum(1 for r in rows if r['vendors'] >= 3)} labels on 3+ vendors ({notin} not in the form); {len(phrases)} phrases on 6+ vendors")


if __name__ == "__main__":
    main()
