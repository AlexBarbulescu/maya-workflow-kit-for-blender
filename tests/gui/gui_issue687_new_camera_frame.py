"""#687: a view looking through a new camera (Panels > Perspective > New) draws no camera frame and no gate mask,
like Maya, also while moving the view moves the camera; turning on Resolution Gate shows them."""
import os
import sys
from importlib import import_module

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, run, step, setup, win, load_maya_layout  # noqa: E402


def big():
    a = max((a for a in win().screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)
    return a, next(r for r in a.regions if r.type == 'WINDOW')


@step
def s0():
    setup()
    load_maya_layout()


@step
def s1():
    a, r = big()
    with bpy.context.temp_override(window=win(), area=a, region=r):
        bpy.ops.allset.panel_new_persp()


@step
def s2():
    a, _r = big()
    sp = a.spaces.active
    check(f"looks through the new camera, moving the view moves it ({sp.region_3d.view_perspective}, "
          f"{sp.lock_camera})", sp.region_3d.view_perspective == 'CAMERA' and sp.lock_camera)
    ov = sp.overlay
    check("no Blender camera frame or gate mask", not ov.show_camera_guides and not ov.show_camera_passepartout)
    state = import_module(MODULE + ".ui.panel_state")
    with bpy.context.temp_override(window=win(), area=a, region=_r, space_data=sp):
        state.apply(bpy.context, "RES_GATE")


@step
def s3():
    a, r = big()
    ov = a.spaces.active.overlay
    check("Resolution Gate on: frame and gate mask", ov.show_camera_guides and ov.show_camera_passepartout)
    state = import_module(MODULE + ".ui.panel_state")
    with bpy.context.temp_override(window=win(), area=a, region=r, space_data=a.spaces.active):
        state.apply(bpy.context, "RES_GATE")


@step
def s4():
    a, _r = big()
    ov = a.spaces.active.overlay
    check("Resolution Gate off again: no frame", not ov.show_camera_guides and not ov.show_camera_passepartout)


run()
