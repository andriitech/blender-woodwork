"""A small L kitchen made with the Woodwork script API: base run, corner, wall cabinets, worktop,
cut list and drawings.

    blender -b --factory-startup -P examples/kitchen.py -- out/kitchen
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402

from woodwork.bl import api as ww  # noqa: E402

out = os.path.abspath(sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "out/kitchen")
bpy.ops.wm.read_factory_settings(use_empty=True)

ww.register_material("Painted MDF", base="MDF", color="#3F5A6B", price_sheet=68.0)
ww.settings(front_style="shaker", front_material="Painted MDF", joints="confirmat", handle_finish="black")

# Base run along the back wall (fronts face -Y), turning right into a second run
sink = ww.cabinet(name="Sink", width=800, doors=2, shelves=0)
drawers = ww.cabinet(name="Drawers", width=600, drawers=3, doors=0, place="right", of=sink, match=True)
corner = ww.cabinet(name="Corner", shape="L-shaped", width=900, return_=900, corner="right",
                    place="right", of=drawers, match=True)
pantry = ww.cabinet(name="Pantry", width=600, doors=1, shelves=2, place="right", of=corner, match=True)
dw = ww.cabinet(name="Dishwasher", shape="gap", appliance="dishwasher", width=600, place="left", of=sink, match=True)
ww.panel(pantry, kind="end", side="R")

# Wall cabinets over the sink and the drawers, on French cleats
wall = dict(height=720, depth=320, plinth="no", wall_mount="cleat")
w1 = ww.cabinet(name="Wall 1", width=800, doors=2, shelves=2, at=(0, 120, 1450), **wall)
ww.cabinet(name="Wall 2", width=600, doors=1, shelves=2, place="right", of=w1, **wall)

ww.worktop([dw, sink, drawers, corner, pantry], material="Oak", cutout_over="Sink",
           cutout_length=560, cutout_width=420, cutout_radius=15)

os.makedirs(out, exist_ok=True)
cl = ww.cutlist(out, title="Example kitchen: cut list")
ww.drawings(os.path.join(out, "drawings"), project="Example kitchen")
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "kitchen.blend"))
print(f"{cl.boards} boards on {sum(s['sheets'] for s in cl.sheets)} sheets; estimate {cl.s['currency']} {cl.total} -> {out}")
