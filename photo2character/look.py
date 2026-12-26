"""Read a photo into a recipe: colours, hair, face, glasses, beard, clothes. Runs on the processor in a few seconds.

Everything is measured on an upright copy of the photo in which the eyes lie at a fixed place and distance, so
one unit is the distance between the eyes: the chin is near y = 1.9, the hairline near y = -1.1.
"""

from __future__ import annotations

import colorsys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from . import models, spec

BACK, HAIR, BODY, FACE, CLOTHES, OTHER = range(6)              # labels of MediaPipe's selfie_multiclass
UNIT = 72                                                      # pixels between the eyes in the upright copy
LEFT, TOP, WIDE, TALL = -7.0, -3.0, 14.0, 31.0                 # what the copy shows, in units
RIGHT_IRIS, LEFT_IRIS = 468, 473
OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150,
        136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]


@dataclass
class View:
    """The upright copy: colours, labels, landmarks in units, and where the photo really has pixels."""

    rgb: np.ndarray
    parts: np.ndarray
    marks: np.ndarray
    seen: np.ndarray
    apart: float                                               # pixels between the eyes in the photo itself
    body: dict[str, tuple[float, float]] = field(default_factory=dict)

    def __post_init__(self):
        h, w = self.parts.shape
        self.y, self.x = (np.mgrid[:h, :w] + 0.5) / UNIT
        self.x += LEFT
        self.y += TOP

    def box(self, x0, x1, y0, y1):
        return self.seen & (self.x > x0) & (self.x < x1) & (self.y > y0) & (self.y < y1)

    def share(self, where, *labels) -> float:
        """How much of a region carries these labels; -1 when the photo does not show it."""
        n = where.sum()
        return float(np.isin(self.parts[where], labels).mean()) if n > 40 else -1.0

    def colours(self, where) -> np.ndarray:
        return self.rgb[where]


# --- finding the person ---------------------------------------------------------------------------------------------

def _tasks():
    from mediapipe.tasks.python import BaseOptions, vision
    return BaseOptions, vision


def _mp(img: Image.Image):
    import mediapipe as mp
    return mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(np.asarray(img)))


def find_face(img: Image.Image) -> np.ndarray | None:
    """478 landmarks in pixels of the largest face, also when it is small in a full-body photo."""
    base, vision = _tasks()
    with vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
            base_options=base(model_asset_path=str(models.fetch("face"))), num_faces=4)) as task:
        w, h = img.size
        side = min(w, h)
        tries = [(0, 0, w, h)]
        for size in (side, side // 2, side // 3):              # squares from the top down, where heads are
            step = max(size // 2, 1)
            tries += [(x, y, x + size, y + size) for y in range(0, max(min(h, 2 * size) - size, 0) + 1, step)
                      for x in range(0, w - size + 1, step)]
        for box in tries:
            crop = img.crop(box)
            scale = max(1.0, 640 / max(crop.size))
            crop = crop.resize([round(s * scale) for s in crop.size])
            faces = task.detect(_mp(crop)).face_landmarks
            if faces:
                every = [np.array([(p.x, p.y) for p in f]) * crop.size / scale + box[:2] for f in faces]
                return max(every, key=lambda p: np.ptp(p[:, 0]))
    return None


def label(img: Image.Image) -> np.ndarray:
    base, vision = _tasks()
    with vision.ImageSegmenter.create_from_options(vision.ImageSegmenterOptions(
            base_options=base(model_asset_path=str(models.fetch("parts"))), output_category_mask=True)) as task:
        out = task.segment(_mp(img)).category_mask.numpy_view()
    return np.array(out).reshape(img.height, img.width)


def find_body(img: Image.Image, to_units) -> dict[str, tuple[float, float]]:
    """Joints that are inside the photo, in units; "l" is the person's left."""
    base, vision = _tasks()
    names = {11: "shoulder_l", 12: "shoulder_r", 13: "elbow_l", 14: "elbow_r", 15: "wrist_l", 16: "wrist_r", 23: "hip_l",
             24: "hip_r", 25: "knee_l", 26: "knee_r", 27: "ankle_l", 28: "ankle_r", 31: "toe_l", 32: "toe_r"}
    with vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
            base_options=base(model_asset_path=str(models.fetch("pose"))))) as task:
        found = task.detect(_mp(img)).pose_landmarks
    if not found:
        return {}
    joints = {}
    for i, name in names.items():
        p = found[0][i]
        if p.visibility > 0.55 and 0.01 < p.x < 0.99 and 0.01 < p.y < 0.985:
            joints[name] = tuple(to_units(np.array([[p.x * img.width, p.y * img.height]]))[0])
    return joints


