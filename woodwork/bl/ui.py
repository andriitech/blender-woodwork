"""The Woodwork tab in the 3D view's sidebar (N)."""
import bpy

from ..core import schema
from . import api

# fields shown only when they apply
CORNER_ONLY = {"return_", "corner", "corner_doors", "split"}
GAP_ONLY = {"appliance", "covered", "placeholder"}
BOX_ONLY = {"dividers", "doors", "first_hinge", "drawers", "drawer_height", "drawer_heights", "drawers_at",
            "top", "drawer_handles", "shelf_pins"}


def _shown(f, pg):
    k = f["key"]
    shape = pg.shape
    if shape == "gap":
        return k in GAP_ONLY or k in ("name", "shape", "width", "height", "depth")
    if k in GAP_ONLY:
        return False
    if k in CORNER_ONLY:
        return shape in ("L-shaped", "diagonal") and not (k == "split" and shape == "diagonal")
    if shape != "box" and k in BOX_ONLY and k not in ("shelf_pins",):
        return False
    if k in ("drawer_height", "drawers_at", "drawer_heights", "drawer_handles") and not pg.drawers:
        return False
    if k == "drawers_at" and not pg.doors:
        return False
    if k == "first_hinge" and pg.doors in (0, 2):
        return False
    return True


def _fields(layout, pg, fields, skip=()):
    col = layout.column(align=False)
    col.use_property_split = True
    col.use_property_decorate = False
    for f in fields:
        if f["key"] in skip or not _shown(f, pg):
            continue
        col.prop(pg, f["key"])


class _Panel(bpy.types.Panel):
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Woodwork"


def _active_root(context, kind=None):
    ob = context.active_object
    r = api.root_of(ob) if ob else None
    if r is not None and (kind is None or r["ww_kind"] == kind):
        return r
    return None


class WW_PT_main(_Panel):
    bl_label = "Woodwork"
    bl_idname = "WW_PT_main"

    def draw(self, context):
        ui = context.scene.woodwork_ui
        if ui.message:
            box = self.layout.box()
            box.alert = True
            for i, line in enumerate(_wrap(ui.message, 44)):
                box.label(text=line, icon="ERROR" if i == 0 else "BLANK1")
        r = _active_root(context)
        if r is not None:
            self.layout.label(text=f"Picked: {r['ww_name']} ({r['ww_kind']})", icon="OBJECT_DATA")
        else:
            self.layout.label(text="Pick a board to edit its cabinet", icon="INFO")


def _wrap(text, n):
    words, lines, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > n:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    return lines or [""]


class WW_PT_edit(_Panel):
    bl_label = "Picked cabinet"
    bl_parent_id = "WW_PT_main"

    @classmethod
    def poll(cls, context):
        return _active_root(context, "cabinet") is not None

    def draw(self, context):
        r = _active_root(context, "cabinet")
        ui = context.scene.woodwork_ui
        row = self.layout.row(align=True)
        row.prop(ui, "live_edit")
        row.operator("woodwork.rebuild", icon="FILE_REFRESH", text="")
        row.operator("woodwork.delete", icon="TRASH", text="")
        _fields(self.layout, r.woodwork, schema.CABINET, skip=("name",))


class WW_PT_new(_Panel):
    bl_label = "New cabinet"
    bl_parent_id = "WW_PT_main"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        ui = context.scene.woodwork_ui
        col = self.layout.column()
        col.prop(ui, "place")
        col.prop(ui, "match")
        col.operator("woodwork.cabinet", icon="ADD")
        _fields(self.layout, context.scene.woodwork_new, schema.CABINET)


class WW_PT_drawers(_Panel):
    bl_label = "Drawers"
    bl_parent_id = "WW_PT_main"

    @classmethod
    def poll(cls, context):
        ob = context.active_object
        r = _active_root(context, "cabinet")
        return r is not None and ob is not None and " Drawer " in ob.name

    def draw(self, context):
        ui = context.scene.woodwork_ui
        self.layout.prop(ui, "drawer_height")
        row = self.layout.row(align=True)
        for a, label in (("height", "Set"), ("above", "Above"), ("below", "Below"), ("remove", "Remove")):
            row.operator("woodwork.drawer", text=label).action = a


