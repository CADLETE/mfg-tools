"""The golden session JSON is shared with the TypeScript tests. If the API shape changes, this fails until the golden
file is regenerated (UPDATE_GOLDEN=1 pytest tests/test_contract.py) and the TypeScript schema is updated to match."""

import json
import os
from pathlib import Path

GOLDEN = Path(__file__).resolve().parents[3] / "packages" / "schema" / "test" / "golden" / "session-olimex-rev-d.json"
GID = "GOLDEN_SESSION_ID_0000000000"


def normalised(view: dict) -> dict:
    view = json.loads(json.dumps(view))
    sid = view["id"]
    view["id"], view["createdAt"] = GID, "2026-01-01T00:00:00Z"
    for layer in view["layers"]:
        if layer["svgUrl"]:
            layer["svgUrl"] = layer["svgUrl"].replace(sid, GID)
    return view


def test_session_view_matches_golden(client):
    view = normalised(client.post("/api/sessions/from-sample/olimex-esp32-devkit-lipo-rev-d").json())
    text = json.dumps(view, indent=1, sort_keys=True)
    if os.environ.get("UPDATE_GOLDEN"):
        GOLDEN.write_text(text)
    assert json.loads(GOLDEN.read_text()) == view, (
        "API response changed. Regenerate the golden file and update the TS schema."
    )
