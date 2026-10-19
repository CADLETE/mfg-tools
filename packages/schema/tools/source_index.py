"""Locked read-modify-write of data/suppliers/sources/sources.json, so several crawlers can run at once without losing each other's records."""
import fcntl
import json
from pathlib import Path

INDEX = Path(__file__).resolve().parents[3] / "data" / "suppliers" / "sources" / "sources.json"


def update(sid, pages=None, error="__keep__", replace=False, drop_prefix=None):
    """Merge `pages` ({key: record}) into supplier `sid`. replace=True drops the supplier's old page records first.
    error: None clears a crawl error, a string sets it, the default leaves it alone. drop_prefix removes records whose key starts with it."""
    INDEX.parent.mkdir(parents=True, exist_ok=True)
    with open(INDEX.with_suffix(".lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        idx = json.loads(INDEX.read_text(encoding="utf-8")) if INDEX.exists() else {}
        cur = idx.get(sid, {})
        if replace:  # keep the crawl error marker and records written by the OCR / browser-render tools (keys img-*, r-*)
            cur = {k: v for k, v in cur.items() if k.startswith(("_", "img-", "r-"))}
        if drop_prefix:
            cur = {k: v for k, v in cur.items() if not k.startswith(drop_prefix)}
        cur.update(pages or {})
        if error is None:
            cur.pop("_crawl", None)
        elif error != "__keep__":
            cur["_crawl"] = {"fetched": __import__("datetime").date.today().isoformat(), "error": error}
        idx[sid] = cur
        INDEX.write_text(json.dumps(idx, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        fcntl.flock(lock, fcntl.LOCK_UN)


def load():
    return json.loads(INDEX.read_text(encoding="utf-8")) if INDEX.exists() else {}
