"""In-memory session store backed by a private folder per session on disk.

Milestone 1 keeps state in memory (lost on restart). Files live under ``data/sessions/<id>/``:
``files/`` (the extracted package), ``svg/`` (rendered layers), ``snapshot.json`` (final spec).
"""

from __future__ import annotations

import re
import secrets
import shutil
import threading
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .detect import DetectedFile
from .models import DesignFacts, FieldValue, Project

SESSION_ID_RE = re.compile(r"^[A-Za-z0-9_-]{20,64}$")
LAYER_ID_RE = re.compile(r"^L\d{2,3}$")


@dataclass
class Session:
    id: str
    root: Path
    created_at: float = field(default_factory=time.time)
    originals: dict[str, str] = field(default_factory=dict)
    overrides: dict[str, dict[str, Any]] = field(default_factory=dict)
    files: list[DetectedFile] = field(default_factory=list)
    layers: list[dict[str, Any]] = field(default_factory=list)
    analysis: dict[str, Any] = field(default_factory=dict)
    facts: DesignFacts = field(
        default_factory=lambda: DesignFacts(copperLayerCount=None, boardSizeMm=None, minDrillMm=None)
    )
    state: dict[str, FieldValue] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    bounds: list[float] | None = None
    board: dict[str, Any] = field(default_factory=lambda: {"loops": [], "holes": []})
    project: Project = field(default_factory=Project)
    snapshot: dict[str, Any] | None = None

    @property
    def files_dir(self) -> Path:
        return self.root / "files"

    @property
    def svg_dir(self) -> Path:
        return self.root / "svg"

    @property
    def created_iso(self) -> str:
        return datetime.fromtimestamp(self.created_at, UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


class SessionStore:
    def __init__(self, data_dir: Path, ttl_seconds: int):
        self.base = data_dir / "sessions"
        self.ttl = ttl_seconds
        self._sessions: dict[str, Session] = {}
        self._lock = threading.Lock()
        shutil.rmtree(self.base, ignore_errors=True)  # a fresh start never inherits old customer files
        self.base.mkdir(parents=True, exist_ok=True)

    def create(self) -> Session:
        self.purge_expired()
        sid = secrets.token_urlsafe(24)
        root = self.base / sid
        (root / "files").mkdir(parents=True)
        (root / "svg").mkdir()
        s = Session(id=sid, root=root)
        with self._lock:
            self._sessions[sid] = s
        return s

    def get(self, sid: str) -> Session | None:
        if not SESSION_ID_RE.match(sid):
            return None
        with self._lock:
            s = self._sessions.get(sid)
        if s and time.time() - s.created_at > self.ttl:
            self.delete(sid)
            return None
        return s

    def delete(self, sid: str) -> None:
        with self._lock:
            s = self._sessions.pop(sid, None)
        if s:
            shutil.rmtree(s.root, ignore_errors=True)

    def purge_expired(self) -> int:
        now = time.time()
        with self._lock:
            old = [sid for sid, s in self._sessions.items() if now - s.created_at > self.ttl]
        for sid in old:
            self.delete(sid)
        return len(old)

    def count(self) -> int:
        with self._lock:
            return len(self._sessions)
