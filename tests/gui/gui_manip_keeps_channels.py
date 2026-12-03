"""A Move / Scale / Rotate manipulator drag leaves the rotation channels it does not change as they were: pCube1 at
Rotate X 370, Z 200 keeps those numbers (not 10 / -160) after an X arrow Move drag, a Scale centre drag and a Rotate
Z ring middle drag (which changes Z only)."""

import math
import os
import sys
from importlib import import_module

import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d, region_2d_to_location_3d
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, run, step, setup, view3d, win, scale, load_maya_layout  # noqa: E402

C = {}
ROT = (370.0, 0.0, 200.0)


def mod(name):
    return import_module(f"{MODULE}.{name}")


def in_3d(fn):
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        return fn()


def screen(world):
    _area, region = view3d()
    p = location_3d_to_region_2d(region, region.data, world)
    return Vector((region.x + p.x, region.y + p.y))


def px_world(at):
    _area, region = view3d()
    p = location_3d_to_region_2d(region, region.data, at)
    w = region_2d_to_location_3d(region, region.data, p + Vector((1, 0)), at)
    return (w - at).length


def cube():
    return bpy.data.objects["pCube1"]


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_cube():
    bpy.ops.allset.keymap_activate()
    in_3d(lambda: bpy.ops.allset.create(kind='CUBE'))


def drag(name, tool, start, delta, button='LEFTMOUSE', handle=None, changed=()):
    def aim():
        in_3d(lambda: bpy.ops.wm.tool_set_by_id(name=tool))
        ob = cube()
        ob.location = (0, 0, 0)
        ob.scale = (1, 1, 1)
        ob.rotation_euler = [math.radians(v) for v in ROT]
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        if handle:
            mod("operators.manip").HANDLES[handle[0]] = handle[1]
        bpy.context.view_layer.update()
        C["p"] = start()
        ev('MOUSEMOVE', 'NOTHING', x=int(C["p"].x), y=int(C["p"].y))
        ev('MOUSEMOVE', 'NOTHING', x=int(C["p"].x) + 1, y=int(C["p"].y))

    def press():
        ev(button, 'PRESS', x=int(C["p"].x), y=int(C["p"].y))

    def mover(i):
        def mv():
            q = C["p"] + Vector(delta) * (i / 6)
            ev('MOUSEMOVE', 'NOTHING', x=int(q.x), y=int(q.y))
        return mv

    def release():
        q = C["p"] + Vector(delta)
        ev(button, 'RELEASE', x=int(q.x), y=int(q.y))

    def done():
        ob = cube()
        rot = [round(math.degrees(v), 3) for v in ob.rotation_euler]
        moved = (ob.location.length > 1e-6 or (ob.scale - Vector((1, 1, 1))).length > 1e-6
                 or abs(rot[2] - ROT[2]) > 1e-3)
        check(f"{name}: the drag changed pCube1 ({tuple(round(v, 4) for v in ob.location)}, "
              f"{tuple(round(v, 4) for v in ob.scale)}, {rot})", moved)
        keep = [k for k in range(3) if k not in changed]
        check(f"{name}: Rotate {'/'.join('XYZ'[k] for k in keep)} stay {[ROT[k] for k in keep]} ({rot})",
              all(abs(rot[k] - ROT[k]) < 1e-3 for k in keep))

    for fn in (aim, press, *[mover(i) for i in range(1, 7)], release, done):
        step(fn)


def x_arrow():
    length = mod("ui.manipulator").ARROW_PX * bpy.context.preferences.view.gizmo_size / 75.0 * scale()
    c = Vector()
    frame = in_3d(lambda: mod("ui.manipulator_frame").pivot_frame(bpy.context, 'TRANSLATE'))[1]
    axis = frame.to_3x3().col[0].normalized()
    return screen(c + axis * length * 0.75 * px_world(c))


drag("move_x_arrow", "builtin.move", x_arrow, (60, 20))
drag("scale_centre", "builtin.scale", lambda: screen(Vector()), (60, 0))
drag("rotate_mmb_z", "builtin.rotate", lambda: screen(Vector()) + Vector((40, -200)), (120, 30),
     button='MIDDLEMOUSE', handle=('ROTATE', {"constraint_axis": (False, False, True), "orient_type": 'GLOBAL',
                                             "orient_axis": 'Z'}), changed=(2,))

run()
