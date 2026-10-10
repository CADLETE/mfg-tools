import json
from pathlib import Path

import pytest

from app.detect import classify
from app.geometry import analyse
from app.safe_zip import StoredFile, extract_zip

FIXTURES = Path(__file__).resolve().parents[3] / "fixtures" / "olimex-esp32-devkit-lipo"
EXPECTED = json.loads((FIXTURES / "expected.json").read_text())


def detected(folder: Path):
    items = []
    for p in sorted(folder.iterdir()):
        data = p.read_bytes()
        items.append((StoredFile(name=p.name, original=p.name, size=len(data), path=p), data[:16384]))
    return classify(items)


@pytest.mark.parametrize(("folder", "key"), [("rev-d", "olimex-rev-d"), ("rev-c", "olimex-rev-c")])
def test_olimex_measurements_match_independent_expected_values(folder, key):
    exp = EXPECTED[key]
    res = analyse(FIXTURES / folder, detected(FIXTURES / folder))
    assert res["copperLayers"] == exp["copperLayers"]
    assert res["outline"]["state"] == "ok"
    tol = exp["boardSizeMm"]["toleranceMm"]
    assert res["outline"]["x"] == pytest.approx(exp["boardSizeMm"]["x"], abs=tol)
    assert res["outline"]["y"] == pytest.approx(exp["boardSizeMm"]["y"], abs=tol)
    assert min(d["diameterMm"] for d in res["drills"]) == pytest.approx(exp["minDrillMm"], abs=0.002)
    plated = [d for d in res["drills"] if d["plated"] is True]
    exp_plated_holes = sum(v["holes"] for v in exp["platedDrills"].values())
    assert sum(d["holes"] for d in plated) == exp_plated_holes
    assert res["minTrackMm"] == pytest.approx(0.127, abs=0.001)  # 5 mil tracks on this board


def test_missing_outline_is_reported_not_guessed(tmp_path):
    stored = extract_zip(FIXTURES.parent / "negative" / "olimex-rev-d-missing-outline.zip", tmp_path)
    files = classify([(s, s.path.read_bytes()[:16384]) for s in stored])
    res = analyse(tmp_path, files)
    assert res["outline"]["state"] == "missing"
    assert res["copperBox"] is not None
