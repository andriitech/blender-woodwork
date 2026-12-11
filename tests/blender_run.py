"""Headless Blender test of the add-on: registration, the script API, editing, worktop, base,
operators, cut list and drawings.

    blender -b --factory-startup --python-exit-code 1 -P tests/blender_run.py
"""
import math
import os
import sys
import tempfile
import traceback

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)

import bpy  # noqa: E402

bpy.ops.wm.read_factory_settings(use_empty=True)
import woodwork  # noqa: E402

woodwork.register()
from woodwork.bl import api as ww  # noqa: E402
from woodwork.bl.build import descendants  # noqa: E402
from woodwork.core import WoodworkError  # noqa: E402

FAILED = []


def case(fn):
    try:
        fn()
        print("ok  ", fn.__name__)
    except Exception:
        FAILED.append(fn.__name__)
        print("FAIL", fn.__name__)
        traceback.print_exc()
    return fn


def near(a, b, tol=1e-4):
    assert abs(a - b) < tol, f"{a} != {b}"


def reset():
    """An empty scene; the add-on stays registered."""
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)
    sc = bpy.context.scene
    if "ww_settings" in sc:
        del sc["ww_settings"]


@case
def builds_and_places_in_a_run():
    reset()
    a = ww.cabinet(name="A", width=800, doors=2)
    b = ww.cabinet(name="B", width=600, drawers=3, doors=0, shelves=0, place="right", of=a, match=True)
    near(b.location.x - a.location.x, 0.7)
    assert any(o.name == "A Side L" for o in descendants(a))
    ww.edit(a, width=1000)                       # B follows its anchor
    near(b.location.x - a.location.x, 0.8)
    ww.edit(b, height=900)                       # the run shares its height
    assert ww.spec_of(a)["height"] == 900


@case
def corner_turns_the_run():
    reset()
    a = ww.cabinet(name="A", width=600)
    c = ww.cabinet(name="C", shape="L-shaped", width=900, return_=900, corner="right", place="right", of=a, match=True)
    d = ww.cabinet(name="D", width=600, place="right", of=c, match=True)
    near(math.degrees(d.matrix_world.to_euler().z) % 360, 270, 0.01)


@case
def refuses_bad_values_and_keeps_the_cabinet():
    reset()
    a = ww.cabinet(name="A", width=600)
    try:
        ww.edit(a, width=-10)
    except WoodworkError:
        pass
    else:
        raise AssertionError("a negative width was accepted")
    assert ww.spec_of(a)["width"] == 600


@case
def worktop_base_and_open_fronts():
    reset()
    a = ww.cabinet(name="A", width=1200, doors=2, plinth="base")
    b = ww.cabinet(name="B", width=600, drawers=2, doors=0, plinth="base", place="right", of=a, match=True)
    w = ww.worktop([a, b], cutout_over="A", cutout_length=500, cutout_width=400)
    tops = [o for o in descendants(w) if o.type == "MESH"]
    assert tops and all(o.dimensions.z > 0.02 for o in tops)
    ww.base([a, b])
    ww.open_fronts(a, 1.0)
    ww.open_fronts(b, 0.5)


@case
def operators_and_ui_props():
    reset()
    bpy.context.scene.woodwork_new.width = 500
    assert bpy.ops.woodwork.cabinet() == {"FINISHED"}
    root = ww.all_roots()[0]
    bpy.context.view_layer.objects.active = root
    root.select_set(True)
    root.woodwork.doors = 2                      # live edit through the panel properties
    assert ww.spec_of(root)["doors"] == 2


@case
def panel_syncs_and_edits_one_field():
    reset()
    root = ww.cabinet(name="D", width=600, drawers=3, doors=0, shelves=0)
    pg = root.woodwork
    ww._busy.add(root.name)                      # as if built by a script without the add-on
    pg.drawers, pg.doors, pg.shelves = 0, 1, 1
    ww._busy.discard(root.name)
    pg.width = 700                               # editing one field changes only that field
    spec = ww.spec_of(root)
    assert spec["width"] == 700 and spec["drawers"] == 3 and spec["doors"] == 0, spec
    ww._busy.add(root.name)
    pg.drawers = 0
    ww._busy.discard(root.name)
    ww.sync_all()                                # what the load handler runs
    assert pg.drawers == 3 and pg.doors == 0 and pg.width == 700


@case
def cutlist_and_drawings():
    reset()
    a = ww.cabinet(name="A", width=800, doors=2)
    ww.cabinet(name="B", width=600, drawers=3, doors=0, place="right", of=a, match=True)
    out = tempfile.mkdtemp(prefix="woodwork-")
    cl = ww.cutlist(out)
    assert cl.boards > 20 and os.path.exists(os.path.join(out, "cutlist.csv"))
    paths = ww.drawings(os.path.join(out, "drawings"))
    main = [p for p in paths if "drilling" not in os.path.basename(p)]
    drill = [p for p in paths if "drilling" in os.path.basename(p)]
    assert len(main) == 2 and drill and all(os.path.getsize(p) > 1000 for p in paths)


woodwork.unregister()
print(f"{len(FAILED)} failed" if FAILED else "all passed")
sys.exit(1 if FAILED else 0)
