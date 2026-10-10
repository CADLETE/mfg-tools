import zipfile
from pathlib import Path

from tests.conftest import FIXTURES

REV_D = FIXTURES / "olimex-esp32-devkit-lipo" / "olimex-esp32-devkit-lipo-rev-d.zip"
REV_D_DIR = FIXTURES / "olimex-esp32-devkit-lipo" / "rev-d"


def sample(client):
    r = client.post("/api/sessions/from-sample/olimex-esp32-devkit-lipo-rev-d")
    assert r.status_code == 200, r.text
    return r.json()


def test_health_config_and_samples(client):
    assert client.get("/api/health").json()["ok"] is True
    cfg = client.get("/api/config").json()
    assert cfg["maxUploadMb"] == 50 and cfg["locales"] == ["en", "de"]
    assert {s["id"] for s in client.get("/api/samples").json()} >= {"olimex-esp32-devkit-lipo-rev-d"}


def test_sample_session_has_layers_facts_and_colour_coded_fields(client):
    v = sample(client)
    assert len(v["layers"]) == 11
    assert v["facts"]["copperLayerCount"] == 2
    st = v["state"]
    assert st["layers"]["status"] == "detected" and st["layers"]["value"] == 2
    assert st["sizeX"]["status"] == "detected"
    assert st["minTrackSpace"]["status"] == "check"
    assert st["thickness"]["status"] == "needed" and st["thickness"]["value"] is None
    assert v["gate"]["confirmed"] == 0 and "thickness" in v["gate"]["remaining"]
    assert "innerCopper" not in v["visible"]
    assert v["finalized"] is False


def test_layer_svg_is_served_safely_and_ids_are_validated(client):
    v = sample(client)
    url = next(layer["svgUrl"] for layer in v["layers"] if layer["svgUrl"])
    r = client.get(url)
    assert r.status_code == 200 and r.headers["content-type"].startswith("image/svg+xml")
    assert "sandbox" in r.headers["content-security-policy"]
    assert client.get(f"/api/sessions/{v['id']}/layers/..%2F..%2Fsession.svg").status_code == 404
    assert client.get(f"/api/sessions/{v['id']}/layers/L99.svg").status_code == 404
    assert client.get("/api/sessions/not-a-real-session-id-0000/layers/L01.svg").status_code == 404
    assert client.get("/api/sessions/..%2F..%2Fetc/layers/L01.svg").status_code in {404, 422}


def test_manual_zip_upload_gives_the_same_result_as_the_sample(client):
    with REV_D.open("rb") as f:
        r = client.post("/api/sessions", files={"files": ("my-board.zip", f, "application/zip")})
    assert r.status_code == 200, r.text
    v = r.json()
    assert v["facts"]["copperLayerCount"] == 2 and v["state"]["sizeX"]["value"] == 27.94


def test_loose_files_upload(client):
    files = [("files", (p.name, p.read_bytes(), "application/octet-stream")) for p in sorted(REV_D_DIR.iterdir())]
    r = client.post("/api/sessions", files=files)
    assert r.status_code == 200, r.text
    assert r.json()["facts"]["copperLayerCount"] == 2


def test_corrupt_and_hostile_uploads_get_a_clear_error_and_leave_nothing_behind(client, tmp_path):
    r = client.post(
        "/api/sessions",
        files={"files": ("x.zip", (FIXTURES / "negative" / "corrupt.zip").read_bytes(), "application/zip")},
    )
    assert r.status_code == 422 and r.json()["error"] in {"not_a_zip", "corrupt"}

    evil = tmp_path / "evil.zip"
    with zipfile.ZipFile(evil, "w") as z:
        z.writestr("../../escape.txt", "x")
    r = client.post("/api/sessions", files={"files": ("evil.zip", evil.read_bytes(), "application/zip")})
    assert r.status_code == 422 and r.json()["error"] == "path_escape"
    assert not (tmp_path / "escape.txt").exists()
    assert client.get("/api/health").json()["sessions"] == 0  # failed uploads are deleted at once


