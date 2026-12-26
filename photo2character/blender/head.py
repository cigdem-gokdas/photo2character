"""The head: one skin with real openings for eyes and mouth, and everything on it that moves with the face.

A point of the face is q = (a, b): the angle from straight ahead, a towards the character's left, b up. `Head.at`
puts q on the head, also while the mouth opens or an eye closes, so lashes, brows, beard and teeth follow the skin
by asking the same function.
"""

from __future__ import annotations

import numpy as np
from mathutils.geometry import delaunay_2d_cdt

from .geo import Part, bell, cone, ellipsoid, linear, mix, outward, ring, solid, step, union, unit, vivid, warm

C = np.array([0.0, 0.0, 0.778])                 # the middle of the head
EYE = np.array([0.415, -0.19])                 # q of the left eye; the right one is mirrored
NOSE_B, MOUTH_B, MOUTH_W = -0.49, -0.755, 0.185
EYE_R = 0.16                                   # the eyeball is much larger than its opening: a flat cartoon eye
IRIS_R = 0.0345
BIG, CHIN = 1.23, np.array([0.0, 0.0, 0.622])  # the finished head grows by this much, from the chin up
ROUND = 2.3                                    # 2 is an ellipse, more is squarer

# how far each movement goes; mouth shapes are mixtures of the same few movements
MOUTH = {
    "viseme_sil": {}, "viseme_PP": dict(press=1), "viseme_FF": dict(open=0.12, tuck=1, upper=0.5),
    "viseme_TH": dict(open=0.32, tongue=1), "viseme_DD": dict(open=0.28, tongue=0.6, wide=0.15),
    "viseme_kk": dict(open=0.36, wide=0.1), "viseme_CH": dict(open=0.28, pucker=0.5, out=0.8, upper=0.7),
    "viseme_SS": dict(open=0.16, wide=0.45, upper=0.4), "viseme_nn": dict(open=0.24, tongue=0.7, wide=0.1),
    "viseme_RR": dict(open=0.3, pucker=0.35, out=0.5), "viseme_aa": dict(open=1.0, upper=0.3),
    "viseme_E": dict(open=0.58, wide=0.45, upper=0.3), "viseme_I": dict(open=0.32, wide=0.65, upper=0.3),
    "viseme_O": dict(open=0.70, pucker=0.65, out=0.9, upper=1.7), "viseme_U": dict(open=0.34, pucker=0.95, out=1.0, upper=1.4),
    "jawOpen": dict(open=1.0), "mouthPucker": dict(pucker=1.0, out=1.0),
    "mouthSmileLeft": dict(smile_l=1.0), "mouthSmileRight": dict(smile_r=1.0),
    "mouthFrownLeft": dict(smile_l=-0.8), "mouthFrownRight": dict(smile_r=-0.8),
}
EYES = {
    "eyeBlinkLeft": dict(blink_l=1.0), "eyeBlinkRight": dict(blink_r=1.0),
    "eyeWideLeft": dict(wide_l=1.0), "eyeWideRight": dict(wide_r=1.0),
    "eyeSquintLeft": dict(squint_l=1.0), "eyeSquintRight": dict(squint_r=1.0),
    "browInnerUp": dict(inner=1.0), "browOuterUpLeft": dict(outer_l=1.0), "browOuterUpRight": dict(outer_r=1.0),
    "browDownLeft": dict(down_l=1.0), "browDownRight": dict(down_r=1.0),
}
SHAPES = MOUTH | EYES


def direction(q):
    theta = np.linalg.norm(q, axis=-1)
    s = np.sinc(theta / np.pi)                                   # sin(theta) / theta
    return np.stack([q[..., 0] * s, -np.cos(theta), q[..., 1] * s], -1)


def grow(p):
    return CHIN + (np.asarray(p) - CHIN) * BIG


def to_q(d):
    """Directions from the middle of the head -> q."""
    d = unit(d)
    theta = np.arccos(np.clip(-d[..., 1], -1, 1))
    s = theta / np.maximum(np.hypot(d[..., 0], d[..., 2]), 1e-9)
    return np.stack([d[..., 0] * s, d[..., 2] * s], -1)


