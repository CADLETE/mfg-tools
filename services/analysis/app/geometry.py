"""Measurements and rendering built on gerbonara.

Everything here works on files already written to a private session folder and is meant to run
inside the isolated worker (see ``isolation``), because it parses hostile input. The functions
return plain dicts / strings so results cross the process boundary safely.

Layer roles are NOT taken from gerbonara's filename guessing. They come from ``detect``; gerbonara
only reads the file contents.
"""

from __future__ import annotations

import warnings
from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from gerbonara import ExcellonFile, GerberFile
from gerbonara.utils import MM, Inch

from .detect import DetectedFile

SNAP_MM = 0.005  # endpoints closer than this are the same outline vertex
MIL_MM = 0.0254


def _mm(value: float, unit: Any) -> float:
    return MM.convert_from(unit, value) if unit is not MM else value


def _aperture_width_mm(obj: Any) -> float:
    ap = getattr(obj, "aperture", None)
    d = getattr(ap, "diameter", None)
    if d is None:
        return 0.0
    return _mm(float(d), getattr(ap, "unit", getattr(obj, "unit", MM)) or MM)


def _open_gerber(path: Path, notes: list[str]) -> GerberFile | None:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            gf = GerberFile.open(path)
        except Exception as exc:  # noqa: BLE001 - hostile input, any parser error must be contained
            notes.append(f"{path.name}: could not be read as a Gerber file ({type(exc).__name__}).")
            return None
    for w in caught:
        notes.append(f"{path.name}: {w.message}")
    return gf


def _open_excellon(path: Path, notes: list[str]) -> ExcellonFile | None:
    with warnings.catch_warnings(record=True):
        warnings.simplefilter("always")
        try:
            return ExcellonFile.open(path)
        except Exception as exc:  # noqa: BLE001
            notes.append(f"{path.name}: could not be read as a drill file ({type(exc).__name__}).")
            return None


# ---- outline ----------------------------------------------------------------------------------


def _outline_loops(objects: Iterable[Any]) -> list[dict[str, Any]]:
    """Group outline strokes into connected loops. Returns one dict per loop with bbox and closed flag."""
    parent: dict[tuple[int, int], tuple[int, int]] = {}

    def key(x: float, y: float) -> tuple[int, int]:
        return (round(x / SNAP_MM), round(y / SNAP_MM))

    def find(k: tuple[int, int]) -> tuple[int, int]:
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    segs: list[tuple[tuple[int, int], tuple[int, int], tuple[float, float, float, float]]] = []
    for o in objects:
        name = type(o).__name__
        if name not in {"Line", "Arc"}:
            continue
        unit = getattr(o, "unit", MM)
        x1, y1, x2, y2 = (_mm(float(v), unit) for v in (o.x1, o.y1, o.x2, o.y2))
        (bx0, by0), (bx1, by1) = o.bounding_box(MM)
        half = _aperture_width_mm(o) / 2
        box = (bx0 + half, by0 + half, bx1 - half, by1 - half)  # centre-line box
        a, b = key(x1, y1), key(x2, y2)
        parent.setdefault(a, a)
        parent.setdefault(b, b)
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
        segs.append((a, b, box))

    groups: dict[tuple[int, int], dict[str, Any]] = {}
    for a, b, box in segs:
        g = groups.setdefault(find(a), {"deg": Counter(), "box": box})
        g["deg"][a] += 1
        g["deg"][b] += 1
        x0, y0, x1, y1 = g["box"]
        g["box"] = (min(x0, box[0]), min(y0, box[1]), max(x1, box[2]), max(y1, box[3]))
    return [{"box": g["box"], "closed": all(d == 2 for d in g["deg"].values())} for g in groups.values()]


def _contains(outer: tuple[float, float, float, float], inner: tuple[float, float, float, float]) -> bool:
    t = SNAP_MM
    return (
        outer[0] - t <= inner[0] and outer[1] - t <= inner[1] and outer[2] + t >= inner[2] and outer[3] + t >= inner[3]
    )


