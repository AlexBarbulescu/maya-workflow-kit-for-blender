"""#630: a joint whose only animation is a Set Driven Key is listed in the Graph Editor as its own node with its
driven channel (like a keyed joint), not as the skeleton's bare node row; rotation limits on the joint change
nothing."""

import math
import types
from importlib import import_module

import bpy

import kit

chrome = import_module(kit.MODULE + ".ui.editor_chrome")
sdk = import_module(kit.MODULE + ".operators.driven_key")


def _clear():
    st = bpy.context.window_manager.allset_sdk
    st.open = False
    st.driven.clear()
    st.driver.object = None
    if bpy.context.active_object is not None and bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    for coll in (bpy.data.meshes, bpy.data.armatures, bpy.data.actions):
        for d in list(coll):
            coll.remove(d)
    chrome._expanded.clear()
    chrome._picked["ids"], chrome._picked["sig"] = set(), None
    chrome._pinned.clear()
    wm = bpy.context.window_manager
    for name, _label, _tip in chrome.FLAGS:
        setattr(wm, name, name in chrome.FLAGS_ON)       # default state


def _space(only_selected=True):
    return types.SimpleNamespace(type='GRAPH_EDITOR', mode='FCURVES',
                                 dopesheet=types.SimpleNamespace(show_only_selected=only_selected, show_hidden=True,
                                                                 filter_text="", filter_collection=None))


def _ctx(space):
    return types.SimpleNamespace(scene=bpy.context.scene, space_data=space, area=None,
                                 view_layer=bpy.context.view_layer)


def _set(node, key, value):
    sdk.set_raw_value(node, key, value)
    node.id_data.update_tag()
    bpy.context.view_layer.update()


def _sdk_key(drv, dattr, dv, tgt, attr, v):
    _set(drv, dattr, dv)
    sdk.set_raw_value(tgt, attr, v)
    sdk.set_key(tgt, attr, drv, dattr)
    _set(drv, dattr, 0.0)


def _rig():
    """skeleton1 (joint1 - joint3); joint2 Rotate Y driven by ctrl.curl (no time keys anywhere)."""
    _clear()
    drv = bpy.data.objects.new("ctrl", None)
    bpy.context.scene.collection.objects.link(drv)
    drv["curl"] = 0.0
    arm = bpy.data.objects.new("skeleton1", bpy.data.armatures.new("skeleton1"))
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    for i, name in enumerate(("joint1", "joint2", "joint3")):
        eb = arm.data.edit_bones.new(name)
        eb.head, eb.tail = (0, 0, i), (0, 0, i + 1)
    bpy.ops.object.mode_set(mode='OBJECT')
    pb = arm.pose.bones["joint2"]
    pb.rotation_mode = 'XYZ'
    _sdk_key(drv, "cp:curl", 0, pb, "ry", 0.0)
    _sdk_key(drv, "cp:curl", 10, pb, "ry", math.radians(40))
    assert not (arm.animation_data and arm.animation_data.action)       # driven only
    return drv, arm


def _select_joints(arm, *names):
    for ob in bpy.context.scene.objects:
        ob.select_set(ob == arm)
    bpy.context.view_layer.objects.active = arm
    for pb in arm.pose.bones:
        pb.select = pb.name in names


def _labels(rows):
    return [(k, n.name if k in ("OBJECT", "JOINT") else chrome.attr_label(fc)) for k, n, fc in rows
            if k in ("OBJECT", "JOINT", "ATTR")]


def test_selected_driven_joint_is_its_own_row():
    _drv, arm = _rig()
    _select_joints(arm, "joint2")
    sp = _space()
    rows = chrome.rows(_ctx(sp), sp)
    assert _labels(rows) == [("JOINT", "joint2"), ("ATTR", "Rotate Y")], _labels(rows)
    up = [r for r in rows if r[0] == "UP_SDK"]
    assert len(up) == 1 and up[0][2].data_path == 'pose.bones["joint2"].rotation_euler', up


def test_unselected_joints_are_not_listed():
    # Auto Load: only the selected joints are nodes of the list
    _drv, arm = _rig()
    _select_joints(arm, "joint1")
    sp = _space()
    assert _labels(chrome.rows(_ctx(sp), sp)) == [], _labels(chrome.rows(_ctx(sp), sp))


def test_all_animated_lists_the_driven_joint():
    # nothing loaded (Only Show Selected off): every animated node, the driven joint included
    _drv, arm = _rig()
    _select_joints(arm)
    sp = _space(only_selected=False)
    assert ("JOINT", "joint2") in _labels(chrome.rows(_ctx(sp), sp))
    assert ("OBJECT", "skeleton1") not in _labels(chrome.rows(_ctx(sp), sp))


