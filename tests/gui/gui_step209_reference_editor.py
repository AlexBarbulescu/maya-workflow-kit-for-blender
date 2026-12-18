"""In a real UI: a source scene referenced twice (prop / prop1, the second unloaded), then File > Reference
Editor -> a new window whose Properties area is the kit Reference Editor (Maya menu bar File / Reference / Proxy /
View / Help, icon row, File Particulars, list "propRN srcA.blend" with load check boxes); Reload from the list's
selection; a right-click on a row = Maya's File / Reference / Proxy / View submenus and the row becomes the selected
reference; shot beside Maya's Reference Editor."""

import os
import sys
from importlib import import_module
from pathlib import Path

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, _steps, check, run, setup, step, win, load_maya_layout  # noqa: E402

GUI_TIMEOUT = 200
SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
TMP = Path(__file__).resolve().parents[2] / "tmp" / os.environ.get("ALLSET_SANDBOX", "test_env") / "gui209"
C = {}


def mod(name):
    return import_module(MODULE + name)


def shot(name, window=None):
    if SHOTS:
        with bpy.context.temp_override(window=window or win()):
            bpy.ops.screen.screenshot(filepath=os.path.join(SHOTS, name))


def v3d():
    area = max((a for a in win().screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)
    return area, next(r for r in area.regions if r.type == 'WINDOW')


def redraw():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            a.tag_redraw()


@step
def s_setup():
    setup()
    bpy.ops.allset.make_maya(open_layout=False)
    load_maya_layout()


@step
def s_source():
    bpy.ops.allset.keymap_activate()
    TMP.mkdir(parents=True, exist_ok=True)
    area, region = v3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.allset.create(kind='CUBE')
        bpy.ops.allset.create(kind='SPHERE')
    bpy.data.objects["pSphere1"].location.x = 0.03
    C["src"] = str(TMP / "srcA.blend")
    bpy.ops.wm.save_as_mainfile(filepath=C["src"], copy=True)
    load_maya_layout()


@step
def s_reference():
    bpy.ops.allset.keymap_activate()
    for _ in range(2):
        bpy.ops.allset.create_reference(filepath=C["src"], namespace="prop")
    refs = mod(".operators.references")
    names = [(r.name, refs.node_name(r)) for r in refs.references()]
    check(f"two references like Maya: {names}", names == [("prop", "propRN"), ("prop1", "propRN1")])
    bpy.ops.allset.reference_cmd(action="UNLOAD", reference="prop1")
    bpy.context.window_manager.allset_ref_current = "prop"
    bpy.data.objects["prop:pCube1"].location.z = 0.05
    area, region = v3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        C["open"] = bpy.ops.allset.menu_item(item="File/Reference Editor")


@step
def s_wait():
    redraw()


@step
def s_check():
    re_ = mod(".ui.reference_editor")
    w = re_.find_window(bpy.context)
    check(f"File > Reference Editor opens a window with the kit pane ({C['open']})", w is not None)
    if w is None:
        return
    C["win"] = w
    area = next(a for a in w.screen.areas if re_.is_pane(a))
    check("one area, header hidden (Maya window)", len(w.screen.areas) == 1 and not area.spaces.active.show_region_header)
    ms = mod(".ui.menu_sets")
    ids = [ms.editor_menu_idname("Reference Editor", i) for i in range(5)]
    check("its five menus are registered", all(hasattr(bpy.types, i) for i in ids))
    bpy.ops.allset.reference_cmd(action="RELOAD")
    ob = bpy.data.objects.get("prop:pCube1")
    check(f"Reload from the selected row keeps the edit ({tuple(ob.location) if ob else None})",
          ob is not None and abs(ob.location.z - 0.05) < 1e-6)
    redraw()


@step
def s_wait2():
    redraw()


@step
def s_shot():
    w = C.get("win")
    if w is not None:
        shot("gui_step209_reference_editor.png", w)
    shot("gui_step209_main.png")


def _pane(w):
    re_ = mod(".ui.reference_editor")
    area = next(a for a in w.screen.areas if re_.is_pane(a))
    return area, next(r for r in area.regions if r.type == 'WINDOW')


def _command_under_mouse(w):
    area, region = _pane(w)
    wm = bpy.context.window_manager
    wm.clipboard = ""
    try:
        with bpy.context.temp_override(window=w, screen=w.screen, area=area, region=region):
            bpy.ops.ui.copy_python_command_button()
    except RuntimeError:
        pass
    return wm.clipboard


def s_find_row():
    """Move down the Reference Editor's left third (one probe per tick) until the mouse is on the prop1 row."""
    w = C.get("win")
    if w is None:
        return
    area, region = _pane(w)
    if "y" not in C:
        C["x"] = region.x + int(3.5 * 20 * bpy.context.preferences.system.ui_scale)    # past the load check box
        C["y"] = region.y + region.height - 4
        C["row"] = None
    elif _found(_command_under_mouse(w)):
        C["row"] = (C["x"], C["y"])
        return
    else:
        C["y"] -= 6
        if C["y"] < region.y + 2:
            return
    w.event_simulate(type='MOUSEMOVE', value='NOTHING', x=C["x"], y=C["y"])
    _steps.insert(0, s_find_row)


def _found(command):
    C.setdefault("seen", set()).add(command)
    return "reference_pick" in command and "prop1" in command


step(s_find_row)


@step
def s_rmb_row():
    w, row = C.get("win"), C.get("row")
    check(f"the prop1 row is found in the list ({row}, {sorted(C.get('seen', ()))[:8]})", row is not None)
    if w is None or row is None:
        return
    check("prop is the selected reference before the right-click",
          bpy.context.window_manager.allset_ref_current == "prop")
    w.event_simulate(type='RIGHTMOUSE', value='PRESS', x=row[0], y=row[1])
    w.event_simulate(type='RIGHTMOUSE', value='RELEASE', x=row[0], y=row[1])


@step
def s_rmb_wait():
    redraw()


@step
def s_rmb_check():
    w = C.get("win")
    if w is None or C.get("row") is None:
        return
    check(f"the right-clicked row becomes the selected reference ({bpy.context.window_manager.allset_ref_current})",
          bpy.context.window_manager.allset_ref_current == "prop1")
    shot("gui_reference_editor_row_rmb.png", w)
    w.event_simulate(type='ESC', value='PRESS', x=C["row"][0], y=C["row"][1])
    w.event_simulate(type='ESC', value='RELEASE', x=C["row"][0], y=C["row"][1])


run()