def view(photo: Path) -> View:
    img = ImageOps.exif_transpose(Image.open(photo)).convert("RGB")
    img.thumbnail((1600, 1600))
    marks = find_face(img)
    if marks is None:
        raise ValueError(f"no face found in {photo.name}: use a photo in which one person looks towards the camera")
    a, b = marks[RIGHT_IRIS], marks[LEFT_IRIS]
    if a[0] > b[0]:
        a, b = b, a
    along = (b - a) / 1.0
    apart = np.linalg.norm(along)
    if apart < 12:
        raise ValueError(f"the face in {photo.name} is too small: crop the photo or take one from closer by")
    middle, ex = (a + b) / 2, along / apart
    ey = np.array([-ex[1], ex[0]])

    def to_units(p):
        return np.stack([(p - middle) @ ex, (p - middle) @ ey], 1) / apart

    def look_through(left, top, wide, tall, unit, source, fill, how):
        k = apart / unit
        start = middle + apart * (left * ex + top * ey)
        return source.transform((round(wide * unit), round(tall * unit)), Image.AFFINE, (
            ex[0] * k, ey[0] * k, start[0], ex[1] * k, ey[1] * k, start[1]), how, fillcolor=fill)

    copy = look_through(LEFT, TOP, WIDE, TALL, UNIT, img, (127, 127, 127), Image.BICUBIC)
    white = Image.new("L", img.size, 255)
    seen = np.asarray(look_through(LEFT, TOP, WIDE, TALL, UNIT, white, 0, Image.NEAREST)) > 128
    low = min(TALL, 3 + max((np.array([[0, 0], [img.width, 0], [0, img.height], img.size]) - middle) @ ey) / apart)
    small = look_through(-low / 2, TOP, low, low, 512 / low, img, (127, 127, 127), Image.BICUBIC)       # the whole person
    whole = Image.fromarray(label(small).astype(np.uint8))
    y, x = np.mgrid[:copy.height, :copy.width]
    x = ((x / UNIT + LEFT + low / 2) * 512 / low).astype(int)
    y = (y / UNIT * 512 / low).astype(int)
    inside = (x >= 0) & (x < whole.width) & (y < whole.height)
    parts = np.zeros(seen.shape, np.uint8)
    parts[inside] = np.asarray(whole)[y[inside], x[inside]]
    x0, x1 = int((-4 - LEFT) * UNIT), int((4 - LEFT) * UNIT)
    parts[:x1 - x0, x0:x1] = label(copy.crop((x0, 0, x1, x1 - x0)))                                               # the head in detail
    parts[~seen] = BACK
    return View(np.asarray(copy) / 255.0, parts, to_units(marks), seen, float(apart), find_body(img, to_units))


# --- colours --------------------------------------------------------------------------------------------------------

def hex_of(rgb) -> str:
    return "#" + "".join(f"{round(float(np.clip(c, 0, 1)) * 255):02x}" for c in rgb)


def lab(rgb: np.ndarray) -> np.ndarray:
    c = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    xyz = c @ np.array([[0.4124, 0.2126, 0.0193], [0.3576, 0.7152, 0.1192], [0.1805, 0.0722, 0.9505]]) / [0.9505, 1, 1.089]
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def tone(pixels: np.ndarray, low=40, high=80) -> np.ndarray:
    """The colour of a surface as it looks in good light: shadows and glare left out."""
    light = pixels.mean(1)
    a, b = np.percentile(light, (low, high))
    return np.median(pixels[(light >= a) & (light <= b)], 0)


def lively(rgb, saturation=1.15, light=1.0, least=0.0) -> np.ndarray:
    """Clearly purer and brighter than the photo, as cartoons are."""
    h, s, v = colorsys.rgb_to_hsv(*np.clip(rgb, 0, 1))
    pure = min(s ** 0.7 * saturation, 0.92)
    s += (pure - s) * np.clip((s - 0.08) / 0.10, 0, 1)           # grey stays grey
    return np.array(colorsys.hsv_to_rgb(h, s, max(min(v ** 0.88 * light, 1), least)))


