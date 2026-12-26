"""The body below the head: joints, clothes, hands and shoes."""

from __future__ import annotations

import numpy as np

from .geo import Part, bell, box, cone, cut, ellipsoid, linear, mix, ring, smooth_path, solid, step, union, unit, warm
from .hair import rod
from .head import Head

ARM = np.array([0.643, 0.0, -0.766])           # the left arm at rest; the right one is mirrored
PALM = np.array([-0.766, 0.0, -0.643])         # the way the left palm looks
FRONT = np.array([0.0, -1.0, 0.0])
SHOULDER = np.array([0.080, 0.002, 0.556])
UPPER, FORE = 0.092, 0.090
ELBOW, WRIST = SHOULDER + ARM * UPPER, SHOULDER + ARM * (UPPER + FORE)
HIP, KNEE, ANKLE = np.array([0.050, 0.0, 0.325]), np.array([0.053, -0.004, 0.190]), np.array([0.055, 0.006, 0.060])

# fingers in the hand's own directions (along, towards the thumb, towards the palm): base, tip, radius
FINGERS = {
    "Index": ((0.038, 0.0212, 0.0), (0.069, 0.0262, 0.001), 0.0062),
    "Middle": ((0.040, 0.0071, 0.0), (0.075, 0.0088, 0.001), 0.0063),
    "Ring": ((0.039, -0.0071, 0.0), (0.071, -0.0092, 0.001), 0.0061),
    "Pinky": ((0.036, -0.0205, 0.0), (0.061, -0.0265, 0.001), 0.0056),
}
THUMB = ((0.006, 0.016, 0.004), (0.022, 0.034, 0.008), (0.032, 0.0415, 0.010), (0.042, 0.0465, 0.011))


TILE = 0.036                                   # metres of cloth per repeat of a pattern


def print_picture(top: dict, n=256) -> np.ndarray:
    """One repeat of the pattern of the top, RGBA in sRGB."""
    a, b = (np.array([int(top[k][i:i + 2], 16) / 255 for i in (1, 3, 5)]) for k in ("color", "accent"))
    v, u = np.mgrid[0:n, 0:n] / n

    def band(x, share):
        return step(share + 0.02, share - 0.02, np.abs(x - 0.5) * 2)

    t = {"plain": lambda: 0 * u, "stripes": lambda: band(v, 0.42), "pinstripes": lambda: band((u * 2) % 1, 0.22),
         "plaid": lambda: 0.5 * band(u, 0.4) + 0.5 * band(v, 0.4),
         "dots": lambda: step(0.25, 0.23, np.hypot(u - 0.5, v - 0.5))}[top["pattern"]]()
    return np.concatenate([mix(a[None, None], b, t), np.ones((n, n, 1))], -1)


def in_hand(p):
    return WRIST + p[0] * ARM + p[1] * FRONT + p[2] * PALM


def joints() -> dict[str, tuple]:
    """name -> (parent, head, tail); names as in Mixamo so that other motions fit too."""
    j = {
        "Hips": (None, (0, 0, 0.345), (0, 0, 0.395)),
        "Spine": ("Hips", (0, 0, 0.395), (0, 0, 0.445)),
        "Spine1": ("Spine", (0, 0, 0.445), (0, 0, 0.500)),
        "Spine2": ("Spine1", (0, 0, 0.500), (0, 0.003, 0.585)),
        "Neck": ("Spine2", (0, 0.003, 0.585), (0, 0.005, 0.625)),
        "Head": ("Neck", (0, 0.005, 0.625), (0, 0.005, 0.960)),
    }
    for side, name in ((1, "Left"), (-1, "Right")):
        m = np.array([side, 1, 1])
        j[f"{name}Shoulder"] = ("Spine2", m * [0.022, 0.002, 0.560], m * SHOULDER)
        j[f"{name}Arm"] = (f"{name}Shoulder", m * SHOULDER, m * ELBOW)
        j[f"{name}ForeArm"] = (f"{name}Arm", m * ELBOW, m * WRIST)
        j[f"{name}Hand"] = (f"{name}ForeArm", m * WRIST, m * in_hand((0.038, 0, 0)))
        for finger, (a, b, _) in FINGERS.items():
            a, b, parent = np.array(a), np.array(b), f"{name}Hand"
            for k, (s, e) in enumerate(((0, 0.42), (0.42, 0.74), (0.74, 1.0)), 1):
                bone = f"{name}Hand{finger}{k}"
                j[bone] = (parent, m * in_hand(a + (b - a) * s), m * in_hand(a + (b - a) * e))
                parent = bone
        parent = f"{name}Hand"
        for k in (1, 2, 3):
            bone = f"{name}HandThumb{k}"
            j[bone] = (parent, m * in_hand(THUMB[k - 1]), m * in_hand(THUMB[k]))
            parent = bone
        j[f"{name}UpLeg"] = ("Hips", m * HIP, m * KNEE)
        j[f"{name}Leg"] = (f"{name}UpLeg", m * KNEE, m * ANKLE)
        j[f"{name}Foot"] = (f"{name}Leg", m * ANKLE, m * [0.057, -0.040, 0.018])
        j[f"{name}ToeBase"] = (f"{name}Foot", m * [0.057, -0.040, 0.018], m * [0.058, -0.082, 0.014])
    return j


