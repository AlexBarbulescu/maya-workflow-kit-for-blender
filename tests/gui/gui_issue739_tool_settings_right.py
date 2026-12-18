"""#739 in a real UI: the floating Tool Settings docks into the right dock's tabs, like Maya's Tool Settings dragged
onto the Channel Box / Attribute Editor tab group. Its ::::: handle menu offers Dock Left / Dock Right; Dock Right
closes the window and the Tool Settings is the raised tab of the right dock (the Tool Settings Tab preference turns
on, so a Tool Box double-click opens it there again); torn off that tab, Dock Left puts it in the column left of the
viewport and the tab goes away. Screenshots: gui_issue739_*.png."""

import os
import sys
from importlib import import_module

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, load_maya_layout, run, setup, step, win  # noqa: E402

GUI_TIMEOUT = 240
SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
C = {}


def mod(name):
    return import_module(MODULE + name)


def md():
    return mod(".ui.maya_dock")


def td():
    return mod(".ui.tool_dock")


def prefs():
    return mod(".preferences").get()


def wm():
    return bpy.context.window_manager


def shot(name, window=None):
    path = os.path.join(SHOTS or bpy.app.tempdir, name)
    with bpy.context.temp_override(window=window or win()):
        bpy.ops.screen.screenshot(filepath=path)


def region(area, kind='WINDOW'):
    return next(r for r in area.regions if r.type == kind)


def in_area(window, area, fn, *a, **kw):
    with bpy.context.temp_override(window=window, screen=window.screen, area=area, region=region(area)):
        return fn(*a, **kw)


def view():
    return max((a for a in win().screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)


def floating():
    return [w for w in wm().windows if md().is_floating(w)]


def redraw():
    for w in wm().windows:
        for a in w.screen.areas:
            a.tag_redraw()


def wait(n=6):
    for _ in range(n):
        step(redraw)


@step
def s_setup():
    setup()
    load_maya_layout()


wait()


@step
def s_open():
    bpy.ops.allset.keymap_activate()
    check("the Tool Settings Tab preference starts off", not prefs().tool_settings_tab)
    in_area(win(), view(), td().show, bpy.context)       # a Tool Box double-click


wait(8)


@step
def s_floating():
    window, area = td().find_any()
    check(f"the Tool Settings opens as a floating window ({window and md().is_floating(window)})",
          window is not None and md().is_floating(window))
    C["float"] = window
    if window is not None:
        in_area(window, area, bpy.ops.allset.dock_handle, 'INVOKE_DEFAULT')    # its ::::: handle menu


wait(4)


@step
def s_menu_shot():
    if C.get("float") is not None:
        shot("gui_issue739_1_handle_menu.png", C["float"])
        w = C["float"]
        in_area(w, w.screen.areas[0], bpy.ops.allset.dock_back, action='RIGHT')


wait(10)


@step
def s_right():
    stack = md().find_stack(win().screen)
    check(f"Dock Right closes the floating Tool Settings ({len(floating())} floating)", not floating())
    check("the Tool Settings Tab preference is on", prefs().tool_settings_tab)
    check(f"the Tool Settings is the raised tab of the right dock ({md().stack_tabs()}, {md().current_tab()})",
          stack is not None and md().stack_tabs()[-1] == 'TOOL_SETTINGS' and md().current_tab() == 'TOOL_SETTINGS')
    check("no Tool Settings column left of the viewport", td().find(win().screen) is None)
    redraw()


wait(2)


@step
def s_right_shot():
    shot("gui_issue739_2_right_tab.png")
    wm().allset_dock = 'CHANNEL_BOX'
    in_area(win(), view(), td().show, bpy.context)       # a Tool Box double-click again


wait(4)


@step
def s_again():
    check(f"a Tool Box double-click raises the Tool Settings tab, no window ({md().current_tab()}, "
          f"{len(floating())} floating)", md().current_tab() == 'TOOL_SETTINGS' and not floating())
    stack = md().find_stack(win().screen)
    in_area(win(), stack, bpy.ops.allset.dock_handle, 'EXEC_DEFAULT')            # tear the tab off


wait(8)


@step
def s_torn():
    fl = floating()
    check(f"the Tool Settings tab tears off into a floating window ({[md().role(w.screen.areas[0]) for w in fl]})",
          len(fl) == 1 and md().role(fl[0].screen.areas[0]) == 'TOOL_SETTINGS')
    if fl:
        in_area(fl[0], fl[0].screen.areas[0], bpy.ops.allset.dock_back, action='LEFT')


wait(12)


@step
def s_left():
    check(f"Dock Left closes the window ({len(floating())} floating)", not floating())
    check("the Tool Settings Tab preference is off", not prefs().tool_settings_tab)
    area = td().find(win().screen)
    v = view()
    check(f"the Tool Settings is a column left of the viewport ({area and area.x}, view {v.x})",
          area is not None and area.x + area.width <= v.x)
    check(f"the right dock lists no Tool Settings tab ({md().stack_tabs()})", 'TOOL_SETTINGS' not in md().stack_tabs())
    redraw()


wait(2)


@step
def s_left_shot():
    shot("gui_issue739_3_left_column.png")
    prefs().tool_settings_tab = False


run()
