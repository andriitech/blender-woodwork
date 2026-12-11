"""Woodwork in Blender, for scripts and for the panels: every function of the add-on.

    import woodwork.bl.api as ww
    ww.settings(joints="confirmat", plinth_height=100)
    a = ww.cabinet(name="Base 1", width=800, doors=2)
    b = ww.cabinet(name="Base 2", width=600, drawers=3, place="right", of=a, match=True)
    ww.worktop([a, b], front_overhang=25)
    ww.cutlist("/path/to/folder")

Lengths are millimetres; positions (`at`) too. Objects are in metres.
"""
import json
import math
import os

import bpy
from mathutils import Matrix, Vector

from ..core import schema, materials, cabinet as core_cabinet, worktop as core_worktop, base as core_base
from ..core import cutlist as core_cutlist, drawing as core_drawing
from ..core.model import WoodworkError
from . import build

MM = build.MM
KINDS = ("cabinet", "worktop", "base")
_busy = set()


# ------------------------------------------------------------------ settings

def settings_dict(scene=None):
    scene = scene or bpy.context.scene
    raw = scene.get("ww_settings")
    data = json.loads(raw) if raw else {}
    return schema.check(schema.SETTINGS, data, "Woodwork settings")


def settings(scene=None, **changes):
    """Change the design-wide Woodwork settings; returns them all."""
    scene = scene or bpy.context.scene
    cur = settings_dict(scene)
    cur.update(schema.check(schema.SETTINGS, {**cur, **changes}, "Woodwork settings"))
    scene["ww_settings"] = json.dumps(cur)
    _sync_settings_ui(scene, cur)
    materials.load(json.loads(cur["materials"]) if cur["materials"] else [])
    return cur


def register_material(name, scene=None, **kw):
    """A material of the design (kept in its settings): `register_material("Sage MDF", base="MDF", color="#7C8670")`."""
    m = materials.register(name, **kw)
    s = settings_dict(scene)
    lst = json.loads(s["materials"]) if s["materials"] else []
    lst = [e for e in lst if e["name"] != name] + [m.as_dict()]
    settings(scene, materials=json.dumps(lst))
    mat = bpy.data.materials.get(build.PREFIX + name)
    if mat is not None:   # made again with the new colour
        bpy.data.materials.remove(mat)
    return m


def _sync_settings_ui(scene, values):
    pg = getattr(scene, "woodwork_settings", None)
    if pg is None:
        return
    _busy.add("settings")
    try:
        for k, v in values.items():
            if hasattr(pg, k) and getattr(pg, k) != v:
                setattr(pg, k, v)
    finally:
        _busy.discard("settings")


def sync_all(scene=None):
    """Fill the panels from what the file stores: the settings (and their materials) and every
    cabinet's fields. Run after a file loads, since a design made by a script without the add-on
    registered has no panel values yet."""
    scene = scene or bpy.context.scene
    cur = settings_dict(scene)
    materials.load(json.loads(cur["materials"]) if cur["materials"] else [])
    _sync_settings_ui(scene, cur)
    for r in all_roots(scene=scene):
        _sync_cabinet_ui(r)


# ------------------------------------------------------------------ roots and specs

def root_of(ob):
    """The cabinet, worktop or base an object belongs to (itself if it is one)."""
    while ob is not None:
        if ob.get("ww_kind") in KINDS:
            return ob
        ob = ob.parent
    return None


def spec_of(root):
    return json.loads(root["ww_spec"])


def all_roots(kind="cabinet", scene=None):
    scene = scene or bpy.context.scene
    return [o for o in scene.objects if o.get("ww_kind") == kind]


def find(name, scene=None):
    scene = scene or bpy.context.scene
    for o in scene.objects:
        if o.get("ww_kind") and o.get("ww_name") == name:
            return o
    raise KeyError(f"no Woodwork object named '{name}'")


def free_name(name, scene=None):
    taken = {o.get("ww_name") for o in (scene or bpy.context.scene).objects if o.get("ww_kind")}
    if name not in taken:
        return name
    base = name.rstrip("0123456789").rstrip()
    i = 2
    while f"{base} {i}" in taken:
        i += 1
    return f"{base} {i}"


def model_of(root):
    """The core Model of a cabinet (in its own frame, mm)."""
    spec = spec_of(root)
    return core_cabinet.build(spec, spec.get("settings") or settings_dict())


def _new_root(name, kind, collection):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = "PLAIN_AXES"
    e.empty_display_size = 0.08
    collection.objects.link(e)
    e["ww_kind"] = kind
    e["ww_name"] = name
    return e


