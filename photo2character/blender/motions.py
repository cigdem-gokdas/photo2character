"""What the character can do. Each motion is a handful of key poses; everything between is worked out here.

Settings of a pose, all in the character's own directions (x its left, -y ahead, z up):
  hips, root      offsets in metres          hips_r, chest_r, head_r   (pitch forward, turn left, lean left) in degrees
  turn, flip      whole body, in degrees     air                       1: the legs follow the hips, 0: the feet stay put
  L_up, L_fore, L_hand, L_palm               directions of upper arm, forearm, hand and palm (R_ is mirrored)
  L_curl          thumb, index, middle, ring, little finger: 0 open .. 1 closed
  L_foot          ankle offset (x, y, z) and pitch of the foot in degrees
"""

from __future__ import annotations

import numpy as np

from .body import ARM, FRONT, PALM, THUMB
from .geo import unit

FPS = 30
FLEX = np.cross(ARM, PALM)                                     # fingers close about this
MIRROR = np.diag([-1.0, 1, 1])

REST = {
    "root": (0, 0, 0), "hips": (0, 0, -0.003), "hips_r": (0, 0, 0), "chest_r": (0, 0, 0), "head_r": (0, 0, 0),
    "turn": 0, "flip": 0, "air": 0, "ok": 0,
}
SIDE = {
    "up": (0.52, 0.02, -1), "fore": (0.26, -0.30, -1), "hand": (0.12, -0.25, -1), "palm": (-1, -0.15, -0.1),
    "curl": (0.15, 0.22, 0.26, 0.30, 0.34), "foot": (0, 0, 0, 0),
}
for _s in "LR":
    REST |= {f"{_s}_{k}": v for k, v in SIDE.items()}

FIST, POINT, OPEN = (0.9, 1, 1, 1, 1), (0.8, 0, 1, 1, 1), (0, 0.03, 0.03, 0.05, 0.08)


def arm(side, up, fore, hand=None, palm=(-1, 0, 0), curl=OPEN):
    return {f"{side}_up": up, f"{side}_fore": fore, f"{side}_hand": hand or fore, f"{side}_palm": palm, f"{side}_curl": curl}


def both(up, fore, hand=None, palm=(-1, 0, 0), curl=OPEN):
    return arm("L", up, fore, hand, palm, curl) | arm("R", up, fore, hand, palm, curl)


def feet(z, pitch=0, y=0.0):
    return {"L_foot": (0, y, z, pitch), "R_foot": (0, y, z, pitch)}


# --- motions made of key poses: seconds -> what differs from standing ---------------------------------------------
UP, ACROSS = (1, -0.48, 0.0), (0.62, -0.42, 0.80)              # a raised arm that stays clear of the big head
OK_ARM = arm("R", (1, -0.65, -0.35), (0.42, -0.70, 0.62), (0.15, -0.20, 1), (0.0, -1, -0.1), (0, 0, 0.05, 0.02, 0))
CROUCH = {"hips": (0, 0.012, -0.050), "chest_r": (16, 0, 0), "head_r": (-8, 0, 0)}
BACK_ARMS = both((0.55, 0.55, -0.9), (0.35, 0.35, -1))
HIGH_ARMS = both((1, -0.30, 0.42), (0.85, -0.35, 0.80), palm=(0, -1, 0))


def wave():
    keys = {0: {}, 0.35: arm("R", UP, ACROSS, palm=(0, -1, 0)) | {"head_r": (0, -4, -6), "chest_r": (0, -4, -3)}}
    for i in range(6):
        s = 1 if i % 2 else -1
        fore = (0.66 + 0.30 * s, -0.42, 0.80)
        keys[0.55 + 0.2 * i] = arm("R", UP, fore, (0.40 + 0.55 * s, -0.35, 0.95), (0, -1, 0)) | {
            "head_r": (0, -4, -6 - 2 * s), "chest_r": (0, -4, -3)}
    return keys | {2.2: {}}


