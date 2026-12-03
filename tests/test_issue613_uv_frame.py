"""#613: A / F in the UV Editor frame the UVs it shows (object mode: the selected meshes' UVs; edit mode: A = all
shown UVs, F = the selected ones), like Maya, instead of the 0-1 image area. GUI: tests/gui/gui_issue613_uv_frame_keys.py
(the view really moves there)."""

from importlib import import_module

import bmesh
import bpy

import kit

uv_display = import_module(kit.MODULE + ".ui.uv_display")
editor_menu_map = import_module(kit.MODULE + ".ui.editor_menu_map")


def _item(key):
    km = kit.maya_kc().keymaps["Image"]
    return next(k for k in km.keymap_items if k.type == key and not (k.shift or k.ctrl or k.alt or k.oskey))


def test_a_and_f_run_the_kit_frame():
    a, f = _item("A"), _item("F")
    assert a.idname == "allset.uv_frame" and not a.properties.selected
    assert f.idname == "allset.uv_frame" and f.properties.selected
    # A gives no value: F's last value must not carry over to it
    prop = bpy.ops.allset.uv_frame.get_rna_type().properties["selected"]
    assert prop.is_skip_save
    m = editor_menu_map.MAP
    assert m["UV Editor/View/Frame All"] == "allset.uv_frame"
    assert m["UV Editor/View/Frame Selection"] == ("allset.uv_frame", {"selected": True})


def _grid(name, du, dv, x):
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=2, y_subdivisions=2, size=1.0, location=(x, 0, 0))
    ob = bpy.context.active_object
    ob.name = name
    for d in ob.data.uv_layers.active.data:
        d.uv = (d.uv.x + du, d.uv.y + dv)
    return ob


def _close(a, b):
    return all(abs(x - y) < 1e-5 for x, y in zip(a, b))


def test_bounds_of_the_shown_uvs():
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    a = _grid("far", 2.0, 1.0, 0)
    b = _grid("near", 0.0, 0.0, 3)
    bpy.ops.object.select_all(action='DESELECT')
    a.select_set(True)
    bpy.context.view_layer.objects.active = a
    # object mode: only the selected mesh's UVs
    assert _close(uv_display.shown_uv_bounds(bpy.context), (2.0, 1.0, 3.0, 2.0))
    b.select_set(True)
    assert _close(uv_display.shown_uv_bounds(bpy.context), (0.0, 0.0, 3.0, 2.0))
    b.select_set(False)
    a.hide_set(True)
    assert uv_display.shown_uv_bounds(bpy.context) is None
    a.hide_set(False)
    a.select_set(True)
    # edit mode, UV Sync on: all faces; selected_only = the selected UVs
    bpy.ops.object.mode_set(mode='EDIT')
    ts = bpy.context.scene.tool_settings
    ts.use_uv_select_sync = True
    bm = bmesh.from_edit_mesh(a.data)
    for el in (*bm.verts, *bm.edges, *bm.faces):
        el.select = False
    bm.faces.ensure_lookup_table()
    bm.faces[0].select_set(True)
    bmesh.update_edit_mesh(a.data)
    assert _close(uv_display.shown_uv_bounds(bpy.context), (2.0, 1.0, 3.0, 2.0))
    sel = uv_display.shown_uv_bounds(bpy.context, selected_only=True)
    assert sel is not None and sel[2] - sel[0] < 1.0 - 1e-6, sel
    # UV Sync off: the editor shows the selected faces only
    ts.use_uv_select_sync = False
    shown = uv_display.shown_uv_bounds(bpy.context)
    assert shown is not None and _close(shown, sel), (shown, sel)
    bpy.ops.object.mode_set(mode='OBJECT')
