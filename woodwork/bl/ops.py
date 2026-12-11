"""Operators: each function of the add-on as a button (and in F3 search, under Woodwork)."""
import json
import os

import bpy

from ..core import schema
from ..core.model import WoodworkError
from . import api, build


def _picked_roots(context, kind="cabinet"):
    seen = []
    for ob in context.selected_objects or []:
        r = api.root_of(ob)
        if r is not None and r["ww_kind"] == kind and r not in seen:
            seen.append(r)
    act = api.root_of(context.active_object) if context.active_object else None
    if act is not None and act["ww_kind"] == kind and act in seen:
        seen.remove(act)
        seen.insert(0, act)
    return seen


def _vals(pg, fields):
    return {f["key"]: getattr(pg, f["key"]) for f in fields}


class _Op(bpy.types.Operator):
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        try:
            msg = self.run(context)
        except (WoodworkError, ValueError, KeyError) as e:
            self.report({"ERROR"}, str(e))
            context.scene.woodwork_ui.message = str(e)
            return {"CANCELLED"}
        context.scene.woodwork_ui.message = ""
        if msg:
            self.report({"INFO"}, msg)
        return {"FINISHED"}


class WW_OT_cabinet(_Op):
    """Make a cabinet with the New cabinet fields, next to the picked one or at the 3D cursor"""
    bl_idname = "woodwork.cabinet"
    bl_label = "Add cabinet"

    def run(self, context):
        ui = context.scene.woodwork_ui
        fields = _vals(context.scene.woodwork_new, schema.CABINET)
        picked = _picked_roots(context)
        other = picked[0] if picked else None
        place = ui.place
        if place == "auto":
            place = "right" if other else "cursor"
        if place in ("right", "left") and other is None:
            raise WoodworkError("Pick a part of the cabinet to place it against")
        at = tuple(v * 1000 for v in context.scene.cursor.location) if place == "cursor" else None
        root = api.cabinet(place=place if place != "cursor" else "origin", of=other, match=ui.match and other is not None,
                           at=at, **fields)
        _select(context, root)
        return f"Made {root['ww_name']}"


class WW_OT_rebuild(_Op):
    """Make the picked cabinets (worktops, bases) again from their fields"""
    bl_idname = "woodwork.rebuild"
    bl_label = "Make again"

    def run(self, context):
        n = 0
        for kind in api.KINDS:
            for r in _picked_roots(context, kind):
                api.rebuild(r)
                n += 1
        return f"Made {n} again"


class WW_OT_delete(_Op):
    """Delete the picked cabinets with all their parts"""
    bl_idname = "woodwork.delete"
    bl_label = "Delete cabinet"

    def run(self, context):
        for kind in api.KINDS:
            for r in _picked_roots(context, kind):
                api.delete(r)


class WW_OT_drawer(_Op):
    """Change the picked drawer: its front's height, a drawer above or below it, or remove it"""
    bl_idname = "woodwork.drawer"
    bl_label = "Drawer"
    action: bpy.props.EnumProperty(items=[("height", "Set height", ""), ("above", "Add above", ""),
                                          ("below", "Add below", ""), ("remove", "Remove", "")])

    def run(self, context):
        ob = context.active_object
        root = api.root_of(ob)
        if root is None:
            raise WoodworkError("Pick a part of a drawer")
        name = ob.name.replace(root["ww_name"] + " ", "", 1)
        if not name.startswith("Drawer "):
            pivot = ob.parent
            info = json.loads(pivot["ww_mover"]) if pivot and pivot.get("ww_mover") else {}
            name = info.get("id", "")
        if not name.startswith("Drawer "):
            raise WoodworkError("Pick a part of a drawer")
        i = int(name.split()[1]) - 1
        spec = api.spec_of(root)
        n = spec.get("drawers", 0)
        hs = [float(x) for x in (spec.get("drawer_heights") or "").split(",") if x.strip()] or \
             ([spec.get("drawer_height", 0)] + [0.0] * (n - 1) if n else [])
        h = context.scene.woodwork_ui.drawer_height
        if self.action == "height":
            hs[i] = h
        elif self.action == "above":
            hs.insert(i, h)
        elif self.action == "below":
            hs.insert(i + 1, h)
        else:
            hs.pop(i)
        if hs and all(hs):
            hs[-1] = 0.0          # one front takes what is left
        api.drawers(root, hs)


class WW_OT_panel(_Op):
    """Add an end panel, a filler or a back cover to the picked cabinet"""
    bl_idname = "woodwork.panel"
    bl_label = "Add panel"

    def run(self, context):
        picked = _picked_roots(context)
        if not picked:
            raise WoodworkError("Pick a part of a cabinet")
        p = context.scene.woodwork_panel
        api.panel(picked[0], **_vals(p, schema.PANEL))


class WW_OT_panels_clear(_Op):
    """Take the panels off the picked cabinet"""
    bl_idname = "woodwork.panels_clear"
    bl_label = "Remove panels"

    def run(self, context):
        for r in _picked_roots(context):
            api.edit(r, panels=[])


