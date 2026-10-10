"""Runs the shared gate vectors (packages/schema/gate-cases.json) against the Python gate."""

import json
from pathlib import Path

import pytest

from app.models import Proposal
from app.spec import (
    CATALOGUE,
    GateError,
    accept_standard_in_group,
    accept_suggestion,
    can_finalize,
    confirm_detected_in_group,
    confirm_field,
    edit_field,
    gate_report,
    init_state,
    reopen_field,
    visible_fields,
)

CASES = json.loads((Path(__file__).resolve().parents[3] / "packages" / "schema" / "gate-cases.json").read_text())
NOW = CASES["now"]


def confirm_all(state):
    for g in CATALOGUE["groups"]:
        state = confirm_detected_in_group(CATALOGUE, state, g["id"], NOW)
    for _ in range(200):
        remaining = gate_report(CATALOGUE, state).remaining
        if not remaining:
            break
        fid = remaining[0]
        state = (
            confirm_field(CATALOGUE, state, fid, NOW)
            if state[fid].value is not None
            else accept_suggestion(CATALOGUE, state, fid, NOW)
        )
    return state


def run(state, step):
    op, *args = step
    match op:
        case "confirmGroup":
            return confirm_detected_in_group(CATALOGUE, state, args[0], NOW)
        case "acceptStandard":
            return accept_standard_in_group(CATALOGUE, state, args[0], NOW)
        case "edit":
            return edit_field(CATALOGUE, state, args[0], args[1], NOW)
        case "editFails":
            with pytest.raises(GateError):
                edit_field(CATALOGUE, state, args[0], args[1], NOW)
            return state
        case "confirm":
            return confirm_field(CATALOGUE, state, args[0], NOW)
        case "accept":
            return accept_suggestion(CATALOGUE, state, args[0], NOW)
        case "reopen":
            return reopen_field(state, args[0])
        case "confirmAll":
            return confirm_all(state)
    raise AssertionError(f"unknown op {op}")


@pytest.mark.parametrize("case", CASES["cases"], ids=[c["name"] for c in CASES["cases"]])
def test_shared_vector(case):
    state = init_state(CATALOGUE, {k: Proposal(**v) for k, v in case["proposals"].items()})
    for step in case["steps"]:
        state = run(state, step)
    e = case["expect"]
    report = gate_report(CATALOGUE, state)
    vis = [f["id"] for f in visible_fields(CATALOGUE, state)]
    if "confirmed" in e:
        assert report.confirmed == e["confirmed"]
    if "remaining" in e:
        assert sorted(report.remaining) == sorted(e["remaining"])
    for fid in e.get("remainingIncludes", []):
        assert fid in report.remaining
    for fid in e.get("visibleIncludes", []):
        assert fid in vis
    for fid in e.get("visibleExcludes", []):
        assert fid not in vis
    for fid in e.get("confirmedIds", []):
        assert state[fid].confirmed is not None, fid
    for fid in e.get("unconfirmedIds", []):
        assert state[fid].confirmed is None, fid
    for fid, v in e.get("values", {}).items():
        assert state[fid].value == v, fid
    for fid, v in e.get("sources", {}).items():
        assert state[fid].source == v, fid
    if "canFinalize" in e:
        assert can_finalize(CATALOGUE, state, True) == e["canFinalize"]["withTick"]
        assert can_finalize(CATALOGUE, state, False) == e["canFinalize"]["withoutTick"]