def _collection(collection):
    if collection is not None:
        return collection
    return bpy.context.collection or bpy.context.scene.collection


def rebuild(root):
    """Make a cabinet (worktop, base) again from its spec, keeping where it stands and which
    doors stand open."""
    kind = root["ww_kind"]
    spec = spec_of(root)
    opened = {}
    for o in build.descendants(root):
        if o.get("ww_mover"):
            opened[json.loads(o["ww_mover"])["id"]] = build.open_fraction(o)
    coll = root.users_collection[0] if root.users_collection else _collection(None)
    if kind == "cabinet":
        s = spec.get("settings") or settings_dict()
        model = core_cabinet.build(spec, s)
        drill = s.get("drill_holes", True)
    elif kind == "worktop":
        model = core_worktop.build({k: v for k, v in spec.items() if k not in ("cabinets", "overrides")},
                                   _placed(spec["cabinets"]), {"overrides": spec.get("overrides")})
        drill = True
    else:
        s = settings_dict()
        model = core_base.build({k: v for k, v in spec.items() if k != "cabinets"}, _placed(spec["cabinets"]), s)
        drill = True
    build.clear(root)
    build.build_objects(model, root, coll, drill)
    for o in build.descendants(root):
        if o.get("ww_mover"):
            i = json.loads(o["ww_mover"])["id"]
            if opened.get(i):
                build.set_open(o, opened[i])
    root["ww_size"] = list(model.size)
    _sync_cabinet_ui(root)
    return model


def _sync_cabinet_ui(root):
    pg = getattr(root, "woodwork", None)
    if pg is None or root["ww_kind"] != "cabinet":
        return
    spec = spec_of(root)
    own, _ = core_cabinet.split_spec(spec)
    vals = schema.check(schema.CABINET, own, "Cabinet")
    _busy.add(root.name)
    try:
        for k, v in vals.items():
            if hasattr(pg, k) and getattr(pg, k) != v:
                setattr(pg, k, v)
    finally:
        _busy.discard(root.name)


# ------------------------------------------------------------------ cabinets

def cabinet(collection=None, place="origin", of=None, match=False, at=None, rz=None, panels=None, z=None, **fields):
    """Make a cabinet. `place`: 'origin', 'right' or 'left' of the cabinet `of`, 'above' it (a wall
    unit over a floor unit: give `at` z), or at `at` (mm) turned `rz` degrees. `match` takes
    height, depth, thickness and plinth from `of` and keeps them in step with its run. `z` (mm)
    stands it that high (a wall unit lower than its neighbour's top), kept when it is moved along."""
    coll = _collection(collection)
    s = settings_dict()
    fields = dict(fields)
    if "return" in fields:
        fields["return_"] = fields.pop("return")
    name = free_name(fields.get("name", "Cabinet"))
    fields["name"] = name
    other = _root(of) if of is not None else None
    if match and other is not None:
        o = spec_of(other)
        for k in ("height", "depth", "thickness", "plinth"):
            if k in o:
                fields[k] = o[k]
        if "wall_mount" in o and "wall_mount" not in fields:
            fields["wall_mount"] = o["wall_mount"]
        fields["run"] = o.get("run") or other["ww_name"]
        if not o.get("run"):
            o["run"] = other["ww_name"]
            other["ww_spec"] = json.dumps(o)
    if panels:
        fields["panels"] = list(panels)
    spec = _full(fields)
    spec["settings"] = s
    core_cabinet.build(spec, s)            # refuse a bad combination before anything is made
    root = _new_root(name, "cabinet", coll)
    root["ww_spec"] = json.dumps(spec)
    if place in ("right", "left") and other is not None:
        spec["anchor"] = {"to": other["ww_name"], "side": place}
        root["ww_spec"] = json.dumps(spec)
    rebuild(root)
    _place(root, place, other, at, rz)
    if z is not None:
        root.location.z = z * MM
    return root


def _full(fields):
    """A cabinet spec with every field filled in (defaults), plus its extra keys."""
    own, extra = core_cabinet.split_spec(fields)
    return {**schema.check(schema.CABINET, own, "Cabinet"), **extra}


def _root(x):
    if isinstance(x, str):
        return find(x)
    r = root_of(x)
    if r is None:
        raise WoodworkError(f"{x.name} is not part of a Woodwork cabinet")
    return r


def _segments(root):
    """World-space segments of a placed cabinet (mm)."""
    m = model_of(root)
    mw = root.matrix_world
    out = []
    for sg in m.segments:
        p0 = mw @ Vector((sg["p0"][0] * MM, sg["p0"][1] * MM, 0))
        p1 = mw @ Vector((sg["p1"][0] * MM, sg["p1"][1] * MM, 0))
        f = mw.to_3x3() @ Vector((sg["facing"][0], sg["facing"][1], 0))
        out.append(dict(p0=p0 / MM, p1=p1 / MM, facing=f.normalized(), depth=sg["depth"]))
    return out, m


