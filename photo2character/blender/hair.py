"""Hair as thick, soft locks over a cap, and what is worn on the head: hats, bows, a headscarf, glasses."""

from __future__ import annotations

import numpy as np

from .geo import Part, bell, box, cone, cut, ellipsoid, linear, outward, ring, smooth_path, solid, step, tube, union, unit
from .head import EYE, C, Head, direction, to_q

LINE = unit(np.array([0, 0.60, 0.80]))         # hair grows where d . LINE > 0: high forehead, over the ears, nape
HAT = unit(np.array([0, 0.37, 0.93]))
HAT_C = 0.020
VOLUME = {"bald": 0.0, "buzz": 0.004, "short": 0.020, "medium": 0.026, "long": 0.026}
END = {"medium": 0.640, "long": 0.485}


def around(phi, el):
    """A direction: phi from the front towards the left, el up."""
    phi, el = np.broadcast_arrays(np.asarray(phi, float), np.asarray(el, float))
    return np.stack([np.sin(phi) * np.cos(el), -np.cos(phi) * np.cos(el), np.sin(el)], -1)


def arc(a, b, t):
    """Great circle from a to b."""
    a, b = unit(a), unit(b)
    w = np.arccos(np.clip(a @ b, -1, 1))
    if w < 1e-4:
        return np.repeat(a[None], len(t), 0)
    return (np.sin((1 - t) * w)[:, None] * a + np.sin(t * w)[:, None] * b) / np.sin(w)