class WW_PT_panel(_Panel):
    bl_label = "Panel"
    bl_parent_id = "WW_PT_main"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        p = context.scene.woodwork_panel
        col = self.layout.column()
        col.use_property_split = True
        for f in schema.PANEL:
            if f["key"] == "filler_width" and p.kind != "filler":
                continue
            col.prop(p, f["key"])
        row = self.layout.row(align=True)
        row.operator("woodwork.panel", icon="ADD")
        row.operator("woodwork.panels_clear", icon="X")


class WW_PT_material(_Panel):
    bl_label = "Material and run"
    bl_parent_id = "WW_PT_main"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        ui = context.scene.woodwork_ui
        col = self.layout.column()
        col.prop(ui, "material")
        col.prop(ui, "material_scope")
        col.operator("woodwork.material", icon="MATERIAL")
        col.separator()
        col.operator("woodwork.match", icon="LINKED")
        col.operator("woodwork.bolts", icon="MOD_SCREW")


class WW_PT_worktop(_Panel):
    bl_label = "Worktop"
    bl_parent_id = "WW_PT_main"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        wt = context.scene.woodwork_worktop
        col = self.layout.column()
        col.use_property_split = True
        for f in schema.WORKTOP:
            col.prop(wt, f["key"])
        editing = _active_root(context, "worktop") is not None
        self.layout.operator("woodwork.worktop", text="Make picked worktop again" if editing else "Worktop over picked",
                             icon="MESH_PLANE")


class WW_PT_base(_Panel):
    bl_label = "Base"
    bl_parent_id = "WW_PT_main"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        b = context.scene.woodwork_base
        col = self.layout.column()
        col.use_property_split = True
        for f in schema.BASE:
            col.prop(b, f["key"])
        self.layout.operator("woodwork.base", icon="MOD_LATTICE")


class WW_PT_open(_Panel):
    bl_label = "Doors and drawers"
    bl_parent_id = "WW_PT_main"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        ui = context.scene.woodwork_ui
        row = self.layout.row(align=True)
        row.prop(ui, "open_fraction")
        row.operator("woodwork.open", text="", icon="CHECKMARK")


class WW_PT_settings(_Panel):
    bl_label = "Woodwork settings"
    bl_parent_id = "WW_PT_main"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        self.layout.operator("woodwork.apply_settings", icon="FILE_REFRESH")


def _settings_panel(group):
    def draw(self, context):
        col = self.layout.column()
        col.use_property_split = True
        col.use_property_decorate = False
        s = context.scene.woodwork_settings
        for f in schema.SETTINGS:
            if f.get("group") == group:
                col.prop(s, f["key"])
    return type(f"WW_PT_settings_{group.replace(' ', '_').lower()}", (_Panel,),
                {"bl_label": group, "bl_parent_id": "WW_PT_settings", "bl_options": {"DEFAULT_CLOSED"}, "draw": draw})


class WW_PT_output(_Panel):
    bl_label = "Cut list and drawings"
    bl_parent_id = "WW_PT_main"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        ui = context.scene.woodwork_ui
        col = self.layout.column()
        col.prop(ui, "folder")
        col.prop(ui, "cutlist_name")
        row = col.row(align=True)
        row.operator("woodwork.cutlist", icon="TEXT")
        row.operator("woodwork.drawings", icon="DOCUMENTS")


CLASSES = (WW_PT_main, WW_PT_edit, WW_PT_new, WW_PT_drawers, WW_PT_panel, WW_PT_material, WW_PT_worktop, WW_PT_base,
           WW_PT_open, WW_PT_settings, *[_settings_panel(g) for g in schema.GROUPS], WW_PT_output)
