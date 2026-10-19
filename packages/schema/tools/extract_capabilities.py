#!/usr/bin/env python3
"""First-pass extraction of capabilities from saved supplier pages, in the language of the supplier form.

Run from the repo root:  python3 -I packages/schema/tools/extract_capabilities.py [supplier-id ...]

For every supplier in the registry that has saved pages (data/suppliers/sources/<id>/*.txt) and no hand-written mapping,
this reads the text with a table of keyword and number rules and writes data/suppliers/mappings-auto/<id>.json in the
same format build_suppliers.py reads. Every answer carries a verbatim quote from the page, and build_suppliers.py
re-checks each quote, so an extracted answer can never cite words the page did not say.

What this is and is not: a rule-based reader, not a judge. It finds what a page *mentions* ("aluminium PCB", "up to 12
layers", "ENIG"). A mention in marketing copy is not a guarantee, and a rule can misread a sentence. Every answer is
therefore `basis: "extracted"` (lower trust than a reviewed `stated` / `derived` mapping) and is shown separately in the
reports. To promote a supplier, review its auto file, copy it to data/suppliers/mappings/<id>.json and fix it by hand;
a hand-written mapping always replaces the auto one.
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import facts as F  # noqa: E402
import supplier_form as sf  # noqa: E402

SOURCES = sf.DATA / "sources"
AUTO = sf.DATA / "mappings-auto"
FACTS = sf.DATA / "facts"
VERSION = "1"
I = re.I

# ---- tick-box rules: (question id, form label, regex, optional regex the same sentence must also match)
SEL = []


def sel(qid, label, rx, also=None):
    SEL.append((qid, label, re.compile(rx, I), re.compile(also, I) if also else None))


for lab, rx in [
    ("Aluminium metal core PCB (MCPCB)", r"alumini?um[- ]?(?:core|based|backed|clad|base|pcb|substrate)|\bmcpcb\b|metal[- ]?(?:core|clad|backed|based)"),
    ("Copper core PCB", r"copper[- ]core|copper[- ]based pcb|copper base pcb"),
    ("Rogers / PTFE high-frequency laminates", r"\brogers\b|\bptfe\b|teflon|high[- ]frequency (?:pcb|laminate|material)|rf[ /-]+microwave"),
    ("Polyimide flex PCB", r"\bflex(?:ible)?\b[- ](?:pcb|circuit|board)|\bfpcs?\b|polyimide"),
    ("Rigid-flex PCB", r"rigid[- ]?flex"),
    ("Ceramic PCB", r"ceramic (?:pcb|substrate|board)"),
]:
    sel("FAB-005", lab, rx)
for lab, rx in [
    ("FR4 high Tg (170 C or above)", r"high[- ]?tg|\btg ?(?:1[789]\d|2\d\d)\b"),
    ("FR4 mid Tg (150 to 170 C)", r"\btg ?(?:15\d|16\d)\b|mid[- ]tg"),
    ("FR4 standard Tg (130 to 140 C)", r"\btg ?1[34]0\b"),
    ("Halogen-free FR4", r"halogen[- ]free"),
]:
    sel("FAB-004", lab, rx)
for lab, rx in [
    ("HASL / lead-free", r"lead[- ]?free hasl|hasl[ (\-/]*(?:lf|lead[- ]?free|pb[- ]?free)|\blf[- ]?hasl|lead[- ]?free (?:hot air|solder level)"),
    ("HASL / leaded", r"leaded hasl|hasl[ (\-/]*(?:with )?lead\b(?![- ]?free)|tin[- ]lead hasl|hasl[ (\-/]*snpb"),
    ("ENIG (immersion gold)", r"\benig\b|immersion gold|electroless nickel"),
    ("ENEPIG", r"enepig"),
    ("OSP", r"\bosp\b|organic solderability"),
    ("Immersion silver", r"immersion silver|\bimm\.? ?ag\b|immersion[- ]ag\b"),
    ("Immersion tin", r"immersion tin|\bimm\.? ?sn\b"),
    ("Hard gold (edge connectors)", r"hard gold|electrolytic gold|gold ?fingers?"),
]:
    sel("FAB-055", lab, rx)
for lab, rx in [
    ("Controlled impedance", r"impedance"), ("Gold fingers", r"gold ?fingers?"), ("Gold finger bevelling", r"bevel"),
    ("Castellated holes (plated half-holes)", r"castellat|plated half[- ]?holes?"), ("Plated edges", r"edge plating|side plating|plated edges"),
    ("Countersink / counterbore", r"counter ?sink|counter ?bore"), ("Blind slots / controlled-depth routing", r"blind slot|depth rout|controlled[- ]depth"),
    ("Press-fit holes", r"press[- ]?fit"), ("Carbon ink / carbon contacts", r"carbon (?:ink|contact|print)"),
    ("Embedded copper coin / heat slug", r"copper coin|heat slug"), ("Heavy copper (3 oz and above) boards", r"heavy copper|thick copper"),
]:
    sel("FAB-024", lab, rx)
for lab, rx in [
    ("Via-in-pad", r"via[- ]in[- ]pad|\bvippo?\b"), ("Resin-filled and capped vias (VIPPO)", r"resin[- ]fill|epoxy[- ]fill|filled and capped"),
    ("Copper-filled vias", r"copper[- ]fill"), ("Plugged vias (mask or epoxy plug)", r"via[- ]plug|plugged via|via plugging"),
    ("Tented vias (covered by solder mask)", r"tent(?:ed|ing)? via|via tent"),
]:
    sel("FAB-049", lab, rx)
for lab, rx in [
    ("Blind vias", r"blind (?:and |& |/ ?)?(?:buried )?vias?|blind/buried"), ("Buried vias", r"buried vias?|blind (?:and|&|/) ?buried"),
    ("Laser microvias", r"micro ?vias?|laser (?:drill|via)|\bhdi\b"), ("Back-drilling", r"back[- ]?drill"),
]:
    sel("FAB-050", lab, rx)
for lab, rx in [
    ("V-score (V-cut) offered", r"\bv[- ]?(?:cut|score|scoring|groove)"), ("Tab-route with mouse bites offered", r"tab[- ]rout|mouse[- ]?bite|stamp hole"),
    ("Break-away rails offered", r"break[- ]?away|edge rails?"),
]:
    sel("FAB-082", lab, rx)
for lab, rx in [
    ("100% electrical test (flying probe or fixture)", r"100 ?% ?(?:electrical|e-?test|tested)|flying probe|e-?test|electrical test|bed of nails"),
    ("Microsection report on request", r"micro-?section|cross[- ]section"), ("Ionic contamination (cleanliness) testing", r"ionic contamination|cleanliness test"),
    ("Solderability testing", r"solderability test"), ("UL 94V-0 flame rating", r"94 ?v-?0"),
]:
    sel("FAB-090", lab, rx)
for lab, rx in [
    ("Flying probe electrical test", r"flying probe"), ("Fixture / bed-of-nails electrical test", r"bed[- ]of[- ]nails|test fixture"),
    ("Impedance test (TDR)", r"\btdr\b"), ("Microsection analysis", r"micro-?section"), ("Ionic contamination test", r"ionic contamination"),
    ("Bow and twist measurement", r"bow (?:and|&) twist"),
]:
    sel("QA-001", lab, rx)
for lab, rx in [
    ("ISO 9001", r"iso[ -]?9001"), ("IATF 16949 (automotive)", r"iatf"), ("ISO 13485 (medical)", r"13485"), ("AS9100 (aerospace)", r"as ?9100"),
    ("UL certified PCB (UL file number in Notes)", r"\bul (?:certif|listed|approved|file|recogni)|ul ?94|\bul\b certified"), ("ISO 14001 (environment)", r"14001"),
    ("ISO / IEC 27001 (information security)", r"27001"), ("RoHS compliant process", r"rohs"), ("REACH compliant", r"\breach\b"),
    ("IPC trained / certified inspectors (CIS/CIT) on staff", r"ipc[- ]?(?:trained|certified|cis\b|cit\b)"),
]:
    sel("CO-021", lab, rx)
for lab, rx, also in [
    ("IPC-6012 Class 2", r"ipc[- ]?6012", r"class ?(?:2|ii)\b"), ("IPC-6012 Class 3", r"ipc[- ]?6012", r"class ?(?:3|iii)\b"),
    ("IPC-A-600 Class 2", r"ipc[- ]?a?[- ]?600", r"class ?(?:2|ii)\b"), ("IPC-A-600 Class 3", r"ipc[- ]?a?[- ]?600", r"class ?(?:3|iii)\b"),
    ("IATF 16949", r"iatf", None), ("ISO 13485", r"13485", None),
]:
    sel("FAB-096", lab, rx, also)
for lab, rx, also in [
    ("green", r"\bgreen\b", None), ("blue", r"\bblue\b", None), ("red", r"\bred\b", None), ("black", r"\bblack\b", None), ("white", r"\bwhite\b", None),
    ("yellow", r"\byellow\b", None), ("purple", r"\bpurple\b", None), ("matte black", r"matt?e? black", None), ("matte green", r"matt?e? green", None),
]:
    sel("FAB-058", lab, rx, r"solder ?mask|soldermask|solder resist|mask colou?r")
for lab, rx, also in [
    ("SMT single-sided", r"\bsmt\b|surface[- ]mount", None), ("SMT double-sided", r"double[- ]sided", r"\bsmt\b|assembly|placement|surface[- ]mount"),
    ("Through-hole (THT) assembly", r"through[- ]?hole|\btht\b", r"assembl|solder|mount|insert"), ("Mixed SMT + THT", r"mixed (?:technology|assembly)|\bsmt (?:and|\+|&) (?:tht|through)", None),
    ("Wave soldering", r"wave[- ]solder", None), ("Selective soldering", r"selective solder", None),
    ("Hand soldering / manual wire soldering", r"hand[- ]solder|manual (?:assembly|solder)", None), ("BGA assembly", r"\bbga\b", r"assembl|mount|placement|x-?ray|rework"),
    ("Flex PCB assembly", r"flex(?:ible)? (?:pcb |circuit )?assembly", None),
]:
    sel("ASM-002", lab, rx, also)
for lab, rx, also in [
    ("01005 package supported", r"\b01005\b", None), ("0201 package supported", r"\b0201\b", None), ("QFN / DFN", r"\bqfn\b|\bdfn\b", None), ("LGA", r"\blga\b", None),
    ("QFP / TQFP / LQFP", r"\b[tl]?qfp\b", None), ("PoP (package on package) / CSP / WLCSP", r"\bpop\b|package[- ]on[- ]package|\bw?l?csp\b", None),
    ("Odd-form components (large connectors / relays / transformers)", r"odd[- ]?form", None),
]:
    sel("ASM-016", lab, rx, also)
for lab, rx in [("Tape and reel handling", r"\breels?\b|tape (?:and|&) reel"), ("Cut tape handling", r"cut[- ]tape"), ("Tray / tube / loose part handling", r"\btrays?\b|\btubes?\b|loose part")]:
    sel("ASM-025", lab, rx, r"component|part|supply|smt|assembl")
for lab, rx, also in [
    ("Lead-free process (SAC305 or similar)", r"lead[- ]?free|pb[- ]?free|sac ?305", r"solder|assembl|reflow|smt"), ("Leaded process (Sn63/Pb37)", r"\bleaded\b|sn ?63|tin[- ]lead", r"solder|assembl|reflow|smt"),
    ("Nitrogen reflow available", r"nitrogen", r"reflow"), ("Vapour-phase reflow", r"vapou?r[- ]phase", None),
]:
    sel("ASM-029", lab, rx, also)
for lab, rx in [("MSD handling and baking oven", r"baking|\bmsd\b|moisture[- ]sensitive"), ("ESD-controlled production area", r"\besd\b"), ("Board cleaning (ultrasonic / aqueous)", r"ultrasonic clean|aqueous clean|board clean")]:
    sel("ASM-031", lab, rx)
for lab, rx in [
    ("Conformal coating", r"conformal"), ("Underfill", r"underfill"), ("Potting / encapsulation", r"potting|encapsulat"), ("Glue / adhesive dispensing", r"glue|adhesive dispens"),
    ("MCU programming / firmware flashing", r"firmware (?:flash|load|program)|programming|flashing"), ("BGA rework and reballing", r"reball|bga rework"),
    ("Serial number / label marking", r"serial number|barcode|label"), ("Box build / enclosure and cable harness integration", r"box build|cable harness|wire harness|enclosure"),
]:
    sel("ASM-032", lab, rx)
for lab, rx in [("Depanelling after assembly (routing / V-cut / laser)", r"depanel"), ("Cable and wire harness assembly", r"cable (?:and|&) wire harness|wire harness|cable assembl"),
                ("ESD packaging", r"esd (?:bag|packag|pack)|anti[- ]static (?:bag|packag)"), ("Custom / branded packaging", r"custom(?:ised|ized)? packag|branded packag")]:
    sel("ASM-035", lab, rx)
for lab, rx in [
    ("Laser-cut stainless steel stencil", r"laser[- ]cut"), ("Framed stencil", r"\bframed\b|framework"), ("Frameless stencil", r"frameless|non[- ]?frame"),
    ("Step (stepped) stencil", r"step stencil"), ("Nano-coated stencil", r"nano[- ]coat"), ("Electropolished stencil", r"electro[- ]?polish"),
]:
    sel("NRE-012", lab, rx, r"stencil")
for lab, rx in [
    ("Turnkey (you buy all components)", r"turn[- ]?key"), ("Partial turnkey (you buy some / customer supplies some)", r"partial turn[- ]?key|combo"),
    ("Consigned / kitted (customer supplies all parts)", r"consign|kitted|free[- ]issue"), ("Customer-supplied parts accepted", r"customer[- ]supplied|client[- ]supplied|supplied by (?:the )?customer"),
    ("Parts from our own in-stock library", r"parts? library|in[- ]stock"), ("Global distributor sourcing", r"global (?:sourcing|distributor)"),
]:
    sel("SRC-001", lab, rx)
for lab, rx in [
    ("Buys only from authorised distributors or manufacturers", r"authori[sz]ed (?:distributor|dealer|channel)"), ("Digi-Key", r"digi-?key"), ("Mouser", r"mouser"),
    ("Arrow / Avnet", r"\barrow\b|avnet"), ("LCSC", r"lcsc"), ("Element14 / Farnell / RS", r"element ?14|farnell|\brs components"),
]:
    sel("SRC-007", lab, rx)
for lab, rx in [
    ("Solder paste inspection (SPI)", r"\bspi\b|solder paste inspection"), ("Automated optical inspection (AOI)", r"\baoi\b|automated? optical"),
    ("2D X-ray inspection", r"x-?ray"), ("In-circuit test (ICT)", r"\bict\b|in-?circuit test"), ("Functional test (FCT)", r"functional test"),
    ("Boundary scan / JTAG test", r"boundary scan|\bjtag\b"), ("Burn-in / thermal cycling", r"burn[- ]?in|thermal cycl"), ("High-pot / safety test", r"hi-?pot|high[- ]pot"),
    ("Manual visual inspection under magnification", r"visual inspection"),
]:
    sel("QA-002", lab, rx)
for lab, rx in [
    ("First article inspection (FAI) report", r"first article|\bfai\b"), ("Serial number traceability for every board", r"traceab"), ("Statistical process control used", r"\bspc\b|statistical process"),
    ("8D / corrective action report on every defect", r"\b8d\b"), ("Test report supplied with shipment", r"test report|inspection report|certificate of conformance"),
    ("MSL moisture-barrier packaging with humidity card", r"moisture barrier|\bmsl\b"),
]:
    sel("QA-003", lab, rx)

MM_PER_MIL = 0.0254
THICK = {"0.4": "0.4 mm", "0.6": "0.6 mm", "0.8": "0.8 mm", "1.0": "1.0 mm", "1": "1.0 mm", "1.2": "1.2 mm", "1.6": "1.6 mm", "2.0": "2.0 mm", "2": "2.0 mm", "2.4": "2.4 mm", "3.2": "3.2 mm"}
OUTER_OZ = [(0.5, "0.5 oz"), (1, "1 oz"), (2, "2 oz"), (2.5, "2.5 oz"), (3, "3 oz"), (3.5, "3.5 oz"), (4, "4 oz"), (4.5, "4.5 oz"), (8, "8 oz")]
INNER_OZ = [(0.5, "0.5 oz"), (1, "1 oz"), (2, "2 oz")]


def norm(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", s)).strip().lower()


def chunks(page_text):
    """Sentences / table rows with their exact text (so a quote is a verbatim slice of the page)."""
    for line in page_text.split("\n")[3:]:
        if not line.strip():
            continue
        if line.startswith("ROW:"):
            yield line
        else:
            for sent in re.split(r"(?<=[.!?])\s+", line):  # splits after '.', not inside '0.5 oz'
                if sent.strip():
                    yield sent


def window(chunk, m, pad=70):
    a, b = max(0, m.start() - pad), min(len(chunk), m.end() + pad)
    q = chunk[a:b]
    if a > 0 and " " in q[:20]:
        q = q[q.index(" ") + 1:]
    if b < len(chunk) and " " in q[-20:]:
        q = q[:q.rindex(" ")]
    return re.sub(r"\s+", " ", q).strip()


# Pages that teach rather than state what the company does (blogs, guides, news), and sentences that give advice or
# generalities. Both produced false facts in testing (a blog quoting another company's founding year, "keep legend away
# from fine-pitch pads", "3-zone ovens were adequate"). Spec tables ("ROW:") are never filtered as advice.
EDU_URL = re.compile(r"/(blogs?|news|articles?|posts?|insights?|guides?|learn|knowledge[-a-z]*|resources?|press|media|events?|tags?|categor(?:y|ies)|webinars?|case-stud(?:y|ies)|careers?|jobs?)(/|-|$)|/(what-is|how-to|why-|differences?|vs-|best-|top-\d|types-of|guide-to)", re.I)
ADVICE = re.compile(r"\b(should|must|recommend(?:ed|s)?|avoid|keep (?:the|away|at least)|typically|generally|usually|in general|for example|e\.g\.|designers?|design (?:rules?|guidelines?)|tips?|although|advent|helps? (?:to|you)|ensure that)\b", re.I)
ABOUT_KEYS = re.compile(r"^(home|about|about-us|aboutus|who-we-are|company|company-profile|profile|our-company|overview)(-|$)")


def source_url(page_text):
    m = re.match(r"SOURCE: (\S+)", page_text)
    return m.group(1) if m else ""


def num(s):
    return float(s.replace(",", "")) if s else None


def extract(pages, questions):
    """pages: {key: text}. -> list of mapping entries."""
    sels = {}        # (qid) -> {label: [evidence]}
    vals = {}        # qid -> [(value, evidence)]
    def add_sel(qid, label, key, quote):
        ev = sels.setdefault(qid, {}).setdefault(label, [])
        if len(ev) < 1:
            ev.append({"src": key, "quote": quote})
    def add_val(qid, v, key, quote):
        vals.setdefault(qid, []).append((v, {"src": key, "quote": quote}))
    for key, text in pages.items():
        if EDU_URL.search(source_url(text)):
            continue
        for ch in chunks(text):
            low = ch.lower()
            if len(ch) > 600 or (not ch.startswith("ROW:") and ADVICE.search(ch)):
                continue
            for qid, label, rx, also in SEL:
                m = rx.search(ch)
                if m and (also is None or also.search(ch)):
                    add_sel(qid, label, key, window(ch, m))
            for m in re.finditer(r"(?:up to|upto|maximum(?: of)?|max\.?|upto|to)\s+(\d{1,2})\s*[- ]?layers?|(\d{1,2})\s*(?:-|to|–)\s*(\d{1,2})\s*[- ]?layers?|(\d{1,2})\s*\+?\s*layers? (?:and|&) (?:above|more)", low):
                hi = [int(x) for x in m.groups() if x]
                if hi and 1 <= max(hi) <= 64:
                    add_val("FAB-002", max(hi), key, window(ch, m))
                    if m.group(2):
                        add_val("FAB-001", int(m.group(2)), key, window(ch, m))
            if re.search(r"single[- ]?(?:sided|layer)|1[- ]layer", low) and "pcb" in low:
                add_val("FAB-001", 1, key, window(ch, re.search(r"single[- ]?(?:sided|layer)|1[- ]layer", low)))
            elif re.search(r"double[- ]?(?:sided|layer)|2[- ]layer", low) and "pcb" in low:
                add_val("FAB-001", 2, key, window(ch, re.search(r"double[- ]?(?:sided|layer)|2[- ]layer", low)))
            if "thickness" in low:
                m = re.search(r"(\d(?:\.\d+)?)\s*(?:mm)?\s*(?:-|to|–)\s*(\d(?:\.\d+)?)\s*mm", low)
                if m and 0.05 <= float(m.group(1)) < float(m.group(2)) <= 8:
                    add_val("FAB-015", float(m.group(1)), key, window(ch, m))
                    add_val("FAB-016", float(m.group(2)), key, window(ch, m))
                for t in re.finditer(r"\b(\d\.\d)\s*mm\b", low):
                    if t.group(1) in THICK:
                        add_sel("FAB-017", THICK[t.group(1)], key, window(ch, t))
            if re.search(r"\bcopper\b|\bcu\b", low):
                qid, table = ("FAB-021", INNER_OZ) if "inner" in low else ("FAB-020", OUTER_OZ)
                for m in re.finditer(r"(\d+(?:\.\d+)?|1/2|1/3)\s*(?:oz|ounce)", low):
                    v = {"1/2": 0.5, "1/3": 0.33}.get(m.group(1)) or float(m.group(1))
                    if 0.3 <= v <= 15:
                        add_val("FAB-022" if qid == "FAB-020" else "FAB-023", v, key, window(ch, m))
                        for t, lab in table:
                            if abs(t - v) < 1e-9:
                                add_sel(qid, lab, key, window(ch, m))
            if re.search(r"trace|line|space|spacing|width", low):
                for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(?:/|x|-)\s*(\d+(?:\.\d+)?)\s*mils?", low):
                    a, b = float(m.group(1)), float(m.group(2))
                    if 1 <= a <= 30 and 1 <= b <= 30:
                        add_val("FAB-026", round(a * MM_PER_MIL, 3), key, window(ch, m))
                        add_val("FAB-027", round(b * MM_PER_MIL, 3), key, window(ch, m))
            m = re.search(r"min(?:imum)?[^.\n]{0,40}?(?:hole|drill)[^.\n]{0,30}?(\d\.\d+)\s*mm|(?:hole|drill)[^.\n]{0,30}?(?:min|from|starting)[^.\n]{0,15}?(\d\.\d+)\s*mm", low)
            if m:
                add_val("FAB-034", float(m.group(1) or m.group(2)), key, window(ch, m))
            m = re.search(r"impedance[^.\n]{0,60}?[±+/-]*\s*(\d{1,2})\s*%", low)
            if m:
                add_val("FAB-067", int(m.group(1)), key, window(ch, m))
            for m in re.finditer(r"\b(01005|0201|0402|0603|0805)\b", low):
                if re.search(r"smt|assembl|component|chip|package|passive", low):
                    add_val("ASM-015", m.group(1), key, window(ch, m))
            m = re.search(r"(\d\.\d+)\s*mm\s*(?:fine[- ])?pitch|pitch[^.\n]{0,25}?(\d\.\d+)\s*mm", low)
            if m and re.search(r"fine|qfp|\bic\b|lead|bga", low) and re.search(r"assembl|smt|placement|capabilit|we |our |handle|support", low):
                v = float(m.group(1) or m.group(2))
                if 0.2 <= v <= 1.0:
                    add_val("ASM-018" if "bga" in low else "ASM-017", v, key, window(ch, m))
            m = re.search(r"(\d{1,2})[- ]zone (?:reflow|oven)", low)
            if m and re.search(r"\bour\b|\bwe\b|equipped|facility|line|ROW:", ch, re.I):
                add_val("ASM-028", int(m.group(1)), key, window(ch, m))
            m = re.search(r"\b(yamaha|juki|fuji|panasonic|samsung|hanwha|siemens|mydata|mycronic|essemtec|europlacer|heller|vitronics|ersa|asm)\b[^.\n]{0,40}", low)
            if m and re.search(r"smt|pick|place|reflow|line|machine", low):
                add_val("ASM-026", m.group(0).strip()[:60], key, window(ch, m))
            if re.search(r"no moq|moq[: ]*(?:of )?1\b|from 1 (?:pc|piece|board)s?\b|minimum order (?:quantity )?(?:is |of )?(?:just )?(?:1|one) (?:pc|piece|board|unit)", low):
                add_val("ASM-033", 1, key, window(ch, re.search(r"no moq|moq[: ]*(?:of )?1\b|from 1 (?:pc|piece|board)s?\b|minimum order (?:quantity )?(?:is |of )?(?:just )?(?:1|one) (?:pc|piece|board|unit)", low)))
            m = re.search(r"(?:since|established(?: in)?|founded(?: in)?|incorporated in)\s*(?:the year )?(19[5-9]\d|20[0-2]\d)", low)
            if m and ABOUT_KEYS.match(key):
                add_val("CO-004", int(m.group(1)), key, window(ch, m))
            if re.search(r"pcb ?a\b|pcb assembly|smt assembly|assembly services?|\bems\b|electronics manufacturing", low):
                m = re.search(r"pcb ?a\b|pcb assembly|smt assembly|assembly services?|\bems\b|electronics manufacturing", low)
                add_val("ASM-001", "Yes", key, window(ch, m))
    out = []
    # plain "HASL" without lead / lead-free: both
    plain = None
    for key, text in pages.items():
        for ch in chunks(text):
            m = re.search(r"\bhasl\b|hot air (?:solder )?level", ch, I)
            if m and len(ch) <= 600:
                plain = plain or (key, window(ch, m))
    fin = sels.get("FAB-055", {})
    if plain and "HASL / lead-free" not in fin and "HASL / leaded" not in fin:
        fin["HASL / lead-free"] = [{"src": plain[0], "quote": plain[1]}]
        fin["HASL / leaded"] = [{"src": plain[0], "quote": plain[1]}]
        sels["FAB-055"] = fin
    for qid, per in sels.items():
        q = questions.get(qid)
        if not q:
            continue
        labels = [o for o in q["options"] if o in per]
        if labels:
            ev, seen = [], set()
            for lab in labels:
                for e in per[lab]:
                    k = (e["src"], e["quote"])
                    if k not in seen and len(ev) < 6:
                        seen.add(k)
                        ev.append(e)
            out.append({"id": qid, "selected": labels, "evidence": ev, "basis": "extracted"})
    for qid, cand in vals.items():
        if qid not in questions:
            continue
        if qid in ("FAB-001", "FAB-015", "FAB-026", "FAB-027", "FAB-034", "ASM-017", "ASM-018", "FAB-023" if False else "ASM-028x"):
            v, e = min(cand, key=lambda t: t[0])
        elif qid in ("FAB-002", "FAB-016", "FAB-022", "FAB-023"):
            v, e = max(cand, key=lambda t: t[0])
        elif qid == "ASM-015":
            order = ["01005", "0201", "0402", "0603", "0805"]
            v, e = min(cand, key=lambda t: order.index(t[0]))
        else:
            v, e = cand[0]
        out.append({"id": qid, "value": v, "evidence": [e], "basis": "extracted"})
    for e in out:
        e["note"] = f"auto-extracted (rules v{VERSION}), unreviewed"
    return sorted(out, key=lambda e: e["id"])


INDIA = re.compile(r"\bindia\b|\+91|\b91[- ]?\d{10}\b|\b(?:gujarat|karnataka|maharashtra|tamil ?nadu|telangana|andhra|haryana|uttar pradesh|punjab|west bengal|kolkata|delhi|mumbai|pune|bengaluru|bangalore|chennai|hyderabad|ahmedabad|gandhinagar|coimbatore|noida|gurugram|gurgaon)\b|\bgstin?\b|\bpvt\.? ?ltd\b", re.I)


def looks_indian(pages):
    """A website found only by guessing a domain name can belong to a same-named foreign company; require an India signal on its pages.
    Sites from the vendor list itself or from a web search are trusted and not checked."""
    hits = sum(1 for t in pages.values() if INDIA.search(t))
    return hits >= 1


def main(argv):
    questions = sf.template_questions()
    skipped_foreign = []
    reg = json.loads((sf.DATA / "registry.json").read_text(encoding="utf-8"))["suppliers"]
    AUTO.mkdir(exist_ok=True)
    done = skipped = 0
    FACTS.mkdir(exist_ok=True)
    for s in reg:
        sid = s["id"]
        if argv and sid not in argv:
            continue
        files = sorted((SOURCES / sid).glob("*.txt")) if (SOURCES / sid).exists() else []
        if not files:
            skipped += 1
            continue
        pages = {p.stem: p.read_text(encoding="utf-8") for p in files}
        if str(s.get("websiteSource") or "").startswith("domain check") and not looks_indian(pages):
            skipped_foreign.append(sid)
            (AUTO / f"{sid}.json").unlink(missing_ok=True)
            (FACTS / f"{sid}.json").unlink(missing_ok=True)
            print(f"{sid}: SKIPPED, nothing on its {len(pages)} pages says India (wrong company?)")
            continue
        facts = F.harvest(pages)  # every spec row / statement / equipment mention, mapped or not (all vendors, curated included)
        (FACTS / f"{sid}.json").write_text(json.dumps(facts, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        if (sf.DATA / "mappings" / f"{sid}.json").exists():
            continue  # a hand-written mapping replaces the auto one
        entries = {e["id"]: e for e in extract(pages, questions)}
        for qid, (val, ev) in F.row_answers(facts["rows"], questions).items():  # spec-table rows are more exact than sentence rules
            entries[qid] = {"id": qid, "value": val, "evidence": [ev], "basis": "extracted", "note": f"auto-extracted (rules v{VERSION}), unreviewed"}
        for qid, labs in F.row_selects(facts["rows"], SEL, questions).items():  # tick-boxes named in spec-table rows
            opts = questions[qid]["options"]
            e = entries.setdefault(qid, {"id": qid, "selected": [], "evidence": [], "basis": "extracted", "note": f"auto-extracted (rules v{VERSION}), unreviewed"})
            e["selected"] = [o for o in opts if o in e.get("selected", []) or o in labs]
            for lab, ev in labs.items():
                if len(e["evidence"]) < 8 and ev not in e["evidence"]:
                    e["evidence"].append(ev)
        entries = sorted(entries.values(), key=lambda e: e["id"])
        (AUTO / f"{sid}.json").write_text(json.dumps({"supplier": sid, "comment": f"Auto-extracted by extract_capabilities.py v{VERSION} from {len(pages)} saved pages. Unreviewed.",
                                                      "answers": entries}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        done += 1
        print(f"{sid}: {len(entries)} answers, {len(facts['rows'])} spec rows, {len(facts['statements'])} statements, {len(facts['equipment'])} equipment lines from {len(pages)} pages")
    (AUTO / "_skipped.json").write_text(json.dumps({"notIndia": sorted(set(skipped_foreign) | set(json.loads((AUTO / "_skipped.json").read_text())["notIndia"] if (AUTO / "_skipped.json").exists() and argv else []))}, indent=1) + "\n", encoding="utf-8")
    print(f"{done} suppliers extracted, {skipped} without saved pages, {len(skipped_foreign)} skipped as not Indian")


if __name__ == "__main__":
    main(sys.argv[1:])
