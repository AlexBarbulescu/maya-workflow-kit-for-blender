"""#597: V point snap while dragging one Move manipulator axis.

Maya Workflow Kit cm template, pCube1 at the origin and pCube2 at x = 3 cm, Move tool. The X arrow is dragged to the
screen position of a pCube2 corner (off the X axis): pCube1 (or its selected vertex) ends on that corner's x, its y
and z unchanged. Cases: V held before the press, V pressed during the drag (and the centre handle the same way), and
a selected vertex of pCube1 in component mode; a plain drag stays on the arrow; one undo takes each drag back."""

import os
import sys
from importlib import import_module

import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d, region_2d_to_location_3d
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, run, step, setup, view3d, win, scale, load_maya_layout  # noqa: E402

C = {}
STEPS = 12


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


def arrow_world(c, frac):
    length = mod("ui.manipulator").ARROW_PX * bpy.context.preferences.view.gizmo_size / 75.0 * scale()
    return c + Vector((1, 0, 0)) * length * frac * px_world(c)


def arrow_point(c, frac):
    return screen(arrow_world(c, frac))


def hover(p):
    ev('MOUSEMOVE', 'NOTHING', x=int(p.x), y=int(p.y))
    ev('MOUSEMOVE', 'NOTHING', x=int(p.x) + 1, y=int(p.y))


def cubes():
    return bpy.data.objects["pCube1"], bpy.data.objects["pCube2"]


def in_3d(fn):
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        return fn()


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_cubes():
    bpy.ops.allset.keymap_activate()
    in_3d(lambda: (bpy.ops.allset.create(kind='CUBE'), bpy.ops.allset.create(kind='CUBE')))
    _a, b = cubes()
    b.location = (3 * k(), 0, 0)
    in_3d(lambda: bpy.ops.wm.tool_set_by_id(name="builtin.move"))
    redraw()


def moving_point():
    """World position the manipulator moves: pCube1's origin, or its selected vertex in component mode."""
    a, _b = cubes()
    if a.mode == 'EDIT':
        a.update_from_editmode()
        v = next(v for v in a.data.vertices if v.select)
        return a.matrix_world @ v.co
    return a.matrix_world.translation.copy()