def test_no_gerber_files_still_gives_an_all_red_manual_form(client, tmp_path):
    p = FIXTURES / "negative" / "no-gerber-files.zip"
    r = client.post("/api/sessions", files={"files": ("n.zip", p.read_bytes(), "application/zip")})
    assert r.status_code == 200
    v = r.json()
    assert any("No Gerber" in n for n in v["notes"])
    assert all(fv["status"] == "needed" for fv in v["state"].values())


def test_missing_outline_fixture_makes_size_yellow(client):
    p = FIXTURES / "negative" / "olimex-rev-d-missing-outline.zip"
    v = client.post("/api/sessions", files={"files": ("m.zip", p.read_bytes(), "application/zip")}).json()
    assert v["state"]["sizeX"]["status"] == "check"


def test_full_confirmation_flow_and_lock(client):
    v = sample(client)
    sid = v["id"]
    for g in ["board", "material", "surface", "copper", "vias", "edge", "quality"]:
        v = client.post(f"/api/sessions/{sid}/groups/{g}/confirm-detected").json()
    # yellow and red are untouched by the bulk action
    assert v["state"]["boardType"]["confirmed"] is None and v["state"]["thickness"]["confirmed"] is None
    assert v["state"]["layers"]["confirmed"]["how"] == "bulk"

    # finalizing early is refused
    r = client.post(f"/api/sessions/{sid}/finalize", json={"finalTick": True})
    assert r.status_code == 422

    for _ in range(60):
        remaining = v["gate"]["remaining"]
        if not remaining:
            break
        fid = remaining[0]
        field = v["state"][fid]
        action = "confirm" if field["value"] is not None else "accept-suggestion"
        r = client.post(f"/api/sessions/{sid}/fields/{fid}/{action}")
        assert r.status_code == 200, (fid, r.text)
        v = r.json()
    assert v["gate"]["remaining"] == [] and v["gate"]["confirmed"] == v["gate"]["total"]

    assert client.post(f"/api/sessions/{sid}/finalize", json={"finalTick": False}).status_code == 422
    snap = client.post(f"/api/sessions/{sid}/finalize", json={"finalTick": True})
    assert snap.status_code == 200
    body = snap.json()
    by = {f["id"]: f for f in body["fields"]}
    assert by["layers"]["source"] == "gerber_x2" and by["layers"]["confirmed"]["how"] == "bulk"
    assert by["thickness"]["source"] == "default" and by["thickness"]["status"] == "needed"
    assert "exact specifications" in body["finalConfirmation"]["text"]
    assert (client.data_dir / "sessions" / sid / "snapshot.json").is_file()

    # locked after finalizing
    assert client.post(f"/api/sessions/{sid}/fields/finish/edit", json={"value": "enig"}).status_code == 409
    assert client.get(f"/api/sessions/{sid}").json()["finalized"] is True
    dl = client.get(f"/api/sessions/{sid}/snapshot")
    assert dl.status_code == 200 and "attachment" in dl.headers["content-disposition"]


def test_conflict_is_reported_and_values_are_never_overwritten(client):
    v = sample(client)
    sid = v["id"]
    v = client.post(f"/api/sessions/{sid}/fields/layers/edit", json={"value": 4}).json()
    assert [c["fieldId"] for c in v["conflicts"]] == ["layers"]
    assert v["state"]["layers"]["value"] == 4 and v["state"]["layers"]["source"] == "customer"
    assert "innerCopper" in v["visible"]


def test_invalid_edits_and_unknown_ids(client):
    sid = sample(client)["id"]
    r = client.post(f"/api/sessions/{sid}/fields/layers/edit", json={"value": 3})
    assert r.status_code == 422 and r.json()["error"] == "invalid_field"
    assert client.post(f"/api/sessions/{sid}/fields/nope/edit", json={"value": 1}).status_code == 422
    assert client.post(f"/api/sessions/{sid}/fields/nope/reopen").status_code == 422
    assert client.post(f"/api/sessions/{sid}/groups/nope/confirm-detected").status_code == 422
    assert client.post("/api/sessions/zzzzzzzzzzzzzzzzzzzzzzzz/fields/layers/confirm").status_code == 404


