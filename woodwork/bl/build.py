"""Turn core models into Blender objects, and back.

A cabinet (worktop, base) is an Empty, its root, carrying `ww_kind` and `ww_spec` (JSON): the
spec is what it is made from, so it can be made again after any change. Its boards are mesh
objects under it; each door and drawer hangs on an Empty at its pivot (`ww_mover`), limited by a
constraint to how far its hinge or slide goes, so rotating the hinge Empty opens the door.

Holes are cut with one Boolean per board, evaluated in one go and applied.
"""
import json
import math

import bpy
import bmesh
from mathutils import Matrix, Vector

from ..core import materials as wm
from ..core.model import Part

MM = 0.001
PREFIX = "WW "


# ------------------------------------------------------------------ materials

def _srgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]


def material(name, finish=None):
    """The Blender material for a board material or a hardware finish."""
    key = PREFIX + (finish.capitalize() if finish else name)
    m = bpy.data.materials.get(key)
    if m is not None:
        return m
    m = bpy.data.materials.new(key)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    if finish:
        col, rough, metal = wm.FINISHES.get(finish, wm.FINISHES["metal"])
        b.inputs["Base Color"].default_value = _srgb(col)
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metal
        if finish == "glass":
            b.inputs["Alpha"].default_value = 0.25
            m.surface_render_method = "BLENDED"
    else:
        M = wm.get(name)
        b.inputs["Base Color"].default_value = _srgb(M.color)
        b.inputs["Roughness"].default_value = M.roughness
        if M.transparent:
            b.inputs["Alpha"].default_value = 0.25
            m.surface_render_method = "BLENDED"
        if M.wood:
            _grain(m, M)
    m.diffuse_color = b.inputs["Base Color"].default_value
    m["ww_material"] = name if not finish else ""
    return m


def _grain(m, M):
    """A light procedural grain along the UV's U (the board's length)."""
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    uv = nt.nodes.new("ShaderNodeTexCoord")
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "Y"
    wave.inputs["Scale"].default_value = 18.0 if M.wood == "oak" else 30.0
    wave.inputs["Distortion"].default_value = 6.0
    wave.inputs["Detail"].default_value = 3.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    base = _srgb(M.color)
    dark = [c * 0.78 for c in base[:3]] + [1.0]
    ramp.color_ramp.elements[0].color = dark
    ramp.color_ramp.elements[1].color = base
    ramp.color_ramp.elements[0].position = 0.25
    nt.links.new(uv.outputs["UV"], wave.inputs["Vector"])
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])


# ------------------------------------------------------------------ meshes

def _unflat(axis, u, v, s):
    if axis == "x":
        return (s, u, v)
    if axis == "y":
        return (u, s, v)
    return (u, v, s)


