"""#601: no long axis line across the view while the Move manipulator is dragged.

Blender's own move draws its constraint line through the pivot for as long as it runs. The kit's Move manipulator
drag (allset.manip_move) moves the selection itself while only the mouse moves, so nothing but the manipulator is
drawn. Checked half-way through an X arrow drag and a plane handle drag of pCube1: the kit drag runs and Blender's
transform does not; one screenshot per case when ALLSET_GUI_SHOTS is set. X (grid snap) and J (step snap) held before
the press or pressed during the drag stay in the kit drag too and land pCube1 on whole grid units (1 cm)."""

import os
import sys
from importlib import import_module

import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d, region_2d_to_location_3d
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, run, step, setup, view3d, win, scale, load_maya_layout, screenshot  # noqa: E402

C = {}
SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
STEPS = 6


def mod(name):
    return import_module(f"{MODULE}.{name}")


def k():
    return mod("operators.units").maya_unit()


def redraw():
    for a in win().screen.areas:
        a.tag_redraw()


def screen(world):
    _area, region = view3d()
    p = location_3d_to_region_2d(region, region.data, world)
    return Vector((region.x + p.x, region.y + p.y))


def px_world(at):
    _area, region = view3d()
    p = location_3d_to_region_2d(region, region.data, at)
    w = region_2d_to_location_3d(region, region.data, p + Vector((1, 0)), at)
    return (w - at).length


def handle_point(c, direction, frac):
    length = mod("ui.manipulator").ARROW_PX * bpy.context.preferences.view.gizmo_size / 75.0 * scale()
    return screen(c + Vector(direction) * length * frac * px_world(c))


def in_3d(fn):
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        return fn()


def running():
    return [op.bl_idname for op in win().modal_operators]


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_cube():
    bpy.ops.allset.keymap_activate()
    in_3d(lambda: bpy.ops.allset.create(kind='CUBE'))
    in_3d(lambda: bpy.ops.wm.tool_set_by_id(name="builtin.move"))
    redraw()


def case(name, direction, frac, drag, key=None, when="before"):
    def aim():
        ob = bpy.data.objects["pCube1"]
        ob.location = (0, 0, 0)
        for o in bpy.context.view_layer.objects:
            o.select_set(o is ob)
        bpy.context.view_layer.objects.active = ob
        bpy.context.view_layer.update()
        C["p"] = handle_point(Vector(), direction, frac)
        C["to"] = C["p"] + Vector(drag)
        ev('MOUSEMOVE', 'NOTHING', x=int(C["p"].x), y=int(C["p"].y))
        ev('MOUSEMOVE', 'NOTHING', x=int(C["p"].x) + 1, y=int(C["p"].y))

    def press():
        if key and when == "before":
            ev(key, 'PRESS', x=int(C["p"].x), y=int(C["p"].y))
        ev('LEFTMOUSE', 'PRESS', x=int(C["p"].x), y=int(C["p"].y))

    def mover(i):
        def move():
            q = C["p"] + (C["to"] - C["p"]) * (i / STEPS)
            if key and when == "during" and i == 2:
                ev(key, 'PRESS', x=int(q.x), y=int(q.y))
            ev('MOUSEMOVE', 'NOTHING', x=int(q.x), y=int(q.y))
        return move

    def middle():
        ops = running()
        if SHOTS:
            screenshot(os.path.join(SHOTS, f"gui_issue601_{name}.png"))
        check(f"{name}: the kit drag runs, Blender's move (which draws the axis line) does not ({ops})",
              "ALLSET_OT_manip_move" in ops and not any(o.startswith("TRANSFORM_OT_") for o in ops))

    def release():
        ev('LEFTMOUSE', 'RELEASE', x=int(C["to"].x), y=int(C["to"].y))
        if key:
            ev(key, 'RELEASE', x=int(C["to"].x), y=int(C["to"].y))

    def done():
        got = bpy.data.objects["pCube1"].location
        check(f"{name}: the drag moved pCube1 ({tuple(round(v / k(), 3) for v in got)} cm)", got.length > 0.1 * k())
        if key:
            cm = [v / k() for v in got]
            check(f"{name}: {key} {when} the press lands on whole grid units ({tuple(round(v, 4) for v in cm)} cm)",
                  all(abs(v - round(v)) < 1e-4 for v in cm))
            check(f"{name}: snapping is back off after {key} is released",
                  not bpy.context.scene.tool_settings.use_snap)

    for fn in (aim, press, *[mover(i) for i in range(1, STEPS + 1)], middle, release, done):
        step(fn)


case("x_arrow", (1, 0, 0), 0.75, (90, 0))
case("xz_plane", (1, 0, 1), 0.3, (60, -40))
case("x_arrow_grid_before", (1, 0, 0), 0.75, (90, 0), key='X')
case("x_arrow_grid_during", (1, 0, 0), 0.75, (90, 0), key='X', when="during")
case("xz_plane_grid_during", (1, 0, 1), 0.3, (60, -40), key='X', when="during")
case("x_arrow_step_before", (1, 0, 0), 0.75, (90, 0), key='J')
case("x_arrow_step_during", (1, 0, 0), 0.75, (90, 0), key='J', when="during")

run()
