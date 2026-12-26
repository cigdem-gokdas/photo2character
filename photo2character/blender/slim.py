"""Make the exported file smaller with what plain glTF 2.0 allows, so no viewer needs a decoder."""

from __future__ import annotations

import json
import struct
from pathlib import Path

import numpy as np

FLOAT, BYTE = 5126, 5121


def needed(t, x, slack):
    """Which keys to keep so that straight lines between them stay within `slack` of all keys."""
    keep, todo = {0, len(t) - 1}, [(0, len(t) - 1)]
    while todo:
        a, b = todo.pop()
        if b - a < 2:
            continue
        u = ((t[a + 1:b] - t[a]) / (t[b] - t[a]))[:, None]
        off = np.abs(x[a] * (1 - u) + x[b] * u - x[a + 1:b]).max(1)
        if off.max() > slack:
            k = a + 1 + int(off.argmax())
            keep.add(k)
            todo += [(a, k), (k, b)]
    return sorted(keep)


def slim(path: Path) -> None:
    """Weights and colours as bytes, animation keys only where they are needed, nothing that is not used."""
    raw = path.read_bytes()
    size = struct.unpack_from("<I", raw, 12)[0]
    doc, data = json.loads(raw[20:20 + size]), raw[28 + size:]
    old, views, blob = doc["accessors"], [], bytearray()
    accessors, moved = [], {}

    def view(content: bytes, **extra) -> int:
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(content)} | extra)
        blob.extend(content + b"\0" * (-len(content) % 4))
        return len(views) - 1

    def content(index: int) -> bytes:
        v = doc["bufferViews"][index]
        return data[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]]

    def floats(index: int) -> np.ndarray:
        a = old[index]
        return np.frombuffer(content(a["bufferView"]), np.float32).reshape(a["count"], -1)

    def add(x: np.ndarray, kind: str, **extra) -> int:
        part = np.uint8 if extra.get("componentType") == BYTE else np.float32
        key = (kind, x.astype(part).tobytes())
        if key not in moved:                                                  # many bones share their keys
            accessors.append({"bufferView": view(key[1]), "componentType": FLOAT, "count": len(x), "type": kind} | extra)
            moved[key] = len(accessors) - 1
        return moved[key]

    def keep(index: int) -> int:
        if index not in moved:
            a = dict(old[index])
            if "bufferView" in a:
                target = doc["bufferViews"][a["bufferView"]].get("target")
                a["bufferView"] = view(content(a["bufferView"]), **({"target": target} if target else {}))
            if "sparse" in a:
                a["sparse"] = {k: v | {"bufferView": view(content(v["bufferView"]))} if isinstance(v, dict) else v
                               for k, v in a["sparse"].items()}
            accessors.append(a)
            moved[index] = len(accessors) - 1
        return moved[index]

    for m in doc["meshes"]:
        for p in m["primitives"]:
            for name, index in p["attributes"].items():
                if name in ("WEIGHTS_0", "COLOR_0") and old[index]["componentType"] == FLOAT:
                    x = floats(index)
                    if name == "WEIGHTS_0":
                        x = np.floor(x * 255 + 1e-4).astype(int)
                        x[np.arange(len(x)), x.argmax(1)] += 255 - x.sum(1)      # they must add up exactly
                    else:
                        x = np.round(np.clip(np.c_[x[:, :3], np.ones(len(x))], 0, 1) * 255)
                    p["attributes"][name] = add(x, "VEC4", componentType=BYTE, normalized=True)
                else:
                    p["attributes"][name] = keep(index)
            p["indices"] = keep(p["indices"])
            p["targets"] = [{k: keep(i) for k, i in t.items()} for t in p.get("targets", [])]
            if not p["targets"]:
                del p["targets"]
    for skin in doc["skins"]:
        skin["inverseBindMatrices"] = keep(skin["inverseBindMatrices"])
    for image in doc.get("images", []):
        image["bufferView"] = view(content(image["bufferView"]))

    rest = {"translation": (0, 0, 0), "rotation": (0, 0, 0, 1), "scale": (1, 1, 1)}
    for clip in doc["animations"]:
        channels, samplers = [], []
        for c in clip["channels"]:
            s, target = clip["samplers"][c["sampler"]], c["target"]
            t, x = floats(s["input"])[:, 0], floats(s["output"])
            node = doc["nodes"][target["node"]].get(target["path"], rest[target["path"]])
            if np.abs(x - node).max() < 1e-4:                                # stays as it stands
                continue
            k = needed(t, x, 0.0012 if target["path"] == "rotation" else 0.0004)
            if np.abs(x - x[0]).max() < 1e-4:
                k = k[:1]
            time = add(t[k][:, None], "SCALAR", min=[float(t[k[0]])], max=[float(t[k[-1]])])
            samplers.append({"input": time, "output": add(x[k], f"VEC{x.shape[1]}"), "interpolation": "LINEAR"})
            channels.append({"sampler": len(samplers) - 1, "target": target})
        clip["channels"], clip["samplers"] = channels, samplers

    doc["accessors"], doc["bufferViews"] = accessors, views
    doc["buffers"] = [{"byteLength": len(blob)}]
    text = json.dumps(doc, separators=(",", ":"), ensure_ascii=False).encode()
    text += b" " * (-len(text) % 4)
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(blob)) + struct.pack("<I4s", len(text), b"JSON")
                     + text + struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob))