def _part_bmesh(p):
    bm = bmesh.new()
    if p.poly:
        s0, s1 = p.span
        bot = [bm.verts.new(_unflat(p.axis, u, v, s0)) for u, v in p.poly]
        top = [bm.verts.new(_unflat(p.axis, u, v, s1)) for u, v in p.poly]
        n = len(p.poly)
        bm.faces.new(top)
        bm.faces.new(list(reversed(bot)))
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((bot[i], bot[j], top[j], top[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    else:
        bmesh.ops.create_cube(bm, size=1.0)
        lo, hi = Vector(p.lo), Vector(p.hi)
        for v in bm.verts:
            v.co = Vector(((lo.x + hi.x) / 2 + v.co.x * (hi.x - lo.x), (lo.y + hi.y) / 2 + v.co.y * (hi.y - lo.y),
                           (lo.z + hi.z) / 2 + v.co.z * (hi.z - lo.z)))
    return bm


def _cutter_bmesh(cuts):
    bm = bmesh.new()
    for c in cuts:
        a, b = Vector(c.a), Vector(c.b)
        if c.kind == "box":
            ret = bmesh.ops.create_cube(bm, size=1.0)
            for v in ret["verts"]:
                v.co = Vector(((a.x + b.x) / 2 + v.co.x * abs(b.x - a.x), (a.y + b.y) / 2 + v.co.y * abs(b.y - a.y),
                               (a.z + b.z) / 2 + v.co.z * abs(b.z - a.z)))
        else:
            d = b - a
            segs = 24 if c.d >= 20 else 12
            ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=c.d / 2,
                                        radius2=c.d / 2, depth=d.length)
            q = d.to_track_quat("Z", "Y")
            mid = (a + b) / 2
            for v in ret["verts"]:
                v.co = mid + q @ v.co
    return bm


def _overlapping(cuts):
    """True when two cuts may overlap (the fast solver wants separate cutter pieces)."""
    boxes = []
    for c in cuts:
        r = c.d / 2 if c.kind == "cyl" else 0
        lo = [min(c.a[i], c.b[i]) - r for i in range(3)]
        hi = [max(c.a[i], c.b[i]) + r for i in range(3)]
        boxes.append((lo, hi))
    boxes.sort(key=lambda b: b[0][0])
    for i, (lo, hi) in enumerate(boxes):
        for lo2, hi2 in boxes[i + 1:]:
            if lo2[0] > hi[0]:
                break
            if all(lo2[k] < hi[k] - 0.01 and lo[k] < hi2[k] - 0.01 for k in range(3)):
                return True
    return False


def _solver(mod, overlapping):
    items = {i.identifier for i in mod.bl_rna.properties["solver"].enum_items}
    if overlapping or "MANIFOLD" not in items:
        mod.solver = "EXACT"
        if hasattr(mod, "use_self"):
            mod.use_self = overlapping
    else:
        mod.solver = "MANIFOLD"


def _uvs(me, grain_axis):
    """Box-projected UVs in metres, U along the board's grain where the face allows it."""
    uv = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        n = poly.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        others = [i for i in range(3) if i != ax]
        if grain_axis in others and others[0] != grain_axis:
            others = [others[1], others[0]]
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = (co[others[0]], co[others[1]])


def _grain_axis(p):
    if not p.size:
        return 0
    d = p.dims()
    t = min(range(3), key=lambda i: d[i])
    rest = [i for i in range(3) if i != t]
    return min(rest, key=lambda i: abs(d[i] - p.size[0]))


def _part_matrix(p):
    """Part frame -> cabinet frame, in mm."""
    return Matrix.Translation(Vector(p.origin)) @ Matrix.Rotation(p.rz, 4, "Z")


def _one_material(me):
    """The cut faces come out on the cutter's empty slot: put every face on the part's material."""
    mat = next((m for m in me.materials if m is not None), None)
    me.materials.clear()
    if mat is not None:
        me.materials.append(mat)
    for poly in me.polygons:
        poly.material_index = 0


def build_objects(model, root, collection, drill=True):
    """Make the objects of `model` under `root` (an Empty). Returns {name: object}."""
    movers = {mv.id: mv for mv in model.movers}
    pivots = {}
    for mv in model.movers:
        pivots[mv.id] = _make_mover(model, mv, root, collection, pivots, movers)

    objs = {}
    pairs = []
    pending = []
    for p in model.parts:
        bm = _part_bmesh(p)
        me = bpy.data.meshes.new(p.name)
        bm.to_mesh(me)
        bm.free()
        mat = material(p.material) if p.board or p.material == "Glass" else material("", p.finish or "metal")
        me.materials.append(mat)
        ob = bpy.data.objects.new(p.name, me)
        collection.objects.link(ob)
        objs[p.name] = ob
        pairs.append((p, ob))
        if drill and p.cuts:
            cb = _cutter_bmesh(p.cuts)
            cme = bpy.data.meshes.new(p.name + " cutter")
            cb.to_mesh(cme)
            cb.free()
            cob = bpy.data.objects.new(p.name + " cutter", cme)
            collection.objects.link(cob)
            cob.hide_render = True
            mod = ob.modifiers.new("holes", "BOOLEAN")
            mod.operation = "DIFFERENCE"
            mod.object = cob
            _solver(mod, _overlapping(p.cuts))
            pending.append((ob, cob))
        ob["ww_part"] = json.dumps({"role": p.role, "board": p.board, "size": p.size, "material": p.material,
                                    "banding": p.banding, "grain": p.grain, "note": p.note, "group": p.group})
    # one depsgraph evaluation for every Boolean
    if pending:
        dg = bpy.context.evaluated_depsgraph_get()
        dg.update()
        for ob, cob in pending:
            ev = ob.evaluated_get(dg)
            new = bpy.data.meshes.new_from_object(ev)
            _one_material(new)
            old = ob.data
            ob.modifiers.clear()
            ob.data = new
            new.name = old.name
            bpy.data.meshes.remove(old)
            cm = cob.data
            bpy.data.objects.remove(cob)
            bpy.data.meshes.remove(cm)
    # into place: the part's frame into the cabinet's, then relative to its parent (root or pivot)
    for p, ob in pairs:
        mx = _part_matrix(p)
        piv = Vector(movers[p.group].pivot) if p.group in movers else Vector((0, 0, 0))
        me = ob.data
        me.transform(Matrix.Translation(-piv) @ mx)
        # origin at the part's centre
        cen = sum((v.co for v in me.vertices), Vector()) / max(1, len(me.vertices))
        me.transform(Matrix.Translation(-cen))
        me.transform(Matrix.Scale(MM, 4))
        _uvs(me, _grain_axis(p))
        for poly in me.polygons:
            poly.use_smooth = False
        ob.parent = pivots[p.group] if p.group in pivots else root
        ob.location = cen * MM
    return objs


def _make_mover(model, mv, root, collection, pivots, movers):
    e = bpy.data.objects.new(f"{model.name} {mv.id} {'hinge' if mv.kind == 'hinge' else 'slide'}", None)
    collection.objects.link(e)
    e.empty_display_type = "SINGLE_ARROW" if mv.kind == "slide" else "PLAIN_AXES"
    e.empty_display_size = 0.05
    if mv.parent and mv.parent in pivots:
        e.parent = pivots[mv.parent]
        par = Vector(movers[mv.parent].pivot)
    else:
        e.parent = root
        par = Vector((0, 0, 0))
    e.location = (Vector(mv.pivot) - par) * MM
    e["ww_mover"] = json.dumps({"id": mv.id, "kind": mv.kind, "limit": mv.limit, "sign": mv.sign,
                                "direction": list(mv.direction)})
    if mv.kind == "hinge":
        c = e.constraints.new("LIMIT_ROTATION")
        c.owner_space = "LOCAL"
        c.use_limit_x = c.use_limit_y = c.use_limit_z = True
        lo, hi = sorted((0.0, math.radians(mv.limit) * mv.sign))
        c.min_z, c.max_z = lo, hi
        e.lock_rotation = (True, True, False)
        e.lock_location = (True, True, True)
    else:
        c = e.constraints.new("LIMIT_LOCATION")
        c.owner_space = "LOCAL"
        d = Vector(mv.direction)
        base = e.location.copy()
        for i, axis in enumerate("xyz"):
            lo, hi = sorted((base[i], base[i] + d[i] * mv.limit * MM))
            setattr(c, f"use_min_{axis}", True)
            setattr(c, f"use_max_{axis}", True)
            setattr(c, f"min_{axis}", lo)
            setattr(c, f"max_{axis}", hi)
        e["ww_rest"] = list(base)
    return e


def set_open(e, fraction):
    """Open a door or drawer pivot to `fraction` (0 closed, 1 as far as it goes)."""
    info = json.loads(e["ww_mover"])
    fraction = max(0.0, min(1.0, fraction))
    if info["kind"] == "hinge":
        e.rotation_euler.z = math.radians(info["limit"]) * info["sign"] * fraction
    else:
        rest = Vector(e["ww_rest"])
        e.location = rest + Vector(info["direction"]) * info["limit"] * MM * fraction


def open_fraction(e):
    info = json.loads(e["ww_mover"])
    if info["kind"] == "hinge":
        lim = math.radians(info["limit"]) * info["sign"]
        return e.rotation_euler.z / lim if lim else 0.0
    rest = Vector(e["ww_rest"])
    return (e.location - rest).length / (info["limit"] * MM) if info["limit"] else 0.0


def descendants(ob):
    out = []
    stack = list(ob.children)
    while stack:
        o = stack.pop()
        out.append(o)
        stack.extend(o.children)
    return out


def clear(root):
    """Remove everything under a root (its boards, pivots, hardware)."""
    for o in descendants(root):
        data = o.data
        bpy.data.objects.remove(o)
        if data is not None and data.users == 0:
            bpy.data.meshes.remove(data)
