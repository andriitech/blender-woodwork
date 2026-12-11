"""Takes docs/images/sidebar.png: Blender's 3D view with the Woodwork sidebar open on a picked
cabinet. It opens a Blender window for a few seconds. First build the example, then open it:

    blender -b --factory-startup -P examples/kitchen.py -- out/kitchen
    blender --factory-startup --enable-event-simulate out/kitchen/kitchen.blend -P tools/sidebar_screenshot.py
"""
import math
import os
import subprocess
import sys

import bpy
import mathutils

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT)
OUT = os.path.join(ROOT, "docs", "images", "sidebar.png")
S = {}


def setup():
    import woodwork
    woodwork.register()
    win = bpy.context.window_manager.windows[0]
    area = next(a for a in win.screen.areas if a.type == "VIEW_3D")
    sp = area.spaces[0]
    sp.show_region_ui = True
    sp.shading.type = "MATERIAL"
    ov = sp.overlay
    ov.show_extras = ov.show_relationship_lines = ov.show_floor = ov.show_cursor = False
    ov.show_axis_x = ov.show_axis_y = False
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    part = bpy.data.objects["Drawers Drawer 1 Front"]
    bpy.context.view_layer.objects.active = part
    part.select_set(True)
    r3 = sp.region_3d
    r3.view_perspective = "PERSP"
    r3.view_rotation = mathutils.Euler((math.radians(70), 0, math.radians(-25))).to_quaternion()
    r3.view_distance = 4.6
    r3.view_location = (0.55, 0.0, 0.85)
    S["win"], S["area"] = win, area


def _tab():
    area = S["area"]                     # the sidebar's Woodwork tab, fifth on the right edge
    return area.x + area.width - 24, area.y + area.height - 583


def move():
    S["win"].event_simulate(type="MOUSEMOVE", value="NOTHING", x=_tab()[0], y=_tab()[1])


def click():
    x, y = _tab()
    S["win"].event_simulate(type="LEFTMOUSE", value="PRESS", x=x, y=y)
    S["win"].event_simulate(type="LEFTMOUSE", value="RELEASE", x=x, y=y)


def away():
    S["win"].event_simulate(type="MOUSEMOVE", value="NOTHING", x=S["area"].x + 300, y=S["area"].y + 200)


def shot():
    with bpy.context.temp_override(window=S["win"], area=S["area"]):
        bpy.ops.screen.screenshot_area(filepath=OUT)
    subprocess.run(["magick", OUT, "-resize", "1600x", OUT], check=False)


def done():
    bpy.ops.wm.quit_blender()


for t, fn in ((1.0, setup), (1.8, move), (2.3, click), (2.8, away), (4.0, shot), (5.0, done)):
    bpy.app.timers.register(lambda fn=fn: fn() and None, first_interval=t)