KEYED = {
    "Wave": wave(),
    "Ok": {0: {}, 0.45: OK_ARM | {"ok": 1, "head_r": (4, -5, -6)}, 0.75: OK_ARM | {"ok": 1, "head_r": (-3, -5, -8), "hips": (0, 0, 0)},
           1.0: OK_ARM | {"ok": 1, "head_r": (7, -5, -7)}, 1.7: OK_ARM | {"ok": 1, "head_r": (0, -5, -7)}, 2.2: {}},
    "ThumbsUp": {0: {}, 0.4: arm("R", (0.70, -0.60, -0.80), (0.12, -1, 0.15), (0, -1, 0.12), (-1, 0, 0), (-0.5, 1, 1, 1, 1)),
                 0.55: arm("R", (0.70, -0.70, -0.70), (0.10, -1, 0.25), (0, -1, 0.15), (-1, 0, 0), (-0.6, 1, 1, 1, 1))
                 | {"head_r": (5, 0, -6)},
                 1.5: arm("R", (0.70, -0.70, -0.70), (0.10, -1, 0.25), (0, -1, 0.15), (-1, 0, 0), (-0.6, 1, 1, 1, 1))
                 | {"head_r": (0, 0, -6)}, 2.0: {}},
    "Nod": {0: {}, 0.22: {"head_r": (16, 0, 0)}, 0.45: {"head_r": (-6, 0, 0)}, 0.68: {"head_r": (15, 0, 0)},
            0.9: {"head_r": (-4, 0, 0)}, 1.1: {"head_r": (9, 0, 0)}, 1.4: {}},
    "Shake": {0: {}, 0.2: {"head_r": (2, 24, 0)}, 0.5: {"head_r": (2, -24, 0)}, 0.8: {"head_r": (2, 20, 0)},
              1.05: {"head_r": (1, -14, 0)}, 1.4: {}},
    "Tap": {0: {}, 0.32: arm("R", (0.50, -0.70, -0.45), (0.10, -0.85, 0.40), (0, -1, 0.15), (0, -0.1, -1), POINT)
            | {"chest_r": (0, -6, 0)},
            0.50: arm("R", (0.22, -1, -0.12), (0, -1, 0.05), (0, -1, -0.05), (0, 0, -1), POINT)
            | {"chest_r": (7, 14, 0), "hips": (0, -0.012, -0.006), "head_r": (0, -8, 0)},
            0.66: arm("R", (0.36, -0.90, -0.25), (0.05, -1, 0.25), (0, -1, 0.1), (0, 0, -1), POINT) | {"chest_r": (2, 4, 0)},
            1.05: {}},
    "Point": {0: {}, 0.4: arm("L", (1, -0.30, 0.02), (1, -0.32, 0.10), palm=(0, -0.3, -1), curl=POINT)
              | {"head_r": (0, 22, 4), "chest_r": (0, 6, 3)},
              1.5: arm("L", (1, -0.30, 0.05), (1, -0.32, 0.14), palm=(0, -0.3, -1), curl=POINT)
              | {"head_r": (0, 24, 4), "chest_r": (0, 6, 3)}, 1.95: {}},
    "Bow": {0: {}, 0.55: {"hips_r": (20, 0, 0), "chest_r": (22, 0, 0), "head_r": (12, 0, 0), "hips": (0, 0.030, -0.012)}
            | both((0.50, -0.15, -1), (0.1, -0.5, -1)),
            0.95: {"hips_r": (20, 0, 0), "chest_r": (22, 0, 0), "head_r": (12, 0, 0), "hips": (0, 0.030, -0.012)}
            | both((0.50, -0.15, -1), (0.1, -0.5, -1)), 1.6: {}},
    "Think": {0: {}, 0.5: arm("R", (0.42, -0.90, -0.62), (-0.42, -0.50, 0.72), (-0.45, -0.1, 0.8), (-0.4, 0.8, 0), (0.2, 0.5, 0.9, 1, 1))
              | {"head_r": (-6, 14, 8), "hips": (0.006, 0, -0.003)},
              1.4: arm("R", (0.42, -0.90, -0.60), (-0.42, -0.50, 0.74), (-0.45, -0.1, 0.8), (-0.4, 0.8, 0), (0.2, 0.3, 0.9, 1, 1))
              | {"head_r": (-9, 18, 10), "hips": (0.008, 0, -0.003)},
              2.3: arm("R", (0.42, -0.90, -0.62), (-0.42, -0.50, 0.72), (-0.45, -0.1, 0.8), (-0.4, 0.8, 0), (0.2, 0.5, 0.9, 1, 1))
              | {"head_r": (-6, 8, 8), "hips": (0.006, 0, -0.003)}, 2.8: {}},
    "Jump": {0: {}, 0.28: CROUCH | BACK_ARMS, 0.42: {"hips": (0, -0.004, 0.012), "chest_r": (-4, 0, 0)} | HIGH_ARMS | feet(0.004, 25, 0),
             0.62: {"hips": (0, 0, 0.17), "air": 1} | HIGH_ARMS | feet(0.040, 30, 0.02),
             0.82: {"hips": (0, 0, 0.012), "air": 0} | both((1, -0.1, -0.1), (0.8, -0.2, 0.1)) | feet(0.002, 8),
             0.95: CROUCH | both((0.8, -0.3, -0.7), (0.4, -0.7, -0.4)), 1.3: {}},
    "Flip": {0: {}, 0.32: CROUCH | BACK_ARMS, 0.46: {"hips": (0, -0.004, 0.012), "flip": 6} | HIGH_ARMS | feet(0.004, 25),
             0.60: {"hips": (0, 0, 0.24), "flip": 75, "air": 1, "chest_r": (22, 0, 0), "head_r": (18, 0, 0)}
             | both((0.6, -0.9, -0.2), (0.0, -0.8, -0.6)) | feet(0.105, 20, -0.055),
             0.78: {"hips": (0, 0, 0.33), "flip": 200, "air": 1, "chest_r": (28, 0, 0), "head_r": (22, 0, 0)}
             | both((0.6, -0.9, -0.3), (0.0, -0.7, -0.7)) | feet(0.125, 20, -0.070),
             0.96: {"hips": (0, 0, 0.20), "flip": 325, "air": 1, "chest_r": (10, 0, 0)} | both((1, -0.5, 0), (0.7, -0.5, 0.2))
             | feet(0.050, 10, -0.02),
             1.06: {"hips": (0, 0, 0.004), "flip": 360, "air": 0} | both((1, -0.2, -0.1), (0.8, -0.3, 0.1)),
             1.20: CROUCH | {"flip": 360} | both((0.8, -0.3, -0.7), (0.4, -0.7, -0.4)), 1.6: {"flip": 360}},
    "Turn": {0: {}, 0.16: {"turn": -14, "hips": (0, 0, -0.022), "head_r": (0, 0, 0)} | both((0.8, 0, -0.8), (0.5, -0.3, -0.8)),
             0.62: {"turn": 170, "hips": (0, 0, 0.030), "air": 1} | both((1, 0, -0.35), (1, -0.2, -0.3)) | feet(0.006, 28),
             1.02: {"turn": 366, "hips": (0, 0, -0.016), "air": 0} | both((0.9, 0, -0.6), (0.6, -0.3, -0.7)),
             1.4: {"turn": 360}},
    "Cheer": {0: {}, 0.25: CROUCH | BACK_ARMS, 0.45: {"hips": (0, 0, 0.09), "air": 1} | HIGH_ARMS | feet(0.03, 30),
              0.65: {"hips": (0, 0, -0.030)} | both((1, -0.3, 0.3), (0.4, -0.4, 0.9), palm=(0, -1, 0), curl=FIST),
              0.85: {"hips": (0, 0, 0.09), "air": 1} | HIGH_ARMS | feet(0.03, 30),
              1.05: {"hips": (0, 0, -0.030)} | both((1, -0.3, 0.3), (0.4, -0.4, 0.9), palm=(0, -1, 0), curl=FIST), 1.5: {}},
}


