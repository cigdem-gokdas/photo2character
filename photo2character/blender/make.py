"""Runs inside Blender: recipe -> character.glb, character.blend, preview.png.

blender -b --factory-startup --python-exit-code 1 -P make.py -- recipe.json folder
"""

from __future__ import annotations

import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from photo2character import spec as recipe  # noqa: E402
from photo2character.blender import motions, render, rig  # noqa: E402
from photo2character.blender.body import Body, print_picture  # noqa: E402
from photo2character.blender.geo import Part, mix, step, union  # noqa: E402
from photo2character.blender.hair import Hair, glasses, headwear  # noqa: E402
from photo2character.blender.head import Head, iris_picture  # noqa: E402
from photo2character.blender.slim import slim  # noqa: E402

LOOK = {  # material: roughness, specular level
    "skin": (0.52, 0.45), "hair": (0.50, 0.35), "cloth": (0.88, 0.25), "leather": (0.48, 0.5), "gloss": (0.22, 0.5),
    "print": (0.88, 0.25),
    "eyewhite": (0.10, 0.5), "iris": (0.06, 0.5), "mouth": (0.45, 0.4), "teeth": (0.22, 0.5), "lens": (0.05, 0.5),
    "shade": (0.08, 0.6),
}


def picture(name: str, pixels: np.ndarray, data=False) -> bpy.types.Image:
    h, w = pixels.shape[:2]
    img = bpy.data.images.new(name, w, h, alpha=False, is_data=data)
    img.pixels.foreach_set(pixels.astype(np.float32).ravel())
    img.pack()
    return img


def strands() -> np.ndarray:
    """A normal map of fine hairs that run along a lock."""
    rng = np.random.default_rng(3)
    n = 256
    x = np.arange(n) / n * 2 * np.pi
    h = sum(rng.uniform(0.4, 1) / k ** 0.6 * np.sin(k * x + rng.uniform(0, 6)) for k in range(5, 38))
    slope = np.gradient(h / np.abs(h).max()) * 9
    v = np.stack([-slope, np.zeros(n), np.ones(n)], 1)
    v = v / np.linalg.norm(v, axis=1, keepdims=True) * 0.5 + 0.5
    return np.broadcast_to(np.c_[v, np.ones(n)][None], (8, n, 4))


def materials(spec: dict) -> dict:
    out = {}
    for name, (rough, specular) in LOOK.items():
        m = out[name] = bpy.data.materials.new(name)
        m.use_nodes = True
        nodes, link = m.node_tree.nodes, m.node_tree.links.new
        shader = nodes["Principled BSDF"]
        shader.inputs["Roughness"].default_value = rough
        shader.inputs["Specular IOR Level"].default_value = specular
        if name == "iris":
            tex = nodes.new("ShaderNodeTexImage")
            tex.image = picture("iris", iris_picture(spec["eyes"]))
            link(tex.outputs["Color"], shader.inputs["Base Color"])
            continue
        colour = nodes.new("ShaderNodeVertexColor")
        colour.layer_name = "Color"
        if name == "print":                    # the pattern, times the shadows in the vertex colours
            tex, times = nodes.new("ShaderNodeTexImage"), nodes.new("ShaderNodeMix")
            tex.image = picture("print", print_picture(spec["top"]))
            times.data_type, times.blend_type = "RGBA", "MULTIPLY"
            times.inputs["Factor"].default_value = 1
            link(tex.outputs["Color"], times.inputs["A"])
            link(colour.outputs["Color"], times.inputs["B"])
            link(times.outputs["Result"], shader.inputs["Base Color"])
            continue
        link(colour.outputs["Color"], shader.inputs["Base Color"])
        if name == "hair":
            tex, bump = nodes.new("ShaderNodeTexImage"), nodes.new("ShaderNodeNormalMap")
            tex.image = picture("strands", strands(), data=True)
            bump.inputs["Strength"].default_value = 0.35
            link(tex.outputs["Color"], bump.inputs["Color"])
            link(bump.outputs["Normal"], shader.inputs["Normal"])
        if name in ("lens", "shade"):
            shader.inputs["Alpha"].default_value = 0.05 if name == "lens" else 0.88
            m.surface_render_method = "BLENDED"
    return out


