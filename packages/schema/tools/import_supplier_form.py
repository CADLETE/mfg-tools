#!/usr/bin/env python3
"""Imports a supplier's RETURNED capability form (xlsx) into data/suppliers/forms/<id>.json.

Run from the repo root:
  python3 -I packages/schema/tools/import_supplier_form.py <returned-form.xlsx> <supplier-id> [--name "Lion Circuits"]

Reads the yellow answer cells of sheets 1 to 10 (sheet 11, the quote cases, is not imported yet). The result has
the same shape as the website-sourced suppliers written by build_suppliers.py, so the rest of the system treats
them alike; `basis: "supplier-form"` marks answers the supplier gave us themselves.
Needs openpyxl.
"""
import argparse
import datetime
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import supplier_form as sf  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("xlsx")
    ap.add_argument("supplier_id")
    ap.add_argument("--name")
    ap.add_argument("--received", default=datetime.date.today().isoformat())
    args = ap.parse_args()

    questions = sf.template_questions()
    header, answers, detail, finished = sf.read_answers(args.xlsx, questions)
    problems = sf.validate(answers, questions)
    if problems:
        print("The returned form does not match the template:", *problems, sep="\n  ")
        return 1

    raw = Path(args.xlsx).read_bytes()
    out = {
        "supplier": {
            "id": args.supplier_id,
            "name": args.name or header or args.supplier_id,
            "basis": "supplier-form",
            "received": args.received,
            "sourceFile": Path(args.xlsx).name.strip(),
            "sourceSha256": hashlib.sha256(raw).hexdigest(),
            "sheetsFinished": finished,
            "note": "Supplier-given answers. A sheet not marked Finished means unticked boxes are unanswered, not 'no'.",
        },
        "answers": answers,
        "detail": detail,
    }
    (sf.DATA / "forms").mkdir(parents=True, exist_ok=True)
    dest = sf.DATA / "forms" / f"{args.supplier_id}.json"
    dest.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    by_sheet = {}
    for qid in answers:
        s = questions.get(qid, {}).get("sheet", "9/10")
        by_sheet[s] = by_sheet.get(s, 0) + 1
    print(f"{len(answers)} answered questions -> {dest.relative_to(sf.ROOT)}")
    for s, n in sorted(by_sheet.items()):
        print(f"  {s}: {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
