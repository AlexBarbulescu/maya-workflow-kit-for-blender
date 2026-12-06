"""#668 in a real UI on the Vulkan backend: a joint's Set Driven Key curve in the Graph Editor shows its keys (an
unselected key in the key colour, a selected one in the selected-key colour) and a selected key's tangents end in a
handle point; the curve is drawn at its width. (Sized points and wide plain lines show only on OpenGL.)"""

import math
import os
import sys
from importlib import import_module

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, run, screenshot, setup, step, view3d, win, load_maya_layout  # noqa: E402

GUI_ARGS = "--gpu-backend vulkan"
SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
C = {}


def shot(name):
    path = os.path.join(SHOTS or os.path.join(os.environ.get("TEMP", "."), "gui668"), name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    screenshot(path)
    img = bpy.data.images.load(path)
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(h, w, 4)[..., :3]


def region():
    return next(r for r in C["area"].regions if r.type == 'WINDOW')


def patch(px, x, y_deg, r):
    reg = region()
    rx, ry = reg.view2d.view_to_region(x, y_deg, clip=False)
    wx, wy = reg.x + int(round(rx)), reg.y + int(round(ry))
    return px[wy - r:wy + r + 1, wx - r:wx + r + 1]


def near(p, rgb, tol=0.08):
    """Pixels of patch ``p`` within ``tol`` of colour ``rgb``."""
    return int(np.sum(np.all(np.abs(p - np.asarray(rgb)[None, None, :]) < tol, axis=2)))


def theme():
    t = bpy.context.preferences.themes[0]
    return tuple(t.graph_editor.vertex)[:3], tuple(t.graph_editor.vertex_select)[:3], \
        tuple(t.common.curves.handle_vertex)[:3]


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
    for dv, v in ((40, math.radians(-4)), (100, math.radians(4))):
        sdk.set_raw_value(drv, "cp:curl", dv)
        sdk.set_raw_value(pb, "ry", v)
        sdk.set_key(pb, "ry", drv, "cp:curl")
    sdk.set_raw_value(drv, "cp:curl", 0.0)
    for o in bpy.context.view_layer.objects:
        o.select_set(o == arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='POSE')
    for b in arm.pose.bones:
        b.select = b.name == "joint2"
    area, _reg = view3d()
    area.ui_type = 'FCURVES'
    C["area"], C["arm"] = area, arm.name
    fc = arm.animation_data.drivers[0]
    C["keys"] = [(kp.co.x, math.degrees(kp.co.y)) for kp in fc.keyframe_points]
    print("GUI INFO keys", C["keys"], "backend", __import__("gpu").platform.backend_type_get(), flush=True)
    for kp in fc.keyframe_points:
        kp.select_control_point = kp.co.x > 50
    area.tag_redraw()


@step
def s_wait():
    pass


@step
def s_keys():
    px = shot("gui668_driven_keys.png")
    key, sel, handle = theme()
    (x0, y0), (x1, y1) = C["keys"]
    n_key = near(patch(px, x0, y0, 3), key)
    n_sel = near(patch(px, x1, y1, 3), sel)
    check(f"the unselected driven key is drawn in the key colour ({n_key} px)", n_key >= 12)
    check(f"the selected driven key is drawn in the selected-key colour ({n_sel} px)", n_sel >= 12)
    reg = region()
    kx, ky = reg.view2d.view_to_region(x1, y1, clip=False)
    from_key = [(dx, near(px[reg.y + int(ky) - 4:reg.y + int(ky) + 5, reg.x + int(kx) + dx - 4:reg.x + int(kx) + dx + 5],
                         handle)) for dx in range(30, 70)]
    best = max(n for _dx, n in from_key)
    check(f"the selected key's right tangent ends in a handle point ({best} px)", best >= 8)
    green = patch(px, 160.0, 4.0, 3)
    wide = int(np.sum((green[..., 1] > 0.55) & (green[..., 0] < 0.45) & (green[..., 2] < 0.45)))
    check(f"the curve after the last key is drawn at its width ({wide} px in a 7 px column)", wide >= 14)


run()
