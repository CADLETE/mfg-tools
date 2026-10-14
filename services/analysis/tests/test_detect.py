from pathlib import Path

import pytest

from app.detect import (
    Role,
    classify,
    copper_layer_count,
    role_from_file_function,
    role_from_filename,
    sniff_kind,
)
from app.safe_zip import StoredFile

FIX = Path(__file__).resolve().parents[3] / "fixtures" / "olimex-esp32-devkit-lipo"


def stored(p: Path) -> tuple[StoredFile, bytes]:
    data = p.read_bytes()
    return StoredFile(name=p.name, original=p.name, size=len(data), path=p), data[:16384]


@pytest.mark.parametrize(
    ("value", "role"),
    [
        ("Copper,L1,Top", Role("copper", "top", 1)),
        ("Copper,L2,Bot", Role("copper", "bottom", 2)),
        ("Copper,L2,Inr", Role("copper", "inner", 2)),
        ("Soldermask,Top", Role("mask", "top")),
        ("Soldermask,Bot", Role("mask", "bottom")),
        ("Legend,Top", Role("silk", "top")),
        ("Paste,Bot", Role("paste", "bottom")),
        ("Profile,NP", Role("outline")),
        ("Plated,1,2,PTH", Role("drill_pth")),
        ("NonPlated,1,2,NPTH", Role("drill_npth")),
        ("AssemblyDrawing,Top", Role("other")),
    ],
)
def test_file_function(value, role):
    assert role_from_file_function(value) == role


@pytest.mark.parametrize(
    ("name", "role"),
    [
        ("board-F_Cu.gbr", Role("copper", "top", 1)),
        ("board-B_Cu.gbr", Role("copper", "bottom")),
        ("board-In1_Cu.gbr", Role("copper", "inner", 2)),
        ("board-F.Cu.gbr", Role("copper", "top", 1)),
        ("board-Edge_Cuts.gbr", Role("outline")),
        ("board-F_SilkS.gbr", Role("silk", "top")),
        ("board-B_Silkscreen.gbr", Role("silk", "bottom")),
        ("board-NPTH.drl", Role("drill_npth")),
        ("board-PTH.drl", Role("drill_pth")),
        ("Gerber_TopLayer.GTL", Role("copper", "top", 1)),
        ("Gerber_BoardOutline.GKO", Role("outline")),
        ("Gerber_TopSolderMaskLayer.GTS", Role("mask", "top")),
        ("proj.GTL", Role("copper", "top", 1)),
        ("proj.GBS", Role("mask", "bottom")),
        ("proj.GM1", Role("outline")),
        ("proj.cmp", Role("copper", "top", 1)),
        ("proj.sol", Role("copper", "bottom")),
        ("proj.plc", Role("silk", "top")),
        ("proj.drd", Role("drill")),
        ("INNER_2.G2L", Role("copper", "inner", 2)),
        ("INNER_5.G5L", Role("copper", "inner", 5)),
        ("proj.G5", Role("copper", "inner", 6)),
        ("TOP.GTL", Role("copper", "top", 1)),
        ("BOTTOM.GBL", Role("copper", "bottom")),
        ("OrangeCrab-Drawing.gbr", Role("other")),
        ("board-Assembly.gbr", Role("other")),
    ],
)
def test_filename_conventions(name, role):
    got = role_from_filename(name)
    assert got is not None and (got.use, got.side) == (role.use, role.side), name


def test_unknown_names_are_unassigned():
    assert role_from_filename("layer_01.dat") is None
    assert role_from_filename("readme.txt") is None


def test_sniff_kinds():
    gerber = b"G04 #@! TF.FileFunction,Copper,L1,Top*\n%FSLAX46Y46*%\n%MOMM*%\nG04 x*\nM02*\n"
    assert sniff_kind(gerber.decode(), gerber) == "gerber"
    exc = b"M48\n; comment\nINCH\nT1C0.0236\n%\nT1\nX1Y1\nM30\n"
    assert sniff_kind(exc.decode(), exc) == "excellon"
    assert sniff_kind("hello", b"hello") == "other"
    assert sniff_kind("%PDF", b"\x00\x01\x02") == "other"
    job = b'{"Header": {}, "GeneralSpecs": {}}'
    assert sniff_kind(job.decode(), job) == "jobfile"


def test_olimex_rev_d_is_fully_classified_from_x2_attributes():
    files = classify([stored(p) for p in sorted((FIX / "rev-d").iterdir())])
    by = {f.name.rsplit("-", 1)[1]: f for f in files}
    assert copper_layer_count(files) == 2
    assert all(f.via == "x2" for f in files), [(f.name, f.via) for f in files if f.via != "x2"]
    assert by["F_Cu.gbr"].role == Role("copper", "top", 1)
    assert by["B_Cu.gbr"].role == Role("copper", "bottom", 2)
    assert by["Edge_Cuts.gbr"].role == Role("outline")
    assert by["PTH.drl"].role == Role("drill_pth")
    assert by["NPTH.drl"].role == Role("drill_npth")
    assert by["F_Mask.gbr"].role == Role("mask", "top")
    assert by["B_SilkS.gbr"].role == Role("silk", "bottom")


def test_odd_names_are_still_found_through_x2_attributes():
    import zipfile

    z = zipfile.ZipFile(Path(__file__).resolve().parents[3] / "fixtures" / "negative" / "olimex-rev-d-odd-names.zip")
    items = []
    for i in z.infolist():
        data = z.read(i)
        items.append(
            (
                StoredFile(name=i.filename, original=i.filename, size=len(data), path=Path(i.filename)),
                data[:16384],
            )
        )
    files = classify(items)
    assert copper_layer_count(files) == 2
    assert all(f.via == "x2" for f in files)
