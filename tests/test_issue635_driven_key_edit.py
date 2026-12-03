"""#635: the keys of a driven-key curve the Graph Editor draws are edited like other keys: picked (click rules,
marquee rules), moved by the key tools (Maya auto tangents stay automatic, the driven value follows), given other
tangents and infinity, framed by F / A, deleted (the last key gone = the channel is no longer driven and keeps its
value; a summed channel's input stops adding)."""

import math
import types
from importlib import import_module

import bpy

import kit

sdk = import_module(kit.MODULE + ".operators.driven_key")
gd = import_module(kit.MODULE + ".ui.graph_driven")
gdk = import_module(kit.MODULE + ".operators.graph_driven_keys")
graph_move = import_module(kit.MODULE + ".operators.graph_move")
graph_keys = import_module(kit.MODULE + ".operators.graph_keys")
graph_key_edits = import_module(kit.MODULE + ".operators.graph_key_edits")
graph_frame = import_module(kit.MODULE + ".operators.graph_frame")
chrome = import_module(kit.MODULE + ".ui.editor_chrome")
prefs = import_module(kit.MODULE + ".preferences")


def _clear():
    st = bpy.context.window_manager.allset_sdk
    st.open = False
    st.driven.clear()
    st.driver.object = None
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    for coll in (bpy.data.meshes, bpy.data.actions, bpy.data.textures):
        for d in list(coll):
            coll.remove(d)
    chrome._picked["ids"], chrome._picked["sig"] = set(), None
    chrome._pinned.clear()


def _space():
    return types.SimpleNamespace(type='GRAPH_EDITOR', mode='FCURVES', use_normalization=False,
                                 dopesheet=types.SimpleNamespace(show_only_selected=True, show_hidden=True,
                                                                 filter_text="", filter_collection=None))


def _ctx():
    sp = _space()
    return types.SimpleNamespace(scene=bpy.context.scene, space_data=sp, area=None, region=None,
                                 view_layer=bpy.context.view_layer, preferences=bpy.context.preferences,
                                 editable_fcurves=[], visible_fcurves=[], selected_editable_fcurves=[])


def _sdk_key(drv, dattr, dv, tgt, attr, v):
    sdk.set_raw_value(drv, dattr, dv)
    sdk.set_raw_value(tgt, attr, v)
    sdk.set_key(tgt, attr, drv, dattr)
    sdk.set_raw_value(drv, dattr, 0.0)


def _rig(keys=((0, 0.0), (10, 40.0))):
    """pCube1 Rotate Y driven by ctrl.curl (driver value, degrees), pCube1 selected."""
    _clear()
    prefs.get().maya_panel_menus = True
    drv = bpy.data.objects.new("ctrl", None)
    bpy.context.scene.collection.objects.link(drv)
    drv["curl"] = 0.0
    cube = bpy.data.objects.new("pCube1", bpy.data.meshes.new("pCube1"))
    bpy.context.scene.collection.objects.link(cube)
    for dv, v in keys:
        _sdk_key(drv, "cp:curl", dv, cube, "ry", math.radians(v))
    for ob in bpy.context.scene.objects:
        ob.select_set(ob == cube)
    bpy.context.view_layer.objects.active = cube
    return drv, cube


def _curve(cube):
    return sdk.sdk_fcurve(cube, "ry")


def _driven_at(drv, cube, x):
    drv["curl"] = float(x)
    drv.update_tag()
    cube.update_tag()
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    return math.degrees(cube.evaluated_get(dg).rotation_euler[1])


def _select(fc, *indices):
    for i, kp in enumerate(fc.keyframe_points):
        kp.select_control_point = i in indices


def test_editable_and_selection_model():
    _drv, cube = _rig()
    ctx = _ctx()
    fc = _curve(cube)
    assert [c for c, _ch in gd.editable(ctx)] == [fc]
    _select(fc)
    assert not gd.has_selection(ctx) and gd.selected_keys(ctx) == []
    _select(fc, 1)
    assert gd.has_selection(ctx)
    assert gd.key_state(ctx) == {(fc.as_pointer(), 1)}
    assert [(c, [kp.co.x for kp in pts]) for c, _ch, pts in gd.selected_keys(ctx)] == [(fc, [10.0])]
    assert gd.deselect_all(ctx) and not gd.has_selection(ctx)
    assert gdk.set_state(ctx, {(fc.as_pointer(), 0)}) == 1 and gd.key_state(ctx) == {(fc.as_pointer(), 0)}
    fc.lock = True                          # a locked curve's keys can't be edited
    assert gd.editable(ctx) == []
    fc.lock = False
    prefs.get().maya_panel_menus = False    # no Maya editor chrome: Blender's own Graph Editor
    try:
        assert gd.editable(ctx) == []
    finally:
        prefs.get().maya_panel_menus = True


