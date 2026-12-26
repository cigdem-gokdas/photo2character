"""Shapes as distance functions, and the meshes made from them. Metres, z up, the character looks towards -y."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import openvdb


def linear(hex_colour: str) -> np.ndarray:
    """#rrggbb -> linear light, which is what glTF vertex colours are."""
    c = np.array([int(hex_colour[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def vivid(c, amount: float) -> np.ndarray:
    """Purer (above 1) at the same lightness."""
    grey = np.dot(c, [0.2126, 0.7152, 0.0722])
    return np.clip(grey + (np.asarray(c) - grey) * amount, 0, 1)


def warm(hex_colour: str) -> np.ndarray:
    """Skin with the glow that cartoons have."""
    return np.clip(vivid(linear(hex_colour), 1.12) * [1.07, 1.0, 0.99], 0, 1)


def mix(a, b, t):
    t = np.asarray(t)[..., None] if np.ndim(t) else t
    return np.asarray(a) * (1 - t) + np.asarray(b) * t


def step(lo, hi, x):
    """0 below lo, 1 above hi, smooth between."""
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def bell(x, width):
    return np.exp(-(x / width) ** 2)


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


# --- distance functions: points (n, 3) -> n distances, negative inside ---------------------------------------

def ellipsoid(p, centre, radii):
    q, r = p - np.asarray(centre), np.asarray(radii, float)
    k0, k1 = np.linalg.norm(q / r, axis=1), np.linalg.norm(q / r ** 2, axis=1)
    return np.where(k1 > 1e-9, k0 * (k0 - 1) / np.maximum(k1, 1e-9), -r.min())


def cone(p, a, b, ra, rb):
    """A capsule from a to b whose radius runs from ra to rb."""
    a, ab = np.asarray(a, float), np.asarray(b, float) - np.asarray(a, float)
    t = np.clip((p - a) @ ab / (ab @ ab), 0, 1)
    return np.linalg.norm(p - a - t[:, None] * ab, axis=1) - (ra + (rb - ra) * t)


def box(p, centre, half, r=0.0, axes=None):
    q = p - np.asarray(centre)
    if axes is not None:
        q = q @ np.asarray(axes).T
    q = np.abs(q) - (np.asarray(half) - r)
    return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - r


def ring(p, centre, normal, big, small, squash=1.0):
    """A torus; squash > 1 makes it taller along its axis."""
    q, n = p - np.asarray(centre), unit(normal)
    h = q @ n
    return np.hypot(np.linalg.norm(q - h[:, None] * n, axis=1) - big, h / squash) - small


def union(*ds, k=0.0):
    out = ds[0]
    for d in ds[1:]:
        if k:
            h = np.clip(0.5 + 0.5 * (d - out) / k, 0, 1)
            out = d * (1 - h) + out * h - k * h * (1 - h)
        else:
            out = np.minimum(out, d)
    return out


def cut(d, tool, k=0.004):
    """d without tool, with an edge rounded by k."""
    return -union(-d, tool, k=k)


# --- meshes ---------------------------------------------------------------------------------------------------

@dataclass
class Part:
    """A piece of the character: geometry, colours per vertex, a material, and what moves it."""

    verts: np.ndarray
    faces: list
    colour: np.ndarray
    material: str
    bones: dict | list[str]                    # {bone: weights} or the names among which nearness decides
    normals: np.ndarray | None = None
    uv: np.ndarray | None = None
    corner_uv: np.ndarray | None = None        # per face corner, where a print is laid out face by face
    shapes: dict[str, np.ndarray] = field(default_factory=dict)      # name -> moved vertices

    def __post_init__(self):
        self.colour = np.broadcast_to(self.colour, (len(self.verts), 3)).copy()


def gradient(fn, p, h=5e-4):
    e = np.eye(3) * h
    return unit(np.stack([fn(p + e[i]) - fn(p - e[i]) for i in range(3)], 1))


def mesh(fn, lo, hi, cell):
    """The surface fn = 0 inside a box, as (vertices, quads, normals)."""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    shape = np.ceil((hi - lo) / cell).astype(int) + 1
    axes = [lo[i] + np.arange(shape[i]) * cell for i in range(3)]
    p = np.stack(np.meshgrid(*axes, indexing="ij"), -1).reshape(-1, 3)
    band = 4 * cell
    d = np.empty(len(p), np.float32)
    for i in range(0, len(p), 400_000):
        d[i:i + 400_000] = fn(p[i:i + 400_000])
    grid = openvdb.FloatGrid(background=band)
    grid.copyFromArray(np.clip(d, -band, band).reshape(shape))
    v, quads = grid.convertToQuads(isovalue=0.0)
    v = v.astype(float) * cell + lo
    for _ in range(2):                         # onto the true surface: the grid only came close
        n = gradient(fn, v)
        v -= np.clip(fn(v), -cell / 2, cell / 2)[:, None] * n
    n = gradient(fn, v)
    quads = quads.astype(int)
    a, b, c = (v[quads[:, i]] for i in range(3))
    if (np.cross(b - a, c - a) * n[quads[:, 0]]).sum() < 0:
        quads = quads[:, ::-1]
    return v, quads.tolist(), n


def solid(fn, lo, hi, cell, colour, material, bones) -> Part:
    """A Part from a distance function; colour may be a function of (points, normals)."""
    v, f, n = mesh(fn, lo, hi, cell)
    return Part(v, f, colour(v, n) if callable(colour) else colour, material, bones, normals=n)


def frames(path):
    """A direction and two normals along a path, without twist."""
    path = np.asarray(path, float)
    t = unit(np.gradient(path, axis=0))
    side = unit(np.cross(t[0], [0.3, 0.2, 1.0] if abs(t[0][2]) < 0.9 else [1.0, 0, 0]))
    sides = [side]
    for d in t[1:]:
        side = unit(side - (side @ d) * d)
        sides.append(side)
    sides = np.array(sides)
    return t, sides, np.cross(t, sides)


def tube(path, wide, thick, up=None, n=10):
    """A closed tube along a path. `up` (per point) is the way its flat side faces. -> verts, faces, uv"""
    path = np.asarray(path, float)
    m = len(path)
    if up is None:
        _, side, up = frames(path)
    else:
        t = unit(np.gradient(path, axis=0))
        side = unit(np.cross(t, up))
        up = np.cross(side, t)
    wide, thick = np.broadcast_to(wide, m), np.broadcast_to(thick, m)
    a = np.arange(n) / n * 2 * np.pi
    rings = (path[:, None] + side[:, None] * (np.cos(a)[None] * wide[:, None])[..., None]
             + up[:, None] * (np.sin(a)[None] * thick[:, None])[..., None])
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    uv = np.stack(np.broadcast_arrays(np.abs(np.arange(n) / n * 2 - 1)[None], run[:, None]), -1).reshape(-1, 2)
    v = np.vstack([rings.reshape(-1, 3), path[0], path[-1]])
    uv = np.vstack([uv, [0.5, 0], [0.5, run[-1]]])
    f = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j)
         for i in range(m - 1) for j in range(n)]
    first, last = m * n, m * n + 1
    f += [(first, (j + 1) % n, j) for j in range(n)]
    f += [(last, (m - 1) * n + j, (m - 1) * n + (j + 1) % n) for j in range(n)]
    return v, f, uv


def outward(v, f, away_from):
    """Turn all faces round when they look towards the given points (one per vertex) instead of away."""
    tri = np.array([q[:3] for q in f])
    a, b, c = (v[tri[:, i]] for i in range(3))
    if (np.cross(b - a, c - a) * (a - np.broadcast_to(away_from, v.shape)[tri[:, 0]])).sum() < 0:
        return [tuple(reversed(q)) for q in f]
    return f


def smooth_path(points, n):
    """Catmull-Rom through the points, n samples."""
    p = np.asarray(points, float)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    t = np.linspace(0, len(p) - 3 - 1e-9, n)
    i = t.astype(int)
    u = (t - i)[:, None]
    a, b, c, d = p[i], p[i + 1], p[i + 2], p[i + 3]
    return 0.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u ** 2 + (3 * b - a - 3 * c + d) * u ** 3)