def measure_outline(objects: Iterable[Any]) -> dict[str, Any]:
    loops = _outline_loops(objects)
    if not loops:
        return {"state": "empty"}
    outer = [
        lp
        for lp in loops
        if not any(lp is not o and _contains(o["box"], lp["box"]) and o["box"] != lp["box"] for o in loops)
    ]
    x0 = min(lp["box"][0] for lp in outer)
    y0 = min(lp["box"][1] for lp in outer)
    x1 = max(lp["box"][2] for lp in outer)
    y1 = max(lp["box"][3] for lp in outer)
    return {
        "state": "ok"
        if all(lp["closed"] for lp in outer) and len(outer) == 1
        else ("open" if not all(lp["closed"] for lp in outer) else "multiple"),
        "x": round(x1 - x0, 3),
        "y": round(y1 - y0, 3),
        "box": [x0, y0, x1, y1],
        "outerLoops": len(outer),
        "innerLoops": len(loops) - len(outer),
    }


# ---- drills -----------------------------------------------------------------------------------


def measure_drills(ex: ExcellonFile, plating: bool | None) -> list[dict[str, Any]]:
    """One entry per tool size: diameter (mm), round holes, slots, plated flag (None = unknown)."""
    groups: dict[float, dict[str, Any]] = {}
    for o in ex.objects:
        tool = getattr(o, "aperture", None)
        d = getattr(tool, "diameter", None)
        if d is None:
            continue
        unit = getattr(tool, "unit", getattr(o, "unit", MM))
        dia = round(_mm(float(d), unit), 3)
        g = groups.setdefault(dia, {"diameterMm": dia, "holes": 0, "slots": 0, "plated": plating})
        if type(o).__name__ == "Flash":
            g["holes"] += 1
        else:
            g["slots"] += 1
    return sorted(groups.values(), key=lambda g: g["diameterMm"])


# ---- copper -----------------------------------------------------------------------------------


def min_track_width_mm(gf: GerberFile) -> float | None:
    """Narrowest drawn track (a stroked line with a round aperture) on a copper layer."""
    widths = []
    for o in gf.objects:
        if type(o).__name__ in {"Line", "Arc"}:
            w = _aperture_width_mm(o)
            if w >= 0.02:
                widths.append(w)
    return round(min(widths), 4) if widths else None


# ---- the whole package ------------------------------------------------------------------------


def analyse(base: Path, files: list[DetectedFile]) -> dict[str, Any]:
    """Measure the package. ``base`` is the session folder holding the stored files."""
    notes: list[str] = []
    result: dict[str, Any] = {
        "copperLayers": len([f for f in files if f.role and f.role.use == "copper"]),
        "outline": {"state": "missing"},
        "drills": [],
        "minTrackMm": None,
        "copperBox": None,
        "notes": notes,
    }

    # outline
    for f in files:
        if f.kind == "gerber" and f.role and f.role.use == "outline":
            gf = _open_gerber(base / f.name, notes)
            if gf is not None:
                result["outline"] = measure_outline(gf.objects)
            break

    # copper: narrowest track and overall extents (used only as a fallback size estimate)
    tracks: list[float] = []
    boxes: list[tuple[float, float, float, float]] = []
    for f in files:
        if f.kind == "gerber" and f.role and f.role.use == "copper":
            gf = _open_gerber(base / f.name, notes)
            if gf is None:
                continue
            w = min_track_width_mm(gf)
            if w is not None:
                tracks.append(w)
            if not gf.is_empty:
                (a, b), (c, d) = gf.bounding_box(MM)
                boxes.append((a, b, c, d))
    result["minTrackMm"] = min(tracks) if tracks else None
    if boxes:
        result["copperBox"] = [
            min(b[0] for b in boxes),
            min(b[1] for b in boxes),
            max(b[2] for b in boxes),
            max(b[3] for b in boxes),
        ]

    # drills
    drills: list[dict[str, Any]] = []
    for f in files:
        if f.kind == "excellon":
            ex = _open_excellon(base / f.name, notes)
            if ex is None:
                continue
            plating = (
                True
                if f.role and f.role.use == "drill_pth"
                else False
                if f.role and f.role.use == "drill_npth"
                else None
            )
            drills.extend(measure_drills(ex, plating))
    result["drills"] = drills
    return result


# ---- board shape for the 3D view ----------------------------------------------------------------


def _outline_segments(objects: Iterable[Any]) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    """Every outline stroke as straight segments in mm (arcs are approximated)."""
    segs: list[tuple[tuple[float, float], tuple[float, float]]] = []
    for o in objects:
        name = type(o).__name__
        if name == "Line":
            parts = [o]
        elif name == "Arc":
            try:
                parts = list(o.approximate(0.02))
            except Exception:  # noqa: BLE001 - a degenerate arc must not break the whole outline
                parts = [o]
        else:
            continue
        for p in parts:
            unit = getattr(p, "unit", MM)
            segs.append(
                ((_mm(float(p.x1), unit), _mm(float(p.y1), unit)), (_mm(float(p.x2), unit), _mm(float(p.y2), unit)))
            )
    return segs