def _free_segment(segs, end):
    """The segment whose `end` ('left': p0, 'right': p1) is not shared with another segment."""
    for i, sg in enumerate(segs):
        mine = sg["p0"] if end == "left" else sg["p1"]
        if not any(math.dist(mine, (o["p1"] if end == "left" else o["p0"])) < 1 for j, o in enumerate(segs) if j != i):
            return sg
    return segs[0]


def _panel_t(root, side):
    spec = spec_of(root)
    for p in spec.get("panels") or []:
        if p.get("side") == side and p.get("kind") in ("end", "filler"):
            if p.get("kind") == "filler":
                return p.get("filler_width", 50)
            return p.get("thickness") or spec.get("thickness") or (spec.get("settings") or {}).get("thickness", 18)
    return 0.0


def _place(root, place, other, at, rz, keep_z=False):
    spec = spec_of(root)
    if place in ("right", "left") and other is not None:
        segs, om = _segments(other)
        ends = [(s["p0"].to_2d().freeze(), s["p1"].to_2d().freeze()) for s in segs]
        pick = None
        for i, s in enumerate(segs):
            mine = s["p1"] if place == "right" else s["p0"]
            shared = any((mine.to_2d() - (e[0] if place == "right" else e[1])).length < 1
                         for j, e in enumerate(ends) if j != i)
            if not shared:
                pick = s
                break
        pick = pick or segs[0]
        f = pick["facing"]
        mine = _free_segment(model_of(root).segments, "left" if place == "right" else "right")
        fl = mine["facing"]
        ang = math.atan2(f.y, f.x) - math.atan2(fl[1], fl[0])
        gap = _panel_t(other, "R" if place == "right" else "L") + _panel_t(root, "L" if place == "right" else "R")
        a = Vector((-f.y, f.x, 0))
        if place == "right":
            anchor = pick["p1"] + a * gap
            local = Vector((*mine["p0"], 0))
        else:
            anchor = pick["p0"] - a * gap
            local = Vector((*mine["p1"], 0))
        rot = Matrix.Rotation(ang, 3, "Z")
        pos = anchor - rot @ local
        root.rotation_euler = (0, 0, ang)
        z = root.location.z if keep_z else other.matrix_world.translation.z
        root.location = Vector((pos.x * MM, pos.y * MM, z))
    elif place == "above" and other is not None:
        root.matrix_world = other.matrix_world.copy()
    if at is not None:
        root.location = Vector(at) * MM
    if rz is not None:
        root.rotation_euler = (0, 0, math.radians(rz))
    bpy.context.view_layer.update()


def edit(cab, **changes):
    """Change a cabinet's fields and make it again; its run and the cabinets held to it follow."""
    root = _root(cab)
    if root["ww_kind"] != "cabinet":
        raise WoodworkError(f"{root.name} is not a cabinet")
    spec = spec_of(root)
    if "return" in changes:
        changes["return_"] = changes.pop("return")
    new = _full({**spec, **changes})
    core_cabinet.build(new, new.get("settings") or settings_dict())
    root["ww_spec"] = json.dumps(new)
    rebuild(root)
    shared = {k: changes[k] for k in ("height", "depth", "thickness", "plinth") if k in changes}
    if shared and spec.get("run"):
        for r in all_roots():
            if r is not root and spec_of(r).get("run") == spec["run"]:
                rs = spec_of(r)
                rs.update(shared)
                r["ww_spec"] = json.dumps(rs)
                rebuild(r)
                _follow(r)
    _follow(root)
    return root


def _follow(root, seen=None):
    """Cabinets placed against `root` move with it (and those against them)."""
    seen = seen or {root.name}
    for r in all_roots():
        a = spec_of(r).get("anchor")
        if a and a.get("to") == root["ww_name"] and r.name not in seen:
            seen.add(r.name)
            _place(r, a["side"], root, None, None, keep_z=True)
            _follow(r, seen)


def delete(cab):
    root = _root(cab)
    build.clear(root)
    bpy.data.objects.remove(root)