class Head:
    def __init__(self, spec: dict):
        self.spec, f = spec, spec["face"]
        self.w = 0.93 + 0.14 * f["width"]
        self.jaw = f["jaw"]
        self.nose = 0.014 + 0.018 * f["nose"]
        self.lips = 0.5 + f["lips"]
        size = 0.94 + 0.22 * f["eyes"]
        self.eye_w, self.eye_up, self.eye_low = 0.212 * size, 0.212 * size, 0.212 * size
        self.balls = {}                                          # before the head grows
        for side in (1, -1):
            q = EYE * [side, 1]
            d = direction(q[None])[0]
            self.balls[side] = C + d * (self.plain(q[None])[0] - EYE_R - 0.0015)

    # --- the resting surface ----------------------------------------------------------------------------------
    def distance(self, p):
        """Distance to the head without nose and lips."""
        p, w, j = p - C, self.w, self.jaw
        m = p * [1, 1, 1]
        m[:, 0] = np.abs(m[:, 0])
        return union(
            ellipsoid(p, (0, 0.008, 0.012), (0.168 * w, 0.168, 0.166)),
            ellipsoid(m, (0.060 * w, -0.060, -0.070), (0.088, 0.086, 0.078)),
            ellipsoid(p, (0, -0.02, -0.075), ((0.128 + 0.016 * j) * w, 0.12, 0.09)),
            ellipsoid(p, (0, -0.088, -0.112), (0.040 + 0.040 * j, 0.048, 0.052 + 0.006 * j)), k=0.05)

    def grown_distance(self, p):
        return self.distance(CHIN + (p - CHIN) / BIG) * BIG

    def reach(self, d):
        """How far the head goes in these directions."""
        lo, hi = np.zeros(len(d)), np.full(len(d), 0.3)
        for _ in range(26):
            mid = (lo + hi) / 2
            inside = self.distance(C + d * mid[:, None]) < 0
            lo, hi = np.where(inside, mid, lo), np.where(inside, hi, mid)
        return lo

    def plain(self, q):
        a, b = q[:, 0], q[:, 1]
        r = self.reach(direction(q))
        tip = np.exp(-(a / 0.085) ** 2 - ((b - NOSE_B) / 0.07) ** 2)
        wings = np.exp(-((np.abs(a) - 0.075) / 0.05) ** 2 - ((b - NOSE_B + 0.03) / 0.05) ** 2)
        return r + self.nose * tip + self.nose * 0.22 * wings

    # --- eyes ---------------------------------------------------------------------------------------------------
    def eye(self, q, side):
        """(f, x, y): f = 1 on the rim of the eye, x and y the rim point in the same direction."""
        x = (q[:, 0] - side * EYE[0]) / self.eye_w
        y = (q[:, 1] - EYE[1]) / np.where(q[:, 1] > EYE[1], self.eye_up, self.eye_low)
        f = (np.abs(x) ** ROUND + np.abs(y) ** ROUND) ** (1 / ROUND)
        return f, x / np.maximum(f, 1e-6), y / np.maximum(f, 1e-6)

    def rim(self, side, n, f=1.0):
        t = np.arange(n) / n * 2 * np.pi
        c, s = np.cos(t), np.sin(t)
        r = f / (np.abs(c) ** ROUND + np.abs(s) ** ROUND) ** (1 / ROUND)
        return np.stack([side * EYE[0] + c * r * self.eye_w,
                         EYE[1] + s * r * np.where(s > 0, self.eye_up, self.eye_low)], 1)

    def on_ball(self, d, side, lift):
        e = self.balls[side] - C
        k = d @ e
        return k + np.sqrt(np.maximum(k * k - e @ e + (EYE_R + lift) ** 2, 0))

    # --- mouth --------------------------------------------------------------------------------------------------
    def slit(self, a):
        """The line where the lips meet: a small smile."""
        u = np.clip(np.abs(a) / MOUTH_W, 0, 1.5)
        return MOUTH_B + 0.090 * u ** 2

    def move_mouth(self, q, m):
        a, b = q[:, 0], q[:, 1]
        u, v = a / MOUTH_W, b - self.slit(a)
        lens = np.maximum(1 - u ** 2, 0) ** 0.55
        near = np.exp(-(u / 1.6) ** 2 - (v / 0.25) ** 2)
        g = m.get
        up = (0.05 * g("open", 0) + 0.05 * g("upper", 0)) * lens * bell(v, 0.11)
        down = -(0.27 * g("open", 0) - 0.05 * g("tuck", 0)) * lens * bell(v, 0.42)
        db = np.where(v >= 0, up, down)
        da = a * near * (0.24 * g("wide", 0) - 0.5 * g("pucker", 0))
        db -= 0.085 * g("pucker", 0) * u ** 2 * np.exp(-(u / 1.3) ** 4) * bell(v, 0.12)          # round, not smiling
        out = 0.011 * g("out", 0) * np.exp(-(u / 0.8) ** 2 - (v / 0.13) ** 2)
        out -= 0.004 * g("press", 0) * np.exp(-(u / 1.1) ** 2 - (v / 0.05) ** 2)
        out -= 0.005 * g("tuck", 0) * np.exp(-(u / 0.9) ** 2 - ((v + 0.03) / 0.06) ** 2)
        db -= 0.022 * g("press", 0) * np.sign(v) * np.exp(-(u / 1.1) ** 2 - ((np.abs(v) - 0.06) / 0.05) ** 2)
        for side, amount in ((1, g("smile_l", 0)), (-1, g("smile_r", 0))):
            if amount:
                corner = np.exp(-((side * u - 1.05) / 0.75) ** 2 - (v / 0.2) ** 2)
                cheek = np.exp(-((side * a - 0.42) / 0.2) ** 2 - ((b + 0.55) / 0.16) ** 2)
                db += amount * (0.075 * corner + 0.03 * cheek)
                da += side * amount * 0.035 * corner
                out += max(amount, 0) * 0.006 * cheek
        return np.stack([da, db], 1), out

    # --- the one function everything sits on --------------------------------------------------------------------
    def at(self, q, lift=0.0, m=None, inner=None):
        """Where q is in space, `lift` metres above the skin, with the movements m."""
        q, m = np.asarray(q, float), m or {}
        a, b = q[:, 0], q[:, 1]
        shift, out = self.move_mouth(q, m)
        balls = []
        for side, s in ((1, "l"), (-1, "r")):
            f, x, y = self.eye(q, side)
            rim_b = y * np.where(y > 0, self.eye_up, self.eye_low)
            meet = -0.52 * self.eye_low * np.maximum(1 - np.abs(x) ** ROUND, 0) ** (1 / ROUND)
            hold = 1 - step(1.0, 1.95, f)
            near = f < 1.95
            close = m.get(f"blink_{s}", 0) + np.where(y < 0, 0.55 * m.get(f"squint_{s}", 0), 0.0)
            shift[:, 1] += near * hold * (close * (meet - rim_b)
                                          + np.where(y > 0, 0.13 * m.get(f"wide_{s}", 0) * rim_b, 0))
            brow = np.exp(-((b - 0.235) / 0.17) ** 2) * (side * a > 0)
            inside = bell(side * a - 0.2, 0.2)
            shift[:, 1] += brow * (0.09 * m.get("inner", 0) * inside
                                   + 0.075 * m.get(f"outer_{s}", 0) * bell(side * a - 0.52, 0.25)
                                   - m.get(f"down_{s}", 0) * (0.05 + 0.05 * inside))
            balls.append((side, f))
        u, v = a / MOUTH_W, b - self.slit(a)
        lens = step(1.2, 0.6, np.abs(u))
        out = out + self.lips * lens * (0.0032 * bell(v - 0.026, 0.026) + 0.0044 * bell(v + 0.034, 0.030))
        out -= 0.0018 * bell(np.abs(u) - 1.10, 0.16) * bell(v, 0.07)                 # dimples at the corners
        q2 = q + shift
        d = direction(q2)
        r = self.plain(q2) + out
        for side, f in balls:
            lid = self.on_ball(d, side, 0.0036 + 0.0014 * bell(f - 1.14, 0.1))
            r = mix2(lid, r, step(1.08, 1.95, f))
            r = np.where(self.eye(q2, side)[0] < 1.6, np.maximum(r, lid), r)          # a closing lid slides over the ball
            if inner is not None:                                                    # the wall behind the rim
                r = np.where((f < 1.2) & inner, self.on_ball(d, side, -0.002), r)
        return C + d * (r + lift)[:, None]

    # --- parts --------------------------------------------------------------------------------------------------
    def part(self, q, faces, lift, colour, material, inner=None) -> Part:
        q, lift = np.asarray(q, float), np.broadcast_to(lift, len(q))
        rest = self.at(q, lift, inner=inner)
        shapes = {name: self.at(q, lift, m, inner) for name, m in SHAPES.items()}
        return Part(rest, faces, colour, material, ["Head"], shapes=shapes)

    def ribbon(self, path, wide, thick, lift, colour, material, n=8) -> Part:
        """A tapered strip along a path in q, lying on the skin."""
        path = np.asarray(path, float)
        m = len(path)
        t = unit(np.gradient(path, axis=0))
        side = np.stack([-t[:, 1], t[:, 0]], 1)
        ang = np.arange(n) / n * 2 * np.pi
        q = (path[:, None] + side[:, None] * (np.cos(ang)[None] * np.broadcast_to(wide, m)[:, None])[..., None])
        up = np.broadcast_to(lift, m)[:, None] + np.sin(ang)[None] * np.broadcast_to(thick, m)[:, None]
        q = np.vstack([q.reshape(-1, 2), path[:1], path[-1:]])
        up = np.r_[up.ravel(), np.broadcast_to(lift, m)[[0, -1]]]
        f = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j)
             for i in range(m - 1) for j in range(n)]
        f += [(m * n, (j + 1) % n, j) for j in range(n)]
        f += [(m * n + 1, (m - 1) * n + j, (m - 1) * n + (j + 1) % n) for j in range(n)]
        part = self.part(q, f, up, colour, material)
        centre = self.at(path, np.broadcast_to(lift, m))
        part.faces = outward(part.verts, f, np.vstack([np.repeat(centre, n, 0), centre[:1], centre[-1:]]))
        return part

    def triangles(self):
        """Points of the face in q and the triangles between them, with holes for eyes and mouth."""
        loops, pts, n_eye, n_lip = [], [], 44, 30
        for side in (1, -1):
            loops.append(self.rim(side, n_eye))
        a = np.linspace(-1, 1, n_lip + 1)
        a = np.sin(a * np.pi / 2) * MOUTH_W
        gap = 0.0035 * np.maximum(1 - (a / MOUTH_W) ** 2, 0) ** 0.5
        loops.append(np.vstack([np.stack([a, self.slit(a) + gap], 1),
                                np.stack([a, self.slit(a) - gap], 1)[-2:0:-1]]))
        for side in (1, -1):
            for f in (1.05, 1.12, 1.21, 1.33, 1.5, 1.72):
                pts.append(self.rim(side, n_eye, f))
        for off in (0.012, 0.028, 0.048, 0.072, 0.1):
            for s in (1, -1):
                pts.append(np.stack([a * (1 + off), self.slit(a) + s * off * (0.35 + 0.65 * (1 - np.abs(a / MOUTH_W) ** 3))], 1))

        def grid(size, box):
            x, y = np.meshgrid(np.arange(box[0], box[1], size), np.arange(box[2], box[3], size * 0.866))
            x = x + (np.arange(len(x)) % 2)[:, None] * size / 2
            return np.stack([x.ravel(), y.ravel()], 1)

        taken = np.vstack(pts)
        nose = grid(0.026, (-0.19, 0.19, NOSE_B - 0.14, NOSE_B + 0.17))
        coarse = grid(0.044 if self.spec["beard"] in ("full", "goatee") else 0.062, (-1.35, 1.35, -1.35, 1.35))
        coarse = coarse[np.linalg.norm(coarse, axis=1) < 1.33]
        for extra, near in ((nose, 0.017), (coarse, 0.030)):
            free = np.min(np.linalg.norm(extra[:, None] - taken[None], axis=2), 1) > near
            free &= (self.eye(extra, 1)[0] > 1.72) & (self.eye(extra, -1)[0] > 1.72)
            taken = np.vstack([taken, extra[free]])
        rings = []
        for i, th in enumerate(np.linspace(1.42, 3.0, 14)):
            t = (np.arange(60) + 0.5 * (i % 2)) / 60 * 2 * np.pi
            rings.append(np.stack([np.cos(t), np.sin(t)], 1) * th)
        q = np.vstack([*loops, taken, *rings])
        edges, start = [], 0
        for loop in loops:
            n = len(loop)
            edges += [(start + i, start + (i + 1) % n) for i in range(n)]
            start += n
        out = delaunay_2d_cdt([tuple(p) for p in q], edges, [], 0, 1e-7)
        assert len(out[0]) == len(q), "points fell together"
        order = [src[0] for src in out[3]]
        tri = np.array([[order[i] for i in f] for f in out[2]])
        mid = q[tri].mean(1)
        hole = (self.eye(mid, 1)[0] < 0.995) | (self.eye(mid, -1)[0] < 0.995)
        hole |= (tri < start).all(1) & (tri >= start - len(loops[2])).all(1)
        # q is the face seen from the front, so counter-clockwise there looks outwards
        ccw = np.cross(q[tri[:, 1]] - q[tri[:, 0]], q[tri[:, 2]] - q[tri[:, 0]]) > 0
        tri = np.where(ccw[:, None], tri, tri[:, ::-1])[~hole]
        faces = [tuple(int(i) for i in t) for t in tri]
        last = len(q) - 60
        faces += [(len(q), last + (i + 1) % 60, last + i) for i in range(60)]           # close the back
        return np.vstack([q, [[0, 3.1]]]), faces, loops

    def skin_colour(self, q):
        a, b = q[:, 0], q[:, 1]
        base = warm(self.spec["skin"])
        red = mix(base * [1.0, 0.50, 0.46], linear("#ff4a5e") * base.max(), 0.45)
        c = np.broadcast_to(base, (len(q), 3)).copy()
        c = mix(c, red, 0.62 * np.exp(-((np.abs(a) - 0.54) / 0.20) ** 2 - ((b + 0.55) / 0.16) ** 2))
        c = mix(c, red, 0.42 * np.exp(-(a / 0.1) ** 2 - ((b - NOSE_B) / 0.08) ** 2))
        c = mix(c, red, 0.20 * bell(np.linalg.norm(q - [0, -1.12], axis=1), 0.16))
        for side in (1, -1):
            f = self.eye(q, side)[0]
            c = mix(c, base * [0.80, 0.56, 0.50], 0.55 * bell(f - 1.0, 0.13))
        u, v = np.abs(a) / MOUTH_W, b - self.slit(a)
        tall = np.where(v > 0, 0.036, 0.050) * (0.6 + 0.4 * self.lips) * np.maximum(1.05 - u ** 2, 0) ** 0.6
        lip = step(1.25, 0.8, np.abs(v) / np.maximum(tall, 1e-4))
        c = mix(c, mix(base, vivid(linear(self.spec["lips"]), 1.25), 0.8), lip)
        if self.spec["beard"] == "stubble":
            c = mix(c, linear(self.spec["hair"]["color"]), 0.38 * self.beard_mask(q, "full") * (1 - lip))
        return c

    def beard_mask(self, q, kind):
        a, b = np.abs(q[:, 0]), q[:, 1]
        v = b - self.slit(q[:, 0])
        lip = step(0.075, 0.12, np.abs(v)) + step(1.05, 1.3, a / MOUTH_W)
        lip = np.clip(lip, 0, 1)
        under = step(1.75, 1.5, np.hypot(a, b))
        if kind == "goatee":
            return lip * under * step(0.40, 0.30, a) * step(-0.60, -0.70, b)
        line = np.interp(a, [0, 0.12, 0.34, 0.6, 0.9, 1.2, 1.5], [-0.585, -0.585, -0.70, -0.66, -0.42, -0.02, 0.1])
        return lip * under * step(0.0, 0.09, line - b) * step(1.62, 1.5, a)

    def build(self) -> list[Part]:
        spec, parts = self.spec, []
        q, faces, loops = self.triangles()
        skin = self.part(q, faces, 0.0, self.skin_colour(q), "skin")
        parts.append(skin)
        dark = linear(spec["skin"]) * [0.42, 0.24, 0.2]

        # eyes: the wall behind the rim, the white, the iris
        for i, side in enumerate((1, -1)):
            rim = loops[i]
            n = len(rim)
            wall = np.vstack([rim, rim])
            f = [(j, (j + 1) % n, n + (j + 1) % n, n + j) for j in range(n)]
            back = np.r_[np.zeros(n, bool), np.ones(n, bool)]
            parts.append(self.part(wall, f, 0.0, dark, "skin", inner=back))
            parts += self.eyeball(side)
            parts.append(self.lashes(side))
            parts.append(self.brow(side))
        parts += self.mouth_inside(loops[2])

        beard = spec["beard"]
        if beard in ("full", "goatee"):
            mask = self.beard_mask(q, beard)
            keep = [f for f in faces if max(mask[i] for i in f) > 0.02]
            used = sorted({i for f in keep for i in f})
            new = {old: k for k, old in enumerate(used)}
            bq, bm = q[used], mask[used]
            lumps = 0.5 + 0.5 * np.sin(bq[:, 0] * 34 + 3 * np.sin(bq[:, 1] * 9)) * np.cos(bq[:, 1] * 21)
            low = step(-0.7, -1.15, bq[:, 1])
            lift = -0.004 + bm * (0.012 + 0.005 * lumps + 0.014 * low)
            hair = linear(spec["hair"]["color"])
            parts.append(self.part(bq, [tuple(new[i] for i in f) for f in keep], lift,
                                   hair * (0.75 + 0.5 * lumps)[:, None], "hair"))
        if beard in ("full", "goatee", "mustache"):
            t = np.linspace(0, 1, 14)
            for side in (1, -1):
                path = np.stack([side * (0.012 + 0.235 * t), -0.635 + 0.015 * np.sin(t * 3) - 0.085 * t ** 2], 1)
                parts.append(self.ribbon(path, 0.048 * (1 - t ** 3) * step(-0.3, 0.3, t) + 0.004, 0.0085 * (1 - t ** 3) + 0.001,
                                         0.004, linear(spec["hair"]["color"]) * 0.95, "hair", n=10))
        return parts

    def eyeball(self, side) -> list[Part]:
        rings, n = np.linspace(0, 1.12, 7)[1:], 36
        q = np.vstack([[EYE * [side, 1]], *[self.rim(side, n, f) for f in rings]])
        d = direction(q)
        v = C + d * self.on_ball(d, side, 0.0)[:, None]
        f = [(0, 1 + j, 1 + (j + 1) % n) for j in range(n)]
        f += [(1 + i * n + j, 1 + (i + 1) * n + j, 1 + (i + 1) * n + (j + 1) % n, 1 + i * n + (j + 1) % n)
              for i in range(len(rings) - 1) for j in range(n)]
        edge = np.r_[0, np.repeat(rings, n)]
        shade = np.where(q[:, 1] > EYE[1], 1.0, 0.35) * step(0.62, 1.05, edge)            # shadow of the lid
        white = mix(np.array([0.93, 0.93, 0.95]), np.array([0.50, 0.42, 0.46]), 0.7 * shade)
        ball = Part(v, outward(v, f, self.balls[side]), white, "eyewhite", ["Head"])

        centre = self.balls[side]
        look = EYE * [side, 1] + [-side * 0.022, 0.012]
        d = direction(look[None])
        axis = unit(C + d[0] * self.on_ball(d, side, 0)[0] - centre)
        x = unit(np.cross([0, 0, 1.0], axis))
        z = np.cross(axis, x)
        k, r = 40, np.linspace(0, 1, 7)[1:]
        t = np.arange(k) / k * 2 * np.pi
        disc = np.vstack([[0, 0], *[np.stack([np.cos(t), np.sin(t)], 1) * s for s in r]])
        ang = disc * IRIS_R / EYE_R
        far = np.linalg.norm(ang, axis=1)
        v = centre + (EYE_R + 0.0007) * (np.cos(far)[:, None] * axis
                                         + np.sinc(far / np.pi)[:, None] * (ang[:, :1] * x + ang[:, 1:] * z))
        f = [(0, 1 + j, 1 + (j + 1) % k) for j in range(k)]
        f += [(1 + i * k + j, 1 + (i + 1) * k + j, 1 + (i + 1) * k + (j + 1) % k, 1 + i * k + (j + 1) % k)
              for i in range(len(r) - 1) for j in range(k)]
        iris = Part(v, outward(v, f, centre), np.ones(3), "iris", ["LeftEye" if side > 0 else "RightEye"],
                    uv=disc * 0.5 + 0.5)
        return [ball, iris]

    def lashes(self, side) -> Part:
        long = self.spec["face"]["lashes"]
        t = np.linspace(np.pi * 1.02, -0.10 - 0.12 * long, 26)                      # inner corner to outer
        f = 1.03 + 0.035 * long
        c, s = np.cos(t), np.sin(t)
        r = f / (np.abs(c) ** ROUND + np.abs(s) ** ROUND) ** (1 / ROUND)
        path = np.stack([side * (EYE[0] + c * r * self.eye_w),
                         EYE[1] + s * r * np.where(s > 0, self.eye_up, self.eye_low)], 1)
        run = np.linspace(0, 1, len(t))
        wing = long * step(0.80, 1.0, run)
        path += np.stack([side * 0.055 * wing, 0.030 * wing], 1)
        body = np.sin(np.pi * np.clip(run * 0.9 + 0.06, 0, 1)) ** 0.7
        wide = (0.012 + 0.014 * long) * body * (0.7 + 0.8 * run) * (1 - 0.85 * step(0.88, 1.0, run)) + 0.001
        colour = mix(linear(self.spec["hair"]["color"]) * 0.35, linear("#1a100c"), 0.6)
        return self.ribbon(path, wide, 0.0016 + 0.0012 * long * body, 0.0012 + 0.004 * wing, colour, "hair")

    def brow(self, side) -> Part:
        thick = self.spec["face"]["brows"]
        t = np.linspace(0, 1, 16)
        path = np.stack([side * (0.185 + 0.43 * t), 0.205 + 0.085 * np.sin(np.pi * (0.12 + 0.75 * t)) - 0.05 * t], 1)
        wide = (0.021 + 0.026 * thick) * (1 - 0.8 * t ** 2.2) * step(-0.12, 0.12, t)
        colour = linear(self.spec["hair"]["color"])
        colour = colour * (0.7 if colour.mean() > 0.02 else 0.9)
        return self.ribbon(path, wide + 0.002, 0.0035 + 0.003 * thick, 0.0012, colour, "hair", n=10)

    def mouth_inside(self, loop) -> list[Part]:
        """A dark pocket behind the lips, teeth and a tongue."""
        n, depth = len(loop), (0.0, 0.12, 0.35, 0.65, 0.9)
        goal = C + direction(np.array([[0, MOUTH_B - 0.03]]))[0] * 0.105

        def pocket(m):
            lips = self.at(loop, 0.0, m)
            mid = lips.mean(0)
            rows = []
            for k, s in enumerate(depth):
                wider = 1 + 0.25 * np.sin(np.pi * min(s * 1.4, 1)) * (k > 1) - 0.04 * (k == 1)
                rows.append((mid + (lips - mid) * wider) * (1 - s) + (goal + (lips - mid) * 0.6) * s)
            return np.vstack([*rows, rows[-1].mean(0)])

        f = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j)
             for i in range(len(depth) - 1) for j in range(n)]
        end = (len(depth) - 1) * n
        f += [(end + j, end + (j + 1) % n, end + n) for j in range(n)]
        lip = mix(linear(self.spec["skin"]), linear(self.spec["lips"]), 0.75)
        shades = [lip * 0.8, linear("#8c2f35"), linear("#5a171d"), linear("#33090d"), linear("#1c0407")]
        colour = np.vstack([*[np.tile(c, (n, 1)) for c in shades], shades[-1]])
        opened = pocket(MOUTH["viseme_aa"])
        f = outward(opened, f, opened.mean(0))
        f = [tuple(reversed(x)) for x in f]                                            # seen from within
        parts = [Part(pocket({}), f, colour, "mouth", ["Head"], shapes={k: pocket(m) for k, m in SHAPES.items()})]

        # upper teeth: one smooth band that only shows below the lip when the mouth opens
        k = 17
        a = np.linspace(-0.76, 0.76, k) * MOUTH_W
        rows = ((0.055, -0.0095), (0.02, -0.0068), (-0.028, -0.0068), (-0.034, -0.0085), (-0.03, -0.0125))

        def teeth(m):
            keep = {key: m.get(key, 0) for key in ("wide", "pucker")}
            return np.vstack([self.at(np.stack([a, self.slit(a) * 0 + MOUTH_B + 0.02 * (a / MOUTH_W) ** 2 + b
                                                * (1 - 0.35 * (a / MOUTH_W) ** 2)], 1), off, keep) for b, off in rows])

        f = [(i * k + j, i * k + j + 1, (i + 1) * k + j + 1, (i + 1) * k + j) for i in range(4) for j in range(k - 1)]
        rest = teeth({})
        parts.append(Part(rest, outward(rest, f, C), np.array([0.90, 0.88, 0.84]), "teeth", ["Head"],
                          shapes={name: teeth(m) for name, m in SHAPES.items()}))

        # tongue: lies on the lower lip's side and comes forward for th, d, n
        def tongue(m):
            low = self.at(np.array([[0, MOUTH_B - 0.012]]), 0.0, m)[0]
            go = m.get("tongue", 0)
            centre = low + direction(np.array([[0, MOUTH_B]]))[0] * (-0.030 + 0.017 * go) + [0, 0, -0.004 + 0.009 * go]
            u, w = np.meshgrid(np.linspace(0, 2 * np.pi, 14, endpoint=False), np.linspace(0.02, np.pi - 0.02, 9))
            ball = np.stack([np.cos(u) * np.sin(w) * 0.0175, -np.cos(w) * 0.021, np.sin(u) * np.sin(w) * 0.0062], -1)
            return centre + ball.reshape(-1, 3)

        f = [(i * 14 + j, i * 14 + (j + 1) % 14, (i + 1) * 14 + (j + 1) % 14, (i + 1) * 14 + j)
             for i in range(8) for j in range(14)]
        rest = tongue({})
        parts.append(Part(rest, outward(rest, f, rest.mean(0)), linear("#d9636a"), "mouth", ["Head"],
                          shapes={name: tongue(m) for name, m in SHAPES.items()}))
        return parts

    def ears(self) -> list[Part]:
        out = []
        base = warm(self.spec["skin"])
        for side in (1, -1):
            d = unit(np.array([side, 0.10, -0.20]))
            at = C + d * (self.reach(d[None])[0] + 0.004)
            axis = unit(np.array([side * 0.75, -0.62, 0.05]))                             # the way the ear opens
            up = unit(np.array([side * 0.12, 0.16, 1.0]))
            across = np.cross(axis, up)

            def ear(p, at=at, axis=axis, up=up, across=across):
                q = (p - at) @ np.stack([across, up, axis]).T
                shell = union(ellipsoid(q, (0, 0.006, 0), (0.026, 0.032, 0.012)),
                              ellipsoid(q, (0, -0.022, 0), (0.014, 0.014, 0.010)), k=0.012)
                bowl = ellipsoid(q, (0, 0.004, 0.012), (0.016, 0.021, 0.011))
                rim = ring(q * [1.22, 1, 1], (0, 0.006, 0.005), (0, 0, 1), 0.0275, 0.0042)
                return union(-union(-shell, bowl, k=0.006), rim, k=0.006)

            def colour(v, n, at=at, axis=axis):
                deep = step(0.004, -0.003, (v - at) @ axis) * 0
                inside = bell(np.linalg.norm(v - at, axis=1), 0.02)
                return mix(base, base * [0.95, 0.55, 0.48], 0.35 + 0.35 * inside + deep)

            out.append(solid(ear, at - 0.05, at + 0.05, 0.0042, colour, "skin", ["Head"]))
        return out

    def neck(self, p):
        return cone(p, (0, 0.012, 0.52), (0, 0.004, 0.68), 0.046, 0.042)


