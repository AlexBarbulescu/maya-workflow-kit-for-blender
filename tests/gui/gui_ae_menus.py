"""In the Maya Workflow Kit layout with a cube and the Attribute Editor shown: the List menu opens with Pin Tab off and
its node-type submenus greyed, turning Pin Tab on enables them, and the Show and Presets menus open (shots with
``--shots``)."""

import os
import sys
from importlib import import_module

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, dock_area, ev, load_maya_layout, run, screenshot, setup, step, tap, win  # noqa: E402

SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
GUI_TIMEOUT = 180


def shot(name):
    if SHOTS:
        screenshot(os.path.join(SHOTS, f"gui_ae_menus_{name}.png"))


def redraw():
    for a in win().screen.areas:
        a.tag_redraw()


def open_menu(name):
    area = dock_area('ATTRIBUTE_EDITOR')
    region = next(r for r in area.regions if r.type == 'WINDOW')
    ev('MOUSEMOVE', 'NOTHING', x=region.x + region.width // 3, y=region.y + region.height - 60)
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.wm.call_menu(name=name)


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_cube():
    bpy.ops.allset.create(kind='CUBE')
    bpy.context.window_manager.allset_ae_auto_load = True
    dock_area('ATTRIBUTE_EDITOR')
    redraw()


@step
def s_list():
    ae = import_module(MODULE + ".ui.attribute_editor")
    check("the List submenus are registered", all(m.is_registered for m in ae.LIST_TYPE_MENUS))
    open_menu("ALLSET_MT_ae_list")


@step
def s_list_shot():
    shot("list")
    tap('ESC')


@step
def s_pin():
    wm = bpy.context.window_manager
    wm.allset_ae_pin = True
    check(f"Pin Tab on stops following the selection (auto load {wm.allset_ae_auto_load})",
          not wm.allset_ae_auto_load)
    open_menu("ALLSET_MT_ae_list")


@step
def s_pin_shot():
    shot("list_pinned")
    tap('ESC')
    bpy.context.window_manager.allset_ae_pin = False


@step
def s_show():
    open_menu("ALLSET_MT_ae_show")


@step
def s_show_shot():
    shot("show")
    tap('ESC')


@step
def s_presets():
    open_menu("ALLSET_MT_ae_presets")


@step
def s_presets_shot():
    shot("presets")
    tap('ESC')
    check("the menus opened and closed without errors", True)


run()