def panel(cab, kind="end", side="R", **kw):
    """An end panel, a filler or a back cover on a cabinet (part of it, made again with it)."""
    root = _root(cab)
    spec = spec_of(root)
    p = schema.check(schema.PANEL, {"kind": kind, "side": side, **kw}, "Panel")
    if kind == "back":
        p["side"] = "B"
    panels = [q for q in spec.get("panels") or [] if not (q.get("side") == p["side"] and q.get("kind") == kind)]
    if any(q.get("side") == p["side"] for q in panels) and kind != "back":
        raise WoodworkError(f"{root['ww_name']}: one panel per side")
    panels.append(p)
    return edit(root, panels=panels)


def material_apply(cab_or_parts, material, scope="cabinet"):
    """Material for a whole cabinet ('cabinet'), its fronts ('fronts'), or the picked parts ('parts':
    pass the part objects)."""
    materials.get(material)
    if scope == "parts":
        by_root = {}
        for ob in cab_or_parts:
            r = root_of(ob)
            if r is None or r["ww_kind"] != "cabinet":
                continue
            by_root.setdefault(r, []).append(ob.name.replace(r["ww_name"] + " ", "", 1).split(".")[0])
        for r, names in by_root.items():
            spec = spec_of(r)
            pm = dict(spec.get("part_materials") or {})
            for n in names:
                pm[n] = material
            edit(r, part_materials=pm)
        return
    root = _root(cab_or_parts)
    if root["ww_kind"] != "cabinet":
        spec = spec_of(root)
        spec["material"] = material
        root["ww_spec"] = json.dumps(spec)
        rebuild(root)
        return
    if scope == "fronts":
        edit(root, front_material=material)
    else:
        edit(root, material=material, part_materials={})


def drawers(cab, heights):
    """Each drawer front's height from the top; 0 shares what is left."""
    root = _root(cab)
    spec = spec_of(root)
    return edit(root, drawers=len(heights), drawer_heights=",".join(f"{h:g}" for h in heights),
                **({"doors": 0} if not spec.get("doors") else {}))


def open_fronts(cab=None, fraction=1.0, which=None):
    """Open doors and drawers (of one cabinet, or all): `which` filters by id ('Door L', 'Drawer 2')."""
    roots = [_root(cab)] if cab is not None else all_roots()
    for r in roots:
        for o in build.descendants(r):
            if o.get("ww_mover"):
                i = json.loads(o["ww_mover"])["id"]
                if which is None or i in which:
                    build.set_open(o, fraction)


def apply_settings(cabs=None, **changes):
    """Make cabinets again with the current Woodwork settings (after `settings(**changes)`)."""
    if changes:
        settings(**changes)
    s = settings_dict()
    for r in ([_root(c) for c in cabs] if cabs else all_roots()):
        spec = spec_of(r)
        spec["settings"] = s
        r["ww_spec"] = json.dumps(spec)
        rebuild(r)
    for kind in ("worktop", "base"):
        for r in all_roots(kind):
            rebuild(r)


# ------------------------------------------------------------------ worktop, base, bolts

def _placed(names):
    out = []
    for n in names:
        r = find(n)
        m = model_of(r)
        mw = r.matrix_world
        out.append(dict(name=n, segments=m.segments, top_z=m.top_z + mw.translation.z / MM,
                        x=mw.translation.x / MM, y=mw.translation.y / MM, rz=mw.to_euler().z))
    return out


def worktop(cabs, collection=None, overrides=None, **fields):
    """A worktop over the cabinets (runs joined in corners, or one island top). `overrides`:
    {cabinet name: {"back": 300, "front": .., "left": .., "right": ..}} for that cabinet's run."""
    names = [_root(c)["ww_name"] for c in cabs]
    spec = schema.check(schema.WORKTOP, fields, "Worktop")
    spec["name"] = free_name(spec["name"])
    core_worktop.build(spec, _placed(names), {"overrides": overrides})
    root = _new_root(spec["name"], "worktop", _collection(collection))
    root["ww_spec"] = json.dumps({**spec, "cabinets": names, "overrides": overrides or {}})
    rebuild(root)
    return root


def worktop_edit(wt, **changes):
    root = _root(wt)
    spec = spec_of(root)
    spec.update(changes)
    root["ww_spec"] = json.dumps(spec)
    rebuild(root)
    return root


def base(cabs, collection=None, **fields):
    """One base frame under the cabinets, which lose their own plinth and stand on it."""
    names = [_root(c)["ww_name"] for c in cabs]
    spec = schema.check(schema.BASE, fields, "Base")
    spec["name"] = free_name(spec["name"])
    for n in names:
        r = find(n)
        if spec_of(r).get("plinth") != "base":
            edit(r, plinth="base")
    if settings_dict()["plinth_height"] != spec["height"]:
        settings(plinth_height=spec["height"])
    root = _new_root(spec["name"], "base", _collection(collection))
    root["ww_spec"] = json.dumps({**spec, "cabinets": names})
    rebuild(root)
    return root


