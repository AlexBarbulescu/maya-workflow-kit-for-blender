"""Two Sided Lighting is lighting, which stays Blender's: the Maya layout's 3D views start with it on, so no Face
Orientation overlay paints the inside of an open mesh or a textured object (#716, #717). Lighting > Two Sided
Lighting off shows the overlay, and the menu item reads the overlay's state (#687)."""

import os
from importlib import import_module

import bpy

import kit

app_template = import_module(kit.MODULE + ".app_template")
state = import_module(kit.MODULE + ".ui.panel_state")


def _views():
    return [sp for sc in bpy.data.screens for a in sc.areas for sp in a.spaces if sp.type == 'VIEW_3D'
            and sp.overlay.show_overlays]


def test_template_views_start_two_sided_on():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(app_template.SOURCE_DIR, "startup.blend"))
    try:
        views = _views()
        assert views
        marked = [sp for sp in views if sp.overlay.show_face_orientation]
        assert not marked, f"{len(marked)} of {len(views)} Maya layout views start with the Face Orientation overlay"
        ctx = type("C", (), {"space_data": views[0], "scene": bpy.context.scene, "region_data": views[0].region_3d,
                             "active_object": None, "object": None})()
        assert state.state(ctx, "TWO_SIDED") is True
    finally:
        bpy.ops.wm.read_homefile()


def test_menu_item_reads_off_while_back_faces_are_marked():
    space = next(sp for sc in bpy.data.screens for a in sc.areas for sp in a.spaces if sp.type == 'VIEW_3D')
    old = space.overlay.show_face_orientation
    try:
        space.overlay.show_face_orientation = True
        ctx = type("C", (), {"space_data": space, "scene": bpy.context.scene, "region_data": space.region_3d,
                             "active_object": None, "object": None})()
        assert state.state(ctx, "TWO_SIDED") is False
        space.overlay.show_face_orientation = False
        assert state.state(ctx, "TWO_SIDED") is True
    finally:
        space.overlay.show_face_orientation = old
