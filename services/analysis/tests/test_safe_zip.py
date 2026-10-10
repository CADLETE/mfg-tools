import io
import os
import stat
import zipfile
from pathlib import Path

import pytest

from app.safe_zip import Limits, UnsafeArchive, extract_zip, sanitise_name


def make_zip(
    tmp_path: Path, members: dict[str, bytes], name: str = "in.zip", symlinks: dict[str, str] | None = None
) -> Path:
    p = tmp_path / name
    with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
        for n, data in members.items():
            z.writestr(n, data)
        for n, target in (symlinks or {}).items():
            info = zipfile.ZipInfo(n)
            info.create_system = 3
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            z.writestr(info, target)
    return p


@pytest.fixture
def dest(tmp_path: Path) -> Path:
    d = tmp_path / "out"
    d.mkdir()
    return d


def code(exc: pytest.ExceptionInfo[UnsafeArchive]) -> str:
    return exc.value.code


def test_extracts_normal_files_flat(tmp_path, dest):
    z = make_zip(tmp_path, {"a/b/board-F_Cu.gbr": b"G04*\n", "board-PTH.drl": b"M48\n"})
    files = extract_zip(z, dest)
    assert sorted(f.name for f in files) == ["board-F_Cu.gbr", "board-PTH.drl"]
    assert {p.name for p in dest.iterdir()} == {"board-F_Cu.gbr", "board-PTH.drl"}
    assert files[0].original in {"a/b/board-F_Cu.gbr", "board-PTH.drl"}


@pytest.mark.parametrize(
    "evil",
    ["../../evil.txt", "/etc/passwd", "..\\..\\evil.txt", "C:\\Windows\\evil.txt", "ok/../../evil.txt"],
)
def test_zip_slip_is_refused_and_nothing_escapes(tmp_path, dest, evil):
    z = make_zip(tmp_path, {evil: b"x"})
    with pytest.raises(UnsafeArchive) as exc:
        extract_zip(z, dest)
    assert code(exc) == "path_escape"
    assert not (tmp_path / "evil.txt").exists()
    assert not list(dest.iterdir())


def test_symlink_member_is_refused(tmp_path, dest):
    z = make_zip(tmp_path, {"a.gbr": b"x"}, symlinks={"link.gbr": "/etc/passwd"})
    with pytest.raises(UnsafeArchive) as exc:
        extract_zip(z, dest)
    assert code(exc) == "symlink"


def test_encrypted_member_is_refused(tmp_path, dest):
    p = make_zip(tmp_path, {"a.gbr": b"x"}, name="enc.zip")
    data = bytearray(p.read_bytes())
    data[data.index(b"PK\x03\x04") + 6] |= 0x1  # local header: general-purpose flag bit 0 = encrypted
    data[data.index(b"PK\x01\x02") + 8] |= 0x1  # central directory entry
    p.write_bytes(bytes(data))
    with pytest.raises(UnsafeArchive) as exc:
        extract_zip(p, dest)
    assert code(exc) == "encrypted"


def test_compression_bomb_is_refused(tmp_path, dest):
    z = make_zip(tmp_path, {"zeros.gbr": b"\x00" * (20 * 1024 * 1024)})
    with pytest.raises(UnsafeArchive) as exc:
        extract_zip(z, dest, Limits(max_unpacked_bytes=100 * 1024 * 1024, max_ratio=100))
    assert code(exc) == "compression_bomb"


def test_unpacked_size_cap(tmp_path, dest):
    z = make_zip(tmp_path, {"a.gbr": os.urandom(300_000), "b.gbr": os.urandom(300_000)})
    with pytest.raises(UnsafeArchive) as exc:
        extract_zip(z, dest, Limits(max_unpacked_bytes=500_000))
    assert code(exc) == "too_large_unpacked"


def test_single_file_cap(tmp_path, dest):
    z = make_zip(tmp_path, {"a.gbr": os.urandom(300_000)})
    with pytest.raises(UnsafeArchive) as exc:
        extract_zip(z, dest, Limits(max_file_bytes=100_000))
    assert code(exc) == "file_too_large"


def test_too_many_files(tmp_path, dest):
    z = make_zip(tmp_path, {f"f{i}.gbr": b"x" for i in range(11)})
    with pytest.raises(UnsafeArchive) as exc:
        extract_zip(z, dest, Limits(max_files=10))
    assert code(exc) == "too_many_files"


def test_upload_size_cap(tmp_path, dest):
    z = make_zip(tmp_path, {"a.gbr": os.urandom(5000)})
    with pytest.raises(UnsafeArchive) as exc:
        extract_zip(z, dest, Limits(max_upload_bytes=1000))
    assert code(exc) == "too_large"


@pytest.mark.parametrize("payload", [b"", b"not a zip at all", b"PK\x03\x04garbage" + b"\x00" * 50])
def test_not_a_zip_or_corrupt(tmp_path, dest, payload):
    p = tmp_path / "bad.zip"
    p.write_bytes(payload)
    with pytest.raises(UnsafeArchive) as exc:
        extract_zip(p, dest)
    assert code(exc) in {"not_a_zip", "corrupt"}


def test_empty_zip(tmp_path, dest):
    with pytest.raises(UnsafeArchive) as exc:
        extract_zip(make_zip(tmp_path, {}), dest)
    assert code(exc) == "empty"


def test_junk_files_are_skipped(tmp_path, dest):
    z = make_zip(tmp_path, {"__MACOSX/._a.gbr": b"x", ".DS_Store": b"x", "a.gbr": b"G04*", "._b.gbr": b"x"})
    assert [f.name for f in extract_zip(z, dest)] == ["a.gbr"]


def test_name_collisions_get_unique_names(tmp_path, dest):
    z = make_zip(tmp_path, {"one/top.gbr": b"1", "two/top.gbr": b"2", "THREE/TOP.GBR": b"3"})
    names = sorted(f.name for f in extract_zip(z, dest))
    assert len(set(n.lower() for n in names)) == 3


def test_odd_extensions_are_kept_for_later_sniffing(tmp_path, dest):
    z = make_zip(tmp_path, {"layer_01.dat": b"G04*", "notes.exe": b"MZ"})
    assert sorted(f.name for f in extract_zip(z, dest)) == [
        "layer_01.dat",
        "notes.exe",
    ]  # stored, never executed, never parsed unless sniffed


def test_actual_size_larger_than_declared_is_refused(tmp_path, dest, monkeypatch):
    z = make_zip(tmp_path, {"a.gbr": b"x" * 100})
    real_open = zipfile.ZipFile.open

    class Liar(io.BytesIO):
        pass

    def fake_open(self, name, *a, **kw):
        return Liar(b"y" * 5000)

    monkeypatch.setattr(zipfile.ZipFile, "open", fake_open)
    with pytest.raises(UnsafeArchive) as exc:
        extract_zip(z, dest)
    assert code(exc) == "size_mismatch"
    monkeypatch.setattr(zipfile.ZipFile, "open", real_open)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("a/b/c.gbr", "c.gbr"),
        ("..\\x\\y.drl", "y.drl"),
        ("bad name$%.gbr", "bad name__.gbr"),
        ("   ", "file"),
        ("..", "file"),
    ],
)
def test_sanitise_name(raw, expected):
    assert sanitise_name(raw) == expected


def test_long_names_are_shortened_keeping_extension():
    n = sanitise_name("a" * 500 + ".gbr", 50)
    assert len(n) <= 50 and n.endswith(".gbr")
