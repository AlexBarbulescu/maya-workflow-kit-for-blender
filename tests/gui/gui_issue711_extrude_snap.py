"""#711: the extrude manipulator snaps like the Move manipulator. Top face -> Ctrl+E, then drags of the blue Local
Translate Z arrow: with the Status Line grid snap on the cap lands on a world grid line; with snapping off, X
pressed during the drag snaps it from then on; with point snap on the cap goes to the height of the vertex drawn
nearest the mouse (kept on the arrow); a plain drag follows the mouse. Each drag is taken back with one Ctrl+Z."""

import math
import os
import sys
from importlib import import_module

import bmesh
import bpy
from bpy_extras import view3d_utils
from mathutils import Euler, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import check, ev, run, setup, step, view3d, win  # noqa: E402

C = {}
TARGET_Z = 1.6      # the top of the second cube: a point snap target off the grid


def mod(name):
    return import_module(sys.modules["sim"].MODULE + name)


def cube():
    return bpy.data.objects["Cube"]


def rec():
    return mod(".operators.extrude").active(bpy.context)[1]


def cap_z():
    r = rec()
    bm = bmesh.from_edit_mesh(cube().data)
    bm.verts.ensure_lookup_table()
    mw = cube().matrix_world
    return max((mw @ bm.verts[i].co).z for i in r.cap_verts)


def redraw():
    for a in win().screen.areas:
        a.tag_redraw()


def v3d_ctx():
    area, region = view3d()
    return bpy.context.temp_override(window=win(), area=area, region=region, space_data=area.spaces.active)


def to_window(co):
    area, region = view3d()
    p = view3d_utils.location_3d_to_region_2d(region, area.spaces.active.region_3d, co)
    return region.x + round(p.x), region.y + round(p.y)


def arrow_point(frac):
    """Window point ``frac`` arrow units up the Local Translate Z arrow, and the arrow's screen direction."""
    area, region = view3d()
    in_view = mod(".ui.in_view")
    with v3d_ctx():
        ob, r = in_view.record(bpy.context)
        c, axes, _k = in_view.manip_frame(ob, r)
        upx = in_view.unit_px(bpy.context)
    rv3d = area.spaces.active.region_3d
    p0 = view3d_utils.location_3d_to_region_2d(region, rv3d, c)
    w = view3d_utils.region_2d_to_location_3d(region, rv3d, p0 + Vector((1, 0)), c) - c
    p = view3d_utils.location_3d_to_region_2d(region, rv3d, c + axes.col[2] * upx * w.length * frac)
    return region.x + round(p.x), region.y + round(p.y), (p - p0).normalized()


def snapping(on, elements=('GRID',)):
    ts = bpy.context.scene.tool_settings
    ts.use_snap = on
    ts.snap_elements = set(elements)
    ts.use_snap_translate = True


@step
def s_setup():
    C["x"], C["y"] = setup()
    area, _region = view3d()
    rv3d = area.spaces.active.region_3d
    rv3d.view_perspective = 'PERSP'
    rv3d.view_rotation = Euler((math.radians(70), 0, math.radians(30))).to_quaternion()
    rv3d.view_location = (1.0, 0, 1.3)
    rv3d.view_distance = 9.0
    with v3d_ctx():
        bpy.ops.mesh.primitive_cube_add(size=0.4, location=(2.0, 0.0, TARGET_Z - 0.2))
    bpy.context.active_object.name = "Target"
    for ob in bpy.context.view_layer.objects:
        ob.select_set(False)
    bpy.context.view_layer.objects.active = cube()
    cube().select_set(True)
    with v3d_ctx():
        bpy.ops.object.mode_set('EXEC_DEFAULT', True, mode='EDIT')
    bpy.context.scene.tool_settings.mesh_select_mode = (False, False, True)
    bm = bmesh.from_edit_mesh(cube().data)
    for f in bm.faces:
        f.select_set(f.normal.z > 0.9)
    bm.select_flush_mode()
    bmesh.update_edit_mesh(cube().data)
    snapping(False)
    ev('MOUSEMOVE', 'NOTHING', x=C["x"] - 300, y=C["y"] - 200)
    redraw()


@step
def s_ctrl_e():
    ev('E', 'PRESS', ctrl=True)
    ev('E', 'RELEASE', ctrl=True)


@step
def s_extruded():
    r = rec()
    check(f"Ctrl+E = polyExtrudeFace1 (got {r and r.name})", r is not None and r.name == "polyExtrudeFace1")
    redraw()


def drag_case(name, dist_px, before=None, key=None, to=None, want=None):
    """A drag of the Z arrow by ``dist_px`` along it (or to the window point of world ``to``), ``before`` run
    first, ``key`` pressed after the press and let go of after the release; ``want(z)`` checks the cap height."""
    G = {}

    @step
    def s_hover():
        if before:
            before()
        x, y, d = arrow_point(0.5)
        if to is not None:
            ex, ey = to_window(to)
        else:
            ex, ey = x + round(d.x * dist_px), y + round(d.y * dist_px)
        G.update(x=x, y=y, ex=ex, ey=ey)
        ev('MOUSEMOVE', 'NOTHING', x=x, y=y)

    @step
    def s_press():
        ev('LEFTMOUSE', 'PRESS', x=G["x"], y=G["y"])
        if key:
            ev(key, 'PRESS')

    @step
    def s_moves():
        for i in range(1, 9):
            ev('MOUSEMOVE', 'NOTHING', x=G["x"] + round((G["ex"] - G["x"]) * i / 8),
               y=G["y"] + round((G["ey"] - G["y"]) * i / 8))

    @step
    def s_release():
        ev('LEFTMOUSE', 'RELEASE', x=G["ex"], y=G["ey"])
        if key:
            ev(key, 'RELEASE')

    @step
    def s_check():
        z = cap_z()
        r = rec()
        check(f"{name} (cap z {z:.4f}, ltz {r and r.params['local_translate_z']})", want(z))
        ev('MOUSEMOVE', 'NOTHING', x=C["x"] - 300, y=C["y"] - 200)

    @step
    def s_undo():
        snapping(False)
        ev('Z', 'PRESS', ctrl=True)
        ev('Z', 'RELEASE', ctrl=True)

    @step
    def s_undone():
        check(f"one Ctrl+Z takes the {name.split(':')[0]} drag back (cap z {cap_z():.4f})", abs(cap_z() - 1.0) < 1e-4)


def on_grid(z):
    return z > 1.5 and abs(z - round(z)) < 1e-4


drag_case("plain: the cap follows the mouse, off the grid", 70,
          want=lambda z: z > 1.3 and abs(z - round(z)) > 1e-3)
drag_case("Status Line grid snap: the cap on a world grid line", 70, before=lambda: snapping(True), want=on_grid)
drag_case("X pressed during the drag: the cap on a world grid line", 70, key='X', want=on_grid)
drag_case("point snap: the cap at the height of the vertex nearest the mouse", 0,
          before=lambda: snapping(True, ('VERTEX',)), to=Vector((1.8, 0.2, TARGET_Z)),
          want=lambda z: abs(z - TARGET_Z) < 1e-4)


@step
def s_end():
    snapping(False)


run()
