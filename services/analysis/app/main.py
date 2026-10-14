"""HTTP API for the Cadlete PCB tool (Milestone 1)."""

from __future__ import annotations

import json
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

from .config import Settings
from .detect import Role
from .isolation import WorkerFailed, run_isolated
from .models import Model3D, Project, SessionView
from .proposals import build_facts, build_proposals
from .safe_zip import UnsafeArchive, extract_zip, store_loose_file
from .sessions import LAYER_ID_RE, Session, SessionStore
from .spec import (
    CATALOGUE,
    GateError,
    accept_standard_in_group,
    accept_suggestion,
    build_snapshot,
    confirm_detected_in_group,
    confirm_field,
    detect_conflicts,
    edit_field,
    gate_report,
    init_state,
    reopen_field,
    visible_fields,
)
from .worker import process_package, to_detected

SAMPLES = {
    "olimex-esp32-devkit-lipo-rev-d": {
        "id": "olimex-esp32-devkit-lipo-rev-d",
        "name": "OLIMEX ESP32-DevKit-LiPo Rev D",
        "description": "Open-source ESP32 development board, 2 layers, designed in KiCad.",
        "tag": "2 layers · simple",
        "layers": 2,
        "licence": "Apache-2.0 (hardware), OLIMEX",
        "source": "https://github.com/OLIMEX/ESP32-DevKit-LiPo",
        "file": "olimex-esp32-devkit-lipo-rev-d.zip",
    },
    "olimex-esp32-devkit-lipo-rev-d-3d": {
        "id": "olimex-esp32-devkit-lipo-rev-d-3d",
        "name": "OLIMEX ESP32-DevKit-LiPo Rev D + 3D model",
        "description": "The same board with its STEP 3D model, to see components in the 3D view.",
        "tag": "2 layers · STEP 3D model",
        "layers": 2,
        "licence": "Apache-2.0 (hardware), OLIMEX",
        "source": "https://github.com/OLIMEX/ESP32-DevKit-LiPo",
        "file": "olimex-esp32-devkit-lipo-rev-d-with-3d.zip",
    },
    "olimex-esp32-devkit-lipo-rev-c": {
        "id": "olimex-esp32-devkit-lipo-rev-c",
        "name": "OLIMEX ESP32-DevKit-LiPo Rev C",
        "description": "Earlier revision of the same board.",
        "tag": "2 layers · simple",
        "layers": 2,
        "licence": "Apache-2.0 (hardware), OLIMEX",
        "source": "https://github.com/OLIMEX/ESP32-DevKit-LiPo",
        "file": "olimex-esp32-devkit-lipo-rev-c.zip",
    },
}

def load_pack_samples(packs_dir: Path) -> dict[str, dict[str, Any]]:
    """Complex real boards from fixtures/samples/manifest.json. A sample is listed only when its pack has been built."""
    manifest = packs_dir / "manifest.json"
    if not manifest.is_file():
        return {}
    out: dict[str, dict[str, Any]] = {}
    for m in json.loads(manifest.read_text(encoding="utf-8"))["samples"]:
        pack = packs_dir / "packs" / f"{m['id']}.zip"
        if not pack.is_file():
            continue
        out[m["id"]] = {
            "id": m["id"],
            "name": m["name"],
            "description": m["desc"],
            "licence": m["licence"],
            "source": f"https://github.com/{m['repo']}",
            "tag": m["tag"],
            "layers": m["layers"],
            "path": str(pack),
        }
    return out


VALID_USES = {"copper", "mask", "silk", "paste", "outline", "drill_pth", "drill_npth", "drill", "other"}
VALID_SIDES = {"top", "bottom", "inner", "none"}


class ValueBody(BaseModel):
    value: Any


class RoleBody(BaseModel):
    use: str
    side: str = "none"


class ProjectBody(BaseModel):
    name: str = ""
    notes: str = ""


class FinalizeBody(BaseModel):
    finalTick: bool  # noqa: N815