def skin_tone(rgb) -> np.ndarray:
    """The person's own lightness; the hue only within what skin has, so coloured light does not stay on the face."""
    light, a, b = lab(np.asarray(rgb)[None])[0]
    hue = np.radians(np.clip(np.degrees(np.arctan2(b, a)) if np.hypot(a, b) > 4 else 58, 48, 70))
    strong = np.clip(np.hypot(a, b), 21, 34)
    return from_lab(np.array([np.clip(light * 1.03, 25, 85), strong * np.cos(hue), strong * np.sin(hue)]))


def from_lab(c) -> np.ndarray:
    y = (c[0] + 16) / 116
    f = np.array([y + c[1] / 500, y, y - c[2] / 200])
    xyz = np.where(f > 0.2069, f ** 3, (f - 16 / 116) / 7.787) * [0.9505, 1, 1.089]
    rgb = xyz @ np.linalg.inv(np.array([[0.4124, 0.2126, 0.0193], [0.3576, 0.7152, 0.1192], [0.1805, 0.0722, 0.9505]]))
    rgb = np.clip(rgb, 0, 1)
    return np.where(rgb <= 0.0031308, rgb * 12.92, 1.055 * rgb ** (1 / 2.4) - 0.055)


def without_cast(v: View) -> np.ndarray:
    """Take coloured light off the whole photo: the skin says how it was lit. -> the skin's colour"""
    where = (v.parts == FACE) & v.box(-1.0, 1.0, 0.25, 1.0) & (np.abs(v.x) > 0.35)
    if where.sum() < 200:
        where = v.parts == FACE
    found = tone(v.colours(where), 45, 85)
    skin = skin_tone(found)
    if np.ptp(v.colours(where), 1).mean() < 0.03:                # a black and white photo has no cast
        return skin
    gain = np.clip((skin + 0.02) / (found + 0.02), 0.4, 2.2)
    gain /= gain.mean()
    if np.ptp(gain) > 0.25:
        v.rgb = np.clip(v.rgb * gain, 0, 1)
    return skin


def two_colours(pixels: np.ndarray):
    """The two main colours and their shares."""
    rng = np.random.default_rng(0)
    p = pixels[rng.choice(len(pixels), min(len(pixels), 4000), replace=False)]
    q = lab(p)
    a = q[np.argmax(np.linalg.norm(q - np.median(q, 0), axis=1))]
    centres = np.stack([np.median(q, 0), a])
    for _ in range(12):
        near = np.linalg.norm(q[:, None] - centres[None], axis=2).argmin(1)
        if min((near == 0).sum(), (near == 1).sum()) < 20:
            break
        centres = np.stack([q[near == i].mean(0) for i in (0, 1)])
    share = np.array([(near == i).mean() for i in (0, 1)])
    colours = [np.median(p[near == i], 0) if (near == i).any() else np.median(p, 0) for i in (0, 1)]
    order = np.argsort(-share)
    return [colours[i] for i in order], share[order], float(np.linalg.norm(centres[0] - centres[1]))


# --- what the person looks like -------------------------------------------------------------------------------------

def scale(x, lo, hi) -> float:
    return round(float(np.clip((x - lo) / (hi - lo), 0, 1)), 2)