# --- motions that repeat, written as a function of the phase 0..1 -------------------------------------------------
def idle(p):
    a = 2 * np.pi * p
    s = np.sin(a)
    out = {"hips": (0.004 * s, 0, -0.004 - 0.0015 * np.sin(2 * a)), "chest_r": (1.0 * np.sin(2 * a), 0, -0.8 * s),
           "head_r": (0.8 * np.sin(2 * a - 0.6), 2.0 * np.sin(a + 0.7), 1.2 * s)}
    for side in "LR":
        out[f"{side}_up"] = (0.52 + 0.02 * np.sin(2 * a), 0.02, -1)
    return out


def stepping(p, reach, lift, hang):
    """Foot offset along y and up: on the ground it moves back evenly, so nothing slides."""
    p = p % 1
    if p < 0.5:
        return -reach + 4 * reach * p, 0.0, 0.0
    u = (p - 0.5) * 2
    return reach * np.cos(np.pi * u), lift * np.sin(np.pi * u), hang * np.sin(np.pi * u) * (1 - 1.6 * u)


def gait(reach, lift, hang, bob, lean, swing, bend, sway):
    def fn(p):
        a = 2 * np.pi * p
        out = {"hips": (sway * np.sin(a), 0, -0.010 + bob * np.cos(2 * a + 0.6)),
               "hips_r": (lean * 0.4, -7 * np.cos(a), 0), "chest_r": (lean * 0.6, 12 * np.cos(a), -1.5 * np.sin(a)),
               "head_r": (-lean * 0.8, -5 * np.cos(a), 0)}
        for side, start, s in (("L", 0.0, 1), ("R", 0.5, -1)):
            y, z, pitch = stepping(p + start, reach, lift, hang)
            out[f"{side}_foot"] = (0, y, z, pitch)
            go = s * swing * np.cos(a)
            out[f"{side}_up"] = (0.50, go, -1)
            out[f"{side}_fore"] = (0.12, go * 0.7 - bend, -1 + 0.6 * bend)
            out[f"{side}_hand"] = out[f"{side}_fore"]
        return out
    return fn


