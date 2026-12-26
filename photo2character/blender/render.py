"""Pictures of the character in a small studio."""

from __future__ import annotations

from pathlib import Path

import bpy
from mathutils import Vector

VIEWS = {  # camera, target, height of the picture in metres
    "front": ((0.0, -4, 0.75), (0, 0, 0.560), 1.25), "side": ((-2.6, -3.0, 0.8), (0, 0, 0.560), 1.25),
    "back": ((1.2, 4, 0.9), (0, 0, 0.560), 1.25), "face": ((-0.7, -4, 0.85), (0, 0, 0.825), 0.60),
}


def graphics_card() -> str:
    """Use the card when there is one."""
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.get_devices()
        cards = [d for d in prefs.devices if d.type == kind]
        for d in prefs.devices:
            d.use = d.type == kind
        if cards:
            return "GPU"
    return "CPU"


def studio() -> None:
    scene = bpy.context.scene
    world = scene.world = bpy.data.worlds.new("studio")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (1.0, 0.97, 0.94, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.42
    for name, at, size, power in (("key", (-1.6, -2.4, 2.4), 1.2, 74), ("fill", (2.2, -2.0, 1.2), 1.8, 24),
                                  ("rim", (0.9, 2.0, 2.0), 1.0, 60)):
        light = bpy.data.lights.new(name, "AREA")
        light.size, light.energy = size, power
        ob = bpy.data.objects.new(name, light)
        ob.location = at
        ob.rotation_euler = (Vector((0, 0, 0.6)) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(ob)
    floor = bpy.data.meshes.new("floor")
    floor.from_pydata([(-9, -9, 0), (9, -9, 0), (9, 9, 0), (-9, 9, 0)], [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new("floor", floor)
    ob.is_shadow_catcher = True
    scene.collection.objects.link(ob)
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    scene.render.engine = "CYCLES"
    scene.cycles.device = graphics_card()
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "Standard"


def shoot(path: Path, view="front", size=(720, 900)) -> None:
    scene = bpy.context.scene
    if not scene.camera:
        studio()
    at, target, tall = VIEWS[view]
    camera = scene.camera
    camera.location = at
    aim = Vector(target) - Vector(at)
    camera.rotation_euler = aim.to_track_quat("-Z", "Y").to_euler()
    camera.data.sensor_fit = "VERTICAL"
    camera.data.sensor_height = 24
    camera.data.lens = 24 * aim.length / tall
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