def test_box_rule():
    a, b, c = (1, 0), (1, 1), (2, 0)
    assert gdk.box_rule('SET', {a}, {b, c}) == {b, c}
    assert gdk.box_rule('ADD', {a}, {b}) == {a, b}
    assert gdk.box_rule('SUB', {a, b}, {b}) == {a}
    assert gdk.box_rule('XOR', {a, b}, {b, c}) == {a, c}


def test_move_keeps_auto_and_drives():
    drv, cube = _rig(((0, 0.0), (10, 40.0), (20, 10.0)))
    ctx = _ctx()
    fc = _curve(cube)
    assert gdk.auto_indices(fc) == {0, 1, 2}
    _select(fc, 1)
    keys = graph_move.KeySet(ctx)
    assert keys, "the selected driven key is in the key set"
    keys.apply(2.0, 5.0, False)             # display units: driver value, degrees
    keys.finish()
    k1 = fc.keyframe_points[1].co
    assert abs(k1.x - 12.0) < 1e-6 and abs(math.degrees(k1.y) - 45.0) < 1e-4, tuple(k1)
    assert gdk.auto_indices(fc) == {0, 1, 2}, "Maya auto tangents stay automatic after a move"
    assert abs(_driven_at(drv, cube, 12.0) - 45.0) < 1e-3
    keys = graph_move.KeySet(ctx)
    keys.apply(-30.0, 0.0, False)           # crosses the first key: the curve stays sorted after the move
    keys.restore()
    keys.finish()
    assert abs(fc.keyframe_points[1].co.x - 12.0) < 1e-6
    keys = graph_move.KeySet(ctx)
    keys.apply(0.4, 0.0, True)              # time snap: lands on a whole driver value
    keys.finish()
    assert abs(fc.keyframe_points[1].co.x - 12.0) < 1e-6
    keys = graph_move.KeySet(ctx)
    keys.apply(0.6, 0.0, True)
    keys.finish()
    assert abs(fc.keyframe_points[1].co.x - 13.0) < 1e-6


def test_scale_and_mixed_with_time_keys():
    _drv, cube = _rig()
    ctx = _ctx()
    fc = _curve(cube)
    cube.keyframe_insert("location", index=0, frame=1)
    act_fc = import_module(kit.MODULE + ".compat").id_fcurve_collection(cube).find("location", index=0)
    act_fc.keyframe_points[0].select_control_point = True
    ctx.editable_fcurves = [act_fc]
    _select(fc, 0, 1)
    keys = graph_move.KeySet(ctx)
    assert len(keys.curves) == 2, "Blender's selected keys and the driven keys move together"
    keys.apply_scale((0.0, 0.0), 2.0, 1.0, False)
    keys.finish()
    assert abs(fc.keyframe_points[1].co.x - 20.0) < 1e-6
    assert abs(act_fc.keyframe_points[0].co.x - 2.0) < 1e-6


def test_tangents_and_infinity():
    drv, cube = _rig()
    ctx = _ctx()
    fc = _curve(cube)
    _select(fc, 1)
    assert graph_keys.tangent_selected(ctx, "LINEAR") == 1
    assert fc.keyframe_points[0].interpolation == 'BEZIER'      # an in tangent: the segment keeps the key before's
    assert fc.keyframe_points[1].handle_left_type == 'VECTOR'
    assert graph_keys.target_curves(ctx) == [fc], "a driven curve with selected keys is a selected curve"
    graph_keys.set_infinity(fc, "POST", "LINEAR")
    fc.update()
    graph_keys.time_keys._maya_auto(fc)
    assert fc.extrapolation == 'LINEAR'
    assert dict(cube.get("allset_infinity", {})) == {"rotation_euler|1": "CL"}, "one side Linear, kept on the owner"
    kp = fc.keyframe_points[1]
    kp.handle_right_type = 'FREE'          # an out tangent going up: Linear infinity follows it
    kp.handle_right = (kp.co.x + 3.0, kp.co.y + math.radians(6))
    fc.update()
    after = _driven_at(drv, cube, 20.0)
    before = _driven_at(drv, cube, -10.0)
    assert after > 40.5, f"Post Infinity Linear continues past the last key ({after})"
    assert abs(before - 0.0) < 1e-3, f"Pre Infinity stays Constant ({before})"
    _select(fc)
    assert graph_keys.target_curves(ctx) == [fc], "no selection: every shown curve"
    graph_keys.set_infinity(fc, "POST", "CYCLE")
    assert any(m.type == 'CYCLES' and m.mode_after == 'REPEAT' for m in fc.modifiers)


