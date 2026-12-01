"""Graph Editor click on a curve line (#593): like Maya, a click on a curve away from its keys picks the whole curve
(all its keys), so the Add Key tool's middle click then keys that curve. Shift toggles the curve, Ctrl+Shift adds
it, Ctrl leaves the selection alone, a click on a key still picks that key, a click on empty space clears."""

import os
import sys
from importlib import import_module

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, run, step, setup, view3d, win, load_maya_layout, graph_value  # noqa: E402

GUI_TIMEOUT = 200
C = {}


def region(t='WINDOW'):
    return next(r for r in C["area"].regions if r.type == t)


def curves():
    coll = import_module(MODULE + ".compat").id_fcurve_collection(bpy.data.objects["pCube1"])
    return [coll.find("location", index=i) for i in range(3)]


def at(i, frame, value=None):
    fc = curves()[i]
    r = region()
    v = fc.evaluate(frame) if value is None else value
    x, y = r.view2d.view_to_region(frame, graph_value(fc, v), clip=False)
    return int(r.x + x), int(r.y + y)


def selected():
    """{curve index: selected key frames} and the curves' select flags."""
    keys = {i: [round(kp.co[0]) for kp in fc.keyframe_points if kp.select_control_point]
            for i, fc in enumerate(curves())}
    return {i: f for i, f in keys.items() if f}, [fc.select for fc in curves()]


def click(p, btn='LEFTMOUSE', **mods):
    ev('MOUSEMOVE', 'NOTHING', x=p[0], y=p[1], **mods)
    ev(btn, 'PRESS', x=p[0], y=p[1], **mods)
    ev(btn, 'RELEASE', x=p[0], y=p[1], **mods)


def deselect():
    for fc in curves():
        fc.select = False
        for kp in fc.keyframe_points:
            kp.select_control_point = kp.select_left_handle = kp.select_right_handle = False


# segment points: X at frame 6, Y at frame 12, Z at frame 18 (the three curves lie apart there)
SEG = {0: 6, 1: 12, 2: 18}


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
    ob = bpy.data.objects["pCube1"]
    for f, v in ((1, (0, 0, 0)), (24, (3, 2, 1))):
        ob.location = v
        ob.keyframe_insert("location", frame=f)
    C["area"] = area
    area.ui_type = 'FCURVES'


@step
def s_frame():
    C["area"].spaces.active.use_normalization = False
    deselect()
    with bpy.context.temp_override(window=win(), area=C["area"], region=region()):
        bpy.ops.graph.view_all()


@step
def s_plain_x():
    click(at(0, SEG[0]))


@step
def c_plain_x():
    keys, flags = selected()
    check("plain click on the X curve line selects all its keys, nothing else", keys == {0: [1, 24]})
    check("... and selects the X curve", flags == [True, False, False])
    click(at(1, SEG[1]), shift=True)


@step
def c_shift_y():
    check("Shift click on the Y line adds the Y curve", selected()[0] == {0: [1, 24], 1: [1, 24]})
    click(at(0, SEG[0]), shift=True)


@step
def c_shift_x():
    check("Shift click on the selected X line drops it", selected()[0] == {1: [1, 24]})
    click(at(2, SEG[2]), shift=True, ctrl=True)


@step
def c_ctrl_shift_z():
    check("Ctrl+Shift click on the Z line adds it", selected()[0] == {1: [1, 24], 2: [1, 24]})
    click(at(0, SEG[0]), ctrl=True)


@step
def c_ctrl_x():
    check("Ctrl click on a curve line changes nothing", selected()[0] == {1: [1, 24], 2: [1, 24]})
    click(at(1, SEG[1]))


@step
def c_plain_selected():
    check("plain click on a selected curve keeps the selection", selected()[0] == {1: [1, 24], 2: [1, 24]})
    fc = curves()[0]
    p = at(0, 24, fc.keyframe_points[1].co[1])
    click(p)


@step
def c_key_wins():
    check("a click on a key still picks only that key", selected()[0] == {0: [24]})
    click(at(0, 6, 2.9))


@step
def c_empty():
    check("plain click on empty space clears", selected()[0] == {})
    click(at(0, SEG[0]))


@step
def s_tool():
    check("X picked again", selected()[0] == {0: [1, 24]})
    a = C["area"]
    with bpy.context.temp_override(window=win(), area=a, region=region('HEADER')):
        bpy.ops.allset.add_key_tool('INVOKE_DEFAULT')
    p = at(0, 12, 0.5)
    C["mmb"] = p
    ev('MOUSEMOVE', 'NOTHING', x=p[0], y=p[1])


@step
def s_mmb():
    ev('MIDDLEMOUSE', 'PRESS', x=C["mmb"][0], y=C["mmb"][1])
    ev('MIDDLEMOUSE', 'RELEASE', x=C["mmb"][0], y=C["mmb"][1])


@step
def c_mmb():
    counts = [len(fc.keyframe_points) for fc in curves()]
    check("Add Key tool middle click keys only the picked X curve", counts == [3, 2, 2])
    kp = next((k for k in curves()[0].keyframe_points if round(k.co[0]) == 12), None)
    check("... at the clicked frame and value", kp is not None and abs(kp.co[1] - 0.5) < 0.05)
    ev('ESC', 'PRESS')
    ev('ESC', 'RELEASE')


run()
