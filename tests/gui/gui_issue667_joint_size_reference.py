"""Issue #667: a skeleton made in a centimetre scene, referenced (and appended) into a metre scene, draws its joints at
the same size next to its bones as in its own file, like Maya. The check reads the lead-coloured skeleton's
width / height in a front view framing it. Screenshots with ALLSET_GUI_SHOTS (or --shots)."""

import json
import os
import sys
from importlib import import_module

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, load_maya_layout, run, screenshot, setup, step, view3d, win  # noqa: E402

SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
LEAD = np.array([0x43, 0xff, 0xa3]) / 255.0
C = {}


def _units(length):
    us = bpy.context.scene.unit_settings
    us.system, us.length_unit, us.scale_length = 'METRIC', length, 1.0


def _clear():
    for ob in list(bpy.data.objects):
        if ob.type != 'CAMERA':
            bpy.data.objects.remove(ob)


def _frame(ob):
    mw = ob.matrix_world
    pts = [mw @ v for b in ob.data.bones for v in (b.head_local, b.tail_local)]
    lo = min(p.z for p in pts)
    hi = max(p.z for p in pts)
    for o in bpy.context.scene.objects:
        o.select_set(o is ob)
    bpy.context.view_layer.objects.active = ob
    area, _region = view3d()
    space = area.spaces.active
    span = hi - lo
    space.clip_start, space.clip_end = span * 0.001, span * 1000.0
    rv3d = space.region_3d
    rv3d.view_perspective = 'ORTHO'
    rv3d.view_rotation = (0.7071068, 0.7071068, 0.0, 0.0)      # front
    rv3d.view_location = (pts[0].x, pts[0].y, (lo + hi) / 2)
    rv3d.view_distance = span * 2.0
    for ar in win().screen.areas:
        ar.tag_redraw()


def _measure(name):
    path = os.path.join(SHOTS or bpy.app.tempdir, f"gui_issue667_{name}.png")
    screenshot(path)
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    px = px.reshape(h, w, 4)[..., :3]
    _area, region = view3d()
    ys, xs = np.nonzero(np.abs(px - LEAD).max(axis=-1) < 0.08)
    inside = (xs >= region.x) & (xs < region.x + region.width) & (ys >= region.y) & (ys < region.y + region.height)
    xs, ys = xs[inside], ys[inside]
    if not len(xs):
        return None
    return (xs.max() - xs.min() + 1) / (ys.max() - ys.min() + 1)


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_source():
    _clear()
    _units('CENTIMETERS')
    scene = bpy.context.scene
    if scene.is_property_set("allset_joint_size"):
        scene.property_unset("allset_joint_size")
    k = import_module(MODULE + ".operators.units").maya_unit()
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        assert bpy.ops.allset.joint_tool(points=json.dumps([(0, 0, z * 10 * k) for z in (0, 1, 2)])) == {'FINISHED'}
        if bpy.context.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
    arm = bpy.context.view_layer.objects.active
    arm.name = "skel"
    C["src"] = os.path.join(bpy.app.tempdir, "gui667_src.blend")
    bpy.ops.wm.save_as_mainfile(filepath=C["src"], copy=True)
    _frame(arm)


@step
def s_wait1():
    pass


@step
def s_measure_source():
    C["r0"] = _measure("source_cm")
    check(f"the skeleton draws in the lead colour in its own centimetre file ({C['r0']})", C["r0"] is not None)


@step
def s_reference():
    _clear()
    _units('METERS')
    assert bpy.ops.allset.create_reference(filepath=C["src"], namespace="rig") == {'FINISHED'}
    _frame(bpy.data.objects["rig:skel"])


@step
def s_wait2():
    pass


@step
def s_measure_reference():
    r = _measure("reference_in_m")
    check(f"referenced into a metre scene: width / height {r} = as in its own file {C['r0']}",
          r is not None and C["r0"] and abs(r / C["r0"] - 1.0) < 0.15)


@step
def s_append():
    for c in [c for c in bpy.context.scene.collection.children]:
        bpy.context.scene.collection.children.unlink(c)
    _clear()
    with bpy.data.libraries.load(C["src"], link=False) as (src, dst):
        dst.objects = ["skel"]
    ob = dst.objects[0]
    bpy.context.scene.collection.objects.link(ob)
    _frame(ob)


@step
def s_wait3():
    pass


@step
def s_measure_append():
    r = _measure("append_in_m")
    check(f"appended into a metre scene: width / height {r} = as in its own file {C['r0']}",
          r is not None and C["r0"] and abs(r / C["r0"] - 1.0) < 0.15)


run()