def test_frame_includes_driven_curve():
    _drv, cube = _rig()
    ctx = _ctx()
    fc = _curve(cube)
    data = graph_frame.curve_data(ctx)
    assert len(data) == 1
    keys, sel = data[0]
    assert [round(k[0], 4) for k in keys] == [0.0, 10.0] and abs(keys[1][1] - 40.0) < 1e-4, keys
    _select(fc, 1)
    rect = graph_frame.target_rect(ctx, 'SELECTED')
    assert rect is not None and rect[0] < 10.0 < rect[1] and rect[2] < 40.0 < rect[3], rect


def test_key_edit_helpers_see_driven_keys():
    _drv, cube = _rig()
    ctx = _ctx()
    fc = _curve(cube)
    ctx.space_data.type = 'GRAPH_EDITOR'
    _select(fc, 1)
    assert [c for c, _p in graph_keys.selected_keys(ctx)] == [fc]
    assert [c for c, _p in graph_key_edits.selected_keys(ctx)] == [fc]
    fc.keyframe_points[1].co.y = math.radians(40.3)
    assert graph_key_edits.snap_selected(ctx, "Values", value_multiple=1.0) == 1
    assert abs(math.degrees(fc.keyframe_points[1].co.y) - 40.0) < 1e-4


def test_delete_keys_then_last_key():
    drv, cube = _rig(((0, 0.0), (10, 40.0), (20, 10.0)))
    ctx = _ctx()
    fc = _curve(cube)
    _select(fc, 2)
    assert gdk.delete_selected(ctx) == 1
    fc = _curve(cube)
    assert [kp.co.x for kp in fc.keyframe_points] == [0.0, 10.0]
    assert gdk.auto_indices(fc) == {0, 1}, "the keys left keep Maya auto tangents"
    _driven_at(drv, cube, 10.0)
    _select(fc, 0, 1)
    assert gdk.delete_selected(ctx) == 2
    assert _curve(cube) is None, "a driven-key curve without keys is gone, like Maya"
    assert not (cube.animation_data and len(cube.animation_data.drivers))
    assert abs(math.degrees(cube.rotation_euler[1]) - 40.0) < 1e-3, "the channel keeps its value"
    assert abs(_driven_at(drv, cube, 2.0) - 40.0) < 1e-3, "and is no longer driven"


def test_delete_summed_input():
    drv, cube = _rig()
    drv["spread"] = 0.0
    _sdk_key(drv, "cp:spread", 0, cube, "ry", 0.0)
    _sdk_key(drv, "cp:spread", 10, cube, "ry", math.radians(-30))
    blend = _curve(cube)
    assert sdk.is_blend(blend)
    ctx = _ctx()
    got = gd.editable(ctx)
    assert len(got) == 2
    assert not gd.has_selection(ctx), "new driven keys aren't selected, like Maya"
    spread = next(c for c, _ch in got if abs(c.keyframe_points[1].co.y - math.radians(-30)) < 1e-4)
    _select(spread, 0, 1)
    assert gdk.delete_selected(ctx) == 2
    drv["spread"] = 10.0
    assert abs(_driven_at(drv, cube, 10.0) - 40.0) < 1e-3, "the deleted input adds nothing; the other one still drives"


def test_normalized_view_and_other_modes():
    _drv, cube = _rig()
    ctx = _ctx()
    fc = _curve(cube)
    ctx.space_data.use_normalization = True
    off, k = gd.mapping(ctx, fc, fc)
    assert abs((fc.keyframe_points[1].co.y + off) * k - 1.0) < 1e-6, "View > Normalize: the keys span -1..1"
    _select(fc, 1)
    y0 = fc.keyframe_points[1].co.y
    keys = graph_move.KeySet(ctx)
    keys.apply(0.0, -0.5, False)            # half a normalized unit down = a quarter of the curve's range
    keys.finish()
    assert abs(fc.keyframe_points[1].co.y - (y0 - 0.5 / k)) < 1e-6
    ctx.space_data.use_normalization = False
    ctx.space_data.mode = 'DRIVERS'         # Blender's own Drivers editor edits them itself
    assert gd.editable(ctx) == [] and not graph_move.KeySet(ctx)
