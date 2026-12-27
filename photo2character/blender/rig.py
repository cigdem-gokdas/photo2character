"""The skeleton and what it moves."""

from __future__ import annotations

import json

import bpy
import numpy as np
from mathutils import Matrix, Vector

from . import motions
from .body import joints, reach
from .geo import Part, step
from .head import grow


def segment_distance(p, a, b):
    ab = b - a
    t = np.clip((p - a) @ ab / (ab @ ab), 0, 1)
    return np.linalg.norm(p - a - t[:, None] * ab, axis=1)


def curves_of(action, ob):
    """Where an action keeps its curves: Blender 5 has them per slot, 4.2 on the action itself."""
    if hasattr(action, "fcurves"):
        return action.fcurves
    slot = action.slots.new("OBJECT", ob.name)
    ob.animation_data.action_slot = slot
    return action.layers.new("Layer").strips.new(type="KEYFRAME").channelbag(slot, ensure=True).fcurves


class Skeleton:
    def __init__(self, name: str, head, chains: dict[str, list]):
        self.joints, self.chains = joints(), {k: [grow(p) for p in points] for k, points in chains.items()}
        for side, eye in ((1, "LeftEye"), (-1, "RightEye")):
            c = grow(head.balls[side])                       # in the middle of a large ball: small turns, large glances
            self.joints[eye] = ("Head", tuple(c), tuple(c + [0, -0.05, 0]))
        for chain, points in self.chains.items():
            self.joints[f"{chain}1"] = ("Head", points[0], points[1])
            self.joints[f"{chain}2"] = (f"{chain}1", points[1], points[2])
        arm = bpy.data.armatures.new(name)
        self.object = bpy.data.objects.new(name, arm)
        bpy.context.collection.objects.link(self.object)
        bpy.context.view_layer.objects.active = self.object
        bpy.ops.object.mode_set(mode="EDIT")
        for bone, (parent, a, b) in self.joints.items():
            e = arm.edit_bones.new(bone)
            e.head, e.tail = Vector(a), Vector(b)
            if parent:
                e.parent = arm.edit_bones[parent]
        bpy.ops.object.mode_set(mode="OBJECT")

    def weights(self, part: Part) -> dict[str, np.ndarray]:
        p, names = part.verts, part.bones
        if len(names) == 1:
            return {names[0]: np.ones(len(p))}
        swing = [n for n in names if n.startswith("Hair")]
        if swing:                                      # by height along the chain
            a, b, c = (np.asarray(x)[2] for x in self.chains[swing[0][:-1]])
            free, low = step(a, a - 0.6 * (a - c), p[:, 2]), step(b + 0.02, b - 0.02 - 0.3 * (b - c), p[:, 2])
            return {"Head": 1 - free, swing[0]: free * (1 - low), swing[1]: free * low}
        d = np.stack([segment_distance(p, *(np.asarray(x, float) for x in self.joints[n][1:])) / reach(n) for n in names])
        w = np.exp(-2.2 * (d ** 2 - (d ** 2).min(0)))
        w[w < np.sort(w, axis=0)[-4:][0]] = 0          # four bones per point is what engines take
        w[w < 0.01] = 0
        w /= w.sum(0)
        return dict(zip(names, w, strict=True))

    def skin(self, ob: bpy.types.Object, parts: list[Part], starts) -> None:
        for part, start in zip(parts, starts, strict=False):
            for bone, w in self.weights(part).items():
                group = ob.vertex_groups.get(bone) or ob.vertex_groups.new(name=bone)
                for value in np.unique(np.round(w, 3)):
                    if value > 0:
                        group.add((np.nonzero(np.round(w, 3) == value)[0] + start).tolist(), float(value), "REPLACE")
        ob.parent = self.object
        ob.modifiers.new("Armature", "ARMATURE").object = self.object

    def animate(self) -> None:
        """Every motion as an action on its own track; the exporter makes a clip of each."""
        ob, bones = self.object, self.object.data.bones
        poser = motions.Poser(self.joints, self.chains)
        rest = {n: np.array(bones[n].matrix_local.to_3x3()) for n in self.joints}
        data = ob.animation_data_create()
        for name in motions.NAMES:
            frames = poser.play(name)
            action = data.action = bpy.data.actions.new(name)
            bag = curves_of(action, ob)
            turns = {n: [] for n in rest}
            for local, _ in frames:
                for n, r in rest.items():
                    q = Matrix((r.T @ local[n] @ r).tolist()).to_quaternion()
                    if turns[n] and q.dot(turns[n][-1]) < 0:
                        q.negate()
                    turns[n].append(q)
            curves = [(f'pose.bones["{n}"].rotation_quaternion', i, [q[i] for q in qs]) for n, qs in turns.items() for i in range(4)]
            moves = np.array([rest["Hips"].T @ move for _, move in frames])
            curves += [('pose.bones["Hips"].location', i, moves[:, i]) for i in range(3)]
            for path, i, values in curves:
                curve = bag.new(path, index=i)
                curve.keyframe_points.add(len(values))
                curve.keyframe_points.foreach_set("co", np.stack([np.arange(len(values)), values], 1).astype(np.float32).ravel())
                curve.keyframe_points.foreach_set("interpolation", np.ones(len(values), np.int32))
            track = data.nla_tracks.new()
            track.name = name
            strip = track.strips.new(name, 0, action)
            strip.action_slot = action.slots[0]
            track.mute = True
            data.action = None
        ob["photo2character"] = json.dumps({"motions": motions.notes()})
