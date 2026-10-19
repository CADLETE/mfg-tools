"""Shared reader for the Cadlete supplier capability form (xlsx).

Used by import_supplier_form.py (a returned form -> JSON) and build_suppliers.py (website-sourced answers are
validated against the same questions). The template in docs/ is the source of truth for question IDs, units
and tick-box labels; an answer that names a label the form does not have is an error, not a guess.
"""
import re
import warnings
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[3]
TEMPLATE = ROOT / "docs" / "CADLETE_PCB_Supplier_Capability_Form.xlsx"
DATA = ROOT / "data" / "suppliers"

QID = re.compile(r"^[A-Z]{2,4}-\d{2,3}$")
SECTION = re.compile(r"^[A-Z]\. ")
ALL_ABOVE = re.compile(r"^all of the above", re.I)
OTHER = re.compile(r"^other \(please specify\)", re.I)
# Sheets whose rows are "ID, question, unit, answer, ...". Sheets 9, 10, 11 have their own layouts.
QUESTION_SHEETS = ("1_Company_Profile", "2_Quote_Process", "3_NRE_Stencil", "4_PCB_Fabrication",
                   "5_PCB_Assembly", "6_Sourcing_BOM", "7_Firmware_Testing", "8_Testing_QA")
SELECT_UNIT = "select all that apply"


def load(path, data_only=True):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # openpyxl drops the Excel 365 checkbox extension; the values are kept
        return openpyxl.load_workbook(path, data_only=data_only)


def template_questions(path=TEMPLATE):
    """{qid: {sheet, section, text, unit, kind, options}} for every question in the form."""
    wb = load(path, data_only=False)
    out = {}
    for ws in wb:
        if ws.title in ("Start Here", "Lists", "11_Quote_Cases"):
            continue
        cur, sec = None, None
        for row in ws.iter_rows(min_row=5, values_only=True):
            a, b, c = row[0], row[1], row[2]
            if a and QID.match(str(a)) and not str(a).startswith("OTH"):
                unit = str(c).strip() if c and not str(c).startswith("=") else ""
                cur = {"sheet": ws.title, "section": sec, "text": str(b or "").strip(), "unit": unit,
                       "kind": "select" if unit.lower() == SELECT_UNIT else "value", "options": []}
                out[str(a)] = cur
            elif b and not a:
                label = str(b).strip()
                if SECTION.match(label):
                    sec, cur = label, None
                elif cur is not None and cur["kind"] == "select" and not ALL_ABOVE.match(label) and not OTHER.match(label):
                    cur["options"].append(label)
    return out


def _blank(v):
    return v is None or (isinstance(v, str) and not v.strip())


def _num(d):
    """A cell the supplier typed a plain number into, but which Excel formatted as a date (1900-01-0N)."""
    return openpyxl.utils.datetime.to_excel(d) if getattr(d, "year", 0) == 1900 else d.isoformat()


def read_answers(path, questions=None):
    """Read a returned form. -> (company_header, answers, detail, finished).

    `finished` is {sheet: bool}, the supplier's own "Finished this sheet?" answer. Unticked boxes only mean
    "no" on a finished sheet; on an unfinished one they mean "not answered".
    Ticked "All of the above" is expanded to every option when `questions` (template_questions()) is given.

    answers[qid] is what supplier-coverage.json expects: a list of ticked labels, or one scalar value.
    detail[qid] keeps notes, the "charge extra" ticks and any free text typed against "Other".
    """
    wb = load(path)
    answers, detail, finished = {}, {}, {}
    supplier = None
    for ws in wb:
        if supplier is None and ws.title in QUESTION_SHEETS:
            supplier = str(ws["B3"].value or "").strip() or None
        if ws.title in QUESTION_SHEETS:
            finished[ws.title] = str(ws["E3"].value or "").strip().lower() in ("yes", "true", "ja")
        if ws.title in QUESTION_SHEETS:
            cur = None
            for row in ws.iter_rows(min_row=5, values_only=True):
                r = tuple(row) + (None,) * 8
                a, b, c, d, e, g = r[0], r[1], r[2], r[3], r[4], r[6]  # ID, question, unit, answer, charge extra, notes
                if a and QID.match(str(a)):
                    cur = str(a)
                    if str(c or "").strip().lower() == SELECT_UNIT:
                        answers[cur] = []
                        detail[cur] = {"extraCharge": [], "other": None}
                    else:
                        if not _blank(d):
                            answers[cur] = d.strip() if isinstance(d, str) else _num(d) if hasattr(d, "isoformat") else d
                            if hasattr(d, "isoformat"):
                                detail.setdefault(cur, {})["note"] = "Cell is date-formatted in the form; read back as the number typed."
                        n = {}
                        if not _blank(g):
                            n["note"] = str(g).strip()
                        if e is True:
                            n["extraCharge"] = True
                        if n:
                            detail[cur] = n
                elif cur and not _blank(b) and not a:
                    label = str(b).strip()
                    if SECTION.match(label):
                        cur = None
                        continue
                    if cur not in answers or not isinstance(answers[cur], list):
                        continue
                    if d is True:
                        if ALL_ABOVE.match(label):
                            detail[cur]["allOfTheAbove"] = True
                        elif OTHER.match(label):
                            detail[cur]["other"] = str(g).strip() if not _blank(g) else "(ticked, not described)"
                        else:
                            answers[cur].append(label)
                            if e is True:
                                detail[cur]["extraCharge"].append(label)
        elif ws.title == "9_Lead_Times":
            for row in ws.iter_rows(min_row=5, values_only=True):
                a = row[0]
                if a and str(a).startswith("LT-"):
                    std, exp, sur, note = (list(row) + [None] * 7)[3:7]
                    v = {k: x for k, x in (("standard", std), ("express", exp), ("expressSurchargePct", sur)) if not _blank(x)}
                    if v:
                        answers[str(a)] = v
                        if not _blank(note):
                            detail[str(a)] = {"note": str(note).strip()}
        elif ws.title == "10_Rate_Card":
            for row in ws.iter_rows(min_row=5, values_only=True):
                a = row[0]
                if a and QID.match(str(a)):
                    price, cur_, basis, terms = (list(row) + [None] * 7)[3:7]
                    if not _blank(price):
                        answers[str(a)] = {k: x for k, x in (("price", price), ("currency", cur_), ("basis", basis), ("terms", terms)) if not _blank(x)}
    for qid, det in detail.items():
        if det.get("allOfTheAbove") and questions and qid in questions:
            answers[qid] = list(questions[qid]["options"])
    for qid in [q for q, a in answers.items() if a == []]:
        del answers[qid]  # nothing ticked: not an answer (the sheet may be unfinished)
        detail.pop(qid, None) if not (detail.get(qid) or {}).get("other") else None
    return supplier, answers, detail, finished


def validate(answers, questions):
    """Return a list of problems: unknown IDs, or tick-box labels the form does not have."""
    bad = []
    for qid, a in answers.items():
        q = questions.get(qid)
        if q is None:
            if not qid.startswith(("LT-", "ADD-", "OTH-")):
                bad.append(f"{qid}: not a question in the form")
            continue
        if q["kind"] == "select":
            if not isinstance(a, list):
                bad.append(f"{qid}: expects a list of ticked labels")
                continue
            for lab in a:
                if lab not in q["options"]:
                    bad.append(f"{qid}: '{lab}' is not a tick-box of '{q['text']}' (options: {q['options']})")
    return bad