def dance(p):
    a = 2 * np.pi * p
    out = {"hips": (0.026 * np.sin(a), 0, -0.018 - 0.012 * np.cos(2 * a)), "hips_r": (0, 0, -7 * np.sin(a)),
           "chest_r": (3, 8 * np.sin(a), 8 * np.sin(a)), "head_r": (4 * np.cos(2 * a), 0, -6 * np.sin(a))}
    for side, s in (("L", 1), ("R", -1)):
        k = 0.5 + 0.5 * np.sin(a) * s
        out |= arm(side, (1, -0.45, -0.45 + 0.6 * k), (0.30, -0.65, 0.45 + 0.5 * k), palm=(-0.7, -0.7, 0), curl=(0.4, 0.6, 0.7, 0.7, 0.7))
        out[f"{side}_foot"] = (0, 0, 0.014 * max(0, -s * np.sin(a)), 18 * max(0, -s * np.sin(a)))
    return out


def talk(p):
    a = 2 * np.pi * p
    out = {"hips": (0.004 * np.sin(a), 0, -0.004), "chest_r": (1.5 * np.sin(2 * a), 3 * np.sin(a), 0),
           "head_r": (3 * np.sin(3 * a), 5 * np.sin(a), 3 * np.sin(2 * a))}
    for side, shift in (("L", 0.0), ("R", 2.1)):
        k, m = 0.5 + 0.5 * np.sin(2 * a + shift), 0.5 + 0.5 * np.sin(a + shift)
        out |= arm(side, (0.62, -0.38 - 0.2 * k, -0.85), (0.35 + 0.25 * m, -0.95, 0.05 + 0.45 * k),
                   (0.35 + 0.3 * m, -0.9, 0.2 + 0.4 * k), (-0.6, -0.2, 0.75), (0.1, 0.12, 0.2, 0.26, 0.3))
    return out


