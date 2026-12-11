"""#705 in a real UI: Maya -> Blender -> Maya keeps the Maya layout whole, the Status Line and Shelf rows stay the
Status Line and the Shelf (no plain Image Editors in their place): with the UV Editor open in its own window
(Windows > UV Editor), from the UV Editing workspace (which is the one shown again, like Maya reopening the last
workspace), straight back before the clean-up ran, in a saved file opened again, and from Blender's own UV Editing
tab. Both ways into the Maya layout: a Blender scene switched to Maya, and a new Maya scene."""

import os
import sys
from importlib import import_module

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, run, setup, step, win, load_maya_layout  # noqa: E402

C = {}
STRIPS = (".AllsetStrip", ".AllsetShelf")


def sw():
    return import_module(MODULE + ".switch")


def windows():
    return list(bpy.context.window_manager.windows)


def strip_rows(window):
    """Mask names of the two top Image Editors of ``window``'s screen (Status Line above the Shelf)."""
    rows = sorted((a for a in window.screen.areas if a.type == 'IMAGE_EDITOR' and a.ui_type != 'UV'),
                  key=lambda a: -a.y)[:2]
    return tuple(getattr(getattr(a.spaces.active, "mask", None), "name", None) for a in rows)


def state(tag):
    print(tag, "windows", [(w.workspace.name, w.screen.name, len(w.screen.areas)) for w in windows()],
          "workspaces", [w.name for w in bpy.data.workspaces], "masks", [m.name for m in bpy.data.masks], flush=True)


def open_uv():
    w = win()
    area = next(a for a in w.screen.areas if a.type == 'VIEW_3D')
    region = next(r for r in area.regions if r.type == 'WINDOW')
    with bpy.context.temp_override(window=w, area=area, region=region):
        bpy.ops.allset.open_editor(ui_type='UV')


def close_extra_windows():
    for w in windows()[1:]:
        with bpy.context.temp_override(window=w):
            bpy.ops.wm.window_close()


def ws_mod():
    return import_module(MODULE + ".ui.workspaces")


def round_trip(name, workspace=None, fast=False, saved=False):
    """Steps: open the UV Editor window (or show Maya workspace ``workspace``), Blender, Maya, check (each one tick
    apart)."""
    def s_open():
        C["n"] = len(windows())
        check(f"{name}: the Maya layout shows its Status Line and Shelf ({strip_rows(win())})",
              strip_rows(win()) == STRIPS)
        if workspace:
            with bpy.context.temp_override(window=win()):
                ws_mod().activate(bpy.context, win(), workspace)
        else:
            open_uv()

    def s_save():
        if saved:             # saved with the UV Editor window open, opened again (the windows come back)
            path = os.path.join(os.environ["BLENDER_USER_CONFIG"], "..", "issue705.blend")
            bpy.ops.wm.save_as_mainfile(filepath=path)
            bpy.ops.wm.open_mainfile(filepath=path)

    def s_reopened():
        if saved:
            state(name + " reopened")

    def s_blender():
        if workspace:
            check(f"{name}: {workspace} shown with its Status Line and Shelf ({win().workspace.name}, "
                  f"{strip_rows(win())})", strip_rows(win()) == STRIPS)
        else:
            check(f"{name}: the UV Editor opened in a window of its own ({len(windows())} windows)",
                  len(windows()) == C["n"] + 1)
        state(name + " before Blender")
        sw().set_mode(False)

    def s_wait1():
        if fast:              # straight back, before the left layout's deferred clean-up has run
            sw().set_mode(True)

    def s_wait2():
        state(name + " in Blender")

    def s_maya():
        if not fast:
            sw().set_mode(True)

    def s_wait3():
        pass

    def s_check():
        state(name + " back in Maya")
        check(f"{name}: back in Maya, the window shows a Maya workspace ({win().workspace.name})",
              sw().is_maya_workspace(win().workspace))
        check(f"{name}: the Status Line and Shelf rows are themselves again ({strip_rows(win())})",
              strip_rows(win()) == STRIPS)
        if workspace:
            shown = sw().template_of(win().workspace)
            check(f"{name}: the Maya workspace left ({workspace}) is the one shown again ({shown})",
                  shown == workspace)
            with bpy.context.temp_override(window=win()):
                ws_mod().activate(bpy.context, win(), "General")      # the next rounds start in Maya Classic
        close_extra_windows()

    for fn in (s_open, s_save, s_reopened, s_blender, s_wait1, s_wait2, s_maya, s_wait3, s_check):
        fn.__name__ = f"{fn.__name__}_{name}"
        step(fn)


@step
def s_setup():
    setup()                 # Maya mode on, the factory Blender layout


@step
def s_off():
    sw().set_mode(False)


@step
def s_on():
    sw().set_mode(True)     # the switch appends the Maya layout to the Blender scene


round_trip("switched")
round_trip("uv_workspace", "UV Editing")
round_trip("fast", fast=True)
round_trip("saved", saved=True)


@step
def s_blender_uv_editing():
    sw().set_mode(False)


@step
def s_blender_uv_editing_tab():
    state("blender_uv before tab")
    win().workspace = bpy.data.workspaces["UV Editing"]       # Blender's own UV Editing tab


@step
def s_blender_uv_editing_maya():
    state("blender_uv on tab")
    sw().set_mode(True)


@step
def s_blender_uv_editing_wait():
    pass


@step
def s_blender_uv_editing_check():
    state("blender_uv in Maya")
    check(f"blender_uv: from Blender's UV Editing tab into Maya, the Status Line and Shelf rows ({strip_rows(win())})",
          strip_rows(win()) == STRIPS)
    sw().set_mode(False)


@step
def s_blender_uv_editing_wait2():
    state("blender_uv in Blender again")


@step
def s_blender_uv_editing_maya2():
    sw().set_mode(True)


@step
def s_blender_uv_editing_wait3():
    pass


@step
def s_blender_uv_editing_check2():
    state("blender_uv in Maya again")
    check(f"blender_uv: second time, the Status Line and Shelf rows ({strip_rows(win())})", strip_rows(win()) == STRIPS)


@step
def s_new_maya_scene():
    load_maya_layout()


round_trip("new_scene")

run()
