"""Run risky work (parsing hostile files) in a separate process with a hard time limit.

A parser bug, an infinite loop or a memory blow-up then kills only the child, never the API.
Network and filesystem confinement is a deployment concern (container, read-only mounts) and is
listed in docs/DEVELOPMENT_PLAN.md section 9.
"""

from __future__ import annotations

import multiprocessing as mp
import sys
import traceback
from collections.abc import Callable
from typing import Any


class WorkerFailed(Exception):  # noqa: N818
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def _child(conn: Any, fn: Callable[..., Any], args: tuple[Any, ...], mem_bytes: int | None) -> None:
    try:
        if mem_bytes and sys.platform.startswith("linux"):
            import resource

            resource.setrlimit(resource.RLIMIT_AS, (mem_bytes, mem_bytes))
        conn.send(("ok", fn(*args)))
    except MemoryError:
        conn.send(("err", "memory"))
    except Exception:  # noqa: BLE001 - everything is reported to the parent as a generic failure
        conn.send(("err", traceback.format_exc(limit=3)))
    finally:
        conn.close()


def run_isolated(fn: Callable[..., Any], *args: Any, timeout: float = 60.0, mem_bytes: int | None = 2 * 1024**3) -> Any:
    ctx = mp.get_context("spawn")
    parent, child = ctx.Pipe(duplex=False)
    proc = ctx.Process(target=_child, args=(child, fn, args, mem_bytes), daemon=True)
    proc.start()
    child.close()
    try:
        if not parent.poll(timeout):
            proc.kill()
            raise WorkerFailed("timeout", "Reading these files took too long and was stopped.")
        try:
            status, payload = parent.recv()
        except EOFError as exc:
            raise WorkerFailed("crashed", "These files could not be read.") from exc
    finally:
        parent.close()
        proc.join(2)
        if proc.is_alive():
            proc.kill()
    if status == "err":
        raise WorkerFailed("memory" if payload == "memory" else "failed", "These files could not be read.")
    return payload