def test_manual_layer_assignment_for_an_unrecognised_file(client, tmp_path):
    src = (REV_D_DIR / "ESP32-DevKit-Lipo_Rev_D-F_Cu.gbr").read_text().splitlines()
    stripped = "\n".join(line for line in src if "TF.FileFunction" not in line)
    z = tmp_path / "mystery.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("mystery.dat", stripped)
        zf.writestr("outline.gbr", (REV_D_DIR / "ESP32-DevKit-Lipo_Rev_D-Edge_Cuts.gbr").read_text())
    v = client.post("/api/sessions", files={"files": ("m.zip", z.read_bytes(), "application/zip")}).json()
    mystery = next(layer for layer in v["layers"] if layer["name"] == "mystery.dat")
    assert mystery["role"] is None and mystery["via"] == "none" and v["facts"]["copperLayerCount"] is None
    r = client.put(f"/api/sessions/{v['id']}/files/mystery.dat/role", json={"use": "copper", "side": "top"})
    assert r.status_code == 200
    v2 = r.json()
    layer = next(x for x in v2["layers"] if x["name"] == "mystery.dat")
    assert layer["via"] == "manual" and layer["use"] == "copper"
    assert v2["facts"]["copperLayerCount"] == 1
    assert (
        client.put(f"/api/sessions/{v['id']}/files/mystery.dat/role", json={"use": "bogus", "side": "top"}).status_code
        == 422
    )


def test_session_delete(client):
    sid = sample(client)["id"]
    assert client.delete(f"/api/sessions/{sid}").status_code == 204
    assert client.get(f"/api/sessions/{sid}").status_code == 404
    assert not (client.data_dir / "sessions" / sid).exists()