def read_face(v: View, out: dict, skin: np.ndarray) -> None:
    m = r = v.marks
    out["skin"] = hex_of(skin)

    lips = v.box(m[61, 0], m[291, 0], m[0, 1], m[17, 1]) & (v.parts == FACE)
    lip = np.median(v.colours(lips), 0) if lips.sum() > 30 else skin * [0.8, 0.5, 0.5]
    out["lips"] = hex_of(lively(lip, 1.0, 1.0))

    iris = []
    for c, lids in ((RIGHT_IRIS, (159, 145)), (LEFT_IRIS, (386, 374))):
        radius = np.linalg.norm(r[c + 1:c + 5] - r[c], axis=1).mean()
        far = np.hypot(v.x - r[c, 0], v.y - r[c, 1])
        ring = (far > 0.45 * radius) & (far < 0.88 * radius) & (v.y > r[lids[0], 1] + 0.03) & (v.y < r[lids[1], 1] - 0.02)
        iris.append(v.colours(ring))
    iris = np.vstack(iris)
    if len(iris) > 25 and v.apart > 30:                          # smaller, and it is a guess: brown
        eye = np.percentile(iris[iris.mean(1) < np.percentile(iris.mean(1), 85)], 60, axis=0)
        hue, sat, val = colorsys.rgb_to_hsv(*eye)
        if hue < 0.14 or hue > 0.85:                             # brown, however red the lids shine into it
            eye = colorsys.hsv_to_rgb(0.065, np.clip(sat * 1.2, 0.45, 0.65), np.clip(val * 1.1, 0.26, 0.55))
            out["eyes"] = hex_of(eye)
        else:
            out["eyes"] = hex_of(lively(eye, 1.4, 1.35, 0.42))

    oval = m[OVAL]
    width, height = np.ptp(oval[:, 0]), np.ptp(oval[:, 1])
    f = out["face"]
    f["width"] = scale(width / height, 0.74, 0.96)
    f["jaw"] = scale(abs(m[397, 0] - m[172, 0]) / abs(m[454, 0] - m[234, 0]), 0.74, 0.90)
    f["eyes"] = scale((abs(m[159, 1] - m[145, 1]) + abs(m[386, 1] - m[374, 1])) / 2, 0.10, 0.24)
    f["nose"] = scale(abs(m[358, 0] - m[129, 0]), 0.50, 0.85)
    f["lips"] = scale(abs(m[17, 1] - m[0, 1]), 0.16, 0.50)
    brow = np.zeros_like(v.seen)
    for a, b, inner, outer in ((105, 52, 55, 46), (334, 282, 285, 276)):
        lo, hi = sorted((m[inner, 0], m[outer, 0]))
        brow |= v.box(lo, hi, min(m[a, 1], m[b, 1]) - 0.06, max(m[a, 1], m[b, 1]) + 0.10)
    dark = lab(skin[None])[0, 0] - lab(v.colours(brow & (v.parts == FACE)))[:, 0]
    f["brows"] = scale(float(np.mean(dark > 16)) if len(dark) else 0.3, 0.10, 0.65)


def read_beard(v: View, out: dict) -> None:
    m, skin = v.marks, lab(tone(v.colours((v.parts == FACE) & v.box(-0.9, 0.9, 0.15, 0.8)))[None])[0]
    mouth, chin = m[17, 1], m[152, 1]
    hair = v.parts == HAIR
    hair = lab(tone(v.colours(hair))[None])[0] if hair.sum() > 300 else np.array([0, 0, 0])
    white = hair[0] > 60 and np.hypot(*hair[1:]) < 12

    def hairy(where):
        """Share of pixels clearly darker and less rosy than the cheeks, or as pale as white hair."""
        where = where & np.isin(v.parts, (FACE, HAIR, BODY))
        if where.sum() < 30:
            return 0.0
        c = lab(v.colours(where))
        dark = (skin[0] - c[:, 0] > 17) & (c[:, 1] < skin[1] + 5)
        return float(np.mean(dark | (white & (np.hypot(c[:, 1], c[:, 2]) < 0.6 * np.hypot(*skin[1:])))))

    chin_part = hairy(v.box(-0.32, 0.32, mouth + 0.08, chin - 0.10))
    lip_part = hairy(v.box(-0.35, 0.35, m[2, 1] + 0.06, m[0, 1] - 0.03))
    sides = min(hairy(v.box(-0.95, -0.55, m[61, 1] - 0.05, chin - 0.30)), hairy(v.box(0.55, 0.95, m[61, 1] - 0.05, chin - 0.30)))
    hangs = v.share(v.box(-0.3, 0.3, chin + 0.2, chin + 0.6), FACE) > 0.7           # also when it is white
    if hangs or (chin_part > 0.55 and sides > 0.45):
        out["beard"] = "full"
    elif chin_part > 0.55 and lip_part > 0.4:
        out["beard"] = "goatee"
    elif lip_part > 0.6 and chin_part < 0.4:
        out["beard"] = "mustache"
    elif chin_part > 0.28 and lip_part > 0.3 and sides > 0.15:
        out["beard"] = "stubble"


def read_headwear(v: View, out: dict) -> bool:
    top = v.marks[10, 1]
    above = v.box(-0.9, 0.9, top - 0.75, top - 0.05)
    if v.share(above, OTHER, CLOTHES) < 0.45:
        return False
    worn = np.isin(v.parts, (OTHER, CLOTHES))
    out["headwear"]["color"] = hex_of(lively(tone(v.colours(above & worn))))
    beside = min(v.share(v.box(-1.75, -1.15, 0.6, 1.8), OTHER, CLOTHES), v.share(v.box(1.15, 1.75, 0.6, 1.8), OTHER, CLOTHES))
    brim = v.share(v.box(-0.7, 0.7, top, top + 0.30), OTHER, CLOTHES)
    out["headwear"]["kind"] = "headscarf" if beside > 0.6 else "cap" if brim > 0.35 else "beanie"
    return True


