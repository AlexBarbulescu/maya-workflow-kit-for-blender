"""#687: the Maya layout's 3D views start with Two Sided Lighting off, like Maya: faces whose normals point away
from the camera are marked (Blender's Face Orientation overlay), and the Lighting menu shows the item unticked."""

import os
from importlib import import_module

import bpy

import kit

app_template = import_module(kit.MODULE + ".app_template")
state = import_module(kit.MODULE + ".ui.panel_state")


def _views():
    return [sp for sc in bpy.data.screens for a in sc.areas for sp in a.spaces if sp.type == 'VIEW_3D'
            and sp.overlay.show_overlays]


def test_template_views_mark_back_faces():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(app_template.SOURCE_DIR, "startup.blend"))
    try:
        views = _views()
        assert views
        off = [sp for sp in views if not sp.overlay.show_face_orientation]
        assert not off, f"{len(off)} of {len(views)} Maya layout views start with Two Sided Lighting on"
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
