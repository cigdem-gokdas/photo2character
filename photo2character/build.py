"""Photo or recipe in, a folder with the character out. Blender does the modelling, without a window."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from . import spec

MAKE = Path(__file__).parent / "blender" / "make.py"
PLAYER = Path(__file__).parent / "player"


def find_blender() -> str | None:
    """The BLENDER variable, or `blender` on PATH."""
    return os.environ.get("BLENDER") or shutil.which("blender")


def build(recipe: dict, folder: str | Path) -> Path:
    """Writes character.glb, character.blend, preview.png and recipe.json. -> the GLB"""
    blender = find_blender()
    if not blender:
        raise RuntimeError("Blender was not found: install 4.2 or newer and put it on PATH or in the BLENDER variable")
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    glb = folder / "character.glb"
    with tempfile.TemporaryDirectory() as work:                  # a failed build leaves the last character as it was
        spec.save(recipe, Path(work) / "recipe.json")
        try:
            done = subprocess.run([blender, "-b", "--factory-startup", "--python-exit-code", "1", "-P", str(MAKE), "--",
                                   str(Path(work) / "recipe.json"), work], capture_output=True, text=True, errors="replace",
                                  stdin=subprocess.DEVNULL, timeout=900)
        except subprocess.TimeoutExpired:
            raise RuntimeError("Blender did not finish within 15 minutes") from None
        if done.returncode or not (Path(work) / "character.glb").exists():
            raise RuntimeError("Blender could not build the character:\n" + "\n".join((done.stdout + done.stderr).splitlines()[-12:]))
        for name in ("character.glb", "character.blend", "preview.png", "recipe.json"):
            shutil.copyfile(Path(work) / name, folder / name)
    return glb


def understand(source: str | Path, changes: list[str] = ()) -> tuple[dict, list[str]]:
    """A photo or a recipe file, with changes such as "hair.length=long". -> (recipe, remarks)"""
    source = Path(source)
    if source.suffix.lower() == ".json":
        recipe, notes = spec.load(source), []
    else:
        from .look import read  # MediaPipe takes a moment to load

        recipe, notes = read(source)
    return spec.assign(recipe, list(changes)), notes


def give_player(folder: str | Path) -> list[Path]:
    """Copy the browser player next to a web page."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    return [Path(shutil.copy(f, folder)) for f in sorted(PLAYER.glob("*.js"))]
