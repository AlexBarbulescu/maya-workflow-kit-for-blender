"""#635 in a real UI: pCube1 Rotate Y has a Set Driven Key from ctrl.curl (three keys), pCube1 selected, the big view
switched to the Graph Editor. A (Frame All) frames the driven-key curve; a click on a driven key selects it, Shift
toggles, a click on empty space deselects, a marquee picks the keys inside; a left drag moves the key (the driven
channel follows) and one undo takes it back; Esc puts a drag back; a middle drag moves the selected key; Delete removes
it and undo brings it back; a left drag from a selected key's tangent end turns it. With time keys shown too (Blender's own marquee runs), the marquee picks driven and time keys
alike and a left drag on a selected time key moves both."""

import math
import os
import sys
from importlib import import_module

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import (MODULE, check, ev, run, step, setup, screenshot, view3d, win, load_maya_layout, tap,  # noqa: E402
                 graph_value)

GUI_TIMEOUT = 300
SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
C = {}
KEYS = ((0.0, 0.0), (10.0, 40.0), (20.0, 10.0))      # (driver value, Rotate Y degrees)


def mod(name):
    return import_module(MODULE + name)


def region():
    return next(r for r in C["area"].regions if r.type == 'WINDOW')


def curve():
    return mod(".operators.driven_key").sdk_fcurve(bpy.data.objects["pCube1"], "ry")


def keys():
    fc = curve()
    return [(kp.co.x, math.degrees(kp.co.y)) for kp in fc.keyframe_points] if fc is not None else []


def selected():
    fc = curve()
    return [i for i, kp in enumerate(fc.keyframe_points) if kp.select_control_point]


def key_px(i):
    kp = curve().keyframe_points[i]
    return region().view2d.view_to_region(kp.co.x, math.degrees(kp.co.y), clip=False)


def win_xy(rx, ry):
    r = region()
    return int(round(r.x + rx)), int(round(r.y + ry))


def move_to(rx, ry):
    x, y = win_xy(rx, ry)
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)


def driven_at(x):
    drv, cube = bpy.data.objects["ctrl"], bpy.data.objects["pCube1"]
    drv["curl"] = float(x)
    drv.update_tag()
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    value = math.degrees(cube.evaluated_get(dg).rotation_euler[1])
    drv["curl"] = 0.0
    drv.update_tag()
    return value


def shot(name):
    if SHOTS:
        screenshot(os.path.join(SHOTS, name))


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
    cube = bpy.data.objects["pCube1"]
    for dv, v in KEYS:
        sdk.set_raw_value(drv, "cp:curl", dv)
        sdk.set_raw_value(cube, "ry", math.radians(v))
        sdk.set_key(cube, "ry", drv, "cp:curl")
    sdk.set_raw_value(drv, "cp:curl", 0.0)
    for o in bpy.context.view_layer.objects:
        o.select_set(o == cube)
    bpy.context.view_layer.objects.active = cube
    p = mod(".preferences").get()
    p.graph_auto_frame = False
    p.graph_auto_frame_time = False
    bpy.context.window_manager.allset_graph_key_tool = 'MOVE'
    bpy.context.scene.tool_settings.use_snap_anim = False
    area.ui_type = 'FCURVES'
    C["area"] = area


