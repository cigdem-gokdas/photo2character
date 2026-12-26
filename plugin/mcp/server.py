# /// script
# requires-python = ">=3.10"
# dependencies = ["mcp>=2.3,<3"]
# ///
"""photo2character MCP server: check_setup, list_settings, read_photo and build_character, run in a full install.

The install is PHOTO2CHARACTER_PROJECT (a clone where `uv sync` has run), or `photo2character` on PATH.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError  # the only kind whose words reach Claude

mcp = MCPServer("photo2character", instructions=(
    "Turns a photo of a person into a small animated 3D cartoon character (GLB) that walks, waves, flips, clicks and talks "
    "on a web page. Look at the photo yourself: read_photo measures colours well, you judge hair style, clothes and "
    "accessories better. Correct its recipe, then build_character."))


def command() -> list[str]:
    if project := os.environ.get("PHOTO2CHARACTER_PROJECT"):
        return ["uv", "run", "--project", str(Path(project).expanduser()), "photo2character"]
    if exe := shutil.which("photo2character"):
        return [exe]
    raise ToolError("photo2character is not installed: clone https://github.com/cigdem-gokdas/photo2character, run `uv sync` "
                    "in it and set PHOTO2CHARACTER_PROJECT to that folder")


def run(*args: str) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}      # this server's own environment stays here
    done = subprocess.run([*command(), *args], capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL, timeout=1200)
    if done.returncode and args[0] != "doctor":
        raise ToolError("\n".join(done.stderr.strip().splitlines()[-12:]))
    return done


def existing(path: str) -> Path:
    file = Path(path).expanduser().resolve()
    if not file.is_file():
        raise ToolError(f"no such file: {file}")
    return file


@mcp.tool()
def check_setup() -> str:
    """Is photo2character installed, and are Blender and the photo models there?"""
    done = run("doctor")
    return (done.stdout or done.stderr).strip()


@mcp.tool()
def list_settings() -> str:
    """Every setting of a recipe with its possible values."""
    return run("settings").stdout


@mcp.tool()
def read_photo(photo: str) -> dict:
    """Photo of one person -> the recipe it is read as, and remarks on what the photo does not show. Takes a few seconds."""
    done = run("read", str(existing(photo)))
    notes = [line.removeprefix("photo2character: ") for line in done.stderr.splitlines() if line.startswith("photo2character: ")]
    return {"recipe": json.loads(done.stdout), "notes": notes}


@mcp.tool()
def build_character(out_dir: str, photo: str | None = None, recipe: dict | None = None, changes: list[str] | None = None) -> dict:
    """Build character.glb, character.blend, preview.png and recipe.json in out_dir. Takes about 20 seconds.

    Give a photo, or a recipe (from read_photo, a recipe.json, or written by hand: what is left out takes its default).
    changes: corrections on top, such as ["hair.length=long", "top.kind=jacket", "top.color=#f2b632"].
    """
    if (photo is None) == (recipe is None):
        raise ToolError("give either a photo or a recipe")
    out = Path(out_dir).expanduser().resolve()
    options = [part for change in changes or [] for part in ("--set", change)]
    with tempfile.TemporaryDirectory() as work:
        source = existing(photo) if photo else Path(work) / "recipe.json"
        if recipe is not None:
            source.write_text(json.dumps(recipe), encoding="utf-8")
        run("build", str(source), "-o", str(out), *options)
    return {name: str(out / name) for name in ("character.glb", "character.blend", "preview.png", "recipe.json")}


@mcp.tool()
def copy_player(folder: str) -> list[str]:
    """Copy the JavaScript player (character.js, companion.js, lips.js) into a web project."""
    return run("player", str(Path(folder).expanduser().resolve())).stdout.split("\n")[:-1]


if __name__ == "__main__":
    mcp.run()
