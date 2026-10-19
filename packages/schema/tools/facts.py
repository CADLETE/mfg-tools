"""Harvests EVERYTHING a vendor's pages say about what it can do, whether or not the supplier form asks about it.

harvest(pages)  -> {"rows": [...], "statements": [...], "equipment": [...]} with a verbatim line and its source page for each
row_answers()   -> answers for form questions read from spec-table rows ("Max board size | 600 x 1200 mm"), more precise than sentence rules

Why: the form only has the questions we thought of. Vendors publish many more specs (and name equipment, standards, processes) that we
do not know to ask about. Nothing is thrown away: facts that no form answer quotes are shown per vendor as "not in our form", and
facts_report.py counts them across all vendors to propose the questions form version 2 should add.
"""
import re
import unicodedata

EDU_URL = re.compile(r"/(blogs?|news|articles?|posts?|insights?|guides?|learn|knowledge[-a-z]*|resources?|press|media|events?|tags?|categor(?:y|ies)|webinars?|case-stud(?:y|ies)|careers?|jobs?)(/|-|$)|/(what-is|how-to|why-|differences?|vs-|best-|top-\d|types-of|guide-to)", re.I)
HEADER_CELL = re.compile(r"^(sr\.? ?no\.?|s\.? ?no\.?|sl\.? ?no\.?|no\.?|item|items|feature|features|parameter|parameters|specification|specifications|description|capability|capabilities|particulars?|details?|process|technology|sno|#)$", re.I)
NAV = re.compile(r"\b(home|contact us|about us|login|log in|sign in|privacy|copyright|all rights reserved|read more|learn more|click here|get a quote|request a quote|enquir|subscribe|follow us|cookie)\b", re.I)
UNIT = re.compile(r"\d\s*(?:mm|mil|mils|µm|um|micron|microns|oz|ounce|layers?|layer|°\s?c|℃|%|pcs|pieces|sq\.? ?m|sqm|sqft|inch|inches|kg|kw|w|hz|ghz|mhz|v|a|ohm|ω|ppm|µin|hrs|hours|days|nos|lines?|machines?|zones?|cph|mm2|mil)\b|\d\s*(?:x|×)\s*\d", re.I)
EQUIP = re.compile(r"\b(yamaha|juki|fuji|panasonic|samsung|hanwha|siemens|assembleon|universal instruments|mydata|mycronic|essemtec|europlacer|ersa|heller|btu|vitronics|rehm|speedline|dek|mpm|gkg|koh young|saki|omron|viscom|nordson|dage|yxlon|orbotech|schmoll|posalux|excellon|hitachi|via mechanics|dynamic|atotech|chemcut|cmc|sunkist|taiyo|tamura|isola|shengyi|panasonic megtron|rogers|taconic|arlon|nelco|ventec|itech|nanya|kingboard|park electrochemical|cvt|burkle|bürkle|ipc|ul\b|iso ?\d{4,5}|iatf|as ?9100|nadcap|rohs|reach)\b", re.I)
PHONE = re.compile(r"\+?\d[\d\s-]{8,}\d|@|https?://")
AD = re.compile(r"\b(best|leading|trusted|premier|world[- ]class|affordable|cheap|lowest price|customer satisfaction|one[- ]stop|committed to|dedicated to|years of experience)\b", re.I)