def read_hair(v: View, out: dict, hat: bool) -> None:
    hair, h = v.parts == HAIR, out["hair"]
    top, chin = v.marks[10, 1], v.marks[152, 1]
    if hair.sum() > 300:
        h["color"] = hex_of(lively(tone(v.colours(hair), 35, 75), 0.98, 1.05))
    rows = np.nonzero(hair.any(1))[0]
    crown = top - ((rows[0] + 0.5) / UNIT + TOP) if len(rows) else 0
    over = v.share(v.box(-0.7, 0.7, top - 0.30, top + 0.05), HAIR)

    low = []                                                     # how far the hair falls on each side of the face
    for lo, hi in ((-2.1, -0.95), (0.95, 2.1)):
        side = v.box(lo, hi, -0.5, 7) & hair
        count = side.sum(1)
        full = np.nonzero(count > 0.16 * UNIT)[0]
        low.append((full[-1] + 0.5) / UNIT + TOP if len(full) else -1.0)
    low = max(low)
    if hat:
        h["length"] = "short" if low < 1.0 else "medium" if low < chin + 0.45 else "long"
        h["bangs"] = "none"
        return
    if over < 0.12 and crown < 0.30:
        h["length"] = "bald"
        return
    h["length"] = ("buzz" if crown < 0.22 else "short") if low < 0.95 else "medium" if low < chin + 0.45 else "long"

    brow = min(v.marks[105, 1], v.marks[334, 1])
    third = [v.share(v.box(a, b, top + 0.12, brow - 0.05), HAIR) for a, b in ((-0.8, -0.27), (-0.27, 0.27), (0.27, 0.8))]
    if third[1] > 0.5 and min(third) > 0.4:
        h["bangs"] = "full"
    elif third[1] > 0.12 or (h["length"] == "short" and max(third) > 0.2):
        h["bangs"] = "side"
    else:
        h["bangs"] = "none" if h["length"] == "short" else "curtain"
    h["texture"] = texture(v, hair)


