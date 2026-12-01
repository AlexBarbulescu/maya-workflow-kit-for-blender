"""#588 in a real UI: in component mode the keys 3 / 2 / 1 over the viewport draw the wire and the components on the
smooth surface (3), on the cage (2), and with no preview (1)."""

import os
import sys
from importlib import import_module

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, run, screenshot, setup, step, tap, view3d, win  # noqa: E402

SHOTS = os.path.join(os.environ.get("ALLSET_GUI_SHOTS", ""), "") or None


def _sub():
    return import_module(MODULE + ".operators.display").preview_modifier(bpy.context.object, create=False)


def _kit_draws():
    cc = import_module(MODULE + ".ui.component_colors")
    return cc.state(bpy.context.object, bpy.context.evaluated_depsgraph_get()) is not None


def _shot(name):
    if SHOTS:
        screenshot(os.path.join(SHOTS, f"588_{bpy.app.version_string[:3]}_{name}.png"))


@step
def s_setup():
    setup()
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_mode(type='VERT')
        bpy.ops.mesh.select_all(action='DESELECT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.view3d.view_selected()
        bpy.ops.mesh.select_all(action='DESELECT')


@step
def s_three():
    tap('THREE')


@step
def s_three_check():
    sub = _sub()
    check("3 makes the preview", sub is not None and sub.show_viewport)
    check("3 draws the components on the smooth surface", sub is not None and sub.show_on_cage)
    check("Maya smoothing: no limit surface, border corners kept",
          sub is not None and not sub.use_limit_surface and sub.boundary_smooth == 'PRESERVE_CORNERS')
    check("3: the kit's cage colours step aside for the components on the smooth surface", not _kit_draws())
    _shot("3")
    tap('TWO')


@step
def s_two_check():
    sub = _sub()
    check("2 keeps the preview", sub.show_viewport)
    check("2 draws the components on the cage", not sub.show_on_cage)
    check("2: the kit draws the cage in Maya colours", _kit_draws())
    _shot("2")
    tap('ONE')


@step
def s_one_check():
    check("1 hides the preview", not _sub().show_viewport)


run()
