"""The recipe of a character: what the photo is read into and what Blender builds from. Plain JSON, easy to edit.

No imports beyond the standard library: Blender's own Python reads this file too.
"""

from __future__ import annotations

import copy
import json
import re

CHOICES = {
    "hair.length": ("bald", "buzz", "short", "medium", "long"),
    "hair.texture": ("straight", "wavy", "curly"),
    "hair.tied": ("none", "ponytail", "pigtails", "braids", "bun"),
    "hair.bangs": ("none", "full", "side", "curtain"),
    "beard": ("none", "stubble", "mustache", "goatee", "full"),
    "glasses.kind": ("none", "round", "square", "sunglasses"),
    "headwear.kind": ("none", "bow", "headband", "cap", "beanie", "headscarf"),
    "top.kind": ("tshirt", "shirt", "sweater", "hoodie", "jacket", "blazer", "dress"),
    "top.pattern": ("plain", "stripes", "pinstripes", "plaid", "dots"),
    "top.sleeves": ("short", "long"),
    "bottom.kind": ("trousers", "jeans", "shorts", "skirt"),
    "shoes.kind": ("sneakers", "boots", "flats"),
}
DEFAULT = {
    "name": "character",
    "skin": "#f0bd98",
    "eyes": "#5b3a22",
    "lips": "#c96f66",
    "hair": {"color": "#3b2618", "length": "medium", "texture": "straight", "tied": "none", "bangs": "side"},
    "beard": "none",
    "glasses": {"kind": "none", "color": "#2b2b30"},
    "headwear": {"kind": "none", "color": "#d8343c"},
    "top": {"kind": "tshirt", "color": "#f2b632", "accent": "#fff6e4", "pattern": "plain", "sleeves": "long"},
    "bottom": {"kind": "jeans", "color": "#5f8fb4"},
    "shoes": {"kind": "sneakers", "color": "#c9703c"},
    # 0..1, where 0.5 is the middle
    "face": {"width": 0.5, "jaw": 0.3, "eyes": 0.5, "brows": 0.5, "nose": 0.4, "lips": 0.4, "lashes": 0.5},
    "build": 0.4,
}


def leaves(tree: dict = DEFAULT, prefix: str = "") -> list[str]:
    """Every setting as a dotted path: "hair.color"."""
    out = []
    for key, value in tree.items():
        out += leaves(value, f"{prefix}{key}.") if isinstance(value, dict) else [prefix + key]
    return out


def get(spec: dict, path: str):
    for key in path.split("."):
        spec = spec[key]
    return spec


def put(spec: dict, path: str, value) -> None:
    """Set one value, checked. Numbers and colours may come as text."""
    if path not in leaves():
        raise ValueError(f"unknown setting {path!r}; there are: {', '.join(leaves())}")
    default = get(DEFAULT, path)
    if path in CHOICES:
        if value not in CHOICES[path]:
            raise ValueError(f"{path} is one of {', '.join(CHOICES[path])}, not {value!r}")
    elif isinstance(default, float):
        try:
            value = float(value)
        except (TypeError, ValueError):
            raise ValueError(f"{path} is a number from 0 to 1, not {value!r}") from None
        if not 0 <= value <= 1:
            raise ValueError(f"{path} is a number from 0 to 1, not {value}")
    elif path == "name":
        value = re.sub(r"[^\w -]", "", str(value)).strip()[:60] or "character"
    else:
        value = str(value).lower()
        if not re.fullmatch(r"#[0-9a-f]{6}", value):
            raise ValueError(f"{path} is a colour such as #a0522d, not {value!r}")
    *parents, last = path.split(".")
    for key in parents:
        spec = spec[key]
    spec[last] = value


def complete(partial: dict) -> dict:
    """A full, checked recipe; what is not given takes its default."""
    spec = copy.deepcopy(DEFAULT)

    def walk(tree: dict, prefix: str) -> None:
        for key, value in tree.items():
            if isinstance(value, dict):
                walk(value, f"{prefix}{key}.")
            else:
                put(spec, prefix + key, value)

    walk(partial, "")
    return spec


def assign(spec: dict, texts: list[str]) -> dict:
    """Apply changes written as "hair.length=long"."""
    spec = copy.deepcopy(spec)
    for text in texts:
        path, eq, value = text.partition("=")
        if not eq:
            raise ValueError(f"write a change as setting=value, not {text!r}")
        put(spec, path.strip(), value.strip())
    return spec


def load(path) -> dict:
    with open(path, encoding="utf-8") as f:
        return complete(json.load(f))


def save(spec: dict, path) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(spec, f, indent=2, ensure_ascii=False)
        f.write("\n")