def texture(v: View, hair: np.ndarray) -> str:
    """Straight hair has one direction per neighbourhood, curls have all of them."""
    k, size = 6, (v.rgb.shape[1] // 2, v.rgb.shape[0] // 2)
    light = np.asarray(Image.fromarray((v.rgb.mean(2) * 255).astype(np.uint8)).resize(size, Image.BOX)) / 255
    inside = np.asarray(Image.fromarray(hair).resize(size)) > 0
    gy, gx = np.gradient(light)

    def around(a):
        """Sums over squares of 2k pixels."""
        for axis in (0, 1):
            c = np.cumsum(np.insert(a * 1.0, 0, 0, axis), axis)
            a = np.take(c, np.arange(2 * k, c.shape[axis]), axis) - np.take(c, np.arange(c.shape[axis] - 2 * k), axis)
        return a

    xx, yy, xy = (around(a * inside) for a in (gx * gx, gy * gy, gx * gy))
    use = around(inside) > 0.95 * (2 * k) ** 2
    if use.sum() < 100:
        return "straight"
    aligned = np.hypot(xx - yy, 2 * xy)[use].sum() / max((xx + yy)[use].sum(), 1e-9)
    return "curly" if aligned < 0.48 else "wavy" if aligned < 0.69 else "straight"


def read_glasses(v: View, out: dict) -> None:
    eyes = [v.marks[RIGHT_IRIS], v.marks[LEFT_IRIS]]
    near = np.minimum(*(np.hypot(v.x - e[0], v.y - e[1] - 0.08) for e in eyes))
    worn = (v.parts == OTHER) & (near < 0.62) & (np.abs(v.y) < 0.55)
    lens = np.mean([(v.parts[np.hypot(v.x - e[0], v.y - e[1]) < 0.17] == OTHER).mean() for e in eyes])
    if worn.sum() < 0.05 * UNIT ** 2:
        return
    colour = np.median(v.colours(worn), 0)
    dark = lab(np.median(np.vstack([v.colours(np.hypot(v.x - e[0], v.y - e[1]) < 0.17) for e in eyes]), 0)[None])[0, 0]
    out["glasses"]["kind"] = "sunglasses" if lens > 0.6 and dark < 35 else "round"
    out["glasses"]["color"] = hex_of(colour * 0.75)


def pattern_of(v: View, where: np.ndarray) -> tuple[str, list]:
    """A pattern changes colour again and again; a printed picture or a lanyard only a few times."""
    colours, share, apart = two_colours(v.colours(where))
    c = lab(v.rgb)
    second = np.linalg.norm(c - lab(colours[1][None]), axis=-1) < np.linalg.norm(c - lab(colours[0][None]), axis=-1)
    pairs = where[:, 1:] & where[:, :-1]
    down = where[1:] & where[:-1]
    changes = max((second[:, 1:] != second[:, :-1])[pairs].mean(), (second[1:] != second[:-1])[down].mean()) * UNIT
    if apart < 14 or changes < 2.6:
        return "plain", colours
    if share[1] < 0.24:
        return "dots", colours
    ys, xs = np.nonzero(where)
    y0, y1 = np.percentile(ys, (12, 88)).astype(int)
    x0, x1 = np.percentile(xs, (25, 75)).astype(int)
    patch, ok = lab(v.rgb[y0:y1, x0:x1])[..., 0], where[y0:y1, x0:x1]
    if min(patch.shape) < 24 or ok.mean() < 0.8:
        return "plain", colours

    def repeats(line):
        x = np.arange(len(line))
        line = line - np.polyval(np.polyfit(x, line, 2), x)
        f = np.abs(np.fft.rfft(line * np.hanning(len(line)))) ** 2
        k = np.arange(len(f))
        ok = (k >= 3) & (k < len(f) * 0.6)
        if not ok.any() or line.std() < 3.0:
            return False
        best = k[ok][f[ok].argmax()]
        return f[max(best - 1, 0):best + 2].sum() / max(f[1:].sum(), 1e-9) > 0.38

    tall = np.mean([repeats(s.mean(1)) for s in np.array_split(patch, 4, axis=1)]) >= 0.5
    wide = np.mean([repeats(s.mean(0)) for s in np.array_split(patch, 5, axis=0)]) >= 0.5
    kind = "plaid" if tall and wide else "stripes" if tall else "pinstripes" if wide else "plain"
    return kind, colours


def read_clothes(v: View, out: dict) -> list[str]:
    body, top, notes = v.body, out["top"], []
    chin = v.marks[152, 1]
    hip = np.mean([body[k][1] for k in ("hip_l", "hip_r")]) if {"hip_l", "hip_r"} <= body.keys() else chin + 4.3
    trunk = (v.parts == CLOTHES) & v.box(-1.5, 1.5, chin + 0.3, hip - 0.2)
    main = np.zeros(3)
    if trunk.sum() < 600:
        notes.append("the clothes are not visible, so they are made up")
    else:
        top["pattern"], colours = pattern_of(v, trunk)
        main = tone(v.colours(trunk), 35, 80) if top["pattern"] == "plain" else colours[0]
        top["color"] = hex_of(lively(main, 1.12, 1.05))
        if top["pattern"] != "plain":
            top["accent"] = hex_of(colours[1])
        middle = trunk & v.box(-0.28, 0.28, chin + 0.7, chin + 2.4)
        sides = trunk & (np.abs(v.x) > 0.75) & v.box(-1.4, 1.4, chin + 1.0, chin + 2.6)
        if top["pattern"] == "plain" and middle.sum() > 150 and sides.sum() > 300:
            a, b = np.median(v.colours(middle), 0), np.median(v.colours(sides), 0)
            if np.linalg.norm(lab(a[None]) - lab(b[None])) > 24:                      # something open over something else
                top["kind"], top["accent"], top["color"] = "jacket", hex_of(a), hex_of(lively(b, 1.12, 1.05))

    face = lab(tone(v.colours((v.parts == FACE) & v.box(-0.9, 0.9, 0.15, 0.8)))[None])[0]

    def bare(a, b, t) -> bool | None:
        """Is there skin at this point between two joints? The labels alone take dark leggings for legs."""
        seen = []
        for s in "lr":
            if f"{a}_{s}" in body and f"{b}_{s}" in body:
                p = np.array(body[f"{a}_{s}"]) * (1 - t) + np.array(body[f"{b}_{s}"]) * t
                spot = v.box(p[0] - 0.14, p[0] + 0.14, p[1] - 0.14, p[1] + 0.14)
                if (n := v.share(spot, BODY, FACE)) >= 0 and v.share(spot, BACK) < 0.6:
                    off = np.abs(lab(np.median(v.colours(spot), 0)[None])[0] - face)
                    seen.append(n > 0.45 and off[0] < 32 and np.hypot(*off[1:]) < 22)
        return sum(seen) * 2 >= len(seen) if seen else None

    arms = bare("elbow", "wrist", 0.4)
    if arms is None and "elbow_l" in body and "shoulder_l" in body:
        arms = bare("shoulder", "elbow", 0.85)
    if arms is None:                                                                 # a portrait: skin beside the chest
        arms = v.share(v.box(-2.7, -1.6, chin + 1.6, chin + 3.2) | v.box(1.6, 2.7, chin + 1.6, chin + 3.2), BODY) > 0.12
    top["sleeves"] = "short" if arms else "long"
    if top["kind"] != "jacket":
        top["kind"] = "shirt" if top["pattern"] in ("pinstripes", "plaid") else "tshirt" if arms else "sweater"

    thigh = bare("hip", "knee", 0.8)
    if thigh is None:
        return [*notes, "the legs are not in the photo, so trousers and shoes are made up"]
    calf = bare("knee", "ankle", 0.4)
    hips, knees = (np.array([body[f"{k}_{s}"] for s in "lr" if f"{k}_{s}" in body]) for k in ("hip", "knee"))
    worn = np.isin(v.parts, (CLOTHES, OTHER))
    seated = knees[:, 1].mean() < hips[:, 1].mean() + 3
    if seated:                                                                       # joints hide behind each other
        cloth = worn & v.box(-4, 4, hip + 0.8, hip + 5)
    else:
        y0, y1 = (hips[:, 1].mean() * (1 - t) + knees[:, 1].mean() * t for t in (0.3, 0.6))
        cloth = worn & v.box(knees[:, 0].min() - 0.2, knees[:, 0].max() + 0.2, y0, y1)
    if cloth.sum() > 60:
        colour = tone(v.colours(cloth), 35, 80)
        out["bottom"]["color"] = hex_of(lively(colour, 1.1, 1.05))
    hue, sat, _ = colorsys.rgb_to_hsv(*(colour if cloth.sum() > 60 else (0, 0, 0)))
    if not seated and (thigh or calf):
        y, x = hips[:, 1].mean() * 0.45 + knees[:, 1].mean() * 0.55, knees[:, 0].mean()
        between = v.share(v.box(x - 0.10, x + 0.10, y - 0.2, y + 0.2), CLOTHES, OTHER)
        out["bottom"]["kind"] = "skirt" if between > 0.7 else "shorts"
        if between > 0.7 and np.linalg.norm(np.subtract(*(lab(np.array(c)[None]) for c in (colour, main)))) < 12:
            top["kind"] = "dress"
    else:
        out["bottom"]["kind"] = "jeans" if 0.5 < hue < 0.72 and sat > 0.18 else "trousers"
    feet = [v.colours(v.box(p[0] - 0.2, p[0] + 0.2, p[1] - 0.3, p[1] + 0.2) & np.isin(v.parts, (CLOTHES, OTHER)))
            for k in ("toe_l", "toe_r") if (p := body.get(k))]
    feet = [f for f in feet if len(f) > 30]
    if feet:
        out["shoes"]["color"] = hex_of(lively(tone(np.vstack(feet), 30, 70), 1.1))
    return notes


def read(photo: str | Path) -> tuple[dict, list[str]]:
    """-> (recipe, remarks on what the photo did not show)"""
    photo = Path(photo)
    v = view(photo)
    out = spec.complete({"name": photo.stem})
    out["hair"]["bangs"] = "none"
    read_face(v, out, without_cast(v))
    read_beard(v, out)
    hat = read_headwear(v, out)
    read_hair(v, out, hat)
    read_glasses(v, out)
    notes = read_clothes(v, out)
    if out["beard"] != "none":
        out["face"]["lashes"] = 0.0
    else:
        out["face"]["lashes"] = {"long": 0.8, "medium": 0.7}.get(out["hair"]["length"], 0.25)
    if hat:
        notes.append("hair under a hat cannot be seen")
    return spec.complete(out), notes