def _view(s: Session) -> SessionView:
    vis = [f["id"] for f in visible_fields(CATALOGUE, s.state)]
    layers = []
    for layer in s.layers:
        f = layer["file"]
        if f["kind"] == "model3d":
            continue  # shown in the 3D view, not in the layer list
        role = f.get("role")
        layers.append(
            {
                "id": layer["id"],
                "name": f["name"],
                "original": f["original"],
                "kind": f["kind"],
                "role": Role(**role).label() if role else None,
                "use": role["use"] if role else None,
                "side": role["side"] if role else None,
                "via": f["via"],
                "svgUrl": f"/api/sessions/{s.id}/layers/{layer['id']}.svg" if layer["hasSvg"] else None,
                "color": layer["color"],
                "notes": f.get("notes", []),
            }
        )
    models = [f for f in s.files if f.kind == "model3d"]
    biggest = max(models, key=lambda f: f.size) if models else None
    model3d = (
        Model3D(name=biggest.name, original=biggest.original, size=biggest.size, url=f"/api/sessions/{s.id}/model.step")
        if biggest
        else None
    )
    return SessionView(
        id=s.id,
        createdAt=s.created_iso,
        layers=layers,
        facts=s.facts,
        notes=s.notes,
        state=s.state,
        visible=vis,
        gate=gate_report(CATALOGUE, s.state),
        conflicts=detect_conflicts(s.state, s.facts),
        boardBox=s.bounds,
        hasFiles=bool(s.files),
        model3d=model3d,
        project=s.project,
        finalized=s.snapshot is not None,
    )


