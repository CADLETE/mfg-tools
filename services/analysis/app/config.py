"""Settings read from environment variables (see .env.example)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from .safe_zip import Limits

REPO_ROOT = Path(__file__).resolve().parents[3]


def _int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    data_dir: Path = field(
        default_factory=lambda: Path(os.environ.get("MFG_DATA_DIR", REPO_ROOT / "services/analysis/data"))
    )
    samples_dir: Path = field(
        default_factory=lambda: Path(os.environ.get("MFG_SAMPLES_DIR", REPO_ROOT / "fixtures/olimex-esp32-devkit-lipo"))
    )
    # Sample packs of complex real boards (built by fixtures/samples/build_samples.py from manifest.json).
    packs_dir: Path = field(
        default_factory=lambda: Path(os.environ.get("MFG_PACKS_DIR", REPO_ROOT / "fixtures/samples"))
    )
    # Browser origins allowed to call the API (comma separated). Local dev default only.
    cors_origins: tuple[str, ...] = field(
        default_factory=lambda: tuple(
            o.strip()
            for o in os.environ.get("MFG_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
            if o.strip()
        )
    )
    # Who may frame the tool. 'self' locally; later the Cadlete website origins.
    frame_ancestors: str = field(
        default_factory=lambda: os.environ.get(
            "MFG_FRAME_ANCESTORS", "'self' http://localhost:5173 http://localhost:4321"
        )
    )
    session_ttl_seconds: int = field(default_factory=lambda: _int("MFG_SESSION_TTL_SECONDS", 24 * 3600))
    worker_timeout_seconds: float = field(default_factory=lambda: float(_int("MFG_WORKER_TIMEOUT_SECONDS", 60)))
    max_sessions_per_minute: int = field(default_factory=lambda: _int("MFG_MAX_SESSIONS_PER_MINUTE", 30))
    limits: Limits = field(
        default_factory=lambda: Limits(
            max_upload_bytes=_int("MFG_MAX_UPLOAD_MB", 50) * 1024 * 1024,
            max_unpacked_bytes=_int("MFG_MAX_UNPACKED_MB", 200) * 1024 * 1024,
            max_files=_int("MFG_MAX_FILES", 200),
        )
    )
