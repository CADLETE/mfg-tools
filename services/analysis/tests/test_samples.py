"""Every sample pack listed in fixtures/samples/manifest.json loads through the real pipeline and agrees with the
measurements in Quote_Dataset_Index.xlsx (layer count, board size, smallest drill). Packs are built by
fixtures/samples/build_samples.py; a pack that has not been built is skipped, not failed."""

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3] / "fixtures" / "samples"
MANIFEST = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))["samples"] if (ROOT / "manifest.json").exists() else []
BUILT = [m for m in MANIFEST if (ROOT / "packs" / f"{m['id']}.zip").is_file()]

# The dataset measures the whole Gerber stack, we measure the board outline (the CAM convention). They agree to about a
# stroke width, except where the dataset's number is not the board (OrangeCrab: stray artwork outside the outline).
SIZE_TOLERANCE_MM = 0.6
SIZE_EXCEPTIONS = {"orangecrab"}


def test_ten_complex_samples_are_listed():
    assert len(MANIFEST) == 10
    assert min(m["layers"] for m in MANIFEST) == 4 and max(m["layers"] for m in MANIFEST) == 8


@pytest.mark.parametrize("m", BUILT, ids=[m["id"] for m in BUILT])
def test_sample_loads_and_matches_the_dataset(client, m):
    r = client.post(f"/api/sessions/from-sample/{m['id']}")
    assert r.status_code == 200, r.text
    v = r.json()
    f = v["facts"]
    assert f["copperLayerCount"] == m["layers"]
    assert v["state"]["layers"]["value"] == m["layers"]
    assert any(layer["svgUrl"] for layer in v["layers"])
    assert not [layer for layer in v["layers"] if layer["kind"] in {"gerber", "excellon"} and not layer["role"]], "every Gerber and drill file must be recognised"
    if m["size"] and m["id"] not in SIZE_EXCEPTIONS:
        sx, sy = sorted([f["boardSizeMm"]["x"], f["boardSizeMm"]["y"]])
        ex, ey = sorted(m["size"])
        assert abs(sx - ex) < SIZE_TOLERANCE_MM and abs(sy - ey) < SIZE_TOLERANCE_MM, (f["boardSizeMm"], m["size"])
    if m["drill"]:
        assert abs(f["minDrillMm"] - m["drill"]) < 0.01


def test_easyduino_sample_carries_a_step_model(client):
    if not any(m["id"] == "easyduino-esp32s3" for m in BUILT):
        pytest.skip("pack not built")
    v = client.post("/api/sessions/from-sample/easyduino-esp32s3").json()
    assert v["model3d"] is not None and v["model3d"]["size"] > 10_000_000


def test_samples_endpoint_lists_the_packs_with_a_one_line_tag(client):
    listed = {s["id"]: s for s in client.get("/api/samples").json()}
    for m in BUILT:
        assert listed[m["id"]]["tag"] and listed[m["id"]]["layers"] == m["layers"]
        assert "path" not in listed[m["id"]]
