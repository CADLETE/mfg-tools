"""API data shapes. They mirror packages/schema/src/types.ts; a golden-file contract test keeps the two in sync."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

Scalar = str | int | float | bool
Answer = Scalar | list[Scalar] | None

FieldSource = Literal[
    "jobfile", "gerber_x2", "filename", "gerber_geometry", "drill_file", "fab_notes_ai", "default", "customer"
]
FieldStatus = Literal["detected", "check", "needed"]


class Confirmation(BaseModel):
    model_config = ConfigDict(frozen=True)
    by: Literal["customer"]
    at: str
    how: Literal["field", "bulk", "edit", "standard"]


class FieldValue(BaseModel):
    model_config = ConfigDict(frozen=True)
    value: Answer = None
    source: FieldSource = "default"
    evidence: str | None = None
    status: FieldStatus = "needed"
    suggested: Answer = None
    confirmed: Confirmation | None = None


class Proposal(BaseModel):
    model_config = ConfigDict(frozen=True)
    value: Answer
    source: FieldSource
    evidence: str | None = None
    status: FieldStatus


class DesignFacts(BaseModel):
    copperLayerCount: int | None  # noqa: N815 - JSON field names match the TypeScript schema
    boardSizeMm: dict[str, float] | None  # noqa: N815
    minDrillMm: float | None  # noqa: N815


class LayerInfo(BaseModel):
    id: str
    name: str
    original: str
    kind: Literal["gerber", "excellon", "jobfile", "model3d", "other"]
    role: str | None
    use: str | None
    side: str | None
    via: Literal["x2", "filename", "manual", "none"]
    svgUrl: str | None  # noqa: N815
    color: str | None
    notes: list[str]


class Model3D(BaseModel):
    """A STEP model found in the upload. The browser fetches it from ``url`` and draws it in the 3D view."""

    name: str
    original: str
    size: int
    url: str


class Conflict(BaseModel):
    fieldId: str  # noqa: N815
    customerValue: Answer  # noqa: N815
    detectedValue: str  # noqa: N815
    message: str


class GateReport(BaseModel):
    total: int
    confirmed: int
    remaining: list[str]
    counts: dict[str, int]


class Project(BaseModel):
    name: str = ""
    notes: str = ""


class SessionView(BaseModel):
    id: str
    createdAt: str  # noqa: N815
    layers: list[LayerInfo]
    facts: DesignFacts
    notes: list[str]
    state: dict[str, FieldValue]
    visible: list[str]
    gate: GateReport
    conflicts: list[Conflict]
    boardBox: list[float] | None  # noqa: N815
    hasFiles: bool  # noqa: N815
    model3d: Model3D | None  # noqa: N815
    project: Project
    finalized: bool