class BodyLimitMiddleware:
    """Refuses request bodies above ``limit`` bytes while they stream in, before anything is spooled to disk.

    Content-Length can be missing or false, so the real byte count is enforced too.
    """

    def __init__(self, app: Any, limit: int, paths: tuple[str, ...]):
        self.app, self.limit, self.paths = app, limit, paths

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] != "http" or scope["method"] != "POST" or not scope["path"].startswith(self.paths):
            await self.app(scope, receive, send)
            return
        body = b'{"error":"too_large","message":"The upload is too large."}'
        declared = dict(scope["headers"]).get(b"content-length")
        if declared and declared.isdigit() and int(declared) > self.limit:
            await self._reject(send, body)
            return
        seen = 0
        rejected = False

        async def limited() -> Any:
            nonlocal seen, rejected
            msg = await receive()
            if msg["type"] == "http.request":
                seen += len(msg.get("body", b""))
                if seen > self.limit:
                    rejected = True
                    return {"type": "http.disconnect"}
            return msg

        async def guarded_send(msg: Any) -> None:
            if rejected:
                return
            await send(msg)

        await self.app(scope, limited, guarded_send)
        if rejected:
            await self._reject(send, body)

    @staticmethod
    async def _reject(send: Any, body: bytes) -> None:
        await send(
            {
                "type": "http.response.start",
                "status": 413,
                "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())],
            }
        )
        await send({"type": "http.response.body", "body": body})


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or Settings()
    store = SessionStore(cfg.data_dir, cfg.session_ttl_seconds)
    app = FastAPI(title="Cadlete PCB tool API", version="0.0.1", docs_url="/api/docs", openapi_url="/api/openapi.json")
    app.state.store = store
    app.state.settings = cfg
    hits: dict[str, deque[float]] = defaultdict(deque)
    catalogue_samples = {**SAMPLES, **load_pack_samples(cfg.packs_dir)}

    app.add_middleware(BodyLimitMiddleware, limit=cfg.limits.max_upload_bytes + 1024 * 1024, paths=("/api/sessions",))
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(cfg.cors_origins),
        allow_methods=["GET", "POST", "PUT"],
        allow_headers=["Content-Type"],
        max_age=600,
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):  # type: ignore[no-untyped-def]
        resp = await call_next(request)
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["Cross-Origin-Resource-Policy"] = "cross-origin"
        resp.headers.setdefault(
            "Content-Security-Policy", f"frame-ancestors {cfg.frame_ancestors}"
        )  # SVGs set their own
        resp.headers.setdefault("Cache-Control", "no-store")
        return resp

    @app.exception_handler(UnsafeArchive)
    async def _unsafe(_: Request, exc: UnsafeArchive) -> JSONResponse:
        return JSONResponse(status_code=422, content={"error": exc.code, "message": exc.message})

    @app.exception_handler(GateError)
    async def _gate(_: Request, exc: GateError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"error": "invalid_field", "message": str(exc)})

    @app.exception_handler(WorkerFailed)
    async def _worker(_: Request, exc: WorkerFailed) -> JSONResponse:
        return JSONResponse(status_code=422, content={"error": exc.code, "message": exc.message})

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        if isinstance(exc.detail, dict):
            return JSONResponse(status_code=exc.status_code, content=exc.detail)
        return JSONResponse(status_code=exc.status_code, content={"error": "http_error", "message": str(exc.detail)})

    def session_or_404(sid: str) -> Session:
        s = store.get(sid)
        if not s:
            raise HTTPException(404, detail={"error": "not_found", "message": "Session not found or expired."})
        return s

    def unlocked(sid: str) -> Session:
        s = session_or_404(sid)
        if s.snapshot is not None:
            raise HTTPException(
                409, detail={"error": "finalized", "message": "This specification is already confirmed."}
            )
        return s

    def analyse_session(s: Session) -> None:
        """(Re)run classification, measurement and rendering in the isolated worker, then rebuild the spec state."""
        for p in s.svg_dir.glob("*.svg"):
            p.unlink()
        out = run_isolated(
            process_package,
            str(s.files_dir),
            sorted(s.originals),
            s.originals,
            s.overrides,
            timeout=cfg.worker_timeout_seconds,
        )
        files = [to_detected(d) for d in out["files"]]
        s.files, s.layers, s.analysis, s.bounds = files, out["layers"], out["analysis"], out["bounds"]
        s.board = out["board"]
        s.facts = build_facts(out["analysis"])
        s.notes = list(out["analysis"].get("notes", []))
        if not any(f.kind in {"gerber", "excellon"} for f in files):
            s.notes.append(
                "No Gerber or drill files were found in this upload. You can still enter the specification by hand."
            )
        proposals = build_proposals(CATALOGUE, files, out["analysis"])
        previous = s.state
        s.state = init_state(CATALOGUE, proposals)
        # keep decisions the customer already made when only a layer assignment changed
        for fid, fv in previous.items():
            if fv.source == "customer" and fid in s.state:
                s.state[fid] = fv

    def rate_limit(request: Request) -> None:
        ip = request.client.host if request.client else "unknown"
        q = hits[ip]
        now = time.time()
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= cfg.max_sessions_per_minute:
            raise HTTPException(
                429, detail={"error": "rate_limited", "message": "Too many uploads. Please wait a minute."}
            )
        q.append(now)

    # ---- routes ----------------------------------------------------------------------------------

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "sessions": store.count()}

    @app.get("/api/config")
    def config() -> dict[str, Any]:
        return {
            "maxUploadMb": cfg.limits.max_upload_bytes // (1024 * 1024),
            "maxFiles": cfg.limits.max_files,
            "acceptedFiles": "A zip of your Gerber and drill files (optionally with a STEP 3D model), or the files themselves.",
            "catalogueVersion": CATALOGUE["version"],
            "locales": ["en", "de"],
        }

    @app.get("/api/samples")
    def samples() -> list[dict[str, Any]]:
        return [{k: v for k, v in s.items() if k not in {"file", "path"}} for s in catalogue_samples.values()]

    @app.post("/api/sessions", response_model=SessionView)
    async def create_session(request: Request, files: list[UploadFile] = File(...)) -> SessionView:  # noqa: B008
        rate_limit(request)
        if not files:
            raise HTTPException(422, detail={"error": "no_files", "message": "Choose a file to upload."})
        declared = request.headers.get("content-length")
        if declared and declared.isdigit() and int(declared) > cfg.limits.max_upload_bytes + 1024 * 1024:
            raise HTTPException(413, detail={"error": "too_large", "message": "The upload is too large."})
        s = store.create()
        try:
            taken: set[str] = set()
            used = 0
            stored_all = []
            for up in files:
                name = up.filename or "file"
                head = await up.read(4)
                await up.seek(0)
                if head.startswith(b"PK") or name.lower().endswith(".zip"):
                    tmp = s.root / "upload.zip"
                    with tmp.open("wb") as out:
                        total = 0
                        while chunk := await up.read(1024 * 1024):
                            total += len(chunk)
                            if total > cfg.limits.max_upload_bytes:
                                raise UnsafeArchive("too_large", "The upload is too large.")
                            out.write(chunk)
                    stored_all += extract_zip(tmp, s.files_dir, cfg.limits)
                    tmp.unlink(missing_ok=True)
                else:
                    stored = store_loose_file(name, up.file, s.files_dir, taken, cfg.limits, used)
                    used += stored.size
                    stored_all.append(stored)
            if len(stored_all) > cfg.limits.max_files:
                raise UnsafeArchive("too_many_files", "Too many files in this upload.")
            s.originals = {f.name: f.original for f in stored_all}
            analyse_session(s)
        except (UnsafeArchive, WorkerFailed):
            store.delete(s.id)
            raise
        return _view(s)

    @app.post("/api/sessions/from-sample/{sample_id}", response_model=SessionView)
    def from_sample(request: Request, sample_id: str) -> SessionView:
        rate_limit(request)
        sample = catalogue_samples.get(sample_id)
        if not sample:
            raise HTTPException(404, detail={"error": "not_found", "message": "Unknown sample."})
        s = store.create()
        try:
            stored = extract_zip(Path(sample["path"]) if "path" in sample else Path(cfg.samples_dir) / sample["file"], s.files_dir, cfg.limits)
            s.originals = {f.name: f.original for f in stored}
            analyse_session(s)
        except (UnsafeArchive, WorkerFailed):
            store.delete(s.id)
            raise
        return _view(s)

    @app.post("/api/sessions/blank", response_model=SessionView)
    def blank_session(request: Request) -> SessionView:
        """A session with no files: the customer enters the specification by hand."""
        rate_limit(request)
        s = store.create()
        s.state = init_state(CATALOGUE, {})
        s.notes = []
        return _view(s)

    @app.get("/api/sessions/{sid}", response_model=SessionView)
    def get_session(sid: str) -> SessionView:
        return _view(session_or_404(sid))

    @app.delete("/api/sessions/{sid}", status_code=204)
    def delete_session(sid: str) -> Response:
        session_or_404(sid)
        store.delete(sid)
        return Response(status_code=204)

    @app.get("/api/sessions/{sid}/layers/{layer_id}.svg")
    def layer_svg(sid: str, layer_id: str) -> FileResponse:
        s = session_or_404(sid)
        if not LAYER_ID_RE.match(layer_id):
            raise HTTPException(404)
        path = s.svg_dir / f"{layer_id}.svg"
        if not path.is_file():
            raise HTTPException(404)
        return FileResponse(
            path,
            media_type="image/svg+xml",
            headers={
                "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; sandbox",
                "Cache-Control": "private, max-age=300",
            },
        )

    @app.get("/api/sessions/{sid}/model.step")
    def model_step(sid: str) -> FileResponse:
        """The customer's own STEP model, so the 3D view can show the real components."""
        s = session_or_404(sid)
        models = [f for f in s.files if f.kind == "model3d"]
        if not models:
            raise HTTPException(404, detail={"error": "not_found", "message": "No 3D model in this upload."})
        path = s.files_dir / max(models, key=lambda f: f.size).name
        if not path.is_file() or path.resolve().parent != s.files_dir.resolve():
            raise HTTPException(404)
        return FileResponse(
            path,
            media_type="model/step",
            headers={"Content-Security-Policy": "default-src 'none'; sandbox", "Cache-Control": "private, max-age=300"},
        )

    @app.put("/api/sessions/{sid}/files/{name}/role", response_model=SessionView)
    def assign_role(sid: str, name: str, body: RoleBody) -> SessionView:
        s = unlocked(sid)
        if name not in s.originals:
            raise HTTPException(404, detail={"error": "not_found", "message": "Unknown file."})
        if body.use not in VALID_USES or body.side not in VALID_SIDES:
            raise HTTPException(422, detail={"error": "invalid_role", "message": "Unknown layer type."})
        s.overrides[name] = {"use": body.use, "side": body.side, "index": None}
        analyse_session(s)
        return _view(s)

    @app.post("/api/sessions/{sid}/fields/{field_id}/edit", response_model=SessionView)
    def edit(sid: str, field_id: str, body: ValueBody) -> SessionView:
        s = unlocked(sid)
        s.state = edit_field(CATALOGUE, s.state, field_id, body.value)
        return _view(s)

    @app.post("/api/sessions/{sid}/fields/{field_id}/confirm", response_model=SessionView)
    def confirm(sid: str, field_id: str) -> SessionView:
        s = unlocked(sid)
        s.state = confirm_field(CATALOGUE, s.state, field_id)
        return _view(s)

    @app.post("/api/sessions/{sid}/fields/{field_id}/accept-suggestion", response_model=SessionView)
    def accept(sid: str, field_id: str) -> SessionView:
        s = unlocked(sid)
        s.state = accept_suggestion(CATALOGUE, s.state, field_id)
        return _view(s)

    @app.post("/api/sessions/{sid}/fields/{field_id}/reopen", response_model=SessionView)
    def reopen(sid: str, field_id: str) -> SessionView:
        s = unlocked(sid)
        if field_id not in s.state:
            raise GateError(f"Unknown field: {field_id}")
        s.state = reopen_field(s.state, field_id)
        return _view(s)

    @app.post("/api/sessions/{sid}/groups/{group}/confirm-detected", response_model=SessionView)
    def confirm_group(sid: str, group: str) -> SessionView:
        s = unlocked(sid)
        if group not in {g["id"] for g in CATALOGUE["groups"]}:
            raise GateError(f"Unknown group: {group}")
        s.state = confirm_detected_in_group(CATALOGUE, s.state, group)
        return _view(s)

    @app.post("/api/sessions/{sid}/groups/{group}/accept-standard", response_model=SessionView)
    def accept_standard(sid: str, group: str) -> SessionView:
        s = unlocked(sid)
        if group not in {g["id"] for g in CATALOGUE["groups"]}:
            raise GateError(f"Unknown group: {group}")
        s.state = accept_standard_in_group(CATALOGUE, s.state, group)
        return _view(s)

    @app.put("/api/sessions/{sid}/project", response_model=SessionView)
    def set_project(sid: str, body: ProjectBody) -> SessionView:
        s = unlocked(sid)
        s.project = Project(name=body.name.strip()[:80], notes=body.notes.strip()[:500])
        return _view(s)

    @app.get("/api/sessions/{sid}/board")
    def board(sid: str) -> dict[str, Any]:
        s = session_or_404(sid)
        return {"box": s.bounds, "loops": s.board["loops"], "holes": s.board["holes"]}

    @app.post("/api/sessions/{sid}/finalize")
    def finalize(sid: str, body: FinalizeBody) -> dict[str, Any]:
        s = unlocked(sid)
        snap = build_snapshot(CATALOGUE, s.state, s.id, body.finalTick)
        snap["project"] = s.project.model_dump()
        s.snapshot = snap
        (s.root / "snapshot.json").write_text(json.dumps(snap, indent=2), encoding="utf-8")
        return snap

    @app.get("/api/sessions/{sid}/snapshot")
    def snapshot(sid: str) -> Response:
        s = session_or_404(sid)
        if s.snapshot is None:
            raise HTTPException(
                404, detail={"error": "not_final", "message": "The specification is not confirmed yet."}
            )
        return Response(
            json.dumps(s.snapshot, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="pcb-specification-{s.id[:8]}.json"'},
        )

    return app