def norm(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", s)).strip().lower()


def label_key(label):
    s = re.sub(r"\([^)]*\)", " ", label.lower())
    s = re.sub(r"[^a-z/ ]+", " ", s.replace("&", " and "))
    return re.sub(r"\s+", " ", s).strip()


def source_url(text):
    m = re.match(r"SOURCE: (\S+)", text)
    return m.group(1) if m else ""


def harvest(pages, cap_rows=500, cap_stmt=300):
    rows, stmts, equip, seen = [], [], [], set()
    for key, text in pages.items():
        url = source_url(text)
        if EDU_URL.search(url):
            continue
        for line in text.split("\n")[3:]:
            line = line.strip()
            if not line or line in seen or len(line) > 400:
                continue
            if line.startswith("ROW:"):
                cells = [c.strip() for c in line[4:].split("|")]
                cells = [c for c in cells if c and c != "-"]
                if len(cells) >= 2 and not HEADER_CELL.match(cells[0]) and re.search(r"[A-Za-z]", cells[0]) and len(cells[0]) <= 80 and not NAV.search(cells[0]):
                    val = " | ".join(cells[1:])
                    if not PHONE.search(val) and len(rows) < cap_rows:
                        seen.add(line)
                        rows.append({"label": cells[0], "value": val[:300], "src": key, "line": line})
                continue
            m = re.match(r"^([A-Za-z][A-Za-z0-9 /&().,'’-]{2,50}?)\s*[:–—-]\s+(.{1,200})$", line)
            if m and not NAV.search(m.group(1)) and (UNIT.search(m.group(2)) or re.search(r"\b(yes|no|available|supported|not supported|up to|upto)\b", m.group(2), re.I)) and not PHONE.search(line) and len(rows) < cap_rows:
                seen.add(line)
                rows.append({"label": m.group(1).strip(), "value": m.group(2).strip()[:300], "src": key, "line": line})
                continue
            if PHONE.search(line) or NAV.search(line) or AD.search(line):
                continue
            if EQUIP.search(line) and 12 <= len(line) <= 260 and len(equip) < 200:
                seen.add(line)
                equip.append({"text": line, "src": key})
            elif UNIT.search(line) and 15 <= len(line) <= 240 and len(stmts) < cap_stmt:
                seen.add(line)
                stmts.append({"text": line, "src": key})
    return {"rows": rows, "statements": stmts, "equipment": equip}


# ---------------------------------------------------------------------------------------------------------------- numbers
NUM = r"(\d+(?:\.\d+)?)"
TO_MM = {"mm": 1.0, "mil": 0.0254, "mils": 0.0254, "µm": 0.001, "um": 0.001, "micron": 0.001, "microns": 0.001, "inch": 25.4, "inches": 25.4, "in": 25.4, '"': 25.4, "cm": 10.0}


def mm_values(s):
    """All lengths in a string, in mm."""
    out = []
    for m in re.finditer(NUM + r"\s*(mm|mils?|µm|um|microns?|inch(?:es)?|in\b|\"|cm)", s, re.I):
        u = m.group(2).lower()
        u = u if u in TO_MM else u.rstrip("s")
        out.append(float(m.group(1)) * TO_MM.get(u, 1.0))
    return out


def sizes(s):
    """'600 x 1200 mm', '250*500mm' -> (a, b) in mm."""
    m = re.search(NUM + r"\s*(?:mm)?\s*[x×*]\s*" + NUM + r"\s*(mm|cm|inch(?:es)?|in\b|\")?", s, re.I)
    if not m:
        return None
    unit = (m.group(3) or "mm").lower()
    f = TO_MM.get(unit, 1.0)
    return float(m.group(1)) * f, float(m.group(2)) * f


def rng(s):
    m = re.search(NUM + r"\s*(?:mm|oz|layers?)?\s*(?:-|–|—|to)\s*" + NUM, s, re.I)
    return (float(m.group(1)), float(m.group(2))) if m else None


def first_num(s):
    m = re.search(NUM, s)
    return float(m.group(1)) if m else None


def r3(x):
    return round(x, 3)


def fmt_size(a, b):
    return f"{a:g} x {b:g}"


# (label regex, handler) -> list of (qid, value). Handlers get the label (lowercase) and the value cell text.
def _board_size(label, val):
    sz = sizes(val)
    if not sz:
        return []
    a, b = sz
    if re.search(r"min", label):
        return [("FAB-008", r3(min(a, b)))]
    multi = re.search(r"multi|\b4\b|layer|6", label)
    onetwo = re.search(r"single|double|1[- ]?(?:to|-)?\s?2|two|one", label)
    if multi and not onetwo:
        return [("FAB-011", r3(max(a, b))), ("FAB-012", r3(min(a, b)))]
    return [("FAB-009", r3(max(a, b))), ("FAB-010", r3(min(a, b)))]


def _thickness(label, val):
    out = []
    r = rng(val)
    mmv = mm_values(val)
    if re.search(r"toleran", label):
        return []
    if r and re.search(r"mm|\d", val):
        out += [("FAB-015", r[0]), ("FAB-016", r[1])]
    elif mmv:
        out += [("FAB-015", r3(min(mmv))), ("FAB-016", r3(max(mmv)))] if len(mmv) > 1 else []
    return out


def _tracespace(label, val):
    m = re.search(NUM + r"\s*(?:/|x|×|-)\s*" + NUM + r"\s*(mils?|mm|µm|um)?", val, re.I)
    if not m:
        return []
    a, b, u = float(m.group(1)), float(m.group(2)), (m.group(3) or ("mil" if max(float(m.group(1)), float(m.group(2))) > 2 else "mm")).lower().rstrip("s")
    f = TO_MM.get(u, 0.0254)
    if re.search(r"inner", label):
        return [("FAB-028", r3(a * f)), ("FAB-029", r3(b * f))]
    return [("FAB-026", r3(a * f)), ("FAB-027", r3(b * f))]


def _layers(label, val):
    r = rng(val)
    if r and r[1] <= 64:
        return [("FAB-001", int(r[0])), ("FAB-002", int(r[1]))]
    m = re.search(r"(?:up ?to|max\w*)\s*(\d{1,2})", val, re.I) or re.search(r"^(\d{1,2})\s*(?:layers?)?$", val.strip(), re.I)
    return [("FAB-002", int(m.group(1)))] if m and int(m.group(1)) <= 64 else []


def _single_mm(qid):
    def f(label, val):
        v = mm_values(val)
        return [(qid, r3(min(v)))] if v else []
    return f


def _single_mm_max(qid):
    def f(label, val):
        v = mm_values(val)
        return [(qid, r3(max(v)))] if v else []
    return f


def _drill(label, val):
    v = mm_values(val)
    r = rng(val)
    if re.search(r"min", label) and v:
        return [("FAB-034", r3(min(v)))]
    if re.search(r"max", label) and v:
        return [("FAB-035", r3(max(v)))]
    if r and v:
        return [("FAB-034", r3(min(v))), ("FAB-035", r3(max(v)))]
    return [("FAB-034", r3(min(v)))] if v else []


def _pct(qid):
    def f(label, val):
        m = re.search(NUM + r"\s*%", val)
        return [(qid, float(m.group(1)))] if m else []
    return f


def _int(qid, lo=1, hi=100000):
    def f(label, val):
        m = re.search(r"(\d[\d,]*)", val)
        if not m:
            return []
        v = int(m.group(1).replace(",", ""))
        return [(qid, v)] if lo <= v <= hi else []
    return f


def _text(qid):
    def f(label, val):
        return [(qid, val[:120])]
    return f


def _pkg(label, val):
    m = re.findall(r"\b(01005|0201|0402|0603|0805)\b", val)
    order = ["01005", "0201", "0402", "0603", "0805"]
    return [("ASM-015", min(m, key=order.index))] if m else []


def _asm_size(label, val):
    sz = sizes(val)
    if not sz:
        return []
    a, b = sz
    if re.search(r"panel", label):
        return [("ASM-009" if re.search(r"min", label) else "ASM-010", fmt_size(*sorted((a, b), reverse=True)))]
    return [("ASM-007" if re.search(r"min", label) else "ASM-008", fmt_size(*sorted((a, b), reverse=True)))]


ROW_RULES = [
    (r"(max\w*|largest).*(board|pcb|panel|work ?size|size)|board size|pcb size|panel size|dimension", lambda l, v: [] if re.search(r"assembl|smt|pcba", l) else _board_size(l, v)),
    (r"(min\w*|max\w*)?.*(board|pcb|panel).*(size)|(assembl|smt|pcba).*(board|pcb|size)", _asm_size),
    (r"(board|pcb|finished)?\s*thickness(?!.*toleran)", _thickness),
    (r"thickness\s*toleran.*(<|below|under|less)|toleran.*thickness.*(<|below|under)", _single_mm("FAB-019")),
    (r"thickness\s*toleran|toleran.*thickness", _pct("FAB-018")),
    (r"(min\w*)?.*(trace|track|line).*(width|space|spacing)|line width|track and gap|trace/space|line/space", _tracespace),
    (r"(number of )?layers?|layer count|layer capab", _layers),
    (r"(min\w*|max\w*)?.*(drill|hole size|hole diameter)", lambda l, v: [] if re.search(r"toleran|position|spacing|plating|copper", l) else _drill(l, v)),
    (r"annular", lambda l, v: [] if re.search(r"inner|npth", l) else _single_mm("FAB-037")(l, v)),
    (r"(solder ?mask|resist).*(bridge|dam)|mask.*(bridge|dam)", _single_mm("FAB-059")),
    (r"(silk|legend|character).*(width|line)", _single_mm("FAB-065")),
    (r"(silk|legend|character).*(height|size)", _single_mm("FAB-066")),
    (r"impedance.*toleran|toleran.*impedance", _pct("FAB-067")),
    (r"aspect ratio", lambda l, v: [("FAB-039", first_num(re.sub(r":\s*1\b", "", v)))] if first_num(v) else []),
    (r"hole.*toleran.*(pth|plated)|pth.*toleran", _single_mm("FAB-040")),
    (r"hole.*toleran.*(npth|non)|npth.*toleran", _single_mm("FAB-042")),
    (r"(warp|bow|twist)", _pct("FAB-014")),
    (r"(min\w*|smallest).*(package|component|chip|passive)|smallest (package|component)", _pkg),
    (r"(fine ?pitch|ic pitch|lead pitch)", _single_mm("ASM-017")),
    (r"bga.*(pitch|spacing)", _single_mm("ASM-018")),
    (r"reflow.*zone|zone.*reflow", _int("ASM-028", 2, 30)),
    (r"(smt|pick).*(line|machine)s?\b.*(number|no|count)?|number of (smt )?lines", _int("ASM-027", 1, 100)),
    (r"placement accuracy|placement precision", lambda l, v: [("ASM-022", v[:60])]),
    (r"(min\w*|moq).*(order|qty|quantity).*(assembl|pcba)|assembl.*(moq|min\w* order)", _int("ASM-033", 1, 100000)),
    (r"(min\w*|moq).*(order|qty|quantity)|\bmoq\b", _int("FAB-091", 1, 100000)),
    (r"(max\w*).*(order|qty|quantity)", _int("FAB-092", 1, 10000000)),
    (r"(max\w*).*(component).*(height)", _single_mm_max("ASM-019")),
    (r"copper.*(outer|finish|weight|thickness)|outer.*copper", lambda l, v: []),
]


def row_answers(rows, questions):
    """Answers for numeric/text form questions from spec rows. -> {qid: (value, evidence)}. The first matching rule and row win per question."""
    got = {}
    for r in rows:
        label, val = r["label"].lower(), r["value"]
        for rx, fn in ROW_RULES:
            if re.search(rx, label):
                try:
                    res = fn(label, val)
                except Exception:  # noqa: BLE001
                    res = []
                if res:
                    for qid, v in res:
                        q = questions.get(qid)
                        if q and q["kind"] == "value" and qid not in got and v is not None:
                            got[qid] = (v, {"src": r["src"], "quote": r["line"][:400]})
                    break
    return got


# Spec rows whose VALUE is a list of options. (label regex, form questions whose tick-box rules are applied to the value text)
SEL_ROW_RULES = [
    (r"surface (finish|treatment|coating|plating)|^finish(es)?$|^plating$", ["FAB-055"]),
    (r"(base |raw |core )?material|laminate|substrate|board type|pcb type|type of (pcb|board)|^grade$|^type$", ["FAB-004", "FAB-005", "FAB-006"]),
    (r"(solder ?mask|mask|resist|pcb|board)?\s*colou?rs?$|^colou?rs?$", ["FAB-058"]),
    (r"(silk|legend|component|character).*colou?r", ["FAB-064"]),
    (r"depanel|panel(?:l?)i[sz]ation|routing|v[- ]?(cut|score|groove)|outline", ["FAB-082"]),
    (r"\bvias?\b|hole fill|plugging|plugged|blind|buried|hdi", ["FAB-049", "FAB-050"]),
    (r"certif|approval|standards?|compliance|accreditation|quality system", ["CO-021", "FAB-096"]),
    (r"assembly (type|service|process|technology)|mounting|^technology$|smt|assembly", ["ASM-002", "ASM-016"]),
    (r"inspection|testing|^tests?$|quality (check|control)", ["QA-002", "QA-001", "FAB-090"]),
    (r"stencil", ["NRE-012"]),
    (r"component (supply|sourcing|procurement)|sourcing|turn[- ]?key", ["SRC-001", "SRC-007"]),
    (r"special (process|feature|capabilit)|features?$|capabilit|process(es)?$", ["FAB-024", "FAB-049", "FAB-050", "ASM-032"]),
]


def row_selects(rows, sel_rules, questions):
    """Tick-boxes read from spec rows. sel_rules = extract_capabilities.SEL. -> {qid: {label: evidence}}"""
    out = {}
    for r in rows:
        low = r["label"].lower().strip()
        qids = []
        for rx, ids in SEL_ROW_RULES:
            if re.search(rx, low):
                qids = ids
                break
        if not qids:
            continue
        val = r["value"]
        for qid, label, rx, also in sel_rules:
            if qid in qids and rx.search(val) and (also is None or also.search(val)) and label in questions.get(qid, {}).get("options", []):
                out.setdefault(qid, {}).setdefault(label, {"src": r["src"], "quote": r["line"][:400]})
    return out
