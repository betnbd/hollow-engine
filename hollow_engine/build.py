"""Build a deterministic, offline Python zip application for one adventure."""

from __future__ import annotations

import json
import os
import tempfile
import zipfile
from importlib.metadata import distribution
from pathlib import Path

from .schema import ProjectError

BOOTSTRAP = '''"""Hollow Engine player. The story is data, never imported code."""
import json
import pkgutil

from hollow_engine import Adventure, compile_project, play

data = json.loads(pkgutil.get_data("hollow_engine", "story.json"))
play(Adventure(compile_project(data)))
'''
ENGINE = Path(__file__).resolve().parent


def license_text():
    local = ENGINE.parent / "LICENSE"
    if local.is_file() and (ENGINE.parent / "pyproject.toml").is_file():
        return local.read_bytes()
    return distribution("hollow-engine").read_text("licenses/LICENSE").encode("utf-8")


def members(project):
    yield "__main__.py", BOOTSTRAP.encode("utf-8")
    yield "LICENSE", license_text()
    yield (
        "hollow_engine/story.json",
        json.dumps(project.data, ensure_ascii=False, separators=(",", ":")).encode(
            "utf-8"
        ),
    )
    for directory in (ENGINE, ENGINE / "art"):
        for path in sorted(directory.glob("*.py")):
            if path.name not in {"build.py", "cli.py", "author.py", "__main__.py"}:
                yield path.relative_to(ENGINE.parent).as_posix(), path.read_bytes()


def build(project, destination, *, force=False):
    """Only include engine sources and compiled story data, never the author's tree."""
    path = Path(destination).expanduser().absolute()
    if path.suffix != ".pyz":
        raise ProjectError("Choose a .pyz output filename.")
    if path.exists() and not force:
        raise ProjectError(f"{path} exists. Use --force to replace it.")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        target = Path(tmp) / "adventure.pyz"
        with target.open("wb") as stream:
            stream.write(b"#!/usr/bin/env python3\n")
            with zipfile.ZipFile(stream, "w") as archive:
                for name, data in members(project):
                    info = zipfile.ZipInfo(name)
                    info.external_attr = 0o644 << 16
                    archive.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED)
        target.chmod(0o755)
        if force:
            os.replace(target, path)
        else:
            os.link(target, path)
    return path