def clap(p):
    k = 0.5 - 0.5 * np.cos(2 * np.pi * p)                      # 0 together, 1 apart
    return both((0.12 + 0.35 * k, -0.95, -0.48), (-0.66 + 0.75 * k, -0.62, 0.28), (-0.20 + 0.3 * k, -0.75, 0.62), (-1, -0.1 - 0.3 * k, 0),
                (0.1, 0.05, 0.05, 0.05, 0.05)) | {"hips": (0, 0, -0.004 - 0.005 * k), "head_r": (3 * k, 0, 4 * np.sin(np.pi * p) ** 2)}


REACH_WALK, REACH_RUN = 0.046, 0.075
CYCLES = {  # name: seconds, pose at a phase
    "Idle": (4.0, idle),
    "Walk": (0.80, gait(REACH_WALK, 0.026, 22, 0.005, 4, 0.55, 0.30, 0.006)),
    "Run": (0.50, gait(REACH_RUN, 0.055, 38, 0.013, 13, 0.85, 1.10, 0.003)),
    "Dance": (1.6, dance), "Talk": (4.0, talk), "Clap": (0.44, clap),
}
SPEED = {"Walk": 4 * REACH_WALK / 0.80, "Run": 4 * REACH_RUN / 0.50}       # metres per second
MOOD = {"Wave": "happy", "Ok": "wink", "ThumbsUp": "happy", "Think": "think", "Jump": "happy", "Flip": "happy",
        "Turn": "happy", "Cheer": "laugh", "Dance": "laugh", "Clap": "happy", "Bow": "calm"}


# --- in between ---------------------------------------------------------------------------------------------------
def smooth(times, values, t):
    """Monotone cubic through the keys: soft, and it never overshoots (a foot stays above the floor)."""
    x, y = np.asarray(times, float), np.asarray(values, float)
    h, d = np.diff(x), np.diff(y, axis=0) / np.diff(x)[:, None]
    m = np.zeros_like(y)
    if len(x) > 2:
        a, b = d[:-1], d[1:]
        same = a * b > 0
        w1, w2 = (2 * h[1:] + h[:-1])[:, None], (h[1:] + 2 * h[:-1])[:, None]
        with np.errstate(divide="ignore", invalid="ignore"):
            m[1:-1] = np.where(same, (w1 + w2) / (w1 / a + w2 / b), 0)
    i = np.clip(np.searchsorted(x, t, side="right") - 1, 0, len(h) - 1)
    u = np.clip((t - x[i]) / h[i], 0, 1)
    return (y[i] * (1 + 2 * u) * (1 - u) ** 2 + y[i + 1] * u * u * (3 - 2 * u)
            + h[i] * (m[i] * u * (1 - u) ** 2 - m[i + 1] * u * u * (1 - u)))


def full(pose):
    return {k: np.atleast_1d(np.asarray(pose.get(k, v), float)) for k, v in REST.items()}


def samples(name):
    """The poses of a motion, one per frame."""
    if name in CYCLES:
        seconds, fn = CYCLES[name]
        n = round(seconds * FPS)
        return [full(fn(i / n)) for i in range(n + 1)]
    keys = KEYED[name]
    times, poses = list(keys), [full(p) for p in keys.values()]
    tracks = {k: [p[k] for p in poses] for k in REST}
    return [{k: smooth(times, v, i / FPS) for k, v in tracks.items()} for i in range(round(times[-1] * FPS) + 1)]


# --- from a pose to bones -------------------------------------------------------------------------------------------
def turn(axis, degrees):
    a, t = unit(axis), np.radians(degrees)
    k = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + np.sin(t) * k + (1 - np.cos(t)) * k @ k


def lean(r):
    return turn([0, 0, 1], r[1]) @ turn([1, 0, 0], r[0]) @ turn([0, 1, 0], r[2])