def bolts(cabs, per_side=4):
    """Join box cabinets standing next to each other with connector bolts through the sides they share."""
    roots = [_root(c) for c in cabs]
    boxes = []
    for r in roots:
        spec = spec_of(r)
        if spec.get("shape", "box") != "box":
            continue
        m = model_of(r)
        boxes.append((r, spec, m))
    made = 0
    for i, (a, sa, ma) in enumerate(boxes):
        for b, sb, mb in boxes[i + 1:]:
            if abs(a.matrix_world.to_euler().z - b.matrix_world.to_euler().z) > 1e-3:
                continue
            inv = a.matrix_world.inverted()
            bl = inv @ b.matrix_world.translation / MM
            if abs(abs(bl.x) - (sa["width"] + sb["width"]) / 2) > 1 or abs(bl.y) > max(sa["depth"], sb["depth"]):
                continue
            side_a, side_b = ("R", "L") if bl.x > 0 else ("L", "R")
            T = sa.get("thickness") or settings_dict()["thickness"]
            P = settings_dict()["plinth_height"] if sa.get("plinth", "yes") != "no" else 0
            H = min(sa["height"], sb["height"])
            D = min(sa["depth"], sb["depth"])
            ys = [-D / 2 + 50, D / 2 - 60]
            zs = [P + T + 60, H - T - 60] if per_side >= 4 else [(P + H) / 2]
            pts_a = [(y, z) for y in ys for z in zs]
            pts_b = [(y - bl.y, z) for y, z in pts_a]
            for r, spec, side, pts, head in ((a, sa, side_a, pts_a, True), (b, sb, side_b, pts_b, False)):
                lst = [x for x in spec.get("bolts") or [] if x["side"] != side]
                lst.append({"side": side, "points": pts, "head": head})
                spec["bolts"] = lst
                r["ww_spec"] = json.dumps(spec)
                rebuild(r)
            made += len(pts_a)
    return made


# ------------------------------------------------------------------ outputs

def all_models(scene=None):
    out = []
    for kind in KINDS:
        for r in all_roots(kind, scene):
            if kind == "cabinet":
                out.append(model_of(r))
            else:
                spec = spec_of(r)
                if kind == "worktop":
                    out.append(core_worktop.build({k: v for k, v in spec.items() if k not in ("cabinets", "overrides")},
                                                  _placed(spec["cabinets"]), {"overrides": spec.get("overrides")}))
                else:
                    out.append(core_base.build({k: v for k, v in spec.items() if k != "cabinets"},
                                               _placed(spec["cabinets"]), settings_dict()))
    return out


def cutlist(folder=None, name="cutlist", title=None):
    """The cut list of every Woodwork part in the scene; with a folder, also its files:
    <name>.csv, <name>.html (printable, with the cutting diagrams), and a DXF per sheet."""
    cl = core_cutlist.CutList(all_models(), settings_dict())
    if folder:
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, f"{name}.csv"), "w", encoding="utf-8", newline="\n") as f:
            f.write(cl.csv())
        with open(os.path.join(folder, f"{name}.html"), "w", encoding="utf-8") as f:
            f.write(cl.html(title or "Cut list"))
        dxf_dir = os.path.join(folder, "dxf")
        os.makedirs(dxf_dir, exist_ok=True)
        for fn, text in cl.sheet_dxfs():
            with open(os.path.join(dxf_dir, fn.replace(" ", "_") + ".dxf"), "w", encoding="ascii", errors="replace") as f:
                f.write(text)
    return cl


def drawings(folder, cabs=None, project="Woodwork"):
    """An A3 SVG shop drawing per cabinet in `folder`, plus its drilling sheets (every drilled
    board face-on with its hole positions). Returns the file paths."""
    os.makedirs(folder, exist_ok=True)
    paths = []
    for r in ([_root(c) for c in cabs] if cabs else all_roots()):
        spec = spec_of(r)
        if spec.get("shape") == "gap":
            continue
        m = model_of(r)
        base = r["ww_name"].replace("/", "-")
        pages = core_drawing.drilling(m, project=project)
        sheets = [(f"{base}.svg", core_drawing.sheet(m, project=project, drilling=len(pages)))]
        for k, svg in enumerate(pages):
            sheets.append((f"{base} drilling{'' if len(pages) == 1 else f' {k + 1}'}.svg", svg))
        for fname, svg in sheets:
            path = os.path.join(folder, fname)
            with open(path, "w", encoding="utf-8") as f:
                f.write(svg)
            paths.append(path)
    return paths
