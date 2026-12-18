"""In the Maya Workflow Kit layout with a cube and a joint: the Outliner's Show, Show > Objects, Display and right-click
menus open; Show > Objects > Joints leaves only the joint rows (no cameras, cube or sets), Show All brings every row
back (shots with ``--shots``)."""

import os
import sys
from importlib import import_module

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, load_maya_layout, run, screenshot, setup, step, tap, win  # noqa: E402

SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
GUI_TIMEOUT = 180


def shot(name):
    if SHOTS:
        screenshot(os.path.join(SHOTS, f"gui_outliner_menus_{name}.png"))


def outliner():
    area = next(a for a in win().screen.areas if a.type == 'OUTLINER')
    return area, next(r for r in area.regions if r.type == 'WINDOW')


def tree():
    return import_module(MODULE + ".ui.outliner_tree")


def labels():
    area, region = outliner()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        return [r.label for r in tree().rows_for(bpy.context, area.spaces.active)]


def open_menu(name):
    area, region = outliner()
    ev('MOUSEMOVE', 'NOTHING', x=region.x + region.width // 3, y=region.y + region.height - 80)
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.wm.call_menu(name=name)


def redraw():
    for a in win().screen.areas:
        a.tag_redraw()


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_scene():
    tree().ENABLED = True
    bpy.ops.allset.create(kind='CUBE')
    bpy.ops.allset.joint_tool(points="[[0, 0, 0], [0, 0, 3]]")
    bpy.ops.object.mode_set(mode='OBJECT')
    redraw()


@step
def s_rows():
    got = labels()
    check(f"every row is listed at first ({got})", "pCube1" in got and "persp" in got and "defaultObjectSet" in got)
    open_menu("ALLSET_MT_outliner_show")


@step
def s_show_shot():
    shot("show")
    tap('ESC')


@step
def s_objects():
    open_menu("ALLSET_MT_outliner_show_objects")


@step
def s_objects_shot():
    shot("show_objects")
    tap('ESC')


@step
def s_pick_joints():
    area, region = outliner()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.allset.outliner_show_type(item="Joints")
    redraw()


@step
def s_joints_only():
    got = labels()
    check(f"Show > Objects > Joints lists only joints ({got})",
          got and all(x.startswith("joint") for x in got))


@step
def s_objects_again():
    open_menu("ALLSET_MT_outliner_show_objects")


@step
def s_joints_shot():
    shot("joints_checked")
    tap('ESC')


@step
def s_display():
    open_menu("ALLSET_MT_outliner_display")


@step
def s_display_shot():
    shot("display")
    tap('ESC')


@step
def s_rmb():
    open_menu("ALLSET_MT_outliner_tree")


@step
def s_rmb_shot():
    shot("rmb")
    tap('ESC')


@step
def s_show_all():
    area, region = outliner()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.allset.outliner_tree_show_all()
    redraw()


@step
def s_all_again():
    got = labels()
    check(f"Show All lists every row again ({got})", "pCube1" in got and "persp" in got and "defaultObjectSet" in got)


run()
