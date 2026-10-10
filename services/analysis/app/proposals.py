"""Turns measurements into spec proposals with a green / yellow / red status.

Rules (see docs/DEVELOPMENT_PLAN.md section 5):
* green  (detected): read from structured data with a strong signal and no doubt
* yellow (check):    derived by heuristic, estimated, or only partly measured
* red    (needed):   not in the files at all. No proposal is made; the form shows a suggestion instead.
"""

from __future__ import annotations

from typing import Any

from .detect import DetectedFile
from .models import DesignFacts, Proposal
from .spec import Catalogue, get_field, largest_option_at_most

MIL_MM = 0.0254


def _fmt(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".") if v != int(v) else str(int(v))


def _opts(cat: Catalogue, field_id: str) -> list[Any]:
    return [o["value"] for o in get_field(cat, field_id).get("options", [])]


def build_facts(analysis: dict[str, Any]) -> DesignFacts:
    outline = analysis.get("outline", {})
    size = {"x": outline["x"], "y": outline["y"]} if outline.get("state") in {"ok", "open", "multiple"} else None
    drills = [d["diameterMm"] for d in analysis.get("drills", [])]
    return DesignFacts(
        copperLayerCount=analysis.get("copperLayers") or None,
        boardSizeMm=size,
        minDrillMm=round(min(drills), 3) if drills else None,
    )


def board_box(analysis: dict[str, Any]) -> list[float] | None:
    outline = analysis.get("outline", {})
    if outline.get("box"):
        return list(outline["box"])
    return analysis.get("copperBox")


def build_proposals(cat: Catalogue, files: list[DetectedFile], analysis: dict[str, Any]) -> dict[str, Proposal]:
    props: dict[str, Proposal] = {}
    copper = [f for f in files if f.role and f.role.use == "copper"]

    # layers
    count = len(copper)
    if count and count in _opts(cat, "layers"):
        all_x2 = all(f.via == "x2" for f in copper)
        all_known = all(f.via in {"x2", "filename"} for f in copper)
        props["layers"] = Proposal(
            value=count,
            source="gerber_x2" if all_x2 else "filename",
            evidence=f"{count} copper layer file{'s' if count != 1 else ''} found: "
            + ", ".join(f.name for f in copper),
            status="detected" if all_x2 or (all_known and count <= 2) else "check",
        )

    # size and board type
    outline = analysis.get("outline", {})
    state = outline.get("state")
    outline_file = next((f for f in files if f.role and f.role.use == "outline"), None)
    if state in {"ok", "open", "multiple"} and outline_file:
        x, y = outline["x"], outline["y"]
        note = {
            "ok": "",
            "open": " The outline is not a closed shape, so please check it.",
            "multiple": " Several separate outlines were found, so please check it.",
        }[state]
        status = "detected" if state == "ok" else "check"
        ev = f"Board outline ({outline_file.name}): {_fmt(x)} x {_fmt(y)} mm.{note}"
        props["sizeX"] = Proposal(value=x, source="gerber_geometry", evidence=ev, status=status)
        props["sizeY"] = Proposal(value=y, source="gerber_geometry", evidence=ev, status=status)
        if state == "multiple":
            props["boardType"] = Proposal(
                value="panel_customer",
                source="gerber_geometry",
                evidence=f"{outline.get('outerLoops')} separate board outlines found, so this looks like a panel.",
                status="check",
            )
        elif state == "ok":
            props["boardType"] = Proposal(
                value="single",
                source="gerber_geometry",
                evidence="One closed board outline found. Please confirm these are single boards, not a panel.",
                status="check",
            )
    elif analysis.get("copperBox"):
        x0, y0, x1, y1 = analysis["copperBox"]
        x, y = round(x1 - x0, 3), round(y1 - y0, 3)
        ev = (
            f"No board outline layer found. Estimated from the copper extents: {_fmt(x)} x {_fmt(y)} mm. "
            "Please check it."
        )
        props["sizeX"] = Proposal(value=x, source="gerber_geometry", evidence=ev, status="check")
        props["sizeY"] = Proposal(value=y, source="gerber_geometry", evidence=ev, status="check")

    # smallest hole tier
    drills = analysis.get("drills", [])
    if drills:
        smallest = min(d["diameterMm"] for d in drills)
        tier = largest_option_at_most([v for v in _opts(cat, "minHole") if v != "none"], smallest + 1e-6)
        roles_known = all(d["plated"] is not None for d in drills)
        if tier is not None:
            props["minHole"] = Proposal(
                value=tier,
                source="drill_file",
                evidence=f"Smallest hole in the drill files is {_fmt(smallest)} mm, which fits the {tier} mm tier.",
                status="detected" if roles_known else "check",
            )
        else:
            props["minHole"] = Proposal(
                value=min(v for v in _opts(cat, "minHole") if v != "none"),
                source="drill_file",
                evidence=f"Smallest hole is {_fmt(smallest)} mm, below our smallest tier. Please check.",
                status="check",
            )

    # track / spacing
    track = analysis.get("minTrackMm")
    if track:
        mil = track / MIL_MM
        tiers = [float(v.split("/")[0]) for v in _opts(cat, "minTrackSpace")]  # option values look like "3.5/3.5"
        pick = largest_option_at_most(tiers, mil + 0.05)
        chosen = pick if pick is not None else min(tiers)
        value = f"{chosen:g}/{chosen:g}"
        props["minTrackSpace"] = Proposal(
            value=value,
            source="gerber_geometry",
            evidence=(
                f"Narrowest track found is {mil:.1f} mil ({_fmt(track)} mm). "
                "The gap between copper was not measured, so please check it."
            ),
            status="check",
        )
    return props
