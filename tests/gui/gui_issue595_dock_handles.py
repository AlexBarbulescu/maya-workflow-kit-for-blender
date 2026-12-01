"""#595: the Graph Editor keeps its tangent handles when its floating window is docked, torn off or copied
(the kit draws the handles itself and holds Blender's own Show Handles off meanwhile; a copied editor must not take
that held value as the user's). A Graph Editor whose tangents the user hid stays hidden after docking."""

import os
import sys
from importlib import import_module

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, load_maya_layout, run, setup, step, win  # noqa: E402

GUI_TIMEOUT = 200
C = {}


def gh():
    return import_module(MODULE + ".ui.graph_handles")


def others():
    return [w for w in bpy.context.window_manager.windows if w != win()]


def graphs():
    return [a for a in win().screen.areas if a.ui_type == 'FCURVES']


def region(area, kind):
    return next(r for r in area.regions if r.type == kind)


def v3d():
    area = max((a for a in win().screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)
    return area, region(area, 'WINDOW')


def in_window(w, fn, **kw):
    a = w.screen.areas[0]
    with bpy.context.temp_override(window=w, screen=w.screen, area=a, region=region(a, 'WINDOW')):
        return fn(**kw)


def shown(area):
    sp = area.spaces.active
    return gh().owns(sp), gh().shows_handles(sp)


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_open():
    area, reg = v3d()
    with bpy.context.temp_override(window=win(), area=area, region=reg):
        bpy.ops.allset.open_editor(ui_type='FCURVES')


@step
def c_floating():
    new = others()
    check(f"a floating Graph Editor window opened ({len(new)})", len(new) == 1)
    if new:
        C["w"] = new[0]
        check(f"the floating editor shows handles, drawn by the kit {shown(new[0].screen.areas[0])}",
              shown(new[0].screen.areas[0]) == (True, True))


@step
def s_dock():
    if "w" in C:
        C["res"] = in_window(C["w"], bpy.ops.allset.editor_dock, side='LEFT')


@step
def c_docked():
    ge = graphs()
    check(f"docked into the main window ({C.get('res')}, {len(ge)} Graph Editors)", len(ge) == 1)
    if ge:
        check(f"the docked Graph Editor still shows handles {shown(ge[0])}", shown(ge[0]) == (True, True))
        a = ge[0]
        with bpy.context.temp_override(window=win(), screen=win().screen, area=a, region=region(a, 'HEADER')):
            bpy.ops.allset.panel_run(op="allset.panel_tear_off", props='{"copy": false}')


@step
def c_torn_off():
    new = others()
    check(f"Tear Off opened a window ({len(new)})", len(new) == 1)
    if new:
        C["w"] = new[0]
        check(f"the torn-off Graph Editor shows handles {shown(new[0].screen.areas[0])}",
              shown(new[0].screen.areas[0]) == (True, True))
        # the user hides the tangents (Maya View > Tangents > Never) in the floating window
        sp = new[0].screen.areas[0].spaces.active
        gh().set_shows_handles(sp, False)


@step
def s_dock_hidden():
    if "w" in C:
        C["res2"] = in_window(C["w"], bpy.ops.allset.editor_dock, side='RIGHT')


@step
def c_docked_hidden():
    ge = graphs()
    check(f"docked again ({C.get('res2')}, {len(ge)} Graph Editors)", len(ge) == 1)
    if ge:
        check(f"tangents the user hid stay hidden after docking {shown(ge[0])}", shown(ge[0]) == (True, False))
        gh().set_shows_handles(ge[0].spaces.active, True)
        a = ge[0]
        with bpy.context.temp_override(window=win(), screen=win().screen, area=a, region=region(a, 'HEADER')):
            bpy.ops.allset.panel_run(op="allset.panel_tear_off", props='{}')


@step
def c_copy():
    new = others()
    check(f"Tear Off Copy opened a window ({len(new)})", len(new) == 1)
    if new:
        check(f"the copied Graph Editor shows handles {shown(new[0].screen.areas[0])}",
              shown(new[0].screen.areas[0]) == (True, True))
    ge = graphs()
    check("the pane keeps its handles", bool(ge) and shown(ge[0]) == (True, True))


run()
