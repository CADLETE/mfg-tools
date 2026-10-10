"""Safe handling of customer-supplied archives and loose files.

Everything that comes from the internet is hostile until proven otherwise. This module never
trusts a name, a size or a type from the archive:

* names are flattened to a sanitised basename (no path can escape the destination),
* symlinks, devices and encrypted members are refused,
* file count, declared size, real written size and compression ratio are all capped,
* nothing is executed or opened as anything but bytes.

Files are NOT rejected for an unknown extension (odd Gerber names are common). Whether a file is
parsed at all is decided later by content sniffing in ``detect``.
"""

from __future__ import annotations

import re
import stat
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import BinaryIO

_JUNK_DIRS = {"__MACOSX"}
_JUNK_NAMES = {".ds_store", "thumbs.db", "desktop.ini"}
_SAFE_CHARS = re.compile(r"[^A-Za-z0-9._+() -]")
_COPY_CHUNK = 64 * 1024


@dataclass(frozen=True)
class Limits:
    max_upload_bytes: int = 50 * 1024 * 1024
    max_unpacked_bytes: int = 200 * 1024 * 1024
    max_file_bytes: int = 100 * 1024 * 1024
    max_files: int = 200
    max_ratio: float = 200.0  # unpacked size / compressed size, per member and in total
    max_name_len: int = 120


