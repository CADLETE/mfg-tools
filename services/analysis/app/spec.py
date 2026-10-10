"""Spec catalogue and the confirmation gate.

Python port of packages/schema/src/gate.ts. The server enforces the same rules as the browser, so a
quote request can never be made on an unconfirmed spec. Shared test vectors in
packages/schema/gate-cases.json run against both implementations.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .models import Answer, Confirmation, Conflict, DesignFacts, FieldValue, GateReport, Proposal

CATALOGUE_PATH = Path(__file__).resolve().parents[3] / "packages" / "schema" / "catalogue.json"
FINAL_CONFIRMATION_TEXT = "I confirm these are the exact specifications I want for my PCB."
SIZE_TOLERANCE_MM = 2.0

Catalogue = dict[str, Any]
Field = dict[str, Any]
State = dict[str, FieldValue]


class GateError(Exception):
    pass


def load_catalogue(path: Path = CATALOGUE_PATH) -> Catalogue:
    cat = json.loads(path.read_text(encoding="utf-8"))
    cat["byId"] = {f["id"]: f for f in cat["fields"]}
    return cat


CATALOGUE: Catalogue = load_catalogue()


def get_field(cat: Catalogue, field_id: str) -> Field:
    try:
        return cat["byId"][field_id]
    except KeyError as exc:
        raise GateError(f"Unknown field: {field_id}") from exc


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


# ---- conditions, visibility, options ---------------------------------------------------------------


def _holds(cond: dict[str, Any], state: State) -> bool:
    fv = state.get(cond["field"])
    v = fv.value if fv else None
    if v is None or isinstance(v, list):
        return False
    if "in" in cond and v not in cond["in"]:
        return False
    if "gte" in cond and not (isinstance(v, int | float) and not isinstance(v, bool) and v >= cond["gte"]):
        return False
    return not ("lte" in cond and not (isinstance(v, int | float) and not isinstance(v, bool) and v <= cond["lte"]))


def is_visible(field: Field, state: State) -> bool:
    return all(_holds(c, state) for c in field.get("visibleWhen", []))


def visible_fields(cat: Catalogue, state: State) -> list[Field]:
    return [f for f in cat["fields"] if is_visible(f, state)]


def options_for(field: Field, state: State) -> list[dict[str, Any]]:
    opts = field.get("options", [])
    if "optionsBy" in field:
        # Until the customer has chosen the field this list depends on, assume its standard choice.
        dep = state.get(field["optionsBy"]["field"])
        key = (dep.value if dep.value is not None else dep.suggested) if dep else None
        allowed = field["optionsBy"]["map"].get(key, []) if isinstance(key, str) else []
        opts = [{"value": v} for v in allowed]
    return [o for o in opts if all(_holds(c, state) for c in o.get("requires", []))]


def validate_value(field: Field, value: Answer, state: State) -> str | None:
    if value is None:
        return "A value is required."
    kind = field["kind"]
    if kind == "select":
        if isinstance(value, list):
            return "Choose one option."
        for o in options_for(field, state):
            if o.get("askUs"):
                continue
            same_kind = isinstance(o["value"], bool) == isinstance(value, bool)  # True must not match 1
            if same_kind and o["value"] == value:
                return None
        return "Not an available option."
    if kind == "multiselect":
        if not isinstance(value, list):
            return "Choose a list of options."
        allowed = [o["value"] for o in options_for(field, state) if not o.get("askUs")]
        return None if all(v in allowed for v in value) else "Contains an unavailable option."
    if kind == "number":
        if isinstance(value, bool) or not isinstance(value, int | float):
            return "Enter a number."
        if "min" in field and value < field["min"]:
            return f"Must be at least {field['min']}."
        if "max" in field and value > field["max"]:
            return f"Must be at most {field['max']}."
        return None
    if kind == "text":
        if not isinstance(value, str):
            return "Enter text."
        if "maxLength" in field and len(value) > field["maxLength"]:
            return f"At most {field['maxLength']} characters."
        if not field.get("allowEmpty") and value.strip() == "":
            return "A value is required."
        return None
    return "Unsupported field."


def is_answered(field: Field, fv: FieldValue, state: State) -> bool:
    if fv.value is None:
        return False
    if field.get("allowEmpty") and (fv.value == "" or fv.value == []):
        return True
    return validate_value(field, fv.value, state) is None


# ---- state construction ------------------------------------------------------------------------


def _empty(field: Field) -> FieldValue:
    return FieldValue(value=None, source="default", status="needed", suggested=field.get("suggested"), confirmed=None)


def init_state(cat: Catalogue, proposals: dict[str, Proposal] | None = None) -> State:
    proposals = proposals or {}
    state: State = {}
    for f in cat["fields"]:
        p = proposals.get(f["id"])
        if p:
            state[f["id"]] = FieldValue(
                value=p.value,
                source=p.source,
                evidence=p.evidence,
                status=p.status,
                suggested=f.get("suggested"),
            )
        else:
            state[f["id"]] = _empty(f)
    return state


def _normalize(cat: Catalogue, state: State, except_id: str | None = None) -> State:
    state = dict(state)
    for _ in range(len(cat["fields"])):
        changed = False
        for f in cat["fields"]:
            if f["id"] == except_id:
                continue
            fv = state[f["id"]]
            if fv.value is None:
                continue
            if not is_visible(f, state):
                if fv.confirmed:
                    state[f["id"]] = fv.model_copy(update={"confirmed": None})
                    changed = True
                continue
            if is_answered(f, fv, state):
                continue
            state[f["id"]] = _empty(f)
            changed = True
        if not changed:
            break
    return state


# ---- customer actions ---------------------------------------------------------------------------


def _need(state: State, field_id: str) -> FieldValue:
    if field_id not in state:
        raise GateError(f"Unknown field: {field_id}")
    return state[field_id]


def edit_field(cat: Catalogue, state: State, field_id: str, value: Answer, now: str | None = None) -> State:
    field = get_field(cat, field_id)
    err = validate_value(field, value, state)
    if err:
        raise GateError(f"{field_id}: {err}")
    prev = _need(state, field_id)
    nxt = dict(state)
    nxt[field_id] = prev.model_copy(
        update={
            "value": value,
            "source": "customer",
            "evidence": "Entered by customer",
            "confirmed": Confirmation(by="customer", at=now or _now(), how="edit"),
        }
    )
    return _normalize(cat, nxt, field_id)


def confirm_field(cat: Catalogue, state: State, field_id: str, now: str | None = None) -> State:
    field = get_field(cat, field_id)
    fv = _need(state, field_id)
    if not is_answered(field, fv, state):
        raise GateError(f"{field_id}: choose a value before confirming.")
    nxt = dict(state)
    nxt[field_id] = fv.model_copy(update={"confirmed": Confirmation(by="customer", at=now or _now(), how="field")})
    return nxt


def accept_suggestion(cat: Catalogue, state: State, field_id: str, now: str | None = None) -> State:
    fv = _need(state, field_id)
    if fv.suggested is None:
        raise GateError(f"{field_id}: no suggestion available.")
    err = validate_value(get_field(cat, field_id), fv.suggested, state)
    if err:
        raise GateError(f"{field_id}: suggestion not usable right now ({err})")
    nxt = dict(state)
    nxt[field_id] = fv.model_copy(
        update={
            "value": fv.suggested,
            "confirmed": Confirmation(by="customer", at=now or _now(), how="field"),
        }
    )
    return nxt


def confirm_detected_in_group(cat: Catalogue, state: State, group: str, now: str | None = None) -> State:
    nxt = dict(state)
    stamp = now or _now()
    for f in visible_fields(cat, state):
        if f["group"] != group:
            continue
        fv = state[f["id"]]
        if fv.status == "detected" and not fv.confirmed and is_answered(f, fv, state):
            nxt[f["id"]] = fv.model_copy(update={"confirmed": Confirmation(by="customer", at=stamp, how="bulk")})
    return nxt


def accept_standard_in_group(cat: Catalogue, state: State, group: str, now: str | None = None) -> State:
    """ "Use standard options" on a card: red fields not yet confirmed take their suggestion and are confirmed.
    Green and yellow fields are never touched."""
    stamp = now or _now()
    nxt = dict(state)
    for f in cat["fields"]:
        if f["group"] != group:
            continue
        cur = nxt[f["id"]]
        if not is_visible(f, nxt) or cur.confirmed or cur.status != "needed":
            continue
        value = cur.value if cur.value is not None else cur.suggested
        if value is None or validate_value(f, value, nxt) is not None:
            continue
        nxt[f["id"]] = cur.model_copy(
            update={"value": value, "confirmed": Confirmation(by="customer", at=stamp, how="standard")}
        )
        nxt = _normalize(cat, nxt, f["id"])
    return nxt


def reopen_field(state: State, field_id: str) -> State:
    nxt = dict(state)
    nxt[field_id] = _need(state, field_id).model_copy(update={"confirmed": None})
    return nxt


# ---- the gate ------------------------------------------------------------------------------------


def gate_report(cat: Catalogue, state: State) -> GateReport:
    remaining: list[str] = []
    counts = {"detected": 0, "check": 0, "needed": 0}
    confirmed = 0
    vis = visible_fields(cat, state)
    for f in vis:
        fv = state[f["id"]]
        counts[fv.status] += 1
        if fv.confirmed and is_answered(f, fv, state):
            confirmed += 1
        else:
            remaining.append(f["id"])
    return GateReport(total=len(vis), confirmed=confirmed, remaining=remaining, counts=counts)


def can_finalize(cat: Catalogue, state: State, final_tick: bool) -> bool:
    return final_tick and not gate_report(cat, state).remaining


def build_snapshot(
    cat: Catalogue, state: State, session_id: str, final_tick: bool, now: str | None = None
) -> dict[str, Any]:
    if not can_finalize(cat, state, final_tick):
        raise GateError("Every field must be confirmed and the final confirmation ticked.")
    stamp = now or _now()
    fields = []
    for f in visible_fields(cat, state):
        fv = state[f["id"]]
        assert fv.confirmed is not None
        fields.append(
            {
                "id": f["id"],
                "value": fv.value,
                "source": fv.source,
                **({"evidence": fv.evidence} if fv.evidence else {}),
                "status": fv.status,
                "confirmed": fv.confirmed.model_dump(),
            }
        )
    return {
        "schemaVersion": 1,
        "catalogueVersion": cat["version"],
        "createdAt": stamp,
        "sessionId": session_id,
        "fields": fields,
        "finalConfirmation": {"at": stamp, "text": FINAL_CONFIRMATION_TEXT},
    }


# ---- conflicts -----------------------------------------------------------------------------------


def detect_conflicts(state: State, facts: DesignFacts) -> list[Conflict]:
    out: list[Conflict] = []

    def mine(fid: str) -> Answer:
        fv = state.get(fid)
        return fv.value if fv and fv.source == "customer" else None

    layers = mine("layers")
    if isinstance(layers, int) and facts.copperLayerCount is not None and layers != facts.copperLayerCount:
        out.append(
            Conflict(
                fieldId="layers",
                customerValue=layers,
                detectedValue=str(facts.copperLayerCount),
                message=f"You chose {layers} layers but the files contain {facts.copperLayerCount} copper layers.",
            )
        )
    sx, sy = mine("sizeX"), mine("sizeY")
    if isinstance(sx, int | float) and isinstance(sy, int | float) and facts.boardSizeMm:
        a = sorted([float(sx), float(sy)])
        b = sorted([facts.boardSizeMm["x"], facts.boardSizeMm["y"]])
        if abs(a[0] - b[0]) > SIZE_TOLERANCE_MM or abs(a[1] - b[1]) > SIZE_TOLERANCE_MM:
            fx, fy = facts.boardSizeMm["x"], facts.boardSizeMm["y"]
            out.append(
                Conflict(
                    fieldId="sizeX",
                    customerValue=[sx, sy],
                    detectedValue=f"{fx} x {fy} mm",
                    message=f"You entered {sx} x {sy} mm but the outline in the files measures {fx} x {fy} mm.",
                )
            )
    hole = mine("minHole")
    if isinstance(hole, int | float) and facts.minDrillMm is not None and hole > facts.minDrillMm + 0.001:
        out.append(
            Conflict(
                fieldId="minHole",
                customerValue=hole,
                detectedValue=f"{facts.minDrillMm} mm",
                message=(
                    f"You chose a minimum hole of {hole} mm but the drill files contain a {facts.minDrillMm} mm hole."
                ),
            )
        )
    return out


def largest_option_at_most(options: list[Any], measured: float) -> float | None:
    nums = [o for o in options if isinstance(o, int | float) and not isinstance(o, bool) and o <= measured + 1e-9]
    return max(nums) if nums else None