class WW_OT_material(_Op):
    """Give the picked cabinets, their fronts, or just the picked boards a material"""
    bl_idname = "woodwork.material"
    bl_label = "Apply material"

    def run(self, context):
        ui = context.scene.woodwork_ui
        if ui.material_scope == "parts":
            api.material_apply(list(context.selected_objects), ui.material, "parts")
        else:
            for kind in api.KINDS:
                for r in _picked_roots(context, kind):
                    api.material_apply(r, ui.material, ui.material_scope)


class WW_OT_match(_Op):
    """Put the picked cabinets on the active one's height, depth, thickness and plinth, as one run"""
    bl_idname = "woodwork.match"
    bl_label = "Match picked"

    def run(self, context):
        picked = _picked_roots(context)
        if len(picked) < 2:
            raise WoodworkError("Pick two cabinets or more; the active one gives the sizes")
        first = picked[0]
        s = api.spec_of(first)
        run = s.get("run") or first["ww_name"]
        if not s.get("run"):
            s["run"] = run
            first["ww_spec"] = json.dumps(s)
        for r in picked[1:]:
            rs = api.spec_of(r)
            rs["run"] = run
            r["ww_spec"] = json.dumps(rs)
            api.edit(r, **{k: s[k] for k in ("height", "depth", "thickness", "plinth") if k in s})


class WW_OT_worktop(_Op):
    """Lay a worktop over the picked cabinets, or make the picked worktop again with these fields"""
    bl_idname = "woodwork.worktop"
    bl_label = "Worktop"

    def run(self, context):
        vals = _vals(context.scene.woodwork_worktop, schema.WORKTOP)
        wts = _picked_roots(context, "worktop")
        if wts:
            vals.pop("name")
            api.worktop_edit(wts[0], **vals)
            return
        cabs = _picked_roots(context)
        if not cabs:
            raise WoodworkError("Pick a part of each cabinet the worktop goes over")
        _select(context, api.worktop(cabs, **vals))


class WW_OT_base(_Op):
    """One base frame under the picked cabinets"""
    bl_idname = "woodwork.base"
    bl_label = "Base"

    def run(self, context):
        cabs = _picked_roots(context)
        if not cabs:
            raise WoodworkError("Pick a part of each cabinet that stands on the base")
        _select(context, api.base(cabs, **_vals(context.scene.woodwork_base, schema.BASE)))


class WW_OT_bolts(_Op):
    """Drill connector bolts where the picked cabinets touch side to side"""
    bl_idname = "woodwork.bolts"
    bl_label = "Connector bolts"

    def run(self, context):
        n = api.bolts(_picked_roots(context))
        return f"{n} bolts"


class WW_OT_open(_Op):
    """Open or close the doors and drawers of the picked cabinets (all, with none picked)"""
    bl_idname = "woodwork.open"
    bl_label = "Open fronts"

    def run(self, context):
        f = context.scene.woodwork_ui.open_fraction
        picked = _picked_roots(context)
        for r in picked or [None]:
            api.open_fronts(r, f)


class WW_OT_apply_settings(_Op):
    """Make the picked cabinets (all, with none picked) again with the Woodwork settings"""
    bl_idname = "woodwork.apply_settings"
    bl_label = "Apply settings"

    def run(self, context):
        picked = _picked_roots(context)
        api.apply_settings(picked or None)


class WW_OT_cutlist(_Op):
    """Write the cut list (CSV, printable HTML with cutting diagrams, DXF per sheet) to the folder"""
    bl_idname = "woodwork.cutlist"
    bl_label = "Cut list"

    def run(self, context):
        ui = context.scene.woodwork_ui
        folder = bpy.path.abspath(ui.folder)
        cl = api.cutlist(folder, ui.cutlist_name)
        sheets = ", ".join(f"{s['sheets']} x {s['material']} {s['thickness']:g}" for s in cl.sheets)
        return f"{cl.boards} boards, {sheets}; written to {folder}"


class WW_OT_drawings(_Op):
    """An A3 shop drawing (SVG) of the picked cabinets (all, with none picked) in the folder"""
    bl_idname = "woodwork.drawings"
    bl_label = "Drawings"

    def run(self, context):
        folder = os.path.join(bpy.path.abspath(context.scene.woodwork_ui.folder), "drawings")
        paths = api.drawings(folder, _picked_roots(context) or None)
        return f"{len(paths)} drawings in {folder}"


def _select(context, root):
    for o in context.selected_objects:
        o.select_set(False)
    root.select_set(True)
    context.view_layer.objects.active = root


CLASSES = (WW_OT_cabinet, WW_OT_rebuild, WW_OT_delete, WW_OT_drawer, WW_OT_panel, WW_OT_panels_clear, WW_OT_material,
           WW_OT_match, WW_OT_worktop, WW_OT_base, WW_OT_bolts, WW_OT_open, WW_OT_apply_settings, WW_OT_cutlist,
           WW_OT_drawings)