class UnsafeArchive(Exception):  # noqa: N818 - reads better than UnsafeArchiveError at call sites
    """Raised when an upload must be refused. ``code`` is stable and safe to show to the user."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class StoredFile:
    name: str  # sanitised, flat name used on disk and in the API
    original: str  # name as given in the archive, for display only
    size: int
    path: Path


def sanitise_name(raw: str, max_len: int = 120) -> str:
    """Flatten any archive path to one safe file name."""
    raw = raw.replace("\\", "/")
    base = PurePosixPath(raw).name
    base = _SAFE_CHARS.sub("_", base).strip(" .")
    if not base:
        base = "file"
    if len(base) > max_len:
        stem, dot, ext = base.rpartition(".")
        keep = max(1, max_len - len(ext) - 1) if dot else max_len
        base = (stem[:keep] + dot + ext) if dot else base[:max_len]
    return base


def _is_junk(raw: str) -> bool:
    parts = raw.replace("\\", "/").split("/")
    if any(p in _JUNK_DIRS for p in parts):
        return True
    last = parts[-1]
    return last.lower() in _JUNK_NAMES or last.startswith("._")


def _escapes(raw: str) -> bool:
    """True for absolute paths, drive letters and parent-directory components."""
    norm = raw.replace("\\", "/")
    if norm.startswith("/") or re.match(r"^[A-Za-z]:", norm):
        return True
    return ".." in PurePosixPath(norm).parts


class _Budget:
    """Tracks the total real bytes written for one upload."""

    def __init__(self, limits: Limits):
        self.limits = limits
        self.total = 0

    def spend(self, n: int) -> None:
        self.total += n
        if self.total > self.limits.max_unpacked_bytes:
            raise UnsafeArchive("too_large_unpacked", "The files are too large once unpacked.")


def _unique(name: str, taken: set[str]) -> str:
    if name.lower() not in taken:
        return name
    stem, dot, ext = name.rpartition(".")
    if not dot:
        stem, ext = name, ""
    i = 2
    while True:
        cand = f"{stem}-{i}{dot}{ext}" if dot else f"{stem}-{i}"
        if cand.lower() not in taken:
            return cand
        i += 1


def _copy_limited(src: BinaryIO, dest: Path, declared: int, limits: Limits, budget: _Budget) -> int:
    """Copy at most ``declared`` bytes (and never more than the limits allow). A member that
    produces more bytes than it declared is treated as hostile."""
    written = 0
    with dest.open("wb") as out:
        while True:
            chunk = src.read(_COPY_CHUNK)
            if not chunk:
                break
            written += len(chunk)
            if written > declared or written > limits.max_file_bytes:
                raise UnsafeArchive("size_mismatch", "An archive member is larger than it declares.")
            budget.spend(len(chunk))
            out.write(chunk)
    return written


def extract_zip(zip_path: Path, dest: Path, limits: Limits | None = None) -> list[StoredFile]:
    """Extract a customer zip into ``dest`` (which must already exist and be private to the session)."""
    limits = limits or Limits()
    try:
        size_on_disk = zip_path.stat().st_size
    except OSError as exc:
        raise UnsafeArchive("unreadable", "The upload could not be read.") from exc
    if size_on_disk > limits.max_upload_bytes:
        raise UnsafeArchive("too_large", "The upload is too large.")
    if not zipfile.is_zipfile(zip_path):
        raise UnsafeArchive("not_a_zip", "This is not a valid zip file.")

    try:
        zf = zipfile.ZipFile(zip_path)
    except (zipfile.BadZipFile, OSError, NotImplementedError) as exc:
        raise UnsafeArchive("not_a_zip", "This is not a valid zip file.") from exc

    stored: list[StoredFile] = []
    taken: set[str] = set()
    budget = _Budget(limits)
    with zf:
        members = [m for m in zf.infolist() if not m.is_dir() and not _is_junk(m.filename)]
        if len(members) > limits.max_files:
            raise UnsafeArchive("too_many_files", f"The zip has more than {limits.max_files} files.")
        declared_total = sum(m.file_size for m in members)
        compressed_total = sum(m.compress_size for m in members)
        if declared_total > limits.max_unpacked_bytes:
            raise UnsafeArchive("too_large_unpacked", "The files are too large once unpacked.")
        if (
            declared_total > 1024 * 1024
            and compressed_total > 0
            and declared_total / compressed_total > limits.max_ratio
        ):
            raise UnsafeArchive("compression_bomb", "The zip is compressed suspiciously well and was refused.")

        for m in members:
            mode = m.external_attr >> 16
            if mode and stat.S_ISLNK(mode):
                raise UnsafeArchive("symlink", "The zip contains a symbolic link and was refused.")
            if mode and not (stat.S_ISREG(mode) or stat.S_IFMT(mode) == 0):
                raise UnsafeArchive("special_file", "The zip contains a special file and was refused.")
            if m.flag_bits & 0x1:
                raise UnsafeArchive("encrypted", "Password-protected zips are not supported.")
            if _escapes(m.filename):
                raise UnsafeArchive("path_escape", "The zip contains an unsafe file path and was refused.")
            if m.file_size > limits.max_file_bytes:
                raise UnsafeArchive("file_too_large", "A file in the zip is too large.")
            if m.file_size > 1024 * 1024 and m.compress_size > 0 and m.file_size / m.compress_size > limits.max_ratio:
                raise UnsafeArchive("compression_bomb", "The zip is compressed suspiciously well and was refused.")

            name = _unique(sanitise_name(m.filename, limits.max_name_len), taken)
            taken.add(name.lower())
            target = dest / name
            # Belt and braces: the sanitised name is flat, but verify the final path anyway.
            if target.resolve().parent != dest.resolve():
                raise UnsafeArchive("path_escape", "The zip contains an unsafe file path and was refused.")
            try:
                with zf.open(m) as src:
                    written = _copy_limited(src, target, m.file_size, limits, budget)
            except (zipfile.BadZipFile, RuntimeError, OSError, NotImplementedError) as exc:
                raise UnsafeArchive("corrupt", "A file in the zip is damaged.") from exc
            stored.append(StoredFile(name=name, original=m.filename, size=written, path=target))
    if not stored:
        raise UnsafeArchive("empty", "The zip has no files in it.")
    return stored


def store_loose_file(
    filename: str, src: BinaryIO, dest: Path, taken: set[str], limits: Limits, budget_used: int
) -> StoredFile:
    """Store one directly uploaded file with the same rules."""
    name = _unique(sanitise_name(filename, limits.max_name_len), taken)
    taken.add(name.lower())
    budget = _Budget(limits)
    budget.total = budget_used
    target = dest / name
    written = _copy_limited(src, target, limits.max_file_bytes, limits, budget)
    return StoredFile(name=name, original=filename, size=written, path=target)
