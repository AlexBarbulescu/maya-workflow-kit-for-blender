"""#611: over the UV Editor X / V / J snap UVs only while held (grid / UV points / step), like Maya; they no longer
toggle the 3D View's snapping. GUI: tests/gui/gui_issue611_uv_snap_holds.py (held state and a snapped drag)."""

from importlib import import_module

import bpy

import kit

hold = import_module(kit.MODULE + ".operators.hold")


def _items(key):
    return [k for k in kit.maya_kc().keymaps["UV Editor"].keymap_items
            if k.type == key and not (k.shift or k.ctrl or k.alt or k.oskey)]


def test_uv_editor_x_v_j_are_hold_keys():
    for key, name in (("X", "uv_grid"), ("V", "uv_point"), ("J", "uv_step")):
        items = _items(key)
        assert items and items[0].idname == "allset.hold" and items[0].properties.name == name, \
            (key, [(k.idname, getattr(k.properties, "name", None)) for k in items])
    assert not [k for k in _items("X") if k.idname == "wm.context_toggle"]


def test_uv_hold_snaps_uvs_and_restores():
    ts = bpy.context.scene.tool_settings
    ts.use_snap = False
    ts.snap_elements = {'INCREMENT'}
    ts.use_snap_uv = False
    ts.snap_uv_element = {'INCREMENT'}
    ts.use_snap_translate, ts.use_snap_rotate, ts.use_snap_scale = True, False, False
    before = (ts.use_snap_uv, set(ts.snap_uv_element), ts.use_snap, set(ts.snap_elements))
    for name, element in (("uv_grid", 'GRID'), ("uv_point", 'VERTEX'), ("uv_step", 'INCREMENT')):
        hold.begin(ts, name)
        assert ts.use_snap_uv and set(ts.snap_uv_element) == {element}, (name, ts.snap_uv_element)
        assert ts.use_snap_translate and ts.use_snap_rotate and ts.use_snap_scale
        assert not ts.use_snap and set(ts.snap_elements) == {'INCREMENT'}, "the 3D View's snapping is left alone"
        hold.end(ts, name)
        assert (ts.use_snap_uv, set(ts.snap_uv_element), ts.use_snap, set(ts.snap_elements)) == before, name
        assert (ts.use_snap_translate, ts.use_snap_rotate, ts.use_snap_scale) == (True, False, False)
    # X and V held together: both elements, one restore when the last is released
    hold.begin(ts, "uv_grid")
    hold.begin(ts, "uv_point")
    assert set(ts.snap_uv_element) == {'GRID', 'VERTEX'}
    hold.end(ts, "uv_grid")
    assert set(ts.snap_uv_element) == {'VERTEX'} and ts.use_snap_uv
    hold.end(ts, "uv_point")
    assert (ts.use_snap_uv, set(ts.snap_uv_element)) == (False, {'INCREMENT'})