def case(name, handle="arrow", v_when="before", component=False, own=False, blender=False, far=0):
    def prepare():
        a, b = cubes()
        if bpy.context.mode != 'OBJECT':
            in_3d(lambda: bpy.ops.object.mode_set(mode='OBJECT'))
        a.location = (0, 0, 0)
        a.data.vertices[0].co = (-0.5 * k(), -0.5 * k(), -0.5 * k())   # the corner the earlier cases moved
        for o in bpy.context.view_layer.objects:
            o.select_set(o is a)
        bpy.context.view_layer.objects.active = a
        if component:
            for i, v in enumerate(a.data.vertices):
                v.select = i == 0
            in_3d(lambda: bpy.ops.object.mode_set(mode='EDIT'))
            bpy.context.scene.tool_settings.mesh_select_mode = (True, False, False)
        ts = bpy.context.scene.tool_settings
        # blender=True: snapping on with Affect Move off = Blender's own transform runs the same drag, unsnapped
        ts.use_snap, ts.use_snap_translate = (True, False) if blender else (False, True)
        bpy.context.view_layer.update()
        in_3d(lambda: bpy.ops.ed.undo_push(message="597 case"))     # the state one undo after the drag goes back to
        redraw()

    def aim():
        a, b = cubes()
        _area, region = view3d()
        eye = region.data.view_matrix.inverted().translation
        C["start"] = moving_point()
        if own:     # another corner of the edited mesh itself, off the drag axis, with a different x
            a.update_from_editmode()
            corners = [a.matrix_world @ v.co for v in a.data.vertices if not v.select
                       and abs((a.matrix_world @ v.co).x - C["start"].x) > 0.5 * k()]
        else:
            corners = [b.matrix_world @ v.co for v in b.data.vertices]
        C["target"] = min(corners, key=lambda p: (p - eye).length)
        C["p"] = arrow_point(C["start"], 0.75) if handle == "arrow" else screen(C["start"])
        C["p_world"] = arrow_world(C["start"], 0.75)
        C["to"] = screen(C["target"])
        if v_when == "none":     # a plain drag goes along the arrow on screen, past its tip
            C["to"] = arrow_point(C["start"], 4.0) + Vector((0.0, 6.0))
        if far:     # the mouse ends far from every vertex: the vertex drawn nearest it is still the one (no radius)
            C["to"] = C["to"] + Vector((0.0, -far))
            C["target"] = min((b.matrix_world @ v.co for v in b.data.vertices),
                              key=lambda p: (screen(p) - C["to"]).length)
        hover(C["p"])

    def press():
        if v_when == "before":
            ev('V', 'PRESS', x=int(C["p"].x), y=int(C["p"].y))
        ev('LEFTMOUSE', 'PRESS', x=int(C["p"].x), y=int(C["p"].y))

    def mover(i):
        def move():
            q = C["p"] + (C["to"] - C["p"]) * (i / STEPS)
            if v_when == "during" and i == 3:
                ev('V', 'PRESS', x=int(q.x), y=int(q.y))
            ev('MOUSEMOVE', 'NOTHING', x=int(q.x), y=int(q.y))
            if i == STEPS and v_when != "none" and not blender:
                # #601: V snapping stays in the kit drag; Blender's move (which draws its axis line) never starts
                ops = [op.bl_idname for op in win().modal_operators]
                check(f"{name}: the kit drag snaps, Blender's move does not run ({ops})",
                      "ALLSET_OT_manip_move" in ops and not any(o.startswith("TRANSFORM_OT_") for o in ops))
        return move

    def release():
        ev('LEFTMOUSE', 'RELEASE', x=int(C["to"].x), y=int(C["to"].y))
        if v_when != "none":
            ev('V', 'RELEASE', x=int(C["to"].x), y=int(C["to"].y))

    def done():
        got = moving_point()
        s, t = C["start"], C["target"]
        if v_when == "none":     # no snapping: along the arrow only, where Blender's own transform puts it
            key = "plain" + ("_vertex" if component else "")
            if not blender:
                C[key] = got.copy()
                check(f"{name}: a plain arrow drag moves along X only ({tuple(round(v / k(), 3) for v in got)} cm)",
                      abs(got.y - s.y) < 1e-6 and abs(got.z - s.z) < 1e-6 and abs(got.x - s.x) > 0.1 * k())
            else:
                check(f"{name}: Blender's transform ends where the kit drag ended "
                      f"({tuple(round(v / k(), 4) for v in got)} vs {tuple(round(v / k(), 4) for v in C[key])} cm)",
                      (got - C[key]).length < 1e-3 * k())
                bpy.context.scene.tool_settings.use_snap = False
                bpy.context.scene.tool_settings.use_snap_translate = True
            return
        want = Vector((t.x, s.y, s.z)) if handle == "arrow" else t
        check(f"{name}: V {v_when} the press, {handle}{' (vertex)' if component else ''} ends on the corner"
              f"{' x' if handle == 'arrow' else ''} ({tuple(round(v / k(), 3) for v in got)} cm, "
              f"want {tuple(round(v / k(), 3) for v in want)})", (got - want).length < 1e-5)

    def undo():
        in_3d(lambda: bpy.ops.ed.undo())
        got = moving_point()
        check(f"{name}: one undo puts it back ({tuple(round(v / k(), 3) for v in got)} cm)",
              (got - C["start"]).length < 1e-5)

    for fn in (prepare, aim, press, *[mover(i) for i in range(1, STEPS + 1)], release, done, undo):
        step(fn)


case("arrow_plain", v_when="none")
case("arrow_plain_blender", v_when="none", blender=True)
case("vertex_arrow_plain", v_when="none", component=True)
case("vertex_arrow_plain_blender", v_when="none", component=True, blender=True)
case("own_vertex_arrow_v_before", component=True, own=True)
case("own_vertex_centre_v_before", handle="centre", component=True, own=True)
case("arrow_v_before")
case("arrow_v_during", v_when="during")
case("centre_v_during", handle="centre", v_when="during")
case("vertex_arrow_v_before", component=True)
case("vertex_arrow_v_during", v_when="during", component=True)
case("arrow_v_during_far", v_when="during", far=120)
case("centre_v_before_far", handle="centre", far=120)

run()
