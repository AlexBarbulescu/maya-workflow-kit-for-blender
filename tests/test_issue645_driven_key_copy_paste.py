"""#645: Copy / Paste in the Graph Editor take the keys of driven-key curves, like Maya's Graph Editor paste: the first
copied key lands at the current time number on the driver axis (Time Range Clipboard: where it was copied), Merge
replaces only keys at the same place, values in display units (degrees), onto the driven curves with selected keys,
else the curves they came from."""

import math
from importlib import import_module

import bpy

import test_issue635_driven_key_edit as base

gdk = base.gdk
graph_key_edits = base.graph_key_edits


def _rig():
    drv, cube = base._rig(((0, 0.0), (10, 40.0), (20, 10.0)))
    drv["spread"] = 0.0
    base._sdk_key(drv, "cp:spread", 0, cube, "sx", 1.0)
    base._sdk_key(drv, "cp:spread", 4, cube, "sx", 2.0)
    return drv, cube


def _keys(fc, degrees=False):
    return [(round(kp.co.x, 4), round(math.degrees(kp.co.y) if degrees else kp.co.y, 4)) for kp in fc.keyframe_points]


def _curves(cube):
    sdk = base.sdk
    return sdk.sdk_fcurve(cube, "ry"), sdk.sdk_fcurve(cube, "sx")


def _copy_ry(ctx, ry, sx):
    base._select(sx)
    base._select(ry, 1, 2)
    assert graph_key_edits.copy_selected(ctx) == 2
    base._select(ry)


def test_paste_onto_another_driven_curve_at_the_current_time():
    _drv, cube = _rig()
    ctx = base._ctx()
    ry, sx = _curves(cube)
    _copy_ry(ctx, ry, sx)
    bpy.context.scene.frame_set(5)
    base._select(sx, 1)                     # the target: the driven curve with a selected key
    assert graph_key_edits.paste_editor(ctx) == 2
    assert _keys(sx) == [(0.0, 1.0), (4.0, 2.0), (5.0, 40.0), (15.0, 10.0)], _keys(sx)
    assert [kp.select_control_point for kp in sx.keyframe_points] == [False, False, True, True], "pasted keys selected"
    assert _keys(ry, True) == [(0.0, 0.0), (10.0, 40.0), (20.0, 10.0)], "the source stays"


def test_paste_back_onto_the_source_merges():
    _drv, cube = _rig()
    ctx = base._ctx()
    ry, sx = _curves(cube)
    _copy_ry(ctx, ry, sx)
    bpy.context.scene.frame_set(5)
    assert graph_key_edits.paste_editor(ctx) == 2      # nothing selected: the curve they came from
    assert _keys(ry, True) == [(0.0, 0.0), (5.0, 40.0), (10.0, 40.0), (15.0, 10.0), (20.0, 10.0)], _keys(ry, True)
    assert gdk.auto_indices(ry) == set(range(5)), "auto tangents stay automatic"


def test_clipboard_time_range_and_offsets():
    _drv, cube = _rig()
    ctx = base._ctx()
    ry, sx = _curves(cube)
    ry.keyframe_points[1].co.y = math.radians(30)
    _copy_ry(ctx, ry, sx)
    ry.keyframe_points[1].co.y = math.radians(40)
    assert graph_key_edits.paste_editor(ctx, time_range="Clipboard", value_offset=5.0) == 2
    assert _keys(ry, True) == [(0.0, 0.0), (10.0, 35.0), (20.0, 15.0)], _keys(ry, True)
    bpy.context.scene.frame_set(30)
    assert graph_key_edits.paste_editor(ctx, copies=2) == 4
    assert [k[0] for k in _keys(ry)] == [0.0, 10.0, 20.0, 30.0, 40.0, 41.0, 51.0], _keys(ry)


def test_copy_without_driven_keys_clears_the_driven_clipboard():
    _drv, cube = _rig()
    ctx = base._ctx()
    ry, sx = _curves(cube)
    _copy_ry(ctx, ry, sx)
    assert gdk.has_clip()
    assert gdk.copy_selected(ctx) == 0 and not gdk.has_clip()
