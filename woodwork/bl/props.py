"""Blender properties made from the field schema: the Woodwork settings on the scene, the new
cabinet's fields on the scene, and each cabinet's own fields on its root (editing them makes the
cabinet again)."""
import bpy
from bpy.props import (BoolProperty, EnumProperty, FloatProperty, IntProperty, PointerProperty, StringProperty)

from ..core import schema, materials

MATERIAL_KEYS = {"material", "front_material", "drawer_material"}


def _search_materials(self, context, edit_text):
    return [n for n in materials.CATALOG if edit_text.lower() in n.lower()]


def _prop(f, update=None):
    kw = {"name": f["label"], "description": f["desc"]}
    if update:
        kw["update"] = update
    k = f["kind"]
    if k == "enum":
        return EnumProperty(items=f["items"], default=f["default"], **kw)
    if k == "bool":
        return BoolProperty(default=f["default"], **kw)
    if k == "int":
        return IntProperty(default=f["default"], min=f.get("min", 0), max=f.get("max", 100), **kw)
    if k == "float":
        return FloatProperty(default=f["default"], min=f.get("min", 0.0), max=f.get("max", 1e5), precision=1, **kw)
    if f["key"] in MATERIAL_KEYS:
        kw["search"] = _search_materials
    return StringProperty(default=f["default"], **kw)


def _group(name, fields, update=None, per_key=None):
    """A PropertyGroup of the fields; `per_key(key)` makes each field its own update callback."""
    ann = {f["key"]: _prop(f, per_key(f["key"]) if per_key else update) for f in fields}
    return type(name, (bpy.types.PropertyGroup,), {"__annotations__": ann})


def _settings_changed(self, context):
    from . import api
    if "settings" in api._busy:
        return
    vals = {f["key"]: getattr(self, f["key"]) for f in schema.SETTINGS}
    import json
    context.scene["ww_settings"] = json.dumps(vals)


def _cabinet_changed(key):
    """Editing one field of a picked cabinet makes it again with that one change."""
    def update(self, context):
        from . import api
        root = self.id_data
        if root.name in api._busy or root.get("ww_kind") != "cabinet" or not context.scene.woodwork_ui.live_edit:
            return
        value = getattr(self, key)
        if api.spec_of(root).get(key) == value:
            return
        try:
            api.edit(root, **{key: value})
        except Exception as e:          # a combination that cannot be made: say so, keep the cabinet
            context.scene.woodwork_ui.message = str(e)
            api._sync_cabinet_ui(root)
        else:
            context.scene.woodwork_ui.message = ""
    return update


WoodworkSettings = _group("WoodworkSettings", schema.SETTINGS, _settings_changed)
WoodworkCabinet = _group("WoodworkCabinet", schema.CABINET, per_key=_cabinet_changed)
WoodworkNewCabinet = _group("WoodworkNewCabinet", schema.CABINET)
WoodworkPanel = _group("WoodworkPanel", schema.PANEL)
WoodworkWorktop = _group("WoodworkWorktop", schema.WORKTOP)
WoodworkBase = _group("WoodworkBase", schema.BASE)


class WoodworkUI(bpy.types.PropertyGroup):
    place: EnumProperty(name="Place", items=[
        ("auto", "Next to picked", "Right of the picked cabinet, or at the 3D cursor when none is picked"),
        ("right", "Right of picked", ""), ("left", "Left of picked", ""), ("cursor", "At the 3D cursor", "")],
        default="auto")
    match: BoolProperty(name="Match picked", description="Height, depth, thickness and plinth of the picked cabinet, "
                        "kept in step with its run", default=True)
    live_edit: BoolProperty(name="Edit live", description="A change to a field makes the cabinet again", default=True)
    open_fraction: FloatProperty(name="Open", min=0, max=1, default=0.0, subtype="FACTOR")
    material: StringProperty(name="Material", default="Oak", search=_search_materials)
    material_scope: EnumProperty(name="Apply to", items=[("cabinet", "Cabinet", "Every board"),
                                                         ("fronts", "Fronts", "Doors and drawer fronts"),
                                                         ("parts", "Picked parts", "Only the boards picked")])
    drawer_height: FloatProperty(name="Front height", min=80, max=1000, default=150)
    folder: StringProperty(name="Folder", subtype="DIR_PATH", default="//woodwork")
    cutlist_name: StringProperty(name="Name", default="cutlist")
    message: StringProperty(name="Message", default="")


CLASSES = (WoodworkSettings, WoodworkCabinet, WoodworkNewCabinet, WoodworkPanel, WoodworkWorktop, WoodworkBase, WoodworkUI)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.Scene.woodwork_settings = PointerProperty(type=WoodworkSettings)
    bpy.types.Scene.woodwork_new = PointerProperty(type=WoodworkNewCabinet)
    bpy.types.Scene.woodwork_panel = PointerProperty(type=WoodworkPanel)
    bpy.types.Scene.woodwork_worktop = PointerProperty(type=WoodworkWorktop)
    bpy.types.Scene.woodwork_base = PointerProperty(type=WoodworkBase)
    bpy.types.Scene.woodwork_ui = PointerProperty(type=WoodworkUI)
    bpy.types.Object.woodwork = PointerProperty(type=WoodworkCabinet)


def unregister():
    for attr in ("woodwork_settings", "woodwork_new", "woodwork_panel", "woodwork_worktop", "woodwork_base", "woodwork_ui"):
        delattr(bpy.types.Scene, attr)
    del bpy.types.Object.woodwork
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