def mix2(a, b, t):
    return a * (1 - t) + b * t


def iris_picture(colour: str, n=256) -> np.ndarray:
    """RGBA, bottom row first, as Blender wants it: iris, pupil and the light in the eye."""
    y, x = np.mgrid[-1:1:n * 1j, -1:1:n * 1j]
    r, t = np.hypot(x, y), np.arctan2(y, x)
    c = np.array([int(colour[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    c = np.maximum(c, 0.13)
    light = np.clip(c * 1.75 + 0.06, 0, 1)
    rays = 0.5 + 0.5 * np.sin(t * 46 + 2 * np.sin(t * 7))
    glow = np.clip(0.55 - 0.75 * y, 0, 1) * step(0.98, 0.5, r)                            # brighter below
    img = mix(np.broadcast_to(c * 0.72, (n, n, 3)), light, np.clip(glow * (0.75 + 0.25 * rays), 0, 1))
    img = mix(img, c * 0.18, step(0.74, 0.97, r))
    img = mix(img, np.array([0.025, 0.018, 0.02]), step(0.50, 0.44, r))
    img = mix(img, np.ones(3), step(0.25, 0.215, np.hypot(x + 0.32, y - 0.38)))
    img = mix(img, np.ones(3), 0.85 * step(0.12, 0.095, np.hypot(x - 0.34, y + 0.34)))
    alpha = np.ones((n, n, 1))
    return np.concatenate([img, alpha], -1).astype(np.float32)