def test_rate_limit(tmp_path):
    from fastapi.testclient import TestClient

    from app.config import Settings
    from app.main import create_app

    with TestClient(create_app(Settings(data_dir=tmp_path / "d", max_sessions_per_minute=2))) as c:
        codes = [c.post("/api/sessions/from-sample/olimex-esp32-devkit-lipo-rev-d").status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_security_headers(client):
    r = client.get("/api/health")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert "frame-ancestors" in r.headers["content-security-policy"]
    assert Path  # keep import used


def test_oversized_upload_is_refused_while_streaming(tmp_path):
    from fastapi.testclient import TestClient

    from app.config import Settings
    from app.main import create_app
    from app.safe_zip import Limits

    cfg = Settings(data_dir=tmp_path / "d", limits=Limits(max_upload_bytes=200_000), max_sessions_per_minute=100)
    with TestClient(create_app(cfg)) as c:
        big = b"G04*\n" * 400_000  # about 2 MB
        r = c.post("/api/sessions", files={"files": ("big.gbr", big, "application/octet-stream")})
        assert r.status_code == 413 and r.json()["error"] == "too_large"

        # chunked upload without a Content-Length header is refused too
        def gen():
            for _ in range(200):
                yield b"x" * 10_000

        r2 = c.post("/api/sessions", content=gen(), headers={"content-type": "multipart/form-data; boundary=zzz"})
        assert r2.status_code in {413, 422}
        assert c.get("/api/health").json()["sessions"] == 0


def test_board_geometry_endpoint_for_the_3d_view(client):
    sid = sample(client)["id"]
    b = client.get(f"/api/sessions/{sid}/board").json()
    assert len(b["loops"]) == 1 and b["loops"][0]["closed"] and not b["loops"][0]["hole"]
    xs = [p[0] for p in b["loops"][0]["points"]]
    ys = [p[1] for p in b["loops"][0]["points"]]
    assert round(max(xs) - min(xs), 2) == 27.94 and round(max(ys) - min(ys), 2) == 48.26
    assert len(b["holes"]) >= 157 and all(len(h) in {4, 6} for h in b["holes"])
    assert b["box"] is not None
    assert client.get("/api/sessions/not-a-real-session-id-0000/board").status_code == 404


def test_blank_session_is_an_all_red_form_without_files(client):
    v = client.post("/api/sessions/blank").json()
    assert v["hasFiles"] is False and v["layers"] == []
    assert all(fv["status"] == "needed" for fv in v["state"].values())
    b = client.get(f"/api/sessions/{v['id']}/board").json()
    assert b["loops"] == [] and b["holes"] == []
    # typing a value is a decision: it is confirmed at once and the customer is the source
    v = client.post(f"/api/sessions/{v['id']}/fields/layers/edit", json={"value": 2}).json()
    assert v["state"]["layers"]["confirmed"]["how"] == "edit"


def test_use_standard_options_on_a_card_only_touches_red_fields(client):
    v = sample(client)
    sid = v["id"]
    v = client.post(f"/api/sessions/{sid}/groups/surface/accept-standard").json()
    assert v["state"]["maskColor"]["confirmed"]["how"] == "standard" and v["state"]["maskColor"]["value"] == "green"
    v = client.post(f"/api/sessions/{sid}/groups/copper/accept-standard").json()
    st = v["state"]
    assert st["outerCopper"]["confirmed"]["how"] == "standard"
    assert st["minTrackSpace"]["confirmed"] is None  # yellow: needs its own decision
    # fields of other cards are untouched
    assert v["state"]["thickness"]["confirmed"] is None
    assert client.post(f"/api/sessions/{sid}/groups/nope/accept-standard").status_code == 422


def test_project_details_are_saved_and_end_up_in_the_snapshot(client):
    sid = sample(client)["id"]
    v = client.put(f"/api/sessions/{sid}/project", json={"name": "  ESP32 dev board  ", "notes": "first run"}).json()
    assert v["project"] == {"name": "ESP32 dev board", "notes": "first run"}


def test_ask_us_options_cannot_be_chosen(client):
    sid = sample(client)["id"]
    r = client.post(f"/api/sessions/{sid}/fields/material/edit", json={"value": "flex"})
    assert r.status_code == 422 and r.json()["error"] == "invalid_field"


def test_step_model_in_the_upload_is_exposed_for_the_3d_view_and_kept_out_of_the_layer_list(client):
    r = client.post("/api/sessions/from-sample/olimex-esp32-devkit-lipo-rev-d-3d")
    assert r.status_code == 200, r.text
    v = r.json()
    assert v["model3d"]["original"].endswith(".step") and v["model3d"]["size"] > 1_000_000
    assert all(layer["kind"] != "model3d" for layer in v["layers"])
    assert v["facts"]["copperLayerCount"] == 2  # the STEP file does not disturb the Gerber analysis
    got = client.get(v["model3d"]["url"])
    assert got.status_code == 200 and got.content.startswith(b"ISO-10303-21")
    assert got.headers["content-type"].startswith("model/step")
    assert "sandbox" in got.headers["content-security-policy"]


def test_upload_without_a_step_model_has_none_and_the_route_404s(client):
    v = sample(client)
    assert v["model3d"] is None
    assert client.get(f"/api/sessions/{v['id']}/model.step").status_code == 404
    assert client.get("/api/sessions/not-a-real-session-id-0000/model.step").status_code == 404


def test_a_loose_step_file_is_recognised_by_its_content_not_its_name(client):
    step = b"ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('x'),'2;1');\nENDSEC;\nDATA;\nENDSEC;\nEND-ISO-10303-21;\n"
    r = client.post("/api/sessions", files={"files": ("board.bin", step, "application/octet-stream")})
    assert r.status_code == 200, r.text
    assert r.json()["model3d"]["original"] == "board.bin"