def outline_loops(objects: Iterable[Any]) -> list[dict[str, Any]]:
    """Chain outline strokes into ordered point loops. Each loop: points, closed, hole (inside another loop)."""
    segs = _outline_segments(objects)
    used = [False] * len(segs)
    snap = SNAP_MM

    def near(a: tuple[float, float], b: tuple[float, float]) -> bool:
        return abs(a[0] - b[0]) <= snap and abs(a[1] - b[1]) <= snap

    loops: list[dict[str, Any]] = []
    for i in range(len(segs)):
        if used[i]:
            continue
        used[i] = True
        pts = [segs[i][0], segs[i][1]]
        grew = True
        while grew and not near(pts[0], pts[-1]):
            grew = False
            for j, (a, b) in enumerate(segs):
                if used[j]:
                    continue
                if near(a, pts[-1]):
                    pts.append(b)
                elif near(b, pts[-1]):
                    pts.append(a)
                else:
                    continue
                used[j] = True
                grew = True
                break
        closed = near(pts[0], pts[-1]) and len(pts) > 3
        if closed:
            pts = pts[:-1]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        loops.append(
            {
                "points": [[round(x, 4), round(y, 4)] for x, y in pts],
                "closed": closed,
                "box": (min(xs), min(ys), max(xs), max(ys)),
            }
        )
    for lp in loops:
        lp["hole"] = any(o is not lp and o["box"] != lp["box"] and _contains(o["box"], lp["box"]) for o in loops)
    for lp in loops:
        lp.pop("box")
    return loops


def hole_list(ex: ExcellonFile, plated: bool | None, limit: int = 6000) -> list[list[float]]:
    """Round holes as [x, y, diameter, plated]; slots as [x1, y1, diameter, plated, x2, y2]. Millimetres."""
    out: list[list[float]] = []
    flag = 1.0 if plated else 0.0
    for o in ex.objects:
        if len(out) >= limit:
            break
        tool = getattr(o, "aperture", None)
        d = getattr(tool, "diameter", None)
        if d is None:
            continue
        unit = getattr(tool, "unit", getattr(o, "unit", MM))
        dia = round(_mm(float(d), unit), 3)
        ou = getattr(o, "unit", MM)
        if type(o).__name__ == "Flash":
            out.append([round(_mm(float(o.x), ou), 4), round(_mm(float(o.y), ou), 4), dia, flag])
        else:
            out.append(
                [
                    round(_mm(float(o.x1), ou), 4),
                    round(_mm(float(o.y1), ou), 4),
                    dia,
                    flag,
                    round(_mm(float(o.x2), ou), 4),
                    round(_mm(float(o.y2), ou), 4),
                ]
            )
    return out


def board_geometry(base: Path, files: list[DetectedFile]) -> dict[str, Any]:
    """Outline loops and drill holes for the 3D view. Never raises: a missing piece is simply empty."""
    notes: list[str] = []
    loops: list[dict[str, Any]] = []
    for f in files:
        if f.kind == "gerber" and f.role and f.role.use == "outline":
            gf = _open_gerber(base / f.name, notes)
            if gf is not None:
                loops = outline_loops(gf.objects)
            break
    holes: list[list[float]] = []
    for f in files:
        if f.kind == "excellon":
            ex = _open_excellon(base / f.name, notes)
            if ex is not None:
                plated = (
                    True
                    if f.role and f.role.use == "drill_pth"
                    else False
                    if f.role and f.role.use == "drill_npth"
                    else None
                )
                holes.extend(hole_list(ex, plated))
    return {"loops": loops, "holes": holes}


def render_svg(
    path: Path, kind: str, fg: str, bounds: tuple[float, float, float, float] | None, notes: list[str]
) -> str | None:
    """Render one layer to SVG with a transparent background so layers can be stacked."""
    force = ((bounds[0], bounds[1]), (bounds[2], bounds[3])) if bounds else None
    if kind == "excellon":
        ex = _open_excellon(path, notes)
        return str(ex.to_svg(force_bounds=force, fg=fg, bg="none")) if ex is not None else None
    gf = _open_gerber(path, notes)
    return str(gf.to_svg(force_bounds=force, fg=fg, bg="none")) if gf is not None else None


__all__ = ["Inch", "MM", "analyse", "measure_drills", "measure_outline", "min_track_width_mm", "render_svg"]
