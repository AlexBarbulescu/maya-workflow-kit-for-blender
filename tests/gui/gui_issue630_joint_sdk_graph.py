"""#630 in a real UI: a skeleton whose joint2 Rotate Y has a Set Driven Key (no time keys) and a rotation limit;
joint2 picked in Pose Mode, the big view switched to the Graph Editor: the list shows joint2 with Rotate Y, not the
skeleton's node row, and its driven-key curve is drawn (driver value across, Rotate Y up, in the channel's green);
picking joint1 (not animated) shows joint1 as a bare node row."""

import math
import os
import sys
from importlib import import_module

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, run, screenshot, setup, step, view3d, win, load_maya_layout  # noqa: E402

SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
C = {}


def chrome():
    return import_module(MODULE + ".ui.editor_chrome")


def shot(name):
    path = os.path.join(SHOTS or os.path.join(os.environ.get("TEMP", "."), "gui630"), name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    screenshot(path)
    return path


def green_at(path, x, y_deg):
    """Is the driven-key curve's green drawn within 3 px of view point (x, y_deg) in the screenshot?"""
    region = next(r for r in C["area"].regions if r.type == 'WINDOW')
    rx, ry = region.view2d.view_to_region(x, y_deg, clip=False)
    img = bpy.data.images.load(path)
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    px = px.reshape(h, w, 4)
    wx, wy = region.x + int(rx), region.y + int(ry)
    patch = px[max(0, wy - 3):wy + 4, max(0, wx - 1):wx + 2, :3]
    return bool(np.any((patch[..., 1] > 0.55) & (patch[..., 0] < 0.45) & (patch[..., 2] < 0.45))), (wx, wy)


def labels():
    area = C["area"]
    space = area.spaces.active
    with bpy.context.temp_override(window=win(), area=area, space_data=space):
        rows = chrome().rows(bpy.context, space)
    return [(k, n.name if k in ("OBJECT", "JOINT") else chrome().attr_label(fc)) for k, n, fc in rows
            if k in ("OBJECT", "JOINT", "ATTR")]


def pick(*names):
    arm = bpy.data.objects[C["arm"]]
    for pb in arm.pose.bones:
        pb.select = pb.name in names
    for a in win().screen.areas:
        a.tag_redraw()


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_scene():
    joints = import_module(MODULE + ".operators.joints")
    sdk = import_module(MODULE + ".operators.driven_key")
    drv = bpy.data.objects.new("ctrl", None)
    bpy.context.scene.collection.objects.link(drv)
    drv["curl"] = 0.0
    arm = joints.new_skeleton(bpy.context)
    parent = None
    for p in ((0, 0, 0), (0, 0, 1), (0, 0, 2)):
        parent = joints.add_joint(arm, Vector(p), parent, length=0.5)
    joints.finish(bpy.context, arm, ["joint1", "joint2", "joint3"])
    bpy.ops.object.mode_set(mode='OBJECT')
    pb = arm.pose.bones["joint2"]
    for dv, v in ((0, 0.0), (10, math.radians(4))):
        sdk.set_raw_value(drv, "cp:curl", dv)
        sdk.set_raw_value(pb, "ry", v)
        sdk.set_key(pb, "ry", drv, "cp:curl")
    sdk.set_raw_value(drv, "cp:curl", 0.0)
    con = pb.constraints.new('LIMIT_ROTATION')
    con.use_limit_y, con.min_y, con.max_y = True, math.radians(-45), math.radians(45)
    for o in bpy.context.view_layer.objects:
        o.select_set(o == arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='POSE')
    C["arm"] = arm.name
    pick("joint2")
    area, _reg = view3d()
    area.ui_type = 'FCURVES'
    C["area"] = area


@step
def s_wait():
    pass


@step
def s_driven_joint():
    got = labels()
    print("GUI INFO rows", got, flush=True)
    path = shot("gui630_driven_joint.png")
    drawn, at = green_at(path, 60.0, 4.0)
    check(f"the driven-key curve is drawn at driver value 60 / Rotate Y 4 (constant after the last key) {at}", drawn)
    empty, at = green_at(path, 60.0, -3.0)
    check(f"nothing green where the curve is not {at}", not empty)
    check(f"the picked driven joint is its own row with Rotate Y ({got})",
          got[:2] == [("JOINT", "joint2"), ("ATTR", "Rotate Y")])
    check(f"no skeleton node row ({got})", not any(k == "OBJECT" for k, _n in got))
    pick("joint1")


@step
def s_wait2():
    pass


@step
def s_bare_joint():
    got = labels()
    print("GUI INFO rows", got, flush=True)
    shot("gui630_bare_joint.png")
    check(f"a picked joint without keys is a bare joint row ({got})", got == [("JOINT", "joint1")])


run()