@step
def s_hover():
    move_to(region().width // 2, region().height // 2)


@step
def s_frame():
    tap('A')


step(lambda: None)


@step
def s_frame_check():
    w, h = region().width, region().height
    pts = [key_px(i) for i in range(3)]
    check(f"Frame All shows every driven key ({[(round(x), round(y)) for x, y in pts]} in {w}x{h})",
          all(20 < x < w - 20 and 20 < y < h - 20 for x, y in pts))
    check("new driven keys aren't selected", selected() == [])
    shot("issue635_framed.png")
    move_to(*key_px(1))


@step
def s_click():
    tap('LEFTMOUSE')


step(lambda: None)


@step
def s_click_check():
    check(f"a click on a driven key selects it ({selected()})", selected() == [1])
    shot("issue635_selected.png")
    move_to(*key_px(2))


@step
def s_shift_click():
    ev('LEFT_SHIFT', 'PRESS', shift=True)
    ev('LEFTMOUSE', 'PRESS', shift=True)
    ev('LEFTMOUSE', 'RELEASE', shift=True)
    ev('LEFT_SHIFT', 'RELEASE')


step(lambda: None)


@step
def s_shift_check():
    check(f"Shift+click adds a key ({selected()})", selected() == [1, 2])


@step
def s_shift_click2():
    ev('LEFT_SHIFT', 'PRESS', shift=True)
    ev('LEFTMOUSE', 'PRESS', shift=True)
    ev('LEFTMOUSE', 'RELEASE', shift=True)
    ev('LEFT_SHIFT', 'RELEASE')


step(lambda: None)


@step
def s_shift_check2():
    check(f"Shift+click on a selected key toggles it off ({selected()})", selected() == [1])
    x, y = key_px(1)
    move_to(x, y + 120 if y + 120 < region().height - 10 else y - 120)


@step
def s_empty_click():
    tap('LEFTMOUSE')


step(lambda: None)


@step
def s_empty_check():
    check(f"a click on empty space deselects the driven keys ({selected()})", selected() == [])
    (x1, y1), (x2, y2) = key_px(1), key_px(2)
    C["box"] = (min(x1, x2) - 15, max(y1, y2) + 15, max(x1, x2) + 15, min(y1, y2) - 15)
    move_to(C["box"][0], C["box"][1])


@step
def s_box_press():
    ev('LEFTMOUSE', 'PRESS')


for _i in range(1, 7):
    def _box_move(i=_i):
        x0, y0, x1, y1 = C["box"]
        move_to(x0 + (x1 - x0) * i / 6, y0 + (y1 - y0) * i / 6)
    step(_box_move)


@step
def s_box_release():
    ev('LEFTMOUSE', 'RELEASE')


step(lambda: None)
step(lambda: None)


@step
def s_box_check():
    check(f"a marquee picks the driven keys inside it ({selected()})", selected() == [1, 2])
    shot("issue635_marquee.png")


@step
def s_pick_one():
    move_to(*key_px(1))


@step
def s_pick_one_click():
    tap('LEFTMOUSE')


@step
def s_drag_prep():
    check(f"a click on one of the selected keys keeps only it after the release ({selected()})", selected() == [1])
    C["before"] = keys()
    C["press"] = key_px(1)
    bpy.ops.ed.undo_push(message="before driven drag")


def drag(button, dx, dy, n=6, cancel=False, start=None):
    def press():
        if start is not None:
            C["press"] = start()
        move_to(*C["press"])
    step(press)
    step(lambda: ev(button, 'PRESS'))
    for i in range(1, n + 1):
        def mv(i=i):
            x, y = C["press"]
            move_to(x + dx * i / n, y + dy * i / n)
        step(mv)
    if cancel:
        step(lambda: ev('ESC', 'PRESS'))
        step(lambda: ev('ESC', 'RELEASE'))
    step(lambda: ev(button, 'RELEASE'))
    step(lambda: None)


drag('LEFTMOUSE', 40, 30)


@step
def s_drag_check():
    v2d = region().view2d
    x0, y0 = v2d.region_to_view(*C["press"])
    x1, y1 = v2d.region_to_view(C["press"][0] + 40, C["press"][1] + 30)
    got = keys()[1]
    want = (C["before"][1][0] + x1 - x0, C["before"][1][1] + y1 - y0)
    check(f"a left drag moves the driven key with the mouse ({got} ~ {want})",
          abs(got[0] - want[0]) < 0.05 * abs(x1 - x0) + 1e-3 and abs(got[1] - want[1]) < 0.05 * abs(y1 - y0) + 1e-3)
    check("... the other keys stay", keys()[0] == C["before"][0] and keys()[2] == C["before"][2])
    drv = driven_at(got[0])
    check(f"... and the driven channel follows ({drv:.3f} ~ {got[1]:.3f})", abs(drv - got[1]) < 1e-2)
    C["moved"] = keys()
    shot("issue635_dragged.png")


@step
def s_undo():
    ev('LEFT_CTRL', 'PRESS', ctrl=True)
    ev('Z', 'PRESS', ctrl=True)
    ev('Z', 'RELEASE', ctrl=True)
    ev('LEFT_CTRL', 'RELEASE')


step(lambda: None)


@step
def s_undo_check():
    got = keys()
    check(f"one undo takes the drag back ({got[1]} ~ {C['before'][1]})",
          all(abs(a - b) < 1e-4 for p, q in zip(got, C["before"]) for a, b in zip(p, q)))
    fc = curve()
    for i, kp in enumerate(fc.keyframe_points):
        kp.select_control_point = i == 1


drag('LEFTMOUSE', -30, 25, cancel=True, start=lambda: key_px(1))


@step
def s_cancel_check():
    got = keys()
    check(f"Esc puts a drag back ({got[1]} ~ {C['before'][1]})",
          all(abs(a - b) < 1e-4 for p, q in zip(got, C["before"]) for a, b in zip(p, q)))


drag('MIDDLEMOUSE', 0, -30, start=lambda: (region().width * 0.2, region().height * 0.8))


@step
def s_mmb_check():
    got = keys()
    v2d = region().view2d
    _x0, y0 = v2d.region_to_view(0, 100)
    _x1, y1 = v2d.region_to_view(0, 70)
    want = C["before"][1][1] + (y1 - y0)
    check(f"a middle drag anywhere moves the selected driven key ({got[1][1]:.3f} ~ {want:.3f})",
          abs(got[1][1] - want) < 0.05 * abs(y1 - y0) + 1e-3 and abs(got[1][0] - C["before"][1][0]) < 0.05)
    C["before_delete"] = keys()
    bpy.ops.ed.undo_push(message="before delete")
    move_to(region().width // 2, region().height // 2)


@step
def s_delete():
    tap('DEL')


step(lambda: None)


@step
def s_delete_check():
    got = keys()
    check(f"Delete removes the selected driven key ({got})",
          len(got) == 2 and abs(got[1][0] - C["before_delete"][2][0]) < 1e-6)


@step
def s_undo2():
    ev('LEFT_CTRL', 'PRESS', ctrl=True)
    ev('Z', 'PRESS', ctrl=True)
    ev('Z', 'RELEASE', ctrl=True)
    ev('LEFT_CTRL', 'RELEASE')


step(lambda: None)


@step
def s_undo2_check():
    check(f"undo brings the deleted key back ({keys()})", len(keys()) == 3)



# --- a selected key's tangent: a left drag from its end turns it ----------------------------------------------

def tangent_end(i, side):
    with bpy.context.temp_override(window=win(), area=C["area"], region=region()):
        return next(end for fc, _ch, k, sd, _key, end in mod(".ui.graph_driven").tangent_ends(bpy.context, region())
                    if k == i and sd == side)


@step
def s_tangent_prep():
    fc = curve()
    for i, kp in enumerate(fc.keyframe_points):
        kp.select_control_point = i == 1
    kp = fc.keyframe_points[1]
    C["arm_before"] = (kp.handle_right.x - kp.co.x, kp.handle_right.y - kp.co.y)
    C["third"] = (fc.keyframe_points[2].co.x - kp.co.x) / 3.0
    bpy.ops.ed.undo_push(message="before tangent drag")
    for a in win().screen.areas:
        a.tag_redraw()


step(lambda: None)
drag('LEFTMOUSE', 0, 30, start=lambda: tangent_end(1, 1))


@step
def s_tangent_check():
    kp = curve().keyframe_points[1]
    ax, ay = kp.handle_right.x - kp.co.x, kp.handle_right.y - kp.co.y
    lx, ly = kp.handle_left.x - kp.co.x, kp.handle_left.y - kp.co.y
    check(f"a left drag from a tangent end turns the driven tangent up ({C['arm_before'][1]:.4f} -> {ay:.4f})",
          ay > C["arm_before"][1] + 1e-3 and abs(ax - C["third"]) < 1e-4)
    check(f"... the aligned in side turns along ({lx:.4f}, {ly:.4f})", lx < 0 and abs(ly / lx - ay / ax) < 1e-3)
    check("... the key stays selected and in place", selected() == [1])
    shot("issue635_tangent.png")


@step
def s_tangent_undo():
    ev('LEFT_CTRL', 'PRESS', ctrl=True)
    ev('Z', 'PRESS', ctrl=True)
    ev('Z', 'RELEASE', ctrl=True)
    ev('LEFT_CTRL', 'RELEASE')


step(lambda: None)


@step
def s_tangent_undo_check():
    kp = curve().keyframe_points[1]
    got = (kp.handle_right.x - kp.co.x, kp.handle_right.y - kp.co.y)
    check(f"one undo takes the tangent drag back ({got} ~ {C['arm_before']})",
          all(abs(a - b) < 1e-5 for a, b in zip(got, C["arm_before"])))


# --- with time keys too ---------------------------------------------------------------------------------------

def time_curve():
    return mod(".compat").id_fcurve_collection(bpy.data.objects["pCube1"]).find("location", index=0)


def time_px(i):
    kp = time_curve().keyframe_points[i]
    return region().view2d.view_to_region(kp.co.x, graph_value(time_curve(), kp.co.y), clip=False)


@step
def s_time_keys():
    cube = bpy.data.objects["pCube1"]
    for f in (15, 30):
        cube.keyframe_insert("location", index=0, frame=f)
    fc = time_curve()
    y = 25.0 / graph_value(fc, 1.0)             # drawn at 25 on the value axis
    for kp in fc.keyframe_points:
        kp.co.y = kp.handle_left.y = kp.handle_right.y = y
        kp.select_control_point = kp.select_left_handle = kp.select_right_handle = False
    fc.update()
    for kp in curve().keyframe_points:
        kp.select_control_point = False
    move_to(region().width // 2, region().height // 2)


step(lambda: None)


@step
def s_mixed_box_prep():
    (dx, dy), (tx, ty) = key_px(1), time_px(0)
    C["box"] = (min(dx, tx) - 15, max(dy, ty) + 15, max(dx, tx) + 15, min(dy, ty) - 15)
    C["inside_other"] = [i for i in (0, 2) if C["box"][0] <= key_px(i)[0] <= C["box"][2]
                         and C["box"][3] <= key_px(i)[1] <= C["box"][1]]
    move_to(C["box"][0], C["box"][1])


step(lambda: ev('LEFTMOUSE', 'PRESS'))
for _i in range(1, 7):
    def _mixed_move(i=_i):
        x0, y0, x1, y1 = C["box"]
        move_to(x0 + (x1 - x0) * i / 6, y0 + (y1 - y0) * i / 6)
    step(_mixed_move)
step(lambda: ev('LEFTMOUSE', 'RELEASE'))
step(lambda: None)
step(lambda: None)


@step
def s_mixed_box_check():
    tsel = [i for i, kp in enumerate(time_curve().keyframe_points) if kp.select_control_point]
    check(f"with time keys shown the marquee picks the driven key and the time key inside it ({selected()}, {tsel})",
          sorted(selected()) == sorted([1] + C["inside_other"]) and tsel == [0])
    shot("issue635_mixed_marquee.png")
    C["before"] = keys()
    C["time_before"] = time_curve().keyframe_points[0].co.x
    bpy.ops.ed.undo_push(message="before mixed drag")


drag('LEFTMOUSE', 40, 0, start=lambda: time_px(0))


@step
def s_mixed_drag_check():
    dt_time = time_curve().keyframe_points[0].co.x - C["time_before"]
    dt_driven = keys()[1][0] - C["before"][1][0]
    check(f"a left drag on a selected time key moves the selected driven key too ({dt_time:.3f} ~ {dt_driven:.3f})",
          abs(dt_time) > 0.5 and abs(dt_time - dt_driven) < 1e-3)


run()
