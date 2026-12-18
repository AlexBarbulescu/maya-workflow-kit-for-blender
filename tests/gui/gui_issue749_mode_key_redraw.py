"""#749: the component-mode keys (F9 / F10 / F11) redraw the view at once, like Maya: after a face or edge is clicked,
the next mode key draws the view in its new mode with the mouse standing still (nothing else redraws it)."""

import os
import sys

import bpy
from bpy_extras import view3d_utils

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import check, ev, run, setup, step, view3d, win, load_maya_layout, tap  # noqa: E402

GUI_TIMEOUT = 300
S = {"draws": 0}
MODES = {"F9": (True, False, False), "F10": (False, True, False), "F11": (False, False, True)}


def ctx():
    area, r = view3d()
    return bpy.context.temp_override(window=win(), area=area, region=r)


def ob():
    return bpy.data.objects[S["name"]]


def _count():
    S["draws"] += 1


def to_px(co):
    _area, r = view3d()
    p = view3d_utils.location_3d_to_region_2d(r, r.data, ob().matrix_world @ co)
    return r.x + int(round(p.x)), r.y + int(round(p.y))


def click(co):
    x, y = to_px(co)
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
    ev('LEFTMOUSE', 'PRESS', x=x, y=y)
    ev('LEFTMOUSE', 'RELEASE', x=x, y=y)


def park():
    _area, r = view3d()
    ev('MOUSEMOVE', 'NOTHING', x=r.x + 40, y=r.y + 40)


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_cube():
    with ctx():
        bpy.ops.allset.create(kind='CUBE')
        S["name"] = bpy.context.view_layer.objects.active.name
        me = ob().data
        top = max(me.polygons, key=lambda p: p.center.z)
        S["face"] = top.center.copy()
        a, b = top.edge_keys[0]
        S["edge"] = (me.vertices[a].co + me.vertices[b].co) / 2
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.context.scene.tool_settings.mesh_select_mode = (False, False, True)
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.view3d.view_selected()
        bpy.ops.mesh.select_all(action='DESELECT')
    S["handle"] = bpy.types.SpaceView3D.draw_handler_add(_count, (), 'WINDOW', 'POST_PIXEL')


def mode_key(after_click, key):
    """Click a component, park the mouse, let the view settle, then press ``key`` with the mouse standing still."""
    @step
    def s_click():
        click(S[after_click])

    @step
    def s_park():
        park()

    @step
    def s_settled():
        pass

    @step
    def s_key():
        S["before"] = S["draws"]
        S["mode_before"] = tuple(bpy.context.scene.tool_settings.mesh_select_mode)
        tap(key)

    @step
    def s_check():
        mode = tuple(bpy.context.scene.tool_settings.mesh_select_mode)
        drawn = S["draws"] - S["before"]
        check(f"{key} after a click on the {after_click} ({S['mode_before']} -> {mode}) redraws the view "
              f"({drawn} draws)",
              mode == MODES[key] and drawn > 0)


mode_key("face", "F10")      # face -> edge
mode_key("edge", "F9")       # edge -> vertex
mode_key("face", "F11")      # vertex -> face
mode_key("face", "F9")       # face -> vertex
mode_key("edge", "F10")      # vertex -> edge


@step
def s_done():
    bpy.types.SpaceView3D.draw_handler_remove(S["handle"], 'WINDOW')


run()
