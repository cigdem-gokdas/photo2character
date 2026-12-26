"""The three small MediaPipe models that read the photo: downloaded on first use, checked, kept in the cache."""

from __future__ import annotations

import hashlib
import os
import sys
import urllib.request
from pathlib import Path

BASE = "https://storage.googleapis.com/mediapipe-models"
MODELS = {  # name: (path, sha256), all Apache 2.0
    "face": ("face_landmarker/face_landmarker/float16/1/face_landmarker.task",
             "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff"),
    "pose": ("pose_landmarker/pose_landmarker_heavy/float16/1/pose_landmarker_heavy.task",
             "64437af838a65d18e5ba7a0d39b465540069bc8aae8308de3e318aad31fcbc7b"),
    "parts": ("image_segmenter/selfie_multiclass_256x256/float32/1/selfie_multiclass_256x256.tflite",
              "c6748b1253a99067ef71f7e26ca71096cd449baefa8f101900ea23016507e0e0"),
}


def folder(app: str = "photo2character") -> Path:
    """Override with PHOTO2CHARACTER_HOME."""
    if home := os.environ.get(f"{app.upper()}_HOME"):
        return Path(home).expanduser() / "models"
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / app / "models"


def checksum(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def here(name: str) -> Path | None:
    path, sha = MODELS[name]
    for place in (folder(), folder("photo2avatar")):             # photo2avatar uses the same files
        file = place / Path(path).name
        if file.exists() and checksum(file) == sha:
            return file
    return None


def fetch(name: str) -> Path:
    if found := here(name):
        return found
    path, sha = MODELS[name]
    file = Path(path).name
    place = folder() / file
    place.parent.mkdir(parents=True, exist_ok=True)
    print(f"photo2character: downloading {file}", file=sys.stderr)
    part = place.with_name(f"{file}.{os.getpid()}.part")
    try:
        ask = urllib.request.Request(f"{BASE}/{path}", headers={"User-Agent": "photo2character"})
        with urllib.request.urlopen(ask, timeout=60) as r:
            part.write_bytes(r.read())
        if checksum(part) != sha:
            raise OSError(f"{file}: the download is damaged, try again")
        part.replace(place)
    finally:
        part.unlink(missing_ok=True)
    return place
