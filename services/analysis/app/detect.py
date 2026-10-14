"""Layer identification for an uploaded manufacturing package.

Order of evidence, strongest first:
1. Gerber X2 / Excellon ``TF.FileFunction`` attributes inside the file (``via='x2'``)
2. file name and extension conventions of KiCad, Altium, Eagle, OrCAD/Allegro, EasyEDA (``via='filename'``)
3. nothing found: the file is listed as unassigned and the customer can assign it (``via='none'``)

File *kind* (Gerber, Excellon, job file, other) always comes from sniffing the content, never from
the extension, so a Gerber called ``layer_03.dat`` is still found.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Literal

from .safe_zip import StoredFile

Kind = Literal["gerber", "excellon", "jobfile", "model3d", "other"]
Use = Literal["copper", "mask", "silk", "paste", "outline", "drill_pth", "drill_npth", "drill", "other"]
Side = Literal["top", "bottom", "inner", "none"]
Via = Literal["x2", "filename", "manual", "none"]

SNIFF_BYTES = 16 * 1024


@dataclass(frozen=True)
class Role:
    use: Use
    side: Side = "none"
    index: int | None = None  # copper layer number, 1 = top

    def label(self) -> str:
        names = {
            "copper": "Copper", "mask": "Solder mask", "silk": "Silkscreen", "paste": "Paste",
            "outline": "Board outline", "drill_pth": "Drill (plated)", "drill_npth": "Drill (non-plated)",
            "drill": "Drill", "other": "Other",
        }  # fmt: skip
        side = {
            "top": "top",
            "bottom": "bottom",
            "inner": f"inner {self.index}" if self.index else "inner",
            "none": "",
        }[self.side]
        return f"{names[self.use]} {side}".strip()


@dataclass
class DetectedFile:
    name: str
    original: str
    size: int
    kind: Kind
    role: Role | None = None
    via: Via = "none"
    attributes: dict[str, str] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)


def _head(path_bytes: bytes) -> str:
    return path_bytes[:SNIFF_BYTES].decode("latin-1", errors="replace")


_GERBER_FS = re.compile(r"%FS[LTD][AI]X\d+Y\d+\*%")
_X2_ATTR = re.compile(r"(?:^|\n)(?:G04 #@! |%)TF\.([A-Za-z]+),([^*%\n]*)")
_EXC_TOOL = re.compile(r"^T\d+C[\d.]+", re.M)


def sniff_kind(text_head: str, raw_head: bytes) -> Kind:
    if b"\x00" in raw_head[:2048]:
        return "other"
    stripped = text_head.lstrip("\ufeff \t\r\n")
    if stripped.startswith("ISO-10303-21"):  # STEP: the 3D model with components that EDA tools export next to the Gerbers
        return "model3d"
    if stripped.startswith("{") and '"GeneralSpecs"' in text_head:
        return "jobfile"
    if _GERBER_FS.search(text_head) and ("%MO" in text_head or "%ADD" in text_head or "G04" in text_head):
        return "gerber"
    first_lines = [ln.strip() for ln in text_head.splitlines()[:12] if ln.strip()]
    if any(ln == "M48" for ln in first_lines) or (_EXC_TOOL.search(text_head) and "%" in text_head):
        return "excellon"
    return "other"


def x2_attributes(text_head: str) -> dict[str, str]:
    """Collect ``TF.*`` file attributes (Gerber ``G04 #@! TF.`` and Excellon ``; #@! TF.`` forms)."""
    attrs: dict[str, str] = {}
    for m in re.finditer(r"TF\.([A-Za-z]+),([^*\n]*)", text_head):
        attrs.setdefault(m.group(1), m.group(2).strip().rstrip("*"))
    return attrs


def role_from_file_function(value: str) -> Role | None:
    """Parse the value of ``TF.FileFunction`` (everything after the comma)."""
    parts = [p.strip() for p in value.split(",")]
    head = parts[0].lower()
    last = parts[-1].lower() if parts else ""

    def side_of(token: str) -> Side:
        t = token.lower()
        return {"top": "top", "bot": "bottom", "bottom": "bottom", "inr": "inner"}.get(t, "none")

    if head == "copper":
        idx = int(parts[1][1:]) if len(parts) > 1 and re.fullmatch(r"L\d+", parts[1], re.I) else None
        return Role("copper", side_of(parts[2]) if len(parts) > 2 else "none", idx)
    if head == "soldermask":
        return Role("mask", side_of(last))
    if head == "legend":
        return Role("silk", side_of(last))
    if head == "paste":
        return Role("paste", side_of(last))
    if head == "profile":
        return Role("outline")
    if head == "plated":
        return Role("drill_pth")
    if head == "nonplated":
        return Role("drill_npth")
    if head in {
        "other",
        "assemblydrawing",
        "keepout",
        "drillmap",
        "glue",
        "carbonmask",
        "goldmask",
        "peelablemask",
        "vcut",
        "viafill",
        "component",
        "fabrication",
    }:
        return Role("other")
    return None


# ---- filename conventions -------------------------------------------------------------------------

# (regex on lower-case base name, role). First match wins; more specific patterns come first.
_NAME_RULES: list[tuple[re.Pattern[str], Role]] = [
    # KiCad: board-F_Cu.gbr, board-In1_Cu.gbr, board-F_Mask, board-F_SilkS / F_Silkscreen, board-Edge_Cuts, -PTH.drl
    (re.compile(r"[-_.]f[._]cu\b"), Role("copper", "top", 1)),
    (re.compile(r"[-_.]b[._]cu\b"), Role("copper", "bottom")),
    (re.compile(r"[-_.]in(\d+)[._]cu\b"), Role("copper", "inner")),
    (re.compile(r"[-_.]f[._]mask\b"), Role("mask", "top")),
    (re.compile(r"[-_.]b[._]mask\b"), Role("mask", "bottom")),
    (re.compile(r"[-_.]f[._]silk(s|screen)?\b"), Role("silk", "top")),
    (re.compile(r"[-_.]b[._]silk(s|screen)?\b"), Role("silk", "bottom")),
    (re.compile(r"[-_.]f[._]paste\b"), Role("paste", "top")),
    (re.compile(r"[-_.]b[._]paste\b"), Role("paste", "bottom")),
    (re.compile(r"[-_.]edge[._]cuts\b"), Role("outline")),
    (re.compile(r"[-_.]npth\b"), Role("drill_npth")),
    (re.compile(r"[-_.]pth\b"), Role("drill_pth")),
    # EasyEDA: Gerber_TopLayer.GTL, Gerber_BoardOutline.GKO, Drill_PTH_Through.DRL
    (re.compile(r"toplayer"), Role("copper", "top", 1)),
    (re.compile(r"bottomlayer"), Role("copper", "bottom")),
    (re.compile(r"topsolder"), Role("mask", "top")),
    (re.compile(r"bottomsolder"), Role("mask", "bottom")),
    (re.compile(r"topsilk"), Role("silk", "top")),
    (re.compile(r"bottomsilk"), Role("silk", "bottom")),
    (re.compile(r"toppaste"), Role("paste", "top")),
    (re.compile(r"bottompaste"), Role("paste", "bottom")),
    (re.compile(r"boardoutline"), Role("outline")),
    # documentation layers that some tools export next to the Gerbers (OrangeCrab "Drawing", Altium/KiCad "Assembly" and "Fab")
    (re.compile(r"[-_.](drawings?|dwgs?|assembly|fabrication|user[._]?(drawings|comments))\b"), Role("other")),
    (re.compile(r"drill_npth|npth_through"), Role("drill_npth")),
    (re.compile(r"drill_pth|pth_through"), Role("drill_pth")),
]

# Extension conventions (lower-case, without the dot).
_EXT_RULES: dict[str, Role] = {
    # Protel / Altium
    "gtl": Role("copper", "top", 1), "gbl": Role("copper", "bottom"),
    "gts": Role("mask", "top"), "gbs": Role("mask", "bottom"),
    "gto": Role("silk", "top"), "gbo": Role("silk", "bottom"),
    "gtp": Role("paste", "top"), "gbp": Role("paste", "bottom"),
    "gko": Role("outline"), "gm1": Role("outline"), "gml": Role("outline"),
    "g1": Role("copper", "inner", 2), "g2": Role("copper", "inner", 3), "g3": Role("copper", "inner", 4), "g4": Role("copper", "inner", 5),
    "gp1": Role("copper", "inner", 2), "gp2": Role("copper", "inner", 3),
    # Eagle
    "cmp": Role("copper", "top", 1), "sol": Role("copper", "bottom"),
    "stc": Role("mask", "top"), "sts": Role("mask", "bottom"),
    "plc": Role("silk", "top"), "pls": Role("silk", "bottom"),
    "crc": Role("paste", "top"), "crs": Role("paste", "bottom"),
    "dim": Role("outline"),
    # Drill
    "drl": Role("drill"), "xln": Role("drill"), "drd": Role("drill"), "exc": Role("drill"),
}  # fmt: skip


def role_from_filename(name: str) -> Role | None:
    lower = name.lower()
    base, _, ext = lower.rpartition(".")
    for rx, role in _NAME_RULES:
        m = rx.search(base if base else lower)
        if m:
            if role.use == "copper" and role.side == "inner":
                return Role("copper", "inner", int(m.group(1)) + 1)
            return role
    if ext in _EXT_RULES:
        return _EXT_RULES[ext]
    # Inner layers numbered by extension: Protel ".G1"/".G5" (first inner layer is G1) and the Lion Circuits / EasyEDA style
    # ".G2L"/".G5L" (INNER_2.G2L is copper layer 2). Only the order matters: copper layers are renumbered afterwards.
    m = re.fullmatch(r"g(\d{1,2})(l?)", ext)
    if m:
        n = int(m.group(1))
        return Role("copper", "inner", n if m.group(2) else n + 1)
    return None


def classify(files: list[tuple[StoredFile, bytes]], overrides: dict[str, Role] | None = None) -> list[DetectedFile]:
    """Classify stored files. ``files`` carries the first bytes of each file.

    ``overrides`` maps a stored file name to a role the customer assigned by hand.
    """
    overrides = overrides or {}
    out: list[DetectedFile] = []
    for stored, raw_head in files:
        head = _head(raw_head)
        kind = sniff_kind(head, raw_head)
        det = DetectedFile(name=stored.name, original=stored.original, size=stored.size, kind=kind)
        if kind in {"gerber", "excellon"}:
            det.attributes = x2_attributes(head)
            ff = det.attributes.get("FileFunction")
            role = role_from_file_function(ff) if ff else None
            if role:
                det.role, det.via = role, "x2"
            else:
                role = role_from_filename(stored.name)
                if role:
                    det.role, det.via = role, "filename"
            if kind == "excellon" and det.role is None:
                det.role, det.via = Role("drill"), "filename"
            if det.role is None:
                det.notes.append("Layer not recognised. Please assign it.")
        elif kind == "jobfile":
            try:
                json.loads(raw_head.decode("utf-8", errors="replace")) if len(raw_head) < SNIFF_BYTES else None
            except ValueError:
                det.notes.append("Job file is incomplete.")
        elif kind == "model3d":
            det.notes.append("3D model (STEP). Shown in the 3D view.")
        else:
            det.notes.append("Not a Gerber or drill file. It is kept but not used for the board.")
        if stored.name in overrides and kind in {"gerber", "excellon"}:
            det.role, det.via = overrides[stored.name], "manual"
            det.notes = [n for n in det.notes if "assign" not in n]
        out.append(det)
    _resolve_inner_and_sides(out)
    return out


def _resolve_inner_and_sides(files: list[DetectedFile]) -> None:
    """Give copper layers a stable number and fix bottom copper to be last."""
    copper = [f for f in files if f.role and f.role.use == "copper"]
    if not copper:
        return
    n = len(copper)
    for f in copper:
        assert f.role is not None
        if f.role.side == "top":
            f.role = Role("copper", "top", 1)
        elif f.role.side == "bottom":
            f.role = Role("copper", "bottom", n)
    inner = sorted((f for f in copper if f.role and f.role.side == "inner"), key=lambda f: (f.role.index or 99, f.name))  # type: ignore[union-attr]
    for i, f in enumerate(inner, start=2):
        f.role = Role("copper", "inner", i)


def copper_layer_count(files: list[DetectedFile]) -> int:
    return len([f for f in files if f.role and f.role.use == "copper"])