def test_keyed_and_driven_joints_in_bone_order():
    _drv, arm = _rig()
    arm.pose.bones["joint1"].keyframe_insert("location", index=1, frame=1)
    arm.pose.bones["joint3"].keyframe_insert("rotation_euler", index=2, frame=1)
    _select_joints(arm, "joint1", "joint2", "joint3")
    sp = _space()
    assert _labels(chrome.rows(_ctx(sp), sp)) == [
        ("JOINT", "joint1"), ("ATTR", "Translate Y"), ("JOINT", "joint2"), ("ATTR", "Rotate Y"),
        ("JOINT", "joint3"), ("ATTR", "Rotate Z")], _labels(chrome.rows(_ctx(sp), sp))


def test_rotation_limits_change_nothing():
    _drv, arm = _rig()
    con = arm.pose.bones["joint2"].constraints.new('LIMIT_ROTATION')
    con.use_limit_y, con.min_y, con.max_y = True, math.radians(-45), math.radians(45)
    _select_joints(arm, "joint2")
    sp = _space()
    assert _labels(chrome.rows(_ctx(sp), sp)) == [("JOINT", "joint2"), ("ATTR", "Rotate Y")]


def test_driven_key_filter_keeps_the_joint():
    # Show > Attributes > Driven by Driven Key: the driven joint stays, a keyed-only one goes
    _drv, arm = _rig()
    arm.pose.bones["joint1"].keyframe_insert("location", index=1, frame=1)
    _select_joints(arm, "joint1", "joint2")
    bpy.context.window_manager.allset_attr_driven_key = True
    sp = _space()
    assert _labels(chrome.rows(_ctx(sp), sp)) == [("JOINT", "joint2"), ("ATTR", "Rotate Y")]


def test_selected_joint_without_curves_is_a_bare_joint_row():
    # Pose Mode selection of a joint without keys / driven keys: its own bare node row, not the skeleton's
    _drv, arm = _rig()
    _select_joints(arm, "joint1", "joint2")
    bpy.ops.object.mode_set(mode='POSE')
    try:
        sp = _space()
        assert _labels(chrome.rows(_ctx(sp), sp)) == [("JOINT", "joint1"), ("JOINT", "joint2"), ("ATTR", "Rotate Y")]
        arm.animation_data.drivers.remove(arm.animation_data.drivers[0])     # no animated joint at all
        assert _labels(chrome.rows(_ctx(sp), sp)) == [("JOINT", "joint1"), ("JOINT", "joint2")]
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')


def test_driven_key_curve_is_drawn():
    # Maya draws a listed driven channel's curve (driver value across, driven value up); once rows are picked, only
    # the picked rows' curves
    graph_driven = import_module(kit.MODULE + ".ui.graph_driven")
    _drv, arm = _rig()
    arm.pose.bones["joint1"].keyframe_insert("location", index=1, frame=1)
    _select_joints(arm, "joint1", "joint2")
    sp = _space()
    ctx = _ctx(sp)
    fc = sdk.sdk_fcurve(arm.pose.bones["joint2"], "ry")
    got = graph_driven.driven_curves(ctx, sp)
    assert [c for c, _ch in got] == [fc], got
    k1 = fc.keyframe_points[1].co
    assert abs(k1[0] - 10.0) < 1e-6 and abs(k1[1] - math.radians(40)) < 1e-5, tuple(k1)
    rows = chrome.rows(ctx, sp)
    chrome.pick_row(ctx, next(r for r in rows if r[0] == "JOINT" and r[1].name == "joint1"))
    assert graph_driven.driven_curves(ctx, sp) == []
    chrome.pick_row(ctx, next(r for r in rows if r[0] == "ATTR" and r[2] == fc))
    assert [c for c, _ch in graph_driven.driven_curves(ctx, sp)] == [fc]
    chrome.pick_row(ctx, next(r for r in rows if r[0] == "JOINT" and r[1].name == "joint2"))
    assert [c for c, _ch in graph_driven.driven_curves(ctx, sp)] == [fc]


def test_summed_driven_keys_draw_each_driver_curve():
    # two drivers on one channel (Maya blendWeighted): each driver's curve
    graph_driven = import_module(kit.MODULE + ".ui.graph_driven")
    drv, arm = _rig()
    drv["spread"] = 0.0
    pb = arm.pose.bones["joint2"]
    _sdk_key(drv, "cp:spread", 0, pb, "ry", 0.0)
    _sdk_key(drv, "cp:spread", 10, pb, "ry", math.radians(-30))
    blend = sdk.sdk_fcurve(pb, "ry")
    assert sdk.is_blend(blend)
    _select_joints(arm, "joint2")
    sp = _space()
    got = graph_driven.driven_curves(_ctx(sp), sp)
    assert len(got) == 2 and all(ch == blend for _c, ch in got) and all(len(c.keyframe_points) == 2 for c, _ch in got)