def basis(along, second):
    a = unit(along)
    b = unit(np.asarray(second) - (np.asarray(second) @ a) * a)
    return np.stack([a, b, np.cross(a, b)], 1)


def between(a, b):
    """The smallest turn that takes direction a to b."""
    a, b = unit(a), unit(b)
    axis = np.cross(a, b)
    s = np.linalg.norm(axis)
    return np.eye(3) if s < 1e-7 else turn(axis, np.degrees(np.arctan2(s, a @ b)))


OK_THUMB, OK_INDEX = (28.3, 20.7, 2.8, 13.0, 12.5), (52.7, 44.5, 29.5)       # fitted: the two tips touch
LIMIT = (72.0, 88.0, 62.0)


def fingers(curl, ok):
    """Turns of the left hand's finger bones."""
    out = {}
    for name, c in zip(("Index", "Middle", "Ring", "Pinky"), curl[1:], strict=True):
        for k in range(3):
            angle = LIMIT[k] * c
            if name == "Index":
                angle = angle * (1 - ok) + OK_INDEX[k] * ok
            out[f"{name}{k + 1}"] = turn(FLEX, angle)
    way = unit(np.asarray(THUMB[3]) - THUMB[0])
    way = way[0] * ARM + way[1] * FRONT + way[2] * PALM
    close = np.cross(way, 0.75 * PALM - 0.6 * FRONT)
    c = curl[0]
    a, b, d, e, f = OK_THUMB
    folded = turn(FLEX, a * ok) @ turn(PALM, -b * ok) @ turn(ARM, d * ok)
    out["Thumb1"] = folded @ turn(close, 38 * c * (1 - ok))
    out["Thumb2"] = turn(close, 40 * max(c, 0) * (1 - ok) + e * ok)
    out["Thumb3"] = turn(close, 45 * max(c, 0) * (1 - ok) + f * ok)
    return out


