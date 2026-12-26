"""`photo2character doctor`: check that this machine can build characters, and say what to fix."""

from __future__ import annotations

import re
import subprocess
from importlib.util import find_spec

from . import models
from .build import find_blender

MIN_BLENDER = (4, 2)


def blender_version() -> str:
    try:
        return subprocess.run([find_blender() or "blender", "--version"], capture_output=True, text=True, timeout=60).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def check(version_text: str, mediapipe: bool, missing: list[str]) -> list[tuple[str, str, str]]:
    """-> (ok | note | fail, what, what to do)"""
    found = re.search(r"Blender (\d+)\.(\d+)", version_text)
    good = bool(found) and (int(found[1]), int(found[2])) >= MIN_BLENDER
    return [
        ("ok" if good else "fail", found[0] if found else "Blender not found",
         "" if good else "install Blender 4.2 or newer, on PATH or in the BLENDER variable"),
        ("ok" if mediapipe else "fail", "MediaPipe reads the photo", "" if mediapipe else "run `uv sync`"),
        ("note", f"{len(missing)} small models (51 MB in all) are downloaded with the first photo", "") if missing
        else ("ok", "the photo models are here", ""),
    ]


def report() -> int:
    missing = [name for name in models.MODELS if not models.here(name)]
    lines = check(blender_version(), find_spec("mediapipe") is not None, missing)
    for status, what, fix in lines:
        print(f"[{status}] {what}" + (f"\n       fix: {fix}" if fix else ""))
    return int(any(status == "fail" for status, *_ in lines))