class Hair:
    def __init__(self, spec: dict, head: Head):
        self.spec, self.head, self.hair = spec, head, spec["hair"]
        self.rng = np.random.default_rng(7)
        self.hat = spec["headwear"]["kind"] in ("cap", "beanie")
        self.volume = VOLUME[self.hair["length"]] * (1.35 if self.hair["texture"] == "wavy" else 1.0)
        self.colour = linear(self.hair["color"])
        self.colour = np.maximum(self.colour, 0.006)
        self.chains: dict[str, list] = {}      # swinging hair: bone chain name -> joints

    @property
    def covers_ears(self):
        h = self.hair
        return (h["length"] in ("medium", "long") and h["tied"] == "none") or self.spec["headwear"]["kind"] == "headscarf"

    def skin(self, d, lift):
        return C + d * (self.head.reach(d) + lift)[:, None]

    def lock(self, path, wide, thick, out=None, bones=("Head",), shade=1.0) -> Part:
        """One lock; wide and thick are its largest half sizes."""
        path = np.asarray(path)
        s = np.linspace(0, 1, len(path))
        body = np.clip(np.sin(np.pi * np.clip(0.16 + 0.84 * s, 0, 1)), 0, 1) ** 0.6 + 0.02
        up = unit(path - C * [1, 1, 0] - [0, 0, 1] * np.clip(path[:, 2:], 0, C[2])) if out is None else out
        v, f, uv = tube(path, wide * body, thick * body, up, n=10)
        centre = np.vstack([np.repeat(path, 10, 0), path[:1], path[-1:]])
        run = np.r_[np.repeat(s, 10), 0, 1]
        tone = shade * (0.72 + 0.42 * np.sin(np.pi * run ** 0.8) + 0.16 * run)
        c = self.colour * tone[:, None]
        return Part(v, outward(v, f, centre), c, "hair", list(bones), uv=uv)

    def shade(self):
        return self.rng.uniform(0.84, 1.14)

    # --- styles ---------------------------------------------------------------------------------------------------
    def build(self) -> list[Part]:
        h = self.hair
        if self.spec["headwear"]["kind"] == "headscarf" or h["length"] == "bald":
            return []
        parts = [self.cap()]
        if h["length"] == "buzz":
            return parts
        if h["texture"] == "curly":
            parts += self.curls()
        elif h["tied"] != "none":
            parts += self.gathered()
        elif h["length"] == "short":
            parts += self.short()
        else:
            parts += self.falling()
        if h["texture"] != "curly":
            parts += self.fringe()
        if self.hat:
            for p in parts:
                self.press(p)
        return parts

    def press(self, p: Part) -> None:
        """Flatten what is under a hat."""
        d = unit(p.verts - C)
        under = step(-0.004, 0.02, (p.verts - C) @ HAT - HAT_C)
        far = np.linalg.norm(p.verts - C, axis=1)
        flat = np.minimum(far, self.head.reach(d) + 0.007)
        p.verts = C + d * (far * (1 - under) + flat * under)[:, None]

    def cap(self) -> Part:
        """The closed layer under the locks."""
        x = np.array([1.0, 0, 0])
        y = np.cross(LINE, x)
        n, m = 72, 22
        t = np.arange(n) / n * 2 * np.pi
        polar = np.linspace(0.02, 1.66, m)
        d = (np.cos(polar)[:, None, None] * LINE + np.sin(polar)[:, None, None]
             * (np.cos(t)[None, :, None] * x + np.sin(t)[None, :, None] * y)).reshape(-1, 3)
        s = d @ LINE
        # sideburns: the line dips in front of the ears
        s = s + 0.16 * bell(np.abs(d[:, 0]) - 0.93, 0.10) * bell(d[:, 1] + 0.30, 0.16)
        buzz = self.hair["length"] == "buzz"
        full = max(self.volume * 0.75, 0.004)
        lift = -0.007 + (full + 0.007) * step(-0.05, 0.05 if buzz else 0.22, s)
        v = self.skin(d, lift)
        v = np.vstack([v, self.skin(LINE[None], np.array([full]))])
        f = [(i * n + j, (i + 1) * n + j, (i + 1) * n + (j + 1) % n, i * n + (j + 1) % n)
             for i in range(m - 1) for j in range(n)]
        f += [(len(v) - 1, j, (j + 1) % n) for j in range(n)]
        uv = np.stack([np.abs((np.tile(t, m) / np.pi * 14) % 2 - 1), np.repeat(polar, n) * 0.17], 1)
        tone = 0.8 if buzz else 0.62
        return Part(v, outward(v, f, C), self.colour * tone, "hair", ["Head"], uv=np.vstack([uv, [0, 0]]))

    def wave(self, path, start, strength=0.022, turns=3.2):
        """Let the free part of a path swing in a loose spiral, never inwards."""
        if self.hair["texture"] != "wavy":
            return path
        s = np.clip((start - path[:, 2]) / 0.12, 0, 1)
        t = np.cross(unit(path - C), [0, 0, 1.0])
        angle = (start - path[:, 2]) / 0.12 * turns + self.rng.uniform(0, 0.8)
        out = unit((path - C) * [1, 1, 0])
        return path + (strength * s)[:, None] * (t * np.sin(angle)[:, None] + out * (0.5 + 0.5 * np.cos(angle))[:, None])

    def hang(self, root, phi, end, lift, flare=0.05, curl=0.18, n=20):
        """From root over the head to the side phi, then down to the height `end`."""
        top = self.skin(arc(root, around(phi, 0.02), np.linspace(0, 1, 12)), lift * np.sin(np.linspace(0.5, np.pi / 2, 12)))
        last = top[-1]
        s = np.linspace(0, 1, 11)[1:]
        k = 1 + flare * np.sin(np.pi * s * 0.8) - curl * s ** 2.5
        down = np.stack([last[0] * k, last[1] * k, last[2] + (end - last[2]) * s], 1)
        return self.wave(smooth_path(np.vstack([top, down]), n), last[2])

    def parting(self, side, u):
        """A root on the parting; u from the forehead (0) to the crown (1)."""
        x = {"side": 0.30, "curtain": 0.0}.get(self.hair["bangs"], 0.12)
        return unit(np.array([x * (1 - 0.6 * u) + side * 0.03, -0.70 + 1.05 * u, 0.80 + 0.2 * np.sin(np.pi * u)]))

    def falling(self) -> list[Part]:
        long = self.hair["length"] == "long"
        end, parts = END[self.hair["length"]], []
        for side in (1, -1):
            for layer, count in ((0, 11), (1, 12)):
                for i in range(count):
                    u = (i + 0.5 * layer) / (count - 0.5)
                    phi = side * (0.92 + (np.pi - 0.92) * u)
                    root = self.parting(side, np.clip(0.10 + 1.0 * u, 0, 1))
                    stop = end + self.rng.uniform(-0.012, 0.012) + 0.018 * (1 - layer) + (0.0 if long else 0.015 * u)
                    path = self.hang(root, phi + self.rng.uniform(-0.03, 0.03), stop,
                                     self.volume * (0.82 + 0.30 * layer), flare=0.03 if long else 0.07,
                                     curl=0.10 if long else 0.24)
                    bones = ["Head"]
                    if long:
                        bones += [f"Hair{'L' if side > 0 else 'R'}{k}" for k in (1, 2)]
                    parts.append(self.lock(path, 0.040, 0.0135, bones=bones, shade=self.shade() * (0.86 + 0.14 * layer)))
            if long:
                self.chains["HairL" if side > 0 else "HairR"] = [(side * 0.13, 0.08, 0.70), (side * 0.13, 0.08, 0.595),
                                                                 (side * 0.12, 0.08, 0.485)]
        return parts

    def short(self) -> list[Part]:
        """Close at the sides, where the cap is enough; overlapping locks on top that run away from the crown."""
        parts, whorl = [], around(np.pi, 1.02)
        x = unit(np.cross(whorl, [1.0, 0, 0]))
        y = np.cross(whorl, x)
        for k, (polar, count) in enumerate(((1.02, 19), (0.72, 16), (0.42, 11), (0.10, 5))):
            for i in range(count):
                t = (i + 0.5 * (k % 2)) / count * 2 * np.pi + self.rng.uniform(-0.05, 0.05)
                go = polar + np.linspace(0, 1, 9) * self.rng.uniform(0.50, 0.62)
                d = np.cos(go)[:, None] * whorl + np.sin(go)[:, None] * (np.cos(t) * x + np.sin(t) * y)
                if d[-1] @ LINE < 0.22:                                 # would reach over the forehead or the ears
                    continue
                s = np.linspace(0, 1, 9)
                lift = self.volume * (0.35 + 0.75 * np.sin(np.pi * (0.15 + 0.70 * s)))
                parts.append(self.lock(smooth_path(self.skin(d, lift), 12), 0.032, 0.010, shade=self.shade()))
        return parts

    def fringe(self) -> list[Part]:
        kind, parts, v = self.hair["bangs"], [], self.volume
        short = self.hair["length"] == "short"
        if self.hat or (kind == "none" and not short):
            return parts
        if kind == "none":                                                                  # swept up and back
            for i, a in enumerate(np.linspace(-0.62, 0.62, 9)):
                d = arc(direction(np.array([a, 0.66 - 0.18 * a * a])), around(np.pi, 1.15 + 0.1 * (i % 2)), np.linspace(0, 0.75, 9))
                lift = v * np.array([0.05, 0.8, 1.35, 1.6, 1.6, 1.45, 1.2, 0.9, 0.5])
                parts.append(self.lock(smooth_path(self.skin(d, lift), 14), 0.030, 0.012, shade=self.shade()))
            return parts
        ends = {"full": [(a, 0.30 - 0.05 * abs(a)) for a in np.linspace(-0.86, 0.86, 13)],
                "side": [(a, 0.40 - 0.34 * step(0.35, -1.0, a)) for a in np.linspace(0.62, -0.98, 11)]
                + [(0.86, 0.30), (0.98, 0.12)],
                "curtain": [(s * a, 0.50 - 0.62 * step(0.25, 1.0, a)) for s in (1, -1) for a in np.linspace(0.36, 1.0, 6)],
                }[kind]
        for i, (a, b) in enumerate(ends):
            if kind == "full":
                root = unit(np.array([a * 0.35, -0.38, 0.95]))
            else:
                root = self.parting(np.sign(a) if kind == "curtain" else (1 if a > 0.6 else -1), 0.05 + 0.25 * (i % 2))
            tip = direction(np.array([a, b]))
            s = np.linspace(0, 1, 11)
            d = arc(root, tip, s)
            if kind != "full":                                                               # bend like combed hair
                d = unit(d + np.array([0, 0, 0.16]) * np.sin(np.pi * s)[:, None])
            lift = v * (0.95 + 0.25 * (i % 2)) * (1 - 0.72 * s ** 3) * step(-0.3, 0.3, s) + 0.004
            path = self.skin(d, lift)
            parts.append(self.lock(smooth_path(path, 14), 0.030 if kind == "full" else 0.034, 0.0095, shade=self.shade()))
        return parts

    def gathered(self) -> list[Part]:
        """Combed to one or two ties, and what hangs from them."""
        kind, parts = self.hair["tied"], []
        two = kind in ("braids", "pigtails")
        ties = {"ponytail": [around(np.pi, 0.55)], "bun": [around(np.pi, 1.02)],
                "braids": [around(1.95, -0.30), around(-1.95, -0.30)],
                "pigtails": [around(1.85, 0.28), around(-1.85, 0.28)]}[kind]
        for tie in ties:
            side = np.sign(tie[0]) if two else 0
            for layer in (0, 1):
                n = 15 if two else 26
                for i in range(n):
                    u = (i + 0.5 * layer) / (n - 1)
                    if two and layer:                                                        # from the parting
                        start = self.parting(side, 1.15 * u) if u < 0.87 else around(np.pi - side * 0.03, 1.1 - 2.4 * (u - 0.8) * 5 * 0.33)
                    else:                                                                    # from the hairline
                        span = side * np.pi * u if two else 2 * np.pi * u
                        x = np.array([1.0, 0, 0])
                        front = np.cross(x, LINE)
                        start = 0.10 * LINE + np.sin(span) * x + np.cos(span) * front * np.sign(-front[1])
                        start = unit(start)
                    d = arc(start, tie, np.linspace(0, 1, 11))
                    s = np.linspace(0, 1, 11)
                    lift = self.volume * (0.25 + 0.75 * np.sin(np.pi * (0.10 + 0.75 * s))) * (0.85 + 0.3 * layer)
                    parts.append(self.lock(smooth_path(self.skin(d, lift), 13), 0.024, 0.010, shade=self.shade()))
            base = self.skin(tie[None], np.array([self.volume * 0.7]))[0]
            band = linear(self.spec["headwear"]["color"])
            name = {1: "HairL", -1: "HairR", 0: "HairB"}[int(side)]
            if kind == "bun":
                parts += self.bun(base + tie * 0.035, tie)
                continue
            long = self.hair["length"] == "long"
            if kind == "braids":
                drop = 0.19 if long else 0.14
                line = smooth_path([base, base + [side * 0.026, -0.004, -0.045], base + [side * 0.034, -0.022, -0.6 * drop],
                                    base + [side * 0.030, -0.036, -drop]], 40)
                parts += self.braid(line, name, band)
            else:
                drop = 0.24 if long else 0.15
                if kind == "ponytail":
                    line = [base, base + [0, 0.060, 0.022], base + [0, 0.100, -0.05], base + [0, 0.095, -drop]]
                else:
                    line = [base, base + [side * 0.055, 0.01, 0.020], base + [side * 0.090, 0.01, -0.04],
                            base + [side * 0.080, 0.0, -drop]]
                line = smooth_path(line, 22)
                parts += self.tail(line, name)
                knot = line[2]
                axis = unit(line[4] - line[0])
                parts.append(solid(lambda p, knot=knot, axis=axis: ring(p, knot, axis, 0.017, 0.0075, 1.4), knot - 0.04, knot + 0.04, 0.004,
                                   band, "cloth", ["Head"]))
            self.chains[name] = [line[1], line[len(line) // 2], line[-1]]
        return parts

    def tail(self, line, name) -> list[Part]:
        _, a, b = _frame(line)
        s = np.linspace(0, 1, len(line))
        spread = 0.034 * np.sin(np.pi * np.clip(0.06 + 0.80 * s, 0, 1)) ** 0.8
        parts = []
        for i in range(9):
            t = i / 8 * 2 * np.pi
            k = 0 if i == 8 else 1
            off = (np.cos(t) * a + np.sin(t) * b) * (spread * k)[:, None]
            path = self.wave(line + off, line[2][2], 0.016)
            out = unit(off) if k else a
            cut_at = int(len(line) * self.rng.uniform(0.88, 1.0))
            parts.append(self.lock(path[:cut_at], 0.030, 0.015, out=out[:cut_at], bones=["Head", name + "1", name + "2"],
                                   shade=self.shade()))
        return parts

    def braid(self, line, name, band) -> list[Part]:
        """Three strands that really cross, a tie and a tuft."""
        line = smooth_path(line, 60)
        _, a, b = _frame(line, [0, -1.0, 0])
        s = np.linspace(0, 1, 60)
        bones, parts = ["Head", name + "1", name + "2"], []
        size = 1 - 0.25 * s
        turns = np.linalg.norm(np.diff(line, axis=0), axis=1).sum() / 0.066
        for i in range(3):
            t = s * turns * 2 * np.pi + i * 2 * np.pi / 3
            path = line + a * (0.0165 * size * np.sin(t))[:, None] + b * (0.0095 * size * np.sin(2 * t))[:, None]
            v, f, uv = tube(path, 0.0150 * size, 0.0125 * size, np.repeat(b, 1, 0), n=10)
            centre = np.vstack([np.repeat(path, 10, 0), path[:1], path[-1:]])
            tone = np.r_[np.repeat(0.86 + 0.26 * np.sin(2 * t), 10), 1, 1] * self.shade()
            parts.append(Part(v, outward(v, f, centre), self.colour * tone[:, None], "hair", bones, uv=uv))
        end, axis = line[-1], unit(line[-1] - line[-6])
        parts.append(solid(lambda p: ring(p, end, axis, 0.010, 0.0065, 1.5), end - 0.03, end + 0.03, 0.0035, band, "cloth", bones))
        for i in range(5):
            t = i / 5 * 2 * np.pi
            off = np.array([np.cos(t), np.sin(t), 0])
            tuft = smooth_path([end - axis * 0.006, end + axis * 0.018 + off * 0.011, end + axis * 0.046 + off * 0.004], 9)
            parts.append(self.lock(tuft, 0.012, 0.009, out=np.repeat(off[None], 9, 0), bones=bones, shade=self.shade()))
        return parts

    def bun(self, centre, axis) -> list[Part]:
        parts = []
        x = unit(np.cross(axis, [1.0, 0, 0]))
        y = np.cross(axis, x)
        parts.append(solid(lambda p: ellipsoid(p, centre, (0.046, 0.046, 0.046)), centre - 0.06, centre + 0.06, 0.008,
                           self.colour * 0.7, "hair", ["Head"]))
        for i in range(9):
            a = i / 9 * 2 * np.pi + np.linspace(0, 2.6, 15)
            up = np.linspace(-0.75, 1.35, 15)
            out = np.cos(up)[:, None] * (np.cos(a)[:, None] * x + np.sin(a)[:, None] * y) + np.sin(up)[:, None] * axis
            parts.append(self.lock(centre + out * 0.047, 0.019, 0.011, out=out, shade=self.shade()))
        return parts

    def curls(self) -> list[Part]:
        """Ringlets: short spirals that wind outwards all over the head."""
        h, n = self.hair, 210
        i = np.arange(n) + 0.5
        polar, t = np.arccos(1 - 2 * i / n), np.pi * (1 + 5 ** 0.5) * i
        d = np.stack([np.sin(polar) * np.cos(t), np.sin(polar) * np.sin(t), np.cos(polar)], 1)
        d = d[(d @ LINE > 0.13) | ((d @ LINE > -0.02) & (d[:, 1] > -0.25))]
        big = {"short": 0.0, "medium": 0.022, "long": 0.034}[h["length"]]
        at = self.skin(d, 0.012 + big * step(-0.2, 0.7, d[:, 2]) + self.rng.uniform(-0.004, 0.006, len(d)))
        if h["length"] != "short" and h["tied"] == "none":
            rows = np.arange(0.75, END[h["length"]] + 0.02, -0.042)
            for k, z in enumerate(rows):
                for phi in np.linspace(1.0, 2 * np.pi - 1.0, 17) + 0.12 * (k % 2):
                    edge = self.skin(around(phi, 0.0)[None], np.array([0.022]))[0]
                    at = np.vstack([at, [*(edge[:2] * self.rng.uniform(0.93, 1.03)), z + self.rng.uniform(-0.01, 0.01)]])
        elif h["tied"] != "none":
            tie = around(np.pi, 0.95 if h["tied"] == "bun" else 0.6)
            ball = self.skin(tie[None], np.array([0.05]))[0]
            at = np.vstack([at, ball + d[::2] * 0.045, ball - d[::2] * 0.045])
        parts, turn = [], np.linspace(0, 1, 17)
        for c in at:
            out = unit(c - (C if c[2] > C[2] - 0.03 else np.array([0, 0, c[2]])))
            x = unit(np.cross(out, self.rng.normal(size=3)))
            y = np.cross(out, x) * self.rng.choice((-1, 1))
            size = self.rng.uniform(0.020, 0.026) * (0.8 if h["length"] == "short" else 1)
            ang = self.rng.uniform(0, 6) + turn * 2 * np.pi * 1.7
            r = size * (1 - 0.72 * turn)
            path = c + (np.cos(ang) * r)[:, None] * x + (np.sin(ang) * r)[:, None] * y + (0.016 * turn - 0.006)[:, None] * out
            parts.append(self.lock(path, 0.0098, 0.0098, out=np.repeat(out[None], 17, 0), shade=self.shade()))
        return parts


def _frame(line, hint=(1.0, 0, 0)):
    t = unit(np.gradient(line, axis=0))
    a = unit(np.cross(t, hint))
    return t, a, np.cross(t, a)


# --- worn on the head ---------------------------------------------------------------------------------------------

def headwear(spec: dict, head: Head, hair: Hair) -> list[Part]:
    kind, colour = spec["headwear"]["kind"], linear(spec["headwear"]["color"])
    v = hair.volume * 1.15 + (0.014 if spec["hair"]["texture"] == "curly" else 0)
    if kind == "none":
        return []
    if kind == "headscarf":
        return [headscarf(head, colour)]
    lo, hi = C - [0.24, 0.32, 0.12], C + [0.24, 0.25, 0.27]
    if kind == "cap":
        def dome(p):
            s = (p - C) @ HAT - HAT_C
            shell = cut(head.distance(p) - 0.017, s, 0.006)
            f = p - C - [0, -0.150, 0.079]
            bend = f[:, 2] + 2.6 * f[:, 0] ** 2 + 0.32 * f[:, 1]
            brim = np.maximum(np.hypot(f[:, 0], f[:, 1] / 1.08) - 0.112, np.abs(bend) - 0.0048)
            button = ellipsoid(p, C + [0, 0.012, 0.198], (0.011, 0.011, 0.007))
            return union(union(shell, brim, k=0.006), button, k=0.003)

        def shade(p, n):
            phi = np.arctan2(p[:, 0], -(p[:, 1] - 0.012))
            seam = np.exp(-(np.sin(phi * 3) / 0.055) ** 2) * ((p - C) @ HAT > 0.012)
            return colour * (1 - 0.35 * seam)[:, None]

        return [solid(dome, lo, hi, 0.0048, shade, "cloth", ["Head"])]
    if kind == "beanie":
        def knit(p):
            s = (p - C) @ HAT - HAT_C
            phi = np.arctan2(p[:, 0], -p[:, 1])
            rib = 0.0022 * np.cos(phi * 44)
            d = head.distance(p)
            crown = cut(d - 0.021 - 0.02 * step(0.05, 0.19, s) - rib, s, 0.006)
            cuff = np.maximum(d - 0.029 - rib, np.abs(s - 0.022) - 0.024)
            return union(crown, cuff, k=0.004)

        return [solid(knit, lo, hi, 0.0048, lambda p, n: colour * np.where(
            np.abs((p - C) @ HAT - HAT_C - 0.022) < 0.024, 0.82, 1.0)[:, None], "cloth", ["Head"])]
    if kind == "headband":
        tilt = unit(np.array([0, 0.90, 0.10]))

        def band(p):
            q = p - C
            return np.maximum(np.abs(head.distance(p) - v - 0.005) - 0.006,
                              np.maximum(np.abs(q @ tilt + 0.030) - 0.012, -q[:, 2] - 0.02))

        return [solid(band, lo, hi, 0.0045, colour, "cloth", ["Head"])]
    # a bow, on the side of the crown
    d = around(0.62, 0.98)
    at = hair.skin(d[None], np.array([v + 0.016]))[0]
    out = d
    side = unit(np.cross([0, -1.0, 0.25], out))
    up = np.cross(out, side)
    axes = np.stack([side, up, out])

    def bow(p):
        q = (p - at) @ axes.T
        x = np.abs(q[:, 0])
        h = np.stack([x, q[:, 1], q[:, 2]], 1)
        loop = ellipsoid(h, (0.041, 0.006, 0.002), (0.034, 0.026, 0.015))
        crease = 0.004 * np.exp(-(q[:, 1] / 0.006) ** 2) * step(0.045, 0.012, x)
        tails = box(h, (0.030, -0.030, -0.002), (0.012, 0.026, 0.005), 0.004,
                    np.stack([unit([1, 0.45, 0]), unit([-0.45, 1, 0]), [0, 0, 1.0]]))
        return union(union(loop + crease, tails, k=0.004), ellipsoid(q, (0, 0.004, 0.006), (0.013, 0.015, 0.013)), k=0.003)

    return [solid(bow, at - 0.10, at + 0.10, 0.004, lambda p, n: colour * (
        0.72 + 0.35 * step(0.005, 0.04, np.abs((p - at) @ side)))[:, None], "cloth", ["Head"])]


def headscarf(head: Head, colour) -> Part:
    def cloth(p):
        q = p - C
        face = to_q(q)
        wrap = head.distance(p) - 0.017
        wrap = union(wrap, ellipsoid(p, C + [0, 0.05, 0.03], (0.165, 0.165, 0.16)), k=0.03)
        fold = 0.0035 * np.sin(p[:, 2] * 120 + 3.0 * np.abs(p[:, 0]) * 22 - p[:, 1] * 25)
        drape = union(cone(p, (0, 0.0, 0.68), (0, -0.006, 0.590), 0.082, 0.098),
                      ellipsoid(p, (0, -0.012, 0.565), (0.128, 0.105, 0.052)), k=0.04) + fold
        out = union(wrap, drape, k=0.025)
        hole = (np.hypot(face[:, 0] / 0.86, (face[:, 1] + 0.27) / 0.98) - 1) * 0.14
        hole = np.maximum(hole, q[:, 1])                                                     # only at the front
        return cut(out, hole, 0.012)

    def shade(p, n):
        return colour * (0.86 + 0.16 * np.sin(p[:, 2] * 120 + 66 * np.abs(p[:, 0]) - p[:, 1] * 25))[:, None]

    return solid(cloth, (-0.24, -0.24, 0.50), (0.24, 0.26, 1.03), 0.0052, shade, "cloth", ["Head", "Spine2", "Neck"])


def glasses(spec: dict, head: Head) -> list[Part]:
    kind = spec["glasses"]["kind"]
    if kind == "none":
        return []
    colour, parts, inner = linear(spec["glasses"]["color"]), [], []
    n = {"round": 2.0, "square": 3.6, "sunglasses": 2.8}[kind]
    thick = 0.0042 if kind == "sunglasses" else 0.0034
    for side in (1, -1):
        d = direction((EYE * [side, 1])[None])[0]
        face = unit(np.array([side * 0.22, -1.0, -0.03]))
        x = unit(np.cross(face, [0, 0, 1.0])) * -1
        z = np.cross(x, face) * -1
        z = z if z[2] > 0 else -z
        x = x if x[0] > 0 else -x
        centre = C + d * (head.reach(d[None])[0] + 0.017) + [side * 0.001, 0, 0.0]
        t = np.linspace(0, 2 * np.pi, 41)
        c, s = np.cos(t), np.sin(t)
        r = 1 / (np.abs(c) ** n + np.abs(s) ** n) ** (1 / n)
        w, h = head.eye_w * 0.172 + 0.013, (0.049 if kind == "round" else 0.043)
        loop = centre + (c * r * w)[:, None] * x + (s * r * h)[:, None] * z
        out = unit(loop - centre)
        v, f, _ = tube(loop, thick, thick, np.repeat(face[None], 41, 0), n=8)
        parts.append(Part(v, outward(v, f, np.vstack([np.repeat(loop, 8, 0), loop[:1], loop[-1:]])), colour, "gloss", ["Head"]))
        lens = np.vstack([centre + face * 0.0015, loop[:-1] - out[:-1] * 0.001])
        f = [(0, 1 + j, 1 + (j + 1) % 40) for j in range(40)]
        parts.append(Part(lens, outward(lens, f, centre - face), colour * 0.5 if kind == "sunglasses" else np.ones(3),
                          "shade" if kind == "sunglasses" else "lens", ["Head"]))
        hinge = centre + side * x * (w + 0.001) + z * 0.012
        ear = C + unit(np.array([side, 0.06, -0.09])) * (head.reach(unit(np.array([[side, 0.06, -0.09]])))[0] + 0.010)
        inner.append(centre - side * x * (w - 0.001) + z * 0.010)
        path = smooth_path([hinge, hinge + [side * 0.010, 0.030, 0.0], ear, ear + [-side * 0.004, 0.030, -0.018]], 14)
        parts.append(rod(path, thick * 0.85, colour))
    middle = (inner[0] + inner[1]) / 2 + [0, -0.004, 0.005]
    parts.append(rod(smooth_path([inner[0], middle, inner[1]], 9), thick, colour))
    return parts


def rod(path, r, colour, material="gloss", bones=("Head",)) -> Part:
    v, f, _ = tube(path, r, r, n=8)
    centre = np.vstack([np.repeat(path, 8, 0), path[:1], path[-1:]])
    return Part(v, outward(v, f, centre), colour, material, list(bones))
