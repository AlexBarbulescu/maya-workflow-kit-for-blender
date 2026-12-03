"""#645 in a real UI: pCube1 Rotate Y and Scale X both have Set Driven Keys, the big view is the Graph Editor. Two
Rotate Y driven keys selected, Ctrl+C; the current time set to 5, a click on a Scale X driven key, Ctrl+V: the keys
are pasted onto Scale X from driver value 5 on (values as shown, 40 and 10) and selected; one undo takes the paste
back."""

import math
import os
import sys
from importlib import import_module

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, run, step, setup, view3d, win, load_maya_layout, tap  # noqa: E402

GUI_TIMEOUT = 300
C = {}


def mod(name):
    return import_module(MODULE + name)


def region():
    return next(r for r in C["area"].regions if r.type == 'WINDOW')


def curve(attr):
    return mod(".operators.driven_key").sdk_fcurve(bpy.data.objects["pCube1"], attr)


def keys(attr):
    fc = curve(attr)
    k = 180.0 / math.pi if attr == "ry" else 1.0
    return [(round(kp.co.x, 3), round(kp.co.y * k, 3)) for kp in fc.keyframe_points]


def move_to(rx, ry):
    r = region()
    ev('MOUSEMOVE', 'NOTHING', x=int(round(r.x + rx)), y=int(round(r.y + ry)))


def ctrl(key):
    ev('LEFT_CTRL', 'PRESS', ctrl=True)
    ev(key, 'PRESS', ctrl=True)
    ev(key, 'RELEASE', ctrl=True)
    ev('LEFT_CTRL', 'RELEASE')


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_scene():
    bpy.ops.allset.keymap_activate()
    area, reg = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=reg):
        bpy.ops.allset.create(kind='CUBE')
    sdk = mod(".operators.driven_key")
    drv = bpy.data.objects.new("ctrl", None)
    bpy.context.scene.collection.objects.link(drv)
    drv["curl"] = 0.0
    drv["spread"] = 0.0
    cube = bpy.data.objects["pCube1"]
    for attr, dattr, pts in (("ry", "cp:curl", ((0, math.radians(0)), (10, math.radians(40)), (20, math.radians(10)))),
                             ("sx", "cp:spread", ((0, 1.0), (4, 2.0)))):
        for dv, v in pts:
            sdk.set_raw_value(drv, dattr, dv)
            sdk.set_raw_value(cube, attr, v)
            sdk.set_key(cube, attr, drv, dattr)
        sdk.set_raw_value(drv, dattr, 0.0)
    for o in bpy.context.view_layer.objects:
        o.select_set(o == cube)
    bpy.context.view_layer.objects.active = cube
    mod(".preferences").get().graph_auto_frame = False
    area.ui_type = 'FCURVES'
    C["area"] = area


@step
def s_hover():
    move_to(region().width // 2, region().height // 2)


@step
def s_frame():
    tap('A')


@step
def s_copy_prep():
    for i, kp in enumerate(curve("ry").keyframe_points):
        kp.select_control_point = i in (1, 2)
    for a in win().screen.areas:
        a.tag_redraw()


@step
def s_copy():
    ctrl('C')


@step
def s_pick_target():
    bpy.context.scene.frame_set(5)
    C["before"] = keys("sx")
    kp = curve("sx").keyframe_points[1]
    move_to(*region().view2d.view_to_region(kp.co.x, kp.co.y, clip=False))


@step
def s_click():
    tap('LEFTMOUSE')


@step
def s_click_check():
    sel = [i for i, kp in enumerate(curve("sx").keyframe_points) if kp.select_control_point]
    check(f"a click picks the Scale X driven key ({sel})", sel == [1])
    bpy.ops.ed.undo_push(message="before paste")


@step
def s_paste():
    ctrl('V')


step(lambda: None)


@step
def s_paste_check():
    got = keys("sx")
    check(f"Ctrl+V pastes the copied driven keys onto Scale X from driver value 5 ({got})",
          got == [(0.0, 1.0), (4.0, 2.0), (5.0, 40.0), (15.0, 10.0)])
    sel = [i for i, kp in enumerate(curve("sx").keyframe_points) if kp.select_control_point]
    check(f"... the pasted keys are selected ({sel})", sel == [2, 3])
    check(f"... Rotate Y keeps its keys ({keys('ry')})", keys("ry") == [(0.0, 0.0), (10.0, 40.0), (20.0, 10.0)])


@step
def s_undo():
    ctrl('Z')


step(lambda: None)


@step
def s_undo_check():
    check(f"one undo takes the paste back ({keys('sx')})", keys("sx") == C["before"])


run()
