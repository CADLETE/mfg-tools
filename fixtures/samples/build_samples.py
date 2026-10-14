#!/usr/bin/env python3
"""Builds the sample packs listed in manifest.json from the pinned upstream commits.

    python3 fixtures/samples/build_samples.py [id ...]

Writes packs/<id>.zip (flat file names, fixed timestamps) and licences/<id>-LICENSE.txt. Nothing is taken from a
branch head: every file is fetched from the commit recorded in the manifest. Downloaded content is treated as
data only (never executed); members of upstream zips are flattened to their base name, so a hostile path cannot
escape the pack.
"""
import io
import json
import re
import sys
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIXED_TIME = (2026, 1, 1, 0, 0, 0)
KEEP = re.compile(r"\.(gbr|gbl|gtl|gbs|gts|gbo|gto|gbp|gtp|gm1|gko|g\d+|drl|xln|gbrjob|pos|csv|step|stp|txt|ipc)$", re.I)
JUNK = re.compile(r"(__MACOSX|\.DS_Store|Thumbs\.db)", re.I)


def fetch(repo: str, sha: str, path: str) -> bytes:
    url = f"https://raw.githubusercontent.com/{repo}/{sha}/{urllib.parse.quote(path)}"
    req = urllib.request.Request(url, headers={"User-Agent": "cadlete-mfg-tools"})
    return urllib.request.urlopen(req, timeout=120).read()


def listing(repo: str, sha: str) -> list[dict]:
    req = urllib.request.Request(f"https://api.github.com/repos/{repo}/git/trees/{sha}?recursive=1", headers={"User-Agent": "cadlete-mfg-tools"})
    return json.load(urllib.request.urlopen(req, timeout=60))["tree"]


def build(s: dict) -> None:
    members: dict[str, bytes] = {}

    def add(name: str, data: bytes) -> None:
        base = Path(name.replace("\\", "/")).name
        if base and not JUNK.search(name) and KEEP.search(base) and base not in members:
            members[base] = data

    tree = None
    for src in s["sources"]:
        if "file" in src:
            add(src["file"], fetch(s["repo"], s["sha"], src["file"]))
        elif "zip" in src:
            with zipfile.ZipFile(io.BytesIO(fetch(s["repo"], s["sha"], src["zip"]))) as z:
                for info in z.infolist():
                    if not info.is_dir() and info.file_size < 80 * 1024 * 1024:
                        add(info.filename, z.read(info))
        elif "dir" in src:
            tree = tree or listing(s["repo"], s["sha"])
            pre = src["dir"]
            for x in tree:
                p = x["path"]
                if x["type"] == "blob" and p.startswith(pre) and "/" not in p[len(pre):] and not any(p.lower().endswith(e) for e in src.get("skip", [])):
                    add(p, fetch(s["repo"], s["sha"], p))
    (HERE / "packs").mkdir(exist_ok=True)
    out = HERE / "packs" / f"{s['id']}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name in sorted(members):
            info = zipfile.ZipInfo(name, FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, members[name])
    if s.get("licenceFile"):
        (HERE / "licences").mkdir(exist_ok=True)
        (HERE / "licences" / f"{s['id']}-LICENSE.txt").write_bytes(fetch(s["repo"], s["sha"], s["licenceFile"]))
    print(f"{s['id']}: {len(members)} files, {out.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    wanted = set(sys.argv[1:])
    for s in json.loads((HERE / "manifest.json").read_text())["samples"]:
        if not wanted or s["id"] in wanted:
            build(s)