# how thick the body is around each bone: weights fall off in these units
BIG = 1.12                                     # shoes a little too large, as in cartoons
REACH = {"Hips": 0.095, "Spine": 0.09, "Spine1": 0.088, "Spine2": 0.075, "Neck": 0.046, "Head": 0.15,
         "Shoulder": 0.045, "Arm": 0.040, "ForeArm": 0.036, "Hand": 0.026, "UpLeg": 0.052, "Leg": 0.045,
         "Foot": 0.032, "ToeBase": 0.028, "Hair": 0.05}


def reach(bone: str) -> float:
    if "Hand" in bone and not bone.endswith("Hand"):
        return 0.0075
    short = bone.removeprefix("Left").removeprefix("Right")
    return REACH["Hair"] if bone.startswith("Hair") else REACH[short]


def mirrored(p):
    return np.stack([np.abs(p[:, 0]), p[:, 1], p[:, 2]], 1)


def surface(fn, x, z, front=True):
    """The point of a shape right in front (or behind) at x, z."""
    y = np.linspace(-0.2 if front else 0.2, 0, 400)
    p = np.stack([np.full(400, x), y, np.full(400, z)], 1)
    return p[np.argmax(fn(p) < 0)]


class Body:
    def __init__(self, spec: dict, head: Head):
        self.spec, self.head = spec, head
        self.fat = 0.92 + 0.22 * spec["build"]
        self.skin = warm(spec["skin"])
        self.solids = []                       # everything that casts soft shadow
        top = spec["top"]
        self.dress = top["kind"] == "dress"
        self.short = top["sleeves"] == "short"

    # --- shapes -----------------------------------------------------------------------------------------------
    def trunk(self, p, grow=0.0):
        q = p / [self.fat, 0.84, 1]
        d = union(cone(q, (0, 0, 0.520), (0, 0, 0.430), 0.074, 0.083), cone(q, (0, 0, 0.430), (0, 0, 0.330), 0.083, 0.099),
                  k=0.02) * 0.86
        h = mirrored(p)
        neck = cone(p, (0, 0.006, 0.540), (0, 0.006, 0.578), 0.060, 0.050)
        return union(d, cone(h, (0, 0.002, 0.540), (0.070, 0.002, 0.550), 0.050, 0.044), neck, k=0.03) - grow

    def sleeve(self, h, grow=0.0, end=1.0, flare=0.0):
        along = (h - SHOULDER) @ ARM
        full = UPPER + FORE
        d = union(cone(h, SHOULDER, ELBOW, 0.044, 0.037), cone(h, ELBOW, WRIST, 0.037, 0.033 + flare), k=0.01) - grow
        creased = bell(along - UPPER, 0.035) + 0.5 * bell(along - full * end + 0.035, 0.02)
        fold = 0.0016 * np.sin(along * 210 + 3 * np.sin(h[:, 1] * 60)) * creased
        d = d + fold
        stop = along - (full * end - 0.004)
        inner = np.maximum(d + 0.0085, -(stop + 0.012))
        return cut(np.maximum(d, stop), inner, 0.002)

    def shirt(self, grow=0.0, hem=0.335, end=1.0, flare=0.0):
        """Trunk and sleeves as one cloth, open at the neck, the hem and the cuffs."""
        def fn(p):
            h = mirrored(p)
            wrinkle = 0.0018 * np.sin(p[:, 2] * 130 + 5 * np.sin(p[:, 0] * 25)) * bell(p[:, 2] - 0.395, 0.03)
            d = union(self.trunk(p, grow) + wrinkle, self.sleeve(h, grow, end, flare), k=0.022)
            return cut(np.maximum(d, hem - p[:, 2]), np.maximum(d + 0.009, p[:, 2] - hem - 0.012), 0.002)
        return fn

    # --- colour -------------------------------------------------------------------------------------------------
    def printed(self, part: Part) -> Part:
        """Lay the pattern of the top on the cloth: round the trunk and round each arm, up to the shoulder seam."""
        p, h = part.verts, mirrored(part.verts)
        rel = h - SHOULDER
        off = np.linalg.norm(rel - (rel @ ARM)[:, None] * ARM, axis=1)
        on_arm = (rel @ ARM > 0.008) & (h[:, 0] > 0.078) & (off < 0.062)
        arm_uv = np.stack([np.arctan2(rel @ FRONT, rel @ PALM) / (2 * np.pi) * 7, -(rel @ ARM) / TILE], 1)
        trunk_uv = np.stack([np.arctan2(p[:, 0], -p[:, 1]) / (2 * np.pi) * 16, (p[:, 2] - 0.55) / TILE], 1)
        out = []
        for f in part.faces:
            sleeve = sum(on_arm[i] for i in f) * 2 > len(f)
            uv = (arm_uv if sleeve else trunk_uv)[list(f)]
            round_ = 7 if sleeve else 16
            uv[:, 0] -= np.round((uv[:, 0] - uv[0, 0]) / round_) * round_                     # across the seam
            out.append(uv)
        part.corner_uv = np.vstack(out)
        part.colour = np.ones_like(part.verts)
        part.material = "print"
        return part

    def add(self, fn, lo, hi, cell, colour, material, bones, shadow=True) -> Part:
        if shadow:
            self.solids.append(fn)
        return solid(fn, lo, hi, cell, colour, material, bones)

    # --- clothes --------------------------------------------------------------------------------------------------
    TRUNK = ["Hips", "Spine", "Spine1", "Spine2", "LeftShoulder", "RightShoulder", "LeftArm", "RightArm",
             "LeftForeArm", "RightForeArm"]
    LEGS = ["Hips", "LeftUpLeg", "RightUpLeg", "LeftLeg", "RightLeg"]
    LO, HI = (-0.25, -0.13, 0.30), (0.25, 0.13, 0.63)

    def top(self) -> list[Part]:
        top, parts = self.spec["top"], []
        kind = top["kind"]
        main, accent = linear(top["color"]), linear(top["accent"])
        end = 0.40 if self.short else 1.0
        flare = 0.010 if self.short else 0.0
        cell = 0.0060
        plain = top["pattern"] == "plain"
        cover = (lambda part: part) if plain else self.printed
        neck_c, neck_n = (0, 0.003, 0.590), (0, -0.14, 1)

        def collar(r, size, colour):
            return self.add(lambda p: ring(p, neck_c, neck_n, r, size, 1.5), (-0.09, -0.09, 0.55), (0.09, 0.09, 0.63), 0.0036,
                            colour, "cloth", ["Spine2"], shadow=False)

        if kind in ("jacket", "blazer"):
            inside = self.shirt(0.0, 0.345, 0.5)
            parts.append(self.add(inside, self.LO, self.HI, 0.0072, accent, "cloth", self.TRUNK))
            outer = self.shirt(0.0085, 0.312, end, flare)

            def opening(z):
                if kind == "blazer":
                    return 0.004 + 0.040 * step(0.425, 0.585, z)
                return 0.020 + 0.016 * step(0.45, 0.60, z) + 0.014 * step(0.40, 0.31, z)

            def coat(p):
                w = opening(p[:, 2])
                x = np.abs(p[:, 0])
                lapel = 0.0032 * step(0.024, 0.021, x - w) * step(0.44, 0.45, p[:, 2]) * (p[:, 1] < 0) if kind == "blazer" else 0
                edge = 0.0016 * step(0.008, 0.006, x - w) * (p[:, 1] < 0)
                return cut(outer(p) - lapel - edge, np.maximum(x - w, p[:, 1]), 0.003)

            parts.append(cover(self.add(coat, self.LO, self.HI, cell, main, "cloth", self.TRUNK)))
            parts.append(self.flaps(main * (0.85 if kind == "blazer" else 1.0), 0.063, 0.034 if kind == "jacket" else 0.040))
            if kind == "blazer":
                parts.append(self.flaps(accent, 0.053, 0.010, tall=0.017))
                parts += self.buttons(coat, [0.405], main * 0.4, x=0.010)
            else:
                parts.append(collar(0.050, 0.006, accent * 0.92))
                for side in (1, -1):
                    parts.append(self.pocket(coat, side * 0.062, 0.385, main))
        elif kind == "dress":
            body = self.shirt(0.0, 0.40, 0.30 if self.short else end, 0.0)

            def flared(p, grow=0.0):
                phi, r = np.arctan2(p[:, 0], -p[:, 1]), np.hypot(p[:, 0], p[:, 1] * 1.06)
                down = np.clip((0.435 - p[:, 2]) / 0.215, 0, 1)
                return (r - (0.076 * self.fat + 0.085 * down ** 0.85 + 0.0085 * down * np.cos(phi * 11)) - grow) * 0.88

            def dress(p):
                d = flared(p)
                skirt = np.maximum(np.maximum(d, 0.222 - p[:, 2]), p[:, 2] - 0.440)
                skirt = cut(skirt, np.maximum(d + 0.009, p[:, 2] - 0.30), 0.002)
                puff = ellipsoid(mirrored(p), SHOULDER + ARM * 0.030, (0.050, 0.047, 0.046)) if self.short else 1.0
                return union(union(body(p), puff, k=0.01), skirt, k=0.014)

            lo, hi, bones = (-0.25, -0.19, 0.20), (0.25, 0.19, 0.63), self.TRUNK + ["LeftUpLeg", "RightUpLeg"]
            parts.append(cover(self.add(dress, lo, hi, cell, main, "cloth", bones)))
            parts.append(solid(lambda p: np.maximum(np.abs(flared(p, 0.001)) - 0.0035, np.abs(p[:, 2] - 0.2265) - 0.008),
                               (-0.19, -0.19, 0.21),
                               (0.19, 0.19, 0.245), 0.0042, accent, "cloth", bones))
            parts.append(solid(lambda p: np.maximum(dress(p) - 0.0035, np.abs(p[:, 2] - 0.437) - 0.009), (-0.12, -0.12, 0.42),
                               (0.12, 0.12, 0.455), 0.0040, accent, "cloth", self.TRUNK))
            parts.append(collar(0.051, 0.0075, accent))
        else:
            hem = 0.318 if kind in ("sweater", "hoodie") else 0.328
            grow = {"tshirt": 0.0, "shirt": 0.001, "sweater": 0.004, "hoodie": 0.006}[kind]
            base = self.shirt(grow, hem, end, flare)
            knit = kind in ("sweater", "hoodie")

            def cloth(p):
                d = base(p)
                if knit:                                                                     # ribbed hem and cuffs
                    h = mirrored(p)
                    along = (h - SHOULDER) @ ARM
                    phi = np.arctan2(p[:, 0], p[:, 1])
                    d = d - 0.0024 * step(hem + 0.028, hem + 0.024, p[:, 2]) * (0.8 + 0.5 * np.cos(phi * 46)) * (h[:, 0] < 0.12)
                    cuff = (UPPER + FORE) * end - 0.022
                    d = d - 0.0020 * step(cuff - 0.002, cuff + 0.002, along) * (h[:, 0] > 0.15)
                if kind == "hoodie":
                    back = ring(p, (0, 0.026, 0.578), (0, -0.62, 0.78), 0.061, 0.0205, 1.0)
                    pouch = np.maximum(np.abs(p[:, 0]) + 0.35 * np.clip(p[:, 2] - 0.385, 0, 1) - 0.052, np.abs(p[:, 2] - 0.385) - 0.032)
                    d = union(d - 0.0045 * step(0.002, -0.003, pouch) * (p[:, 1] < 0), back, k=0.010)
                if kind == "shirt":
                    d = d - 0.0018 * step(0.0105, 0.0085, np.abs(p[:, 0])) * (p[:, 1] < 0)
                return d

            parts.append(cover(self.add(cloth, self.LO, self.HI, cell, main, "cloth", self.TRUNK)))
            if kind == "shirt":
                parts.append(self.flaps(main * 0.94, 0.054, 0.028))
                parts += self.buttons(cloth, [0.36, 0.41, 0.46, 0.51], mix(accent, np.ones(3), 0.4))
            elif kind == "hoodie":
                for side in (1, -1):
                    a = surface(cloth, side * 0.026, 0.560)
                    path = [a + [0, -0.004, 0.004], surface(cloth, side * 0.030, 0.525) + [0, -0.004, 0],
                            surface(cloth, side * 0.028, 0.485) + [0, -0.004, 0]]
                    parts.append(rod(smooth_path(path, 10), 0.0030, accent, "cloth", ["Spine2", "Spine1"]))
            else:
                parts.append(collar(0.050, 0.0078 if knit else 0.0062, main * 0.86 if plain else accent))
        return parts

    def flaps(self, colour, r, long, tall=0.013) -> Part:
        """A folded collar, open in front."""
        def fn(p):
            q = p - [0, 0.004, 0.592]
            front = step(0.03, -0.06, p[:, 1])
            z = q[:, 2] - 0.10 * p[:, 1]
            down = np.clip(tall - z, 0, 1)
            shell = np.abs(np.hypot(q[:, 0], q[:, 1] * 0.98) - r - 0.42 * down) - 0.0042
            band = np.maximum(shell, np.maximum(z - tall, -(z - tall) - (0.020 + long * front * 0.75)))
            wedge = np.abs(p[:, 0]) - (0.003 + 0.75 * np.clip(down - 0.012, 0, 1))
            return cut(band, np.maximum(wedge, p[:, 1]), 0.002)
        return self.add(fn, (-0.12, -0.12, 0.52), (0.12, 0.12, 0.64), 0.0034, colour, "cloth", ["Spine2"], shadow=False)

    def buttons(self, fn, heights, colour, x=0.0) -> list[Part]:
        parts = []
        for z in heights:
            at = surface(fn, x, z)
            parts.append(solid(lambda p, at=at: ellipsoid(p, at, (0.0062, 0.0035, 0.0062)), at - 0.011, at + 0.011, 0.0024, colour,
                               "gloss", ["Spine", "Spine1", "Spine2", "Hips"]))
        return parts

    def pocket(self, fn, x, z, colour) -> Part:
        at = surface(fn, x, z)
        out = unit(np.array([x * 1.1, at[1], 0]))
        side = np.array([-out[1], out[0], 0])
        axes = np.stack([side, out, [0, 0, 1.0]])
        return solid(lambda p: union(box(p, at, (0.019, 0.0050, 0.020), 0.005, axes),
                                     box(p, at + [0, 0, 0.016], (0.0205, 0.0072, 0.0075), 0.004, axes), k=0.001),
                     at - 0.035, at + 0.035, 0.0034, colour * 0.92, "cloth", ["Hips", "Spine", "Spine1"])

    def bottom(self) -> list[Part]:
        kind, colour, parts = self.spec["bottom"]["kind"], linear(self.spec["bottom"]["color"]), []
        bare = self.dress or kind in ("skirt", "shorts")
        if bare:
            parts.append(self.legs_skin())
        if self.dress:
            return parts
        lo, hi = (-0.16, -0.13, 0.03), (0.16, 0.13, 0.42)
        if kind == "skirt":
            def skirt(p):
                phi, r = np.arctan2(p[:, 0], -p[:, 1]), np.hypot(p[:, 0], p[:, 1] * 1.1)
                down = np.clip((0.385 - p[:, 2]) / 0.16, 0, 1)
                d = (r - 0.074 * self.fat - 0.052 * down - 0.006 * down * np.cos(phi * 14)) * 0.9
                body = np.maximum(np.maximum(d, 0.228 - p[:, 2]), p[:, 2] - 0.39)
                return cut(body, np.maximum(d + 0.009, p[:, 2] - 0.29), 0.002)
            parts.append(self.add(skirt, lo, hi, 0.0056, colour, "cloth", self.LEGS[:3]))
            return parts
        end = 0.205 if kind == "shorts" else 0.066

        def legs(p):
            h = mirrored(p)
            wide = 0.006 if kind == "shorts" else 0.0
            leg = union(cone(h, HIP + [0.002, 0, 0], KNEE, 0.044 + 0.008 * self.spec["build"], 0.043 + wide),
                        cone(h, KNEE, ANKLE, 0.043, 0.041), k=0.01)
            fold = 0.0017 * np.sin(p[:, 2] * 190 + 5 * np.sin(p[:, 1] * 45)) * (bell(p[:, 2] - 0.19, 0.03) + bell(p[:, 2] - 0.085, 0.03))
            hips = ellipsoid(p, (0, 0.002, 0.345), (0.084 * self.fat, 0.066, 0.055))
            d = union(leg + fold, hips, k=0.018)
            split = np.maximum(np.abs(p[:, 0]) - 0.0022, p[:, 2] - 0.272)                    # the legs never grow together
            d = cut(np.maximum(d, end - p[:, 2]), split, 0.006)
            return cut(d, np.maximum(d + 0.009, p[:, 2] - end - 0.012), 0.002)

        def denim(p, n):
            fade = bell(p[:, 2] - 0.24, 0.07) * step(0.1, 0.9, -n[:, 1])
            return colour * (1 + (0.30 * fade if kind == "jeans" else 0 * fade))[:, None]

        parts.append(self.add(legs, lo, hi, 0.0060, denim, "cloth", self.LEGS))
        if kind == "jeans":                                                                   # turned-up ends
            cuff = np.minimum(colour * 1.7 + 0.08, 1)
            for side in (1, -1):
                at = ANKLE * [side, 1, 0]

                def turned(p, at=at):
                    r = np.hypot(p[:, 0] - at[0], p[:, 1] - at[1])
                    return np.maximum(np.abs(r - 0.0415) - 0.0062, np.abs(p[:, 2] - 0.076) - 0.0155) - 0.002
                parts.append(self.add(turned, at + [-0.06, -0.06, 0.045], at + [0.06, 0.06, 0.11], 0.0042, cuff, "cloth",
                                      ["LeftLeg" if side > 0 else "RightLeg"], shadow=False))
        return parts

    def legs_skin(self) -> Part:
        def fn(p):
            h = mirrored(p)
            return union(cone(h, HIP, KNEE, 0.040, 0.031), cone(h, KNEE, ANKLE, 0.032, 0.024), k=0.01)

        def colour(p, n):
            return mix(np.broadcast_to(self.skin, p.shape), self.skin * [0.95, 0.6, 0.52],
                       0.35 * bell(p[:, 2] - 0.188, 0.022) * step(0, 0.8, -n[:, 1]))
        bones = self.LEGS + ["LeftFoot", "RightFoot"]
        return self.add(fn, (-0.11, -0.06, 0.02), (0.11, 0.06, 0.38), 0.0068, colour, "skin", bones)

    def shoes(self) -> list[Part]:
        kind, colour, parts = self.spec["shoes"]["kind"], linear(self.spec["shoes"]["color"]), []
        light = np.array([0.86, 0.84, 0.80])
        sole_colour = {"sneakers": light, "boots": colour * 0.35, "flats": colour * 0.5}[kind]
        for side, name in ((1, "Left"), (-1, "Right")):
            foot = [f"{name}Foot", f"{name}ToeBase"]
            x0 = side * 0.060

            def local(p, x0=x0, side=side):
                q = p - [x0, 0, 0]
                q = q * [side, 1, 1] / BIG
                q[:, 0] += 0.10 * np.minimum(q[:, 1], 0)                                       # toes a little outwards
                return q

            def plan(q, grow):
                """The outline of the sole, seen from above."""
                toe = np.hypot(q[:, 0] / 1.0, (q[:, 1] + 0.048) / 1.12) - 0.0365
                heel = np.hypot(q[:, 0], q[:, 1] - 0.016) - 0.0295
                return union(toe, heel, k=0.035) - grow

            thick = {"sneakers": 0.017, "boots": 0.016, "flats": 0.008}[kind]

            def sole(p, local=local, thick=thick):
                q = local(p)
                return (np.maximum(plan(q, 0.0), np.abs(q[:, 2] - thick / 2) - thick / 2 + 0.003) - 0.003) * BIG

            def upper(p, local=local):
                q = local(p)
                low = kind == "flats"
                d = union(ellipsoid(q, (0, -0.048, 0.016), (0.0365, 0.042, 0.020 if low else 0.031)),
                          ellipsoid(q, (0, 0.012, 0.022), (0.031, 0.034, 0.022 if low else 0.036)), k=0.022)
                if not low:
                    d = union(d, cone(q, (0, 0.008, 0.035), (-0.002, 0.008, 0.112 if kind == "boots" else 0.060),
                                      0.031, 0.034 if kind == "boots" else 0.030), k=0.012)
                    if kind == "boots":
                        d = np.maximum(d, q[:, 2] - 0.128)
                else:
                    d = cut(d, ellipsoid(q, (0, -0.004, 0.050), (0.024, 0.046, 0.026)), 0.004)
                return np.maximum(d, 0.008 - q[:, 2]) * BIG

            def paint(p, n, local=local):
                q = local(p)
                cap = step(-0.066, -0.069, q[:, 1]) * (kind == "sneakers")
                return mix(np.broadcast_to(colour, p.shape), light, cap)

            box_lo, box_hi = (x0 - 0.07, -0.125, -0.008), (x0 + 0.07, 0.075, 0.155)
            bones = foot + ([f"{name}Leg"] if kind == "boots" else [])
            parts.append(self.add(upper, box_lo, box_hi, 0.0048, paint, "leather", bones))
            parts.append(solid(sole, box_lo, (box_hi[0], box_hi[1], 0.03), 0.0045, sole_colour, "leather", foot))
            if kind == "sneakers":
                for y, w in ((-0.040, 0.012), (-0.028, 0.013), (-0.016, 0.014)):
                    path = []
                    for u in np.linspace(-1, 1, 7):
                        q = np.array([[x0 + side * (u * w - 0.10 * y), y, z] for z in np.linspace(0.12, 0.01, 120)])
                        path.append(q[np.argmax(upper(q) < 0)] + [0, -0.001, 0.0016])
                    parts.append(rod(np.array(path), 0.0026, light, "cloth", foot[:1]))
        return parts

    def skin_parts(self) -> list[Part]:
        """Neck, arms and hands."""
        red = self.skin * [0.95, 0.60, 0.52]
        parts = [solid(self.head.neck, (-0.07, -0.07, 0.53), (0.07, 0.08, 0.72), 0.009, self.skin, "skin", ["Neck", "Head", "Spine2"])]
        for side, name in ((1, "Left"), (-1, "Right")):
            m = np.array([side, 1, 1])

            def hand(p, m=m):
                q = p * m - WRIST
                q = np.stack([q @ ARM, q @ FRONT, q @ PALM], 1)
                palm = union(box(q, (0.020, 0.0, 0.0), (0.0215, 0.0262, 0.0098), 0.0095),
                             cone(q, (-0.030, 0, 0), (0.004, 0, 0), 0.0165, 0.0165), k=0.012)
                f = union(*[cone(q, a, b, r, r * 0.9) for a, b, r in FINGERS.values()])
                thumb = union(cone(q, THUMB[0], THUMB[1], 0.0088, 0.0074), cone(q, THUMB[1], THUMB[3], 0.0074, 0.0064), k=0.002)
                return union(union(palm, f, k=0.0045), thumb, k=0.005)

            def colour(p, n, m=m):
                q = p * m - WRIST
                return mix(np.broadcast_to(self.skin, p.shape), red, 0.45 * step(0.050, 0.078, q @ ARM) + 0.10)

            at = (WRIST + ARM * 0.028) * m
            bones = [b for b in joints() if b.startswith(f"{name}Hand")] + [f"{name}ForeArm"]
            parts.append(solid(hand, at - [0.075, 0.062, 0.075], at + [0.075, 0.05, 0.075], 0.0028, colour, "skin", bones))
            if self.short:
                def arm(p, m=m):
                    h = p * m
                    return union(cone(h, SHOULDER, ELBOW, 0.030, 0.024), cone(h, ELBOW, WRIST, 0.024, 0.0165), k=0.01)
                lo, hi = np.sort(np.stack([SHOULDER * m, WRIST * m]), 0)
                parts.append(solid(arm, lo - 0.045, hi + 0.045, 0.0065, self.skin, "skin",
                                   [f"{name}Arm", f"{name}ForeArm", f"{name}Shoulder"]))
        return parts

    def build(self) -> list[Part]:
        return self.skin_parts() + self.bottom() + self.top() + self.shoes()