def shadows(parts: list[Part], solids: list) -> None:
    """Soft contact shadow in the colours, so the character reads well in plain web lighting too."""
    for part in parts:
        if part.material in ("eyewhite", "iris", "mouth", "teeth", "lens") or len(part.verts) < 9:
            continue
        n = part.normals if part.normals is not None else normals(part)
        dark = np.zeros(len(part.verts))
        for h, w in ((0.010, 0.3), (0.022, 0.4), (0.045, 0.5)):
            d = union(*[fn(part.verts + n * h) for fn in solids])
            dark += w * np.clip(1 - d / h, 0, 1)
        dark = step(0.05, 1.3, dark)
        tint = np.array([0.52, 0.34, 0.32]) if part.material == "skin" else np.array([0.42, 0.40, 0.44])
        part.colour = mix(part.colour, part.colour * tint, dark)


def normals(part: Part) -> np.ndarray:
    tri = np.array([f[:3] for f in part.faces])
    a, b, c = (part.verts[tri[:, i]] for i in range(3))
    each, out = np.cross(b - a, c - a), np.zeros_like(part.verts)
    for f, n in zip(part.faces, each, strict=True):
        for i in f:
            out[i] += n
    return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)


def to_object(name: str, parts: list[Part], mats: dict, skeleton: rig.Skeleton) -> bpy.types.Object:
    verts = np.vstack([p.verts for p in parts])
    starts = np.r_[0, np.cumsum([len(p.verts) for p in parts])]
    faces = [tuple(i + s for i in f) for p, s in zip(parts, starts, strict=False) for f in p.faces]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts.tolist(), [], faces)
    used = sorted({p.material for p in parts})
    for m in used:
        me.materials.append(mats[m])
    me.polygons.foreach_set("material_index", np.concatenate([np.full(len(p.faces), used.index(p.material)) for p in parts]))
    me.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    colour = me.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
    rgba = np.c_[np.vstack([p.colour for p in parts]), np.ones(len(verts))]
    colour.data.foreach_set("color", rgba.astype(np.float32).ravel())
    uv = np.vstack([p.uv if p.uv is not None else np.zeros((len(p.verts), 2)) for p in parts])
    corner = np.empty(len(me.loops), int)
    me.loops.foreach_get("vertex_index", corner)
    laid, at = uv[corner], 0
    for p in parts:
        n = sum(len(f) for f in p.faces)
        if p.corner_uv is not None:
            laid[at:at + n] = p.corner_uv
        at += n
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", laid.astype(np.float32).ravel())
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)

    shapes = sorted({s for p in parts for s in p.shapes})
    if shapes:
        ob.shape_key_add(name="Basis")
        for s in shapes:
            key = ob.shape_key_add(name=s)
            moved = np.vstack([p.shapes.get(s, p.verts) for p in parts])
            key.data.foreach_set("co", moved.astype(np.float32).ravel())
    else:                                      # the true normals of the shapes; a face that moves makes its own
        me.normals_split_custom_set_from_vertices(np.vstack(
            [p.normals if p.normals is not None else normals(p) for p in parts]).tolist())
    skeleton.skin(ob, parts, starts)
    return ob


def make(spec: dict, folder: Path) -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    head = Head(spec)
    hair, body = Hair(spec, head), Body(spec, head)
    face = head.build()
    still = body.build() + hair.build() + headwear(spec, head, hair) + glasses(spec, head)
    if not hair.covers_ears:
        still += head.ears()
    shadows(face + still, [*body.solids, head.distance, head.neck])
    skeleton = rig.Skeleton(spec["name"], head, hair.chains)
    mats = materials(spec)
    to_object("Face", face, mats, skeleton)
    to_object("Body", still, mats, skeleton)
    skeleton.animate()
    folder.mkdir(parents=True, exist_ok=True)
    bpy.context.scene.render.fps = motions.FPS
    bpy.ops.export_scene.gltf(
        filepath=str(folder / "character.glb"), export_format="GLB", export_yup=True, export_apply=False,
        export_animations=True, export_animation_mode="NLA_TRACKS", export_force_sampling=True,
        export_optimize_animation_size=True, export_morph=True, export_morph_normal=True, export_try_sparse_sk=True,
        export_vertex_color="MATERIAL", export_extras=True, export_image_format="AUTO")
    slim(folder / "character.glb")
    data = skeleton.object.animation_data
    data.nla_tracks["Idle"].mute = False
    render.shoot(folder / "preview.png")
    data.nla_tracks["Idle"].mute = True
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / "character.blend"), compress=True)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    make(recipe.load(args[0]), Path(args[1]))
