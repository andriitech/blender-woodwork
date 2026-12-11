"""The demo kitchen staged for rendering: examples/kitchen.py in a room with a floor, two walls,
a sun and a camera. Shared by demo_images.py and demo_video.py."""
import math
import os
import runpy
import sys

import bpy
import bmesh

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT)


def _slab(sc, name, x0, x1, y0, y1, z0, z1, rgb):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        v.co = ((x0 + x1) / 2 + v.co.x * (x1 - x0), (y0 + y1) / 2 + v.co.y * (y1 - y0), (z0 + z1) / 2 + v.co.z * (z1 - z0))
    bm.to_mesh(me)
    bm.free()
    m = bpy.data.materials.new(name)
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*rgb, 1)
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.8
    me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    return ob


def stage(work):
    """Build the example kitchen into `work` (its cut list, drawings and .blend) and light it.
    Returns the scene and its camera."""
    sys.argv = [sys.argv[0], "--", work]
    runpy.run_path(os.path.join(ROOT, "examples", "kitchen.py"), run_name="__main__")
    sc = bpy.context.scene
    _slab(sc, "Floor", -2.0, 3.2, -3.0, 0.6, -0.02, 0, (0.55, 0.47, 0.38))
    _slab(sc, "Back wall", -2.0, 3.2, 0.32, 0.42, 0, 2.6, (0.86, 0.85, 0.82))
    _slab(sc, "Right wall", 1.95, 2.05, -3.0, 0.42, 0, 2.6, (0.86, 0.85, 0.82))
    world = bpy.data.worlds.new("World")
    sc.world = world
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.92, 0.92, 0.94, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 3.2
    sun.data.angle = math.radians(8)
    sun.rotation_euler = (math.radians(48), math.radians(12), math.radians(-35))
    sc.collection.objects.link(sun)
    sc.view_settings.view_transform = "AgX"
    engines = {e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items}
    sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in engines else "BLENDER_EEVEE_NEXT"
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    return sc, cam
