"""Work that runs inside the isolated child process: classify, measure and render a stored package."""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any

from .detect import DetectedFile, Role, classify
from .geometry import analyse, board_geometry, render_svg
from .proposals import board_box
from .safe_zip import StoredFile

HEAD_BYTES = 16 * 1024

COLORS = {
    ("copper", "top"): "#D9A441",
    ("copper", "bottom"): "#5E8FD6",
    ("copper", "inner"): "#9B7BD0",
    ("mask", "top"): "#2E9E5B",
    ("mask", "bottom"): "#2E9E5B",
    ("silk", "top"): "#F4F4F4",
    ("silk", "bottom"): "#E4E4E4",
    ("paste", "top"): "#A7ADB5",
    ("paste", "bottom"): "#A7ADB5",
    ("outline", "none"): "#E8251A",
    ("drill_pth", "none"): "#0F1117",
    ("drill_npth", "none"): "#0F1117",
    ("drill", "none"): "#0F1117",
}


def process_package(
    base: str, names: list[str], originals: dict[str, str], overrides: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    """Classify the files in ``base``, measure them and render one SVG per drawable layer into ``base/../svg``."""
    root = Path(base)
    stored: list[tuple[StoredFile, bytes]] = []
    for name in sorted(names):
        p = root / name
        data = p.read_bytes()[:HEAD_BYTES]
        stored.append((StoredFile(name=name, original=originals.get(name, name), size=p.stat().st_size, path=p), data))
    ov = {n: Role(**r) for n, r in overrides.items()}
    files = classify(stored, ov)
    analysis = analyse(root, files)
    box = board_box(analysis)
    bounds = (box[0] - 1.0, box[1] - 1.0, box[2] + 1.0, box[3] + 1.0) if box else None

    svg_dir = root.parent / "svg"
    svg_dir.mkdir(exist_ok=True)
    layers: list[dict[str, Any]] = []
    for i, f in enumerate(files, start=1):
        lid = f"L{i:02d}"
        svg_ok = False
        color = None
        if f.kind in {"gerber", "excellon"} and f.role and f.role.use != "other" and bounds:
            color = COLORS.get((f.role.use, f.role.side)) or COLORS.get((f.role.use, "none"))
            if color:
                notes: list[str] = []
                svg = render_svg(root / f.name, f.kind, color, bounds, notes)
                if svg:
                    (svg_dir / f"{lid}.svg").write_text(svg, encoding="utf-8")
                    svg_ok = True
                else:
                    f.notes.extend(notes)
        layers.append(
            {
                "id": lid,
                "file": asdict(f),
                "hasSvg": svg_ok,
                "color": color,
            }
        )
    return {
        "files": [asdict(f) for f in files],
        "layers": layers,
        "analysis": analysis,
        "bounds": list(bounds) if bounds else None,
        "board": board_geometry(root, files),
    }


def to_detected(d: dict[str, Any]) -> DetectedFile:
    role = d.get("role")
    return DetectedFile(
        name=d["name"],
        original=d["original"],
        size=d["size"],
        kind=d["kind"],
        role=Role(**role) if role else None,
        via=d["via"],
        attributes=d.get("attributes", {}),
        notes=list(d.get("notes", [])),
    )
