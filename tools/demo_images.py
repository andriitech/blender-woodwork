"""Renders the README images into docs/images from examples/kitchen.py. Needs rsvg-convert and
ImageMagick (`magick`) on the PATH.

    blender -b --factory-startup -P tools/demo_images.py

docs/images/sidebar.png is a screenshot of Blender's window: see tools/sidebar_screenshot.py.
"""
import math
import os
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT)
OUT = os.path.join(ROOT, "docs", "images")
WORK = tempfile.mkdtemp(prefix="woodwork-demo-")
os.makedirs(OUT, exist_ok=True)

import bpy  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from demo_scene import stage  # noqa: E402

sc, cam = stage(WORK)
from woodwork.bl import api as ww  # noqa: E402


def shot(name, loc, rot, lens, res=(1600, 1000)):
    cam.location = loc
    cam.rotation_euler = tuple(math.radians(a) for a in rot)
    cam.data.lens = lens
    sc.render.resolution_x, sc.render.resolution_y = res
    png = os.path.join(WORK, name.replace(".jpg", ".png"))
    sc.render.filepath = png
    bpy.ops.render.render(write_still=True)
    subprocess.run(["magick", png, "-quality", "86", os.path.join(OUT, name)], check=True)


# 1: the kitchen, a door, a drawer and a wall cabinet open
ww.open_fronts(ww.find("Drawers"), 0.55, which=["Drawer 1"])
ww.open_fronts(ww.find("Sink"), 0.6, which=["Door L"])
ww.open_fronts(ww.find("Wall 1"), 0.5)
ww.open_fronts(ww.find("Corner"), 0.35)
shot("kitchen.jpg", (-1.35, -3.7, 1.55), (80, 0, -24), 22)

# 2: one cabinet up close with its holes drilled: worktop and wall cabinets hidden
for r in ww.all_roots("worktop"):
    r.hide_render = True
    for o in r.children_recursive:
        o.hide_render = True
for n in ("Wall 1", "Wall 2", "Sink", "Dishwasher", "Corner", "Pantry"):
    r = ww.find(n)
    for o in [r, *r.children_recursive]:
        o.hide_render = True
ww.open_fronts(ww.find("Drawers"), 0.0)
ww.open_fronts(ww.find("Drawers"), 0.7, which=["Drawer 2"])
d = ww.find("Drawers")
shot("cabinet.jpg", (d.location.x + 0.95, -1.45, 1.55), (58, 0, 33), 38, (1400, 1000))


def raster(svg, png, width=2200):
    subprocess.run(["rsvg-convert", "-w", str(width), svg, "-o", png], check=True)


# 3-5: a shop drawing, a drilling sheet, a cutting diagram
raster(os.path.join(WORK, "drawings", "Sink.svg"), os.path.join(OUT, "drawing.png"))
raster(os.path.join(WORK, "drawings", "Drawers drilling 1.svg"), os.path.join(OUT, "drilling.png"))
cl = ww.cutlist(WORK, "cutlist")
title, svg = max(cl.sheet_svgs(), key=lambda ts: ts[1].count("<rect"))      # the busiest sheet
with open(os.path.join(WORK, "sheet1.svg"), "w") as f:
    f.write(svg)
raster(os.path.join(WORK, "sheet1.svg"), os.path.join(OUT, "cutting.png"), 1600)
print("images in", OUT, "from", WORK, "first sheet:", title)
