#!/usr/bin/env python3
"""Builds the fixture zips and expected.json from the downloaded source files.

Run:  python3 -I fixtures/build_fixtures.py
Standard library only. The expected values are computed here directly from the raw
Gerber/Excellon text, independently of gerbonara, so they can cross-check the parser.
Zips are written with fixed timestamps so rebuilding gives identical bytes.
"""
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OLIMEX = ROOT / "olimex-esp32-devkit-lipo"
FIXED_TIME = (2023, 10, 2, 14, 6, 0)


def write_zip(path: Path, members: dict[str, bytes]) -> None:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name in sorted(members):
            info = zipfile.ZipInfo(name, FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, members[name])


def outline_bbox_mm(text: str) -> tuple[float, float, float, float]:
    """Bounding box of the draw/flash coordinates in a KiCad Edge.Cuts Gerber (FSLAX46Y46, mm)."""
    assert "%FSLAX46Y46*%" in text and "%MOMM*%" in text, "unexpected Gerber format"
    xs, ys = [], []
    for m in re.finditer(r"^X(-?\d+)Y(-?\d+)D0[123]\*$", text, re.M):
        xs.append(int(m.group(1)) / 1e6)
        ys.append(int(m.group(2)) / 1e6)
    return min(xs), min(ys), max(xs), max(ys)


def excellon_summary(text: str) -> dict:
    """Tool diameters (mm) and hole counts for an inch Excellon file written by KiCad."""
    assert "INCH" in text, "expected an inch drill file"
    tools = {m.group(1): float(m.group(2)) * 25.4 for m in re.finditer(r"^(T\d+)C([\d.]+)$", text, re.M)}
    counts = {t: 0 for t in tools}
    current = None
    in_body = False
    for line in text.splitlines():
        line = line.strip()
        if line == "%":
            in_body = True
            continue
        if not in_body:
            continue
        if re.fullmatch(r"T\d+", line):
            current = line
        elif line.startswith("X") and current:
            counts[current] += 1
    return {t: {"diameterMm": round(tools[t], 3), "holes": counts[t]} for t in sorted(tools)}


def build_olimex(rev: str, folder: str) -> dict:
    src = OLIMEX / folder
    files = {p.name: p.read_bytes() for p in sorted(src.iterdir()) if p.is_file()}
    prefix = f"ESP32-DevKit-Lipo_Rev_{rev}"
    edge = files[f"{prefix}-Edge_Cuts.gbr"].decode()
    x0, y0, x1, y1 = outline_bbox_mm(edge)
    pth = excellon_summary(files[f"{prefix}-PTH.drl"].decode())
    npth = excellon_summary(files[f"{prefix}-NPTH.drl"].decode())
    all_dia = [v["diameterMm"] for d in (pth, npth) for v in d.values() if v["holes"]]
    write_zip(OLIMEX / f"olimex-esp32-devkit-lipo-rev-{rev.lower()}.zip", files)
    return {
        "zip": f"olimex-esp32-devkit-lipo-rev-{rev.lower()}.zip",
        "fileCount": len(files),
        "copperLayers": 2,
        "boardSizeMm": {"x": round(x1 - x0, 3), "y": round(y1 - y0, 3), "toleranceMm": 0.05},
        "platedDrills": pth,
        "nonPlatedDrills": npth,
        "minDrillMm": min(all_dia),
        "minPlatedDrillMm": min(v["diameterMm"] for v in pth.values() if v["holes"]),
        # Not stored in Gerber files, so a Gerber-only upload must leave these red.
        "mustBeRed": ["thickness", "outerCopper", "finish", "maskColor", "silkColor", "quantity", "material"],
    }


def build_negatives(rev_d_files: dict[str, bytes]) -> dict:
    neg = ROOT / "negative"
    neg.mkdir(exist_ok=True)
    out = {}

    no_outline = {k: v for k, v in rev_d_files.items() if "Edge_Cuts" not in k}
    write_zip(neg / "olimex-rev-d-missing-outline.zip", no_outline)
    out["missing-outline"] = {"zip": "negative/olimex-rev-d-missing-outline.zip", "expect": "board size is yellow or red, not green; no error page"}

    # Same data with generic names and no recognisable extension, so layer detection must use the X2 attributes or content.
    odd = {f"layer_{i:02d}.dat": v for i, (k, v) in enumerate(sorted(rev_d_files.items()))}
    write_zip(neg / "olimex-rev-d-odd-names.zip", odd)
    out["odd-names"] = {"zip": "negative/olimex-rev-d-odd-names.zip", "expect": "layers still found through X2 attributes or content; derived fields at most yellow"}

    (neg / "corrupt.zip").write_bytes(b"PK\x03\x04this is not a real zip archive" + b"\x00" * 64)
    out["corrupt"] = {"zip": "negative/corrupt.zip", "expect": "clear error, session falls back to the all-red manual form"}

    write_zip(neg / "no-gerber-files.zip", {"readme.txt": b"hello\n", "notes.pdf": b"%PDF-1.4\n"})
    out["no-gerber"] = {"zip": "negative/no-gerber-files.zip", "expect": "clear 'no Gerber files found' message, manual form"}
    return out


def main() -> None:
    expected = {
        "source": "Computed by fixtures/build_fixtures.py directly from the raw files, independent of gerbonara.",
        "olimex-rev-d": build_olimex("D", "rev-d"),
        "olimex-rev-c": build_olimex("C", "rev-c"),
    }
    rev_d_files = {p.name: p.read_bytes() for p in sorted((OLIMEX / "rev-d").iterdir()) if p.is_file()}
    expected["negative"] = build_negatives(rev_d_files)
    # Rev D with a STEP 3D model (board plus components), the way a KiCad or Altium package often arrives
    step = OLIMEX / "rev-d-3d" / "ESP32-DevKit-Lipo_Rev_D.step"
    if step.exists():
        write_zip(OLIMEX / "olimex-esp32-devkit-lipo-rev-d-with-3d.zip", {**rev_d_files, step.name: step.read_bytes()})
    (OLIMEX / "expected.json").write_text(json.dumps(expected, indent=2) + "\n")
    print(json.dumps({k: v for k, v in expected.items() if k.startswith("olimex")}, indent=2))


if __name__ == "__main__":
    main()
