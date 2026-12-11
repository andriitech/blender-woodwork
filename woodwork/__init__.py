"""Woodwork for Blender: parametric cabinets, joinery, worktops, shop drawings and a cut list.

The geometry lives in `woodwork.core` (plain Python, millimetres); `woodwork.bl` makes
it into Blender objects. Scripts use `woodwork.bl.api`.
"""
bl_info = {
    "name": "Woodwork",
    "author": "Woodwork for Blender contributors",
    "version": (0, 1, 0),
    "blender": (4, 2, 0),
    "location": "View3D > Sidebar > Woodwork",
    "description": "Parametric cabinets, joinery, worktops, shop drawings and cut lists",
    "category": "Object",
}

try:
    import bpy  # noqa: F401
except ImportError:          # the core is usable without Blender
    bpy = None


def _add_menu(self, context):
    self.layout.operator("woodwork.cabinet", text="Woodwork cabinet", icon="MOD_BUILD")


def _sync_scenes():
    from .bl import api
    for sc in bpy.data.scenes:
        try:
            api.sync_all(sc)
        except Exception as e:           # a damaged spec must not stop the file from loading
            print("Woodwork: could not read the design of scene", sc.name, "-", e)


if bpy is not None:
    @bpy.app.handlers.persistent
    def _on_load(_dummy):
        _sync_scenes()


def register():
    from .bl import props, ops, ui
    props.register()
    for c in ops.CLASSES + ui.CLASSES:
        bpy.utils.register_class(c)
    bpy.types.VIEW3D_MT_add.append(_add_menu)
    bpy.app.handlers.load_post.append(_on_load)
    bpy.app.timers.register(lambda: _sync_scenes() and None, first_interval=0.1)   # enabled in an open file


def unregister():
    from .bl import props, ops, ui
    if _on_load in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_on_load)
    bpy.types.VIEW3D_MT_add.remove(_add_menu)
    for c in reversed(ops.CLASSES + ui.CLASSES):
        bpy.utils.unregister_class(c)
    props.unregister()
