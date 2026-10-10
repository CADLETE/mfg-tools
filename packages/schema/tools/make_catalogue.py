#!/usr/bin/env python3
"""Generates packages/schema/catalogue.json, the spec field catalogue.

Run from the repo root (after make_supplier_form.py):  python3 -I packages/schema/tools/make_catalogue.py

THE SUPPLIER FORM IS THE SOURCE OF TRUTH. Every option a customer can pick is linked (`xl`) to a question
and tick-box label in docs/CADLETE_PCB_Supplier_Capability_Form.xlsx (via supplier-form.json). The link is
checked while generating: a label that is not in the form fails the build. Options that exist only to make
the flow work (for example "No", "None") are marked `logical`. Things other portals offer that our form does
not ask are NOT shown to customers; they are listed under `notInForm` so Cadlete can add them to the next
version of the form and ask suppliers. Nothing goes live until suppliers have confirmed coverage
(see tools/golive_check.mjs).

Layout: `board` is the compact "essentials" panel next to the viewer (type, size, quantity, layers). The other groups are the collapsible
detail cards below it. German text is AI-drafted and needs native review.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "catalogue.json"
FORM = json.loads((HERE.parent / "supplier-form.json").read_text(encoding="utf-8"))["questions"]


def L(en, de):
    return {"en": en, "de": de}


class FormLinkError(SystemExit):
    pass


def xl(ref):
    """'FAB-055|ENIG' -> 'FAB-055: ENIG (immersion gold)'. Fails if the form has no such tick-box."""
    qid, needle = ref.split("|", 1)
    q = FORM.get(qid)
    if q is None:
        raise FormLinkError(f"Supplier form has no question {qid} ({ref})")
    n = needle.lower()
    labels = q["options"]
    if not labels:  # a numeric question (for example a tolerance in mm): link to the question itself
        if n not in q["text"].lower():
            raise FormLinkError(f"Supplier form {qid} is '{q['text']}', not '{needle}'")
        return f"{qid}: {q['text']}"
    hit = next((o for o in labels if o.lower() == n), None) or next((o for o in labels if o.lower().startswith(n)), None) or next((o for o in labels if n in o.lower()), None)
    if hit is None:
        raise FormLinkError(f"Supplier form {qid} '{q['text']}' has no option like '{needle}'. Options: {labels}")
    return f"{qid}: {hit}"


def opt(v, en=None, de=None, ref=None, logical=False, **kw):
    o = {"value": v}
    if en is not None:
        o["label"] = L(en, de if de is not None else en)
    if ref:
        o["xl"] = xl(ref)
    if logical:
        o["logical"] = True
    o.update(kw)
    return o


def nums(vs, qid, fmt, more_from=None, special=None):
    """Numeric options whose label must exist as a tick-box on question qid."""
    out = []
    for v in vs:
        needle = (special or {}).get(v, fmt(v))
        o = {"value": v, "xl": xl(f"{qid}|{needle}")}
        if more_from is not None and v >= more_from:
            o["more"] = True
        out.append(o)
    return out


def yes_no(ref, de_yes="Ja", de_no="Nein"):
    return [opt("no", "No", de_no, logical=True), opt("yes", "Yes", de_yes, ref=ref)]


fields = []


def F(id, group, kind, label, help, sup, suggested=None, options=None, **kw):
    f = {"id": id, "group": group, "kind": kind, "label": label, "help": help, "supplierIds": sup}
    if suggested is not None or kw.pop("suggestNull", False):
        f["suggested"] = suggested
    if options is not None:
        f["options"] = options
    f.update(kw)
    fields.append(f)


PANEL = [{"field": "boardType", "in": ["panel_customer", "panel_supplier"]}]
g = lambda n: f"{n:g}"  # noqa: E731

# ================= BOARD (side panel next to the viewer) =================
F("boardType", "board", "select", L("Board type", "Leiterplattentyp"),
  L("Single boards ship one by one. A panel holds several boards on one frame for machine assembly.", "Einzelplatinen werden einzeln geliefert. Ein Nutzen hält mehrere Platinen für die Maschinenbestückung."),
  ["FAB-082", "FAB-085", "FAB-097"], "single",
  [opt("single", "Single pieces", "Einzelplatinen", ref="FAB-085|Single pieces", short=L("Single", "Einzeln")),
   opt("panel_customer", "Panel by customer", "Nutzen vom Kunden", ref="FAB-085|Panel by customer", short=L("Own panel", "Eigener Nutzen")),
   opt("panel_supplier", "Panel by supplier", "Nutzen vom Hersteller", ref="FAB-085|Panel by supplier", short=L("Supplier panel", "Hersteller-Nutzen"))],
  short=L("Type", "Typ"))
F("panelBreakAwayRail", "board", "select", L("Break-away rail", "Abbrechschiene"),
  L("A rail around the panel for machines, snapped off after assembly.", "Eine Schiene um den Nutzen für Maschinen, nach der Bestückung abgebrochen."),
  ["FAB-082", "FAB-098"], "yes", yes_no("FAB-082|Break-away rails"), visibleWhen=PANEL)
F("panelRouteProcess", "board", "select", L("Route process", "Trennverfahren"),
  L("How boards are separated: V-score cuts a groove, tab route leaves small bridges.", "Wie getrennt wird: Ritzen oder Fräsen mit Stegen."),
  ["FAB-082", "FAB-086", "FAB-087"], "supplier_preferred",
  [opt("supplier_preferred", "As supplier prefers", "Wie Hersteller bevorzugt", logical=True),
   opt("vscore", "V-score", "V-Score", ref="FAB-082|V-score (V-cut)"),
   opt("tab_route", "Tab route", "Stege fräsen", ref="FAB-082|Tab-route"),
   opt("both", "V-score + route", "V-Score + Fräsen", ref="FAB-082|V-score and break-route combined")], visibleWhen=PANEL)
F("panelXOut", "board", "select", L("X-out allowance", "X-Out erlaubt"),
  L("Allow a few marked bad boards in a panel. Cheaper.", "Einige markierte Ausschussplatinen im Nutzen erlauben. Günstiger."),
  ["FAB-082"], "accept",
  [opt("accept", "Accept", "Ja", ref="FAB-082|X-out"), opt("not_accept", "Do not accept", "Nein", logical=True)], visibleWhen=PANEL)
F("panelDesigns", "board", "select", L("Different designs in panel", "Verschiedene Designs im Nutzen"),
  L("How many different board designs share one panel (max set by the supplier, FAB-097).", "Wie viele verschiedene Designs ein Nutzen enthält."),
  ["FAB-097"], 1, [{"value": n, "logical": True} for n in range(1, 7)], visibleWhen=PANEL, basis="range")
F("sizeX", "board", "number", L("Board size X", "Platinengröße X"),
  L("Width in millimetres, measured on the outline.", "Breite in Millimetern, an der Umrisslinie gemessen."),
  ["FAB-008", "FAB-009", "FAB-011"], unit="mm", min=3, max=1000, step=0.01, suggestNull=True, basis="range", short=L("Size, mm", "Größe, mm"))
F("sizeY", "board", "number", L("Board size Y", "Platinengröße Y"),
  L("Length in millimetres, measured on the outline.", "Länge in Millimetern, an der Umrisslinie gemessen."),
  ["FAB-008", "FAB-010", "FAB-012"], unit="mm", min=3, max=1000, step=0.01, suggestNull=True, basis="range")
F("quantity", "board", "number", L("Quantity", "Menge"),
  L("How many boards (or panels) you want.", "Wie viele Platinen (oder Nutzen) Sie möchten."),
  ["FAB-091", "FAB-092", "FAB-094"], 5, min=1, max=10000, step=1, presets=[5, 10, 25, 100], basis="range")
F("layers", "board", "select", L("Layers", "Lagen"),
  L("Number of copper layers. 2 is typical; more layers allow denser routing and cost more.", "Anzahl der Kupferlagen. 2 ist üblich; mehr Lagen erlauben dichteres Routing und kosten mehr."),
  ["FAB-001", "FAB-002", "FAB-003"], suggestNull=True,
  options=nums([1, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24], "FAB-003", str, more_from=8))
F("material", "material", "select", L("Base material", "Basismaterial"),
  L("FR-4 is the standard. Aluminium and copper core carry heat away. Rogers / PTFE is for high frequency.", "FR-4 ist Standard. Aluminium und Kupferkern leiten Wärme ab. Rogers / PTFE ist für Hochfrequenz."),
  ["FAB-004", "FAB-005"], "fr4",
  [opt("fr4", "FR-4", "FR-4", ref="FAB-004|FR4 standard", note=L("Most common", "Am häufigsten")),
   opt("aluminium", "Aluminum", "Aluminium", ref="FAB-005|Aluminium metal core", note=L("Metal core (MCPCB)", "Metallkern (MCPCB)")),
   opt("copper_base", "Copper core", "Kupferkern", ref="FAB-005|Copper core PCB", note=L("High thermal copper base", "Hohe Wärmeleitung")),
   opt("rogers", "Rogers / PTFE", "Rogers / PTFE", ref="FAB-005|Rogers / PTFE", note=L("High-frequency laminate", "Hochfrequenz-Laminat")),
   opt("flex", "Flex / rigid-flex", "Flex / Starrflex", ref="FAB-005|Polyimide flex", note=L("Polyimide flexible PCB", "Flexible Polyimid-Leiterplatte"), askUs=True)])
F("materialType", "material", "select", L("FR-4 grade", "FR-4-Sorte"),
  L("Tg is the temperature where the laminate softens: higher is better for lead-free assembly and heat. Standard Tg suits most boards.", "Tg ist die Erweichungstemperatur des Laminats: höher ist besser für bleifreie Bestückung und Hitze. Standard-Tg passt für die meisten Platinen."),
  ["FAB-004"], "fr4_std_tg",
  [opt("fr4_std_tg", "Standard Tg (130–140 °C)", "Standard-Tg (130–140 °C)", ref="FAB-004|FR4 standard Tg"),
   opt("fr4_mid_tg", "Mid Tg (150–170 °C)", "Mittleres Tg (150–170 °C)", ref="FAB-004|FR4 mid Tg"),
   opt("fr4_high_tg", "High Tg (170 °C+)", "Hohes Tg (170 °C+)", ref="FAB-004|FR4 high Tg"),
   opt("high_speed", "High-speed low-loss", "High-Speed, verlustarm", ref="FAB-004|High-speed low-loss", more=True),
   opt("high_cti", "High CTI (600 V+)", "Hohe CTI (600 V+)", ref="FAB-004|High-CTI", more=True)],
  visibleWhen=[{"field": "material", "in": ["fr4"]}])
F("rogersModel", "material", "select", L("RF laminate", "HF-Laminat"),
  L("The high-frequency laminate your design is specified for.", "Das Hochfrequenz-Laminat, für das Ihr Design spezifiziert ist."),
  ["FAB-118", "FAB-119"], "ro4350b",
  [opt("ro4350b", "Rogers RO4350B", ref="FAB-118|Rogers RO4350B"), opt("ro4003c", "Rogers RO4003C", ref="FAB-118|Rogers RO4003C"),
   opt("rt5880", "Rogers RT5880", ref="FAB-118|Rogers RT5880"), opt("rt5870", "Rogers RT5870", ref="FAB-118|Rogers RT5870", more=True),
   opt("rt3003", "Rogers RT3003", ref="FAB-118|Rogers RT3003", more=True), opt("ro4534", "Rogers RO4534", ref="FAB-118|Rogers RO4534", more=True),
   opt("ro6002", "Rogers RO6002", ref="FAB-118|Rogers RO6002", more=True), opt("taconic", "Taconic", ref="FAB-118|Taconic", more=True),
   opt("arlon", "Arlon", ref="FAB-118|Arlon", more=True), opt("zyf300ca_p", "PTFE ZYF300CA-P", ref="FAB-118|PTFE ZYF300CA-P", more=True),
   opt("zyf300ca_c", "PTFE ZYF300CA-C", ref="FAB-118|PTFE ZYF300CA-C", more=True), opt("zyf265d", "PTFE ZYF265D", ref="FAB-118|PTFE ZYF265D", more=True),
   opt("zyf255da", "PTFE ZYF255DA", ref="FAB-118|PTFE ZYF255DA", more=True)],
  visibleWhen=[{"field": "material", "in": ["rogers"]}])
F("thermalConductivity", "material", "select", L("Thermal conductivity", "Wärmeleitfähigkeit"),
  L("How well the metal-core dielectric conducts heat, in W/(m·K).", "Wie gut das Dielektrikum Wärme leitet, in W/(m·K)."),
  ["FAB-007", "FAB-120"], 1.0,
  nums([1.0, 1.5, 2.0, 3.0, 5.0], "FAB-007", lambda v: f"{v:.1f}"), unit="W/(m·K)", visibleWhen=[{"field": "material", "in": ["aluminium", "copper_base"]}])
THICK = [0.4, 0.6, 0.8, 1.0, 1.2, 1.6, 2.0, 2.4, 3.2]
F("thickness", "material", "select", L("Board thickness", "Platinendicke"),
  L("Finished thickness in millimetres. 1.6 mm is the common standard and is not in the Gerber files.", "Fertige Dicke in Millimetern. 1,6 mm ist üblich und steht nicht in den Gerber-Dateien."),
  ["FAB-015", "FAB-016", "FAB-017", "FAB-119"], 1.6, nums(THICK, "FAB-017", lambda v: f"{v} mm"), unit="mm",
  optionsBy={"field": "material", "map": {"fr4": THICK, "aluminium": THICK, "copper_base": THICK, "rogers": [0.25, 0.51, 0.76, 1.52]}},
  provisionalOptions=True)  # FAB-017 is not asked per material: aluminium and copper core reuse it until suppliers confirm (proposed form v2 question)

# (material, FR-4 grade, RF laminate, thermal conductivity and thickness are the "material" card below the viewer)

# ================= SURFACE AND COLOUR =================
F("finish", "surface", "select", L("Surface finish", "Oberflächenfinish"),
  L("Coating on exposed copper pads. HASL is the cheap standard. ENIG (gold) is flat and best for fine-pitch parts and BGAs.", "Beschichtung der offenen Kupferpads. HASL ist der günstige Standard. ENIG (Gold) ist plan und ideal für Fine-Pitch und BGAs."),
  ["FAB-055", "FAB-056", "FAB-057"], "hasl_leadfree",
  [opt("hasl_leaded", "HASL (with lead)", "HASL (mit Blei)", ref="FAB-055|HASL / leaded"),
   opt("hasl_leadfree", "Lead-free HASL", "Bleifreies HASL", ref="FAB-055|HASL / lead-free"),
   opt("enig", "ENIG", "ENIG", ref="FAB-055|ENIG"),
   opt("osp", "OSP", "OSP", ref="FAB-055|OSP", more=True), opt("hard_gold", "Hard gold", "Hartgold", ref="FAB-055|Hard gold", more=True),
   opt("imm_silver", "Immersion silver", "Chemisch Silber", ref="FAB-055|Immersion silver", more=True),
   opt("imm_tin", "Immersion tin", "Chemisch Zinn", ref="FAB-055|Immersion tin", more=True), opt("enepig", "ENEPIG", "ENEPIG", ref="FAB-055|ENEPIG", more=True),
   opt("none", "None / plain copper", "Keine / blankes Kupfer", ref="FAB-055|No surface finish", more=True)])
F("maskColor", "surface", "select", L("Solder mask colour", "Lötstopplack-Farbe"),
  L("Colour of the solder mask. Not stored in Gerber files, so please choose. Green is standard and fastest.", "Farbe des Lötstopplacks. Steht nicht in Gerber-Dateien, bitte wählen. Grün ist Standard und am schnellsten."),
  ["FAB-058", "FAB-127"], "green",
  [opt("green", "Green", "Grün", ref="FAB-058|green", swatch="#1f7a3a"), opt("red", "Red", "Rot", ref="FAB-058|red", swatch="#d3281f"),
   opt("yellow", "Yellow", "Gelb", ref="FAB-058|yellow", swatch="#f2c400"), opt("blue", "Blue", "Blau", ref="FAB-058|blue", swatch="#1b4fa8"),
   opt("white", "White", "Weiß", ref="FAB-058|white", swatch="#f4f4f2"), opt("black", "Black", "Schwarz", ref="FAB-058|black", swatch="#151515"),
   opt("purple", "Purple", "Violett", ref="FAB-058|purple", swatch="#6c3a9e"),
   opt("matte_black", "Matte black", "Schwarz matt", ref="FAB-058|matte black", swatch="#262626"),
   opt("matte_green", "Matte green", "Grün matt", ref="FAB-058|matte green", swatch="#2f6b3f"),
   opt("none", "None", "Keine", ref="FAB-058|Boards without solder mask", swatch="none")])
F("silkColor", "surface", "select", L("Silkscreen colour", "Bestückungsdruck-Farbe"),
  L("Colour of the printed text and symbols. White is standard (black on light masks).", "Farbe von Text und Symbolen. Weiß ist Standard (schwarz auf heller Maske)."),
  ["FAB-063", "FAB-064"], "white",
  [opt("white", "White", "Weiß", ref="FAB-064|White", swatch="#f4f4f2"), opt("black", "Black", "Schwarz", ref="FAB-064|Black", swatch="#151515"),
   opt("yellow", "Yellow", "Gelb", ref="FAB-064|Yellow", swatch="#f2c400"), opt("blue", "Blue", "Blau", ref="FAB-064|Blue", swatch="#1b4fa8", more=True),
   opt("grey", "Grey", "Grau", ref="FAB-064|Grey", swatch="#8b8f94", more=True), opt("none", "None", "Keine", logical=True, swatch="none")])

# ================= COPPER AND STACK-UP =================
OUTER = [0.5, 1, 2, 2.5, 3, 3.5, 4, 4.5, 6, 8, 10]
F("outerCopper", "copper", "select", L("Outer copper weight", "Kupfer außen"),
  L("Copper thickness on the outer layers in ounces per square foot. 1 oz (35 µm) is standard.", "Kupferdicke außen in Unzen pro Quadratfuß. 1 oz (35 µm) ist Standard."),
  ["FAB-020", "FAB-022"], 1,
  nums(OUTER, "FAB-020", lambda v: f"{g(v)} oz", more_from=2.5), unit="oz")
F("innerCopper", "copper", "select", L("Inner copper weight", "Kupfer innen"),
  L("Copper thickness on inner layers, in ounces. Only for 4 layers or more.", "Kupferdicke der Innenlagen in Unzen. Nur ab 4 Lagen."),
  ["FAB-021", "FAB-023"], 1, nums([0.5, 1, 2, 3], "FAB-021", lambda v: f"{g(v)} oz"), unit="oz",
  visibleWhen=[{"field": "layers", "gte": 4}], showDisabled=True)
F("minTrackSpace", "copper", "select", L("Min track / spacing", "Min. Leiterbahn / Abstand"),
  L("Narrowest copper line and smallest gap in your design, in mil. Smaller costs more.", "Schmalste Leiterbahn und kleinster Abstand im Design, in mil. Kleiner kostet mehr."),
  ["FAB-026", "FAB-027", "FAB-028", "FAB-029", "FAB-033"], "6/6",
  [opt("3/3", "3/3 mil", ref="FAB-033|3 / 3"), opt("3.5/3.5", "3.5/3.5 mil", ref="FAB-033|3.5 / 3.5"), opt("4/4", "4/4 mil", ref="FAB-033|4 / 4"),
   opt("5/5", "5/5 mil", ref="FAB-033|5 / 5"), opt("6/6", "6/6 mil", ref="FAB-033|6 / 6"), opt("8/8", "8/8 mil or wider", "8/8 mil oder größer", ref="FAB-033|8 / 8")])
F("customStackup", "copper", "select", L("Custom stack-up", "Eigener Lagenaufbau"),
  L("Choose Yes only if you need a specific layer order or dielectric build.", "Nur mit Ja wählen, wenn eine bestimmte Lagenreihenfolge oder ein bestimmter Aufbau nötig ist."),
  ["FAB-024"], "no", yes_no("FAB-024|Customer-defined custom stack-up"), visibleWhen=[{"field": "layers", "gte": 4}])
F("layerOrder", "copper", "text", L("Layer order", "Lagenreihenfolge"),
  L("For example: L1 signal, L2 ground, L3 power, L4 signal.", "Zum Beispiel: L1 Signal, L2 Masse, L3 Versorgung, L4 Signal."),
  ["FAB-024"], "", maxLength=200, allowEmpty=True, visibleWhen=[{"field": "customStackup", "in": ["yes"]}])
F("impedanceControl", "copper", "select", L("Impedance control", "Impedanzkontrolle"),
  L("Needed for high-speed or RF signals. We tune the stack-up to hit your target.", "Nötig für High-Speed- oder HF-Signale. Wir stimmen den Aufbau auf Ihren Zielwert ab."),
  ["FAB-024", "FAB-067", "FAB-068"], "no", yes_no("FAB-024|Controlled impedance"))
F("impedanceValue", "copper", "number", L("Target impedance", "Ziel-Impedanz"),
  L("The impedance you need, in ohms (for example 50).", "Die benötigte Impedanz in Ohm (zum Beispiel 50)."),
  ["FAB-111"], 50, unit="Ω", min=20, max=200, step=1, visibleWhen=[{"field": "impedanceControl", "in": ["yes"]}], basis="range")

# ================= VIAS AND DRILL =================
F("viaProcess", "vias", "select", L("Via covering", "Via-Abdeckung"),
  L("How the solder mask treats vias (small plated holes): tented covers them, plugged fills them, untented leaves them open.", "Wie der Lötstopplack Vias behandelt: Tenting deckt ab, Plugged füllt, Untented lässt offen."),
  ["FAB-049", "FAB-103"], "tenting",
  [opt("tenting", "Tented", "Abgedeckt", ref="FAB-049|Tented vias"), opt("open", "Untented", "Offen", ref="FAB-049|Untented vias"),
   opt("plugged", "Plugged", "Verfüllt", ref="FAB-049|Plugged vias"),
   opt("epoxy_filled", "Resin filled & capped", "Harz gefüllt & überkappt", ref="FAB-049|Resin-filled and capped"),
   opt("copper_filled", "Copper paste filled & capped", "Kupferpaste gefüllt & überkappt", ref="FAB-049|Copper paste filled and capped")])
F("viaPlating", "vias", "select", L("Via plating method", "Via-Beschichtung"),
  L("How filled vias are plated. Filled vias normally use horizontal electroless copper.", "Wie gefüllte Vias beschichtet werden. Gefüllte Vias nutzen normalerweise horizontale stromlose Verkupferung."),
  ["FAB-117"], "horizontal_electroless",
  [opt("horizontal_electroless", "Horizontal electroless copper", "Horizontale stromlose Verkupferung", ref="FAB-117|horizontal electroless"),
   opt("conductive_adhesive", "Conductive adhesive", "Leitkleber", ref="FAB-117|conductive adhesive")],
  visibleWhen=[{"field": "viaProcess", "in": ["epoxy_filled", "copper_filled"]}])
F("minHole", "vias", "select", L("Min drill size", "Min. Bohrdurchmesser"),
  L("Smallest finished hole in your design, in millimetres. Smaller drills cost more.", "Kleinste fertige Bohrung im Design in Millimetern. Kleinere Bohrer kosten mehr."),
  ["FAB-034", "FAB-047", "FAB-048"], 0.3,
  [opt(0.1, "0.10 mm", ref="FAB-048|0.10 mm"), opt(0.15, "0.15 mm", ref="FAB-048|0.15 mm"), opt(0.2, "0.20 mm", ref="FAB-048|0.20 mm"),
   opt(0.25, "0.25 mm", ref="FAB-048|0.25 mm"), opt(0.3, "0.30 mm", ref="FAB-048|0.30 mm"),
   opt(0.31, "Above 0.30 mm", "Über 0,30 mm", ref="FAB-048|Above 0.30 mm"),
   opt("none", "No drill", "Keine Bohrung", logical=True, more=True)], unit="mm")
F("hdiVias", "vias", "select", L("Blind / buried / micro vias", "Blind-, Buried- und Mikrovias"),
  L("Only for dense HDI boards (4 layers or more). Most boards use plain through-hole vias: choose No.", "Nur für dichte HDI-Platinen (ab 4 Lagen). Die meisten Platinen nutzen normale Durchkontaktierungen: Nein wählen."),
  ["FAB-050", "FAB-051", "FAB-052", "FAB-053"], "no",
  [opt("no", "No", "Nein", logical=True), opt("blind_buried", "Blind / buried", "Blind / Buried", ref="FAB-050|Blind vias"),
   opt("microvia", "Laser micro-vias", "Laser-Mikrovias", ref="FAB-050|Laser microvias")],
  visibleWhen=[{"field": "layers", "gte": 4}], showDisabled=True)

# ================= EDGES AND SPECIAL PROCESSES =================
F("outlineTolerance", "edge", "select", L("Outline tolerance", "Umrisstoleranz"),
  L("How precisely the board edge is routed. Standard is fine for most boards.", "Wie genau der Rand gefräst wird. Standard genügt für die meisten Platinen."),
  ["FAB-013", "FAB-125"], "regular",
  [opt("regular", "Standard", "Standard", ref="FAB-013|Board dimension tolerance"), opt("precision", "Precision", "Präzision", ref="FAB-125|Precision outline tolerance")])
F("edgeConnector", "edge", "select", L("Gold fingers", "Goldfinger"),
  L("Gold-plated contact fingers along a board edge for card-edge connectors.", "Vergoldete Kontaktfinger am Rand für Kartenrandstecker."),
  ["FAB-024", "FAB-112"], "no", yes_no("FAB-024|Gold fingers"))
F("edgeBevel", "edge", "select", L("Beveling", "Fasen"),
  L("Angle of the chamfer on the gold-finger edge.", "Winkel der Fase an der Goldfinger-Kante."),
  ["FAB-025"], "none",
  [opt("none", "No", "Nein", logical=True), opt("20", "20°", ref="FAB-025|20 degrees"), opt("30", "30°", ref="FAB-025|30 degrees"),
   opt("45", "45°", ref="FAB-025|45 degrees"), opt("60", "60°", ref="FAB-025|60 degrees")],
  visibleWhen=[{"field": "edgeConnector", "in": ["yes"]}], showDisabled=True)
F("castellated", "edge", "select", L("Castellated holes", "Halblöcher (Castellated)"),
  L("Half-cut plated holes on the board edge, for soldering one board onto another.", "Halbierte Bohrungen am Rand, um eine Platine auf eine andere zu löten."),
  ["FAB-024", "FAB-069"], "no", yes_no("FAB-024|Castellated holes"))
ADV = [("edge_plating", "Plated edges", "Kantenmetallisierung", "FAB-024|Plated edges"),
       ("blind_slots", "Blind slots / controlled-depth routing", "Blind-Schlitze / Tiefenfräsen", "FAB-024|Blind slots"),
       ("press_fit", "Press-fit holes", "Einpresslöcher", "FAB-024|Press-fit holes"),
       ("back_drill", "Back-drilling", "Rückbohren", "FAB-050|Back-drilling"),
       ("via_in_pad", "Via in pad", "Via im Pad", "FAB-049|Via-in-pad"),
       ("countersink", "Countersink / counterbore", "Senkung / Planfräsung", "FAB-024|Countersink / counterbore"),
       ("z_axis_milling", "Depth routing", "Tiefenfräsung", "FAB-024|Depth routing (non-plated)"),
       ("carbon_ink", "Carbon ink", "Carbonlack", "FAB-024|Carbon ink"),
       ("embedded_copper", "Embedded copper coin", "Eingebettete Kupfermünze", "FAB-024|Embedded copper"),
       ("peelable_mask", "Peelable solder mask", "Abziehbarer Lötstopplack", "FAB-061|Peelable solder mask"),
       ("halogen_free", "Halogen-free FR-4", "Halogenfreies FR-4", "FAB-004|Halogen-free"),
       ("black_fr4", "Black FR-4", "Schwarzes FR-4", "FAB-004|Black FR4"),
       ("cavity", "Cavity PCB", "Kavitäten-Leiterplatte", "FAB-005|Cavity PCB"),
       ("semi_flex", "Semi-flex", "Semiflex", "FAB-005|Semi-flex"),
       ("hybrid", "Hybrid stack-up", "Hybrid-Aufbau", "FAB-005|Hybrid PCB")]
F("advancedOptions", "edge", "multiselect", L("Other special processes", "Weitere Spezialprozesse"),
  L("Rare processes. Leave all unticked for a standard board. Each one can change price and lead time.", "Seltene Prozesse. Für eine Standardplatine nichts ankreuzen. Jede Option kann Preis und Lieferzeit ändern."),
  sorted({a[3].split("|")[0] for a in ADV}), [], [opt(v, en, de, ref=r) for v, en, de, r in ADV], allowEmpty=True)

# ================= QUALITY AND DELIVERY =================
F("ipcClass", "quality", "select", L("IPC class", "IPC-Klasse"),
  L("IPC Class 2 is the standard for industrial and consumer boards. Class 3 is stricter, for high-reliability products.", "IPC-Klasse 2 ist der Standard für Industrie und Konsum. Klasse 3 ist strenger, für Produkte mit hoher Zuverlässigkeit."),
  ["FAB-096"], "ipc2",
  [opt("ipc2", "Class 2", "Klasse 2", ref="FAB-096|IPC-6012 Class 2", note=L("Standard", "Standard")), opt("ipc3", "Class 3", "Klasse 3", ref="FAB-096|IPC-6012 Class 3", note=L("High reliability", "Hohe Zuverlässigkeit"))])
F("electricalTest", "quality", "select", L("Electrical test", "Elektrischer Test"),
  L("Boards are checked for opens and shorts. Testing every board is the safe choice; a sample is cheaper.", "Platinen werden auf Unterbrechungen und Kurzschlüsse geprüft. Jede Platine zu testen ist sicher; eine Stichprobe ist günstiger."),
  ["FAB-090"], "full",
  [opt("full", "100% of boards", "100 % der Platinen", ref="FAB-090|100% electrical test"), opt("sample", "Random sample", "Stichprobe", ref="FAB-090|Electrical test: random sample")])
F("qualityReports", "quality", "multiselect", L("Test reports", "Prüfberichte"),
  L("Optional reports sent with your boards. Leave all unticked if you do not need any.", "Optionale Berichte, die mit Ihren Platinen mitgeschickt werden. Nichts ankreuzen, wenn nicht nötig."),
  ["FAB-090"], [],
  [opt("microsection", "Microsection report", "Schliffbild-Bericht", ref="FAB-090|Microsection report"),
   opt("ionic", "Ionic contamination test", "Ionische Verunreinigung", ref="FAB-090|Ionic contamination"),
   opt("solderability", "Solderability test", "Lötbarkeitstest", ref="FAB-090|Solderability testing")], allowEmpty=True)
F("ulMarking", "quality", "select", L("UL marking", "UL-Kennzeichnung"),
  L("Adds the UL safety marking to the board.", "Bringt die UL-Sicherheitskennzeichnung auf der Platine an."),
  ["FAB-062"], "no",
  [opt("no", "No", "Nein", logical=True), opt("yes_any", "Yes (any position)", "Ja (beliebige Position)", ref="FAB-062|UL marking (any position)"),
   opt("yes_specified", "Yes (specify position)", "Ja (Position angeben)", ref="FAB-062|UL marking (specified position)")])
F("markOnPcb", "quality", "select", L("Mark on PCB", "Markierung auf der Platine"),
  L("Remove the factory order number, keep the date code, or add a 2D barcode or serial number.", "Fabrik-Auftragsnummer entfernen, Datumscode behalten oder 2D-Barcode bzw. Seriennummer ergänzen."),
  ["FAB-062"], "remove",
  [opt("remove", "Remove mark", "Markierung entfernen", ref="FAB-062|Remove supplier mark"),
   opt("date_code", "Date code", "Datumscode", ref="FAB-062|Date code (supplier default)"),
   opt("barcode", "2D barcode / serial", "2D-Barcode / Seriennummer", ref="FAB-062|2D barcode")])
F("confirmProductionFile", "quality", "select", L("Approve production files first", "Produktionsdaten vorab freigeben"),
  L("Yes: we send you the production files to approve before building. Adds about a day.", "Ja: Wir senden Ihnen die Produktionsdaten zur Freigabe vor der Fertigung. Dauert etwa einen Tag länger."),
  ["FAB-095"], "no", yes_no("FAB-095|Customer CAM data approval"))
F("humidityCard", "quality", "select", L("Humidity indicator card", "Feuchtigkeitsindikator"),
  L("A humidity indicator card in the pack shows whether boards stayed dry in transit.", "Eine Feuchtigkeitsindikatorkarte in der Verpackung zeigt, ob die Platinen trocken blieben."),
  ["FAB-095"], "no", yes_no("FAB-095|Humidity indicator card"))
F("deliverySpeed", "quality", "select", L("Delivery", "Lieferung"),
  L("Standard or express production. Express costs more (supplier rate card ADD-021).", "Standard- oder Express-Fertigung. Express kostet mehr."),
  ["FAB-093", "LT-001", "ADD-021"], "standard",
  [opt("standard", "Standard", "Standard", logical=True), opt("express", "Express", "Express", ref="FAB-093|1 to 2")])
F("specialRequest", "quality", "text", L("Notes for the factory", "Hinweise für die Fertigung"),
  L("Anything else the factory must know, up to 200 characters. Leave empty if nothing.", "Alles, was die Fertigung wissen muss, bis 200 Zeichen. Leer lassen, wenn nichts."),
  [], "", maxLength=200, allowEmpty=True, informational=True)

groups = [
    {"id": "board", "label": L("Your board", "Ihre Platine")},
    {"id": "material", "label": L("Material and thickness", "Material und Dicke")},
    {"id": "surface", "label": L("Surface and colour", "Oberfläche und Farbe")},
    {"id": "copper", "label": L("Copper and stack-up", "Kupfer und Lagenaufbau")},
    {"id": "vias", "label": L("Vias and drilling", "Vias und Bohrungen")},
    {"id": "edge", "label": L("Edges and special processes", "Kanten und Spezialprozesse")},
    {"id": "quality", "label": L("Quality and delivery", "Qualität und Lieferung")},
]
for i, f in enumerate(fields):
    f["order"] = i

# Options other portals (PCBWay, JLCPCB, Elecbits XOR) show that our supplier form does NOT ask.
# They are not shown to customers. Add the question to the next version of the form, get supplier
# answers, then bring the option back. Kept here so the decision is visible and reviewable.
NOT_IN_FORM = [
    {"item": "Product type (Industrial / Aerospace / Medical)", "seenOn": "Elecbits XOR", "why": "No form question. IPC class (FAB-096) is the capability that matters and is shown instead."},
    {"item": "Metal-core structure (core in middle / base on bottom)", "seenOn": "PCBWay", "why": "FAB-110 asks only the maximum board size for aluminium MCPCB."},
    {"item": "Per-material thickness lists (aluminium, copper core)", "seenOn": "PCBWay, JLCPCB", "why": "FAB-017 is asked once for all materials. Aluminium and copper core reuse it (flagged provisional)."},
    {"item": "HDI as a base material", "seenOn": "PCBWay", "why": "In our form HDI is a via build (FAB-050/051), so it is shown under Vias."},
    {"item": "Laminate brand lists (KB6164, Nan Ya NP-140F, S1141 ...)", "seenOn": "JLCPCB", "why": "FAB-006 asks which brands a supplier uses, not a customer choice. Customers choose the grade (FAB-004)."},
    {"item": "Rogers 4003C / 4350B only", "seenOn": "PCBWay", "why": "FAB-118 lists many more RF laminates; all are offered."},
    {"item": "Outer copper 5, 7, 9, 11, 12, 13 oz; inner copper 1.5, 4, 5, 6 oz", "seenOn": "PCBWay", "why": "FAB-020 / FAB-021 list other weights."},
    {"item": "Min hole 0.8 mm and 1.0 mm", "seenOn": "PCBWay", "why": "FAB-048 sizes are 0.10 to 0.30 mm and above."},
    {"item": "Castellated holes: number of edges", "seenOn": "PCBWay", "why": "No form question."},
    {"item": "Partial hard gold (leadless)", "seenOn": "PCBWay", "why": "FAB-112 asks only hard-gold tab thickness."},
    {"item": "4-wire Kelvin test", "seenOn": "PCBWay, JLCPCB", "why": "No form question (FAB-090 lists 100% test, sample test, reports)."},
    {"item": "Appearance quality 'Superb'", "seenOn": "PCBWay", "why": "FAB-096 lists IPC classes. Class 2 / 3 are offered instead."},
    {"item": "Silkscreen technology (high-precision printing)", "seenOn": "PCBWay", "why": "FAB-065/066 ask only minimum line width and text height."},
    {"item": "Paper between boards; box type with logo", "seenOn": "PCBWay", "why": "FAB-095 asks only about the humidity indicator card."},
    {"item": "Inspection / RoHS report as a deliverable", "seenOn": "PCBWay", "why": "FAB-090 asks microsection, ionic contamination and solderability tests instead."},
    {"item": "Exact lead-time days and shipping method choice", "seenOn": "PCBWay, JLCPCB", "why": "Sheet 9 gives standard and express days per service; shipping is handled at quote."},
]
out = {
    "version": 3,
    "source": "Options are linked (xl) to docs/CADLETE_PCB_Supplier_Capability_Form.xlsx via supplier-form.json. Layout from Elecbits XOR, PCBWay and JLCPCB. "
              "German text is AI-drafted and needs native review. provisionalOptions lists reuse a general form answer and need supplier confirmation per material.",
    "groups": groups,
    "fields": fields,
    "notInForm": NOT_IN_FORM,
}
OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
n_opt = sum(len(f.get("options", [])) for f in fields)
n_xl = sum(1 for f in fields for o in f.get("options", []) if "xl" in o)
print(f"{len(fields)} fields, {len(groups)} groups, {n_opt} options ({n_xl} linked to the supplier form) -> {OUT}")
sys.exit(0)
