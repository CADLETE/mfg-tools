import json
from pathlib import Path

import pytest

from app.isolation import run_isolated
from app.proposals import board_box, build_facts, build_proposals
from app.safe_zip import extract_zip
from app.spec import CATALOGUE
from app.worker import process_package, to_detected

FIX = Path(__file__).resolve().parents[3] / "fixtures"
EXPECTED = json.loads((FIX / "olimex-esp32-devkit-lipo" / "expected.json").read_text())


def run_on(zip_path: Path, tmp_path: Path):
    files_dir = tmp_path / "files"
    files_dir.mkdir()
    stored = extract_zip(zip_path, files_dir)
    out = run_isolated(
        process_package,
        str(files_dir),
        [s.name for s in stored],
        {s.name: s.original for s in stored},
        {},
        timeout=60,
    )
    files = [to_detected(d) for d in out["files"]]
    return out, files, build_proposals(CATALOGUE, files, out["analysis"])


def test_olimex_rev_d_proposals(tmp_path):
    out, files, props = run_on(FIX / "olimex-esp32-devkit-lipo" / "olimex-esp32-devkit-lipo-rev-d.zip", tmp_path)
    exp = EXPECTED["olimex-rev-d"]

    # green: what the files state firmly
    assert props["layers"].value == 2 and props["layers"].status == "detected" and props["layers"].source == "gerber_x2"
    assert props["sizeX"].value == pytest.approx(exp["boardSizeMm"]["x"], abs=0.05)
    assert props["sizeY"].value == pytest.approx(exp["boardSizeMm"]["y"], abs=0.05)
    assert props["sizeX"].status == "detected"
    # the smallest drill is 0.60 mm, which is in the "above 0.30 mm" bucket of the supplier form (FAB-048)
    assert props["minHole"].value == 0.31 and props["minHole"].status == "detected"

    # yellow: heuristics and partial measurements
    assert props["boardType"].status == "check" and props["boardType"].value == "single"
    assert props["minTrackSpace"].status == "check" and props["minTrackSpace"].value == "5/5"

    # red: nothing in a Gerber-only package says these, so no proposal at all
    for field_id in exp["mustBeRed"]:
        assert field_id not in props, f"{field_id} must stay red"

    facts = build_facts(out["analysis"])
    assert facts.copperLayerCount == 2
    assert facts.boardSizeMm == {"x": pytest.approx(27.94, abs=0.05), "y": pytest.approx(48.26, abs=0.05)}
    assert facts.minDrillMm == pytest.approx(0.6, abs=0.002)
    assert board_box(out["analysis"]) is not None

    layer_ids = {layer["file"]["name"].rsplit("-", 1)[1]: layer for layer in out["layers"]}
    assert layer_ids["F_Cu.gbr"]["hasSvg"] and layer_ids["PTH.drl"]["hasSvg"]
    assert (tmp_path / "svg" / f"{layer_ids['F_Cu.gbr']['id']}.svg").read_text().startswith("<?xml")


def test_missing_outline_makes_size_yellow_with_an_estimate(tmp_path):
    _, _, props = run_on(FIX / "negative" / "olimex-rev-d-missing-outline.zip", tmp_path)
    assert props["sizeX"].status == "check" and "No board outline" in (props["sizeX"].evidence or "")
    assert "boardType" not in props


def test_odd_names_still_give_the_green_facts(tmp_path):
    _, _, props = run_on(FIX / "negative" / "olimex-rev-d-odd-names.zip", tmp_path)
    assert props["layers"].value == 2 and props["layers"].status == "detected"


def test_hostile_worker_input_does_not_crash_the_caller(tmp_path):
    from app.isolation import WorkerFailed

    d = tmp_path / "files"
    d.mkdir()
    (d / "bad.gbr").write_bytes(b"%FSLAX46Y46*%\n%MOMM*%\n" + b"X" * 5000 + b"\x00\xff" * 2000)
    out = run_isolated(process_package, str(d), ["bad.gbr"], {"bad.gbr": "bad.gbr"}, {}, timeout=60)
    assert out["layers"][0]["hasSvg"] in {True, False}  # either parsed or flagged, never an exception
    with pytest.raises(WorkerFailed):
        run_isolated(process_package, str(d / "missing"), ["x"], {}, {}, timeout=30)