class Poser:
    """Turns poses into a rotation per bone, relative to its parent, in the character's directions."""

    def __init__(self, joints: dict, chains: dict):
        self.parent = {n: j[0] for n, j in joints.items()}
        self.at = {n: np.asarray(j[1], float) for n, j in joints.items()}
        self.tip = {n: np.asarray(j[2], float) for n, j in joints.items()}
        self.chains, self.swing = chains, {}

    def solve(self, pose):
        """-> ({bone: 3x3 turn}, offset of the hips)"""
        local, world, place = {}, {}, {}
        whole = turn([0, 0, 1], pose["turn"][0])
        root = pose["root"]

        def put(bone, r):
            up = self.parent[bone]
            local[bone], world[bone] = r, world[up] @ r
            place[bone] = place[up] + world[up] @ (self.at[bone] - self.at[up])

        def aim(bone, r):                                       # r is the whole turn, not relative
            put(bone, world[self.parent[bone]].T @ r)

        spin = turn([1, 0, 0], pose["flip"][0])
        middle = np.array([0, 0, 0.50])
        local["Hips"] = world["Hips"] = whole @ spin @ lean(pose["hips_r"])
        place["Hips"] = root + whole @ (middle + spin @ (self.at["Hips"] - middle) + pose["hips"])
        for bone in ("Spine", "Spine1", "Spine2"):
            put(bone, lean(pose["chest_r"] / 3))
        put("Neck", lean(pose["head_r"] * 0.35))
        put("Head", lean(pose["head_r"] * 0.65))
        for eye in ("LeftEye", "RightEye"):
            put(eye, np.eye(3))

        for s, side in (("L", "Left"), ("R", "Right")):
            flip = np.eye(3) if s == "L" else MIRROR
            up, fore, hand, palm = (pose[f"{s}_{k}"] for k in ("up", "fore", "hand", "palm"))
            put(f"{side}Shoulder", flip @ turn([0, -1, 0], -14 * np.clip(unit(up)[2], 0, 1)) @ flip)
            chest = world["Spine2"]
            bend = unit(fore) - (unit(fore) @ unit(up)) * unit(up) + 0.12 * np.array([0, -1, 0.5])
            for bone, way, second, rest in ((f"{side}Arm", up, bend, FRONT), (f"{side}ForeArm", fore, palm, PALM),
                                            (f"{side}Hand", hand, palm, PALM)):
                r = basis(way, second) @ basis(ARM, rest).T
                aim(bone, chest @ flip @ r @ flip)
            for finger, r in fingers(pose[f"{s}_curl"], pose["ok"][0] if s == "R" else 0).items():
                put(f"{side}Hand{finger}", flip @ r @ flip)

            hip, knee, ankle, toe = (f"{side}{b}" for b in ("UpLeg", "Leg", "Foot", "ToeBase"))
            x, y, z, pitch = pose[f"{s}_foot"]
            start = place["Hips"] + world["Hips"] @ (self.at[hip] - self.at["Hips"])
            on_floor = root + whole @ (self.at[ankle] + [x, y, z])
            in_air = place["Hips"] + world["Hips"] @ (self.at[ankle] + [x, y, z] - self.at["Hips"])
            air = pose["air"][0]
            goal = on_floor * (1 - air) + in_air * air
            a, b = np.linalg.norm(self.at[knee] - self.at[hip]), np.linalg.norm(self.at[ankle] - self.at[knee])
            way = goal - start
            d = np.clip(np.linalg.norm(way), abs(a - b) + 1e-3, (a + b) * 0.9995)
            way = unit(way)
            ahead = (world["Hips"] if air > 0.5 else whole) @ np.array([0, -1.0, 0])
            ahead = unit(ahead - (ahead @ way) * way)
            along = (a * a - b * b + d * d) / (2 * d)
            joint = start + way * along + ahead * np.sqrt(max(a * a - along * along, 0))
            for bone, p, q in ((hip, start, joint), (knee, joint, start + way * d)):
                child = knee if bone == hip else ankle
                aim(bone, basis(q - p, ahead) @ basis(self.at[child] - self.at[bone], [0, -1, 0]).T)
            level = whole if air < 0.5 else world["Hips"]
            aim(ankle, level @ turn([1, 0, 0], pitch))
            put(toe, turn([1, 0, 0], -0.7 * pitch if air < 0.5 else 0))

        for chain in self.chains:                              # hair lags behind and swings back
            for bone in (f"{chain}1", f"{chain}2"):
                up = self.parent[bone]
                head = place[up] + world[up] @ (self.at[bone] - self.at[up])
                rest = world[up] @ (self.tip[bone] - self.at[bone])
                p, v = self.swing.get(bone, (head + rest, np.zeros(3)))
                v = (v + (head + rest - p) * 0.22) * 0.74
                p = p + v
                way = unit(p - head) * np.linalg.norm(rest)
                self.swing[bone] = (head + way, v)
                aim(bone, between(rest, unit(rest) + 0.8 * (unit(way) - unit(rest))) @ world[up])
        return local, place["Hips"] - self.at["Hips"]

    def play(self, name):
        """[(turns, hips offset)] per frame; a repeating motion is run in first, so its hair repeats too."""
        poses, self.swing = samples(name), {}
        if name in CYCLES:
            for _ in range(3):
                for p in poses[:-1]:
                    self.solve(p)
        return [self.solve(p) for p in poses]


NAMES = [*CYCLES, *KEYED]


def notes() -> dict:
    """What a player wants to know about each motion."""
    out = {}
    for n in NAMES:
        seconds = CYCLES[n][0] if n in CYCLES else max(KEYED[n])
        out[n] = {"loop": n in CYCLES, "seconds": round(seconds, 3)}
        if n in SPEED:
            out[n]["speed"] = round(SPEED[n], 4)
        if n in MOOD:
            out[n]["mood"] = MOOD[n]
    out["Tap"]["touch"] = 0.50
    return out
