"""Make the exported file smaller with what plain glTF 2.0 allows, so no viewer needs a decoder."""

from __future__ import annotations

import json
import struct
from pathlib import Path

import numpy as np

FLOAT, BYTE = 5126, 5121


def slim(path: Path) -> None:
    """Skin weights and colours as bytes instead of floats."""
    raw = path.read_bytes()
    size = struct.unpack_from("<I", raw, 12)[0]
    doc, data = json.loads(raw[20:20 + size]), raw[28 + size:]
    views, accessors = doc["bufferViews"], doc["accessors"]
    chunks = [data[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]] for v in views]
    todo = {(p["attributes"][k], k) for m in doc["meshes"] for p in m["primitives"] for k in ("WEIGHTS_0", "COLOR_0")
            if k in p["attributes"]}
    for index, kind in todo:
        a = accessors[index]
        if a["componentType"] != FLOAT:
            continue
        width = {"VEC3": 3, "VEC4": 4}[a["type"]]
        x = np.frombuffer(chunks[a["bufferView"]], np.float32).reshape(-1, width)
        if kind == "WEIGHTS_0":
            out = np.floor(x * 255 + 1e-4).astype(int)
            out[np.arange(len(out)), x.argmax(1)] += 255 - out.sum(1)               # they must add up exactly
        else:
            out = np.round(np.clip(np.c_[x[:, :3], np.ones(len(x))], 0, 1) * 255).astype(int)
        a.update(componentType=BYTE, normalized=True, type="VEC4")
        a.pop("min", None), a.pop("max", None)
        chunks[a["bufferView"]] = out.astype(np.uint8).tobytes()
    blob = b""
    for v, c in zip(views, chunks, strict=True):
        v["byteOffset"], v["byteLength"] = len(blob), len(c)
        v.pop("byteStride", None)
        blob += c + b"\0" * (-len(c) % 4)
    doc["buffers"][0]["byteLength"] = len(blob)
    text = json.dumps(doc, separators=(",", ":"), ensure_ascii=False).encode()
    text += b" " * (-len(text) % 4)
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(blob)) + struct.pack("<I4s", len(text), b"JSON")
                     + text + struct.pack("<I4s", len(blob), b"BIN\0") + blob)
