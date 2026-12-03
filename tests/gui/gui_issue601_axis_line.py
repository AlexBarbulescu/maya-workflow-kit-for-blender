"""#601: no long axis line across the view while the Move manipulator is dragged.

Blender's own move draws its constraint line through the pivot for as long as it runs. The kit's Move manipulator
drag (allset.manip_move) moves the selection itself, so nothing but the manipulator is drawn. Checked half-way
through each drag: the kit drag runs and Blender's transform does not; one screenshot per case when ALLSET_GUI_SHOTS
is set. Cases: a plain X arrow / plane handle drag; X (grid) and J (step) held before the press or pressed during
the drag; C (curve) pressed during the drag onto another cube's edge; a Status Line snap button turned on; Ctrl held
at the press or pressed during the drag (it snaps; at the press on an axis it moves in the plane of the other two
axes instead); Shift during the drag (a tenth of the speed); the middle drag along the active handle; X / J in the front orthographic view (the grid
step follows the zoom) and on a handle frame turned 30 degrees (Local). Where the kit drag snaps, the result is the
same as Blender's own move with that snapping (same mouse path). Alt+LMB on a handle tumbles the camera, no move."""

import math
import os
import sys
from importlib import import_module

import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d, region_2d_to_location_3d
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, run, step, setup, view3d, win, scale, load_maya_layout, screenshot  # noqa: E402

C = {}
SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
STEPS = 6
TURN = math.radians(30.0)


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


def ts():
    return bpy.context.scene.tool_settings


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
    in_3d(lambda: bpy.ops.allset.create(kind='CUBE'))      # pCube2: the C (curve snap) target, out of the way
    bpy.data.objects["pCube2"].location = (0, 0, -50 * k())
    in_3d(lambda: bpy.ops.wm.tool_set_by_id(name="builtin.move"))
    C["view"] = in_3d(lambda: bpy.context.region_data.view_matrix.copy())
    redraw()


# --- scene states a case starts from -------------------------------------------------------------------------

def orient(kind):
    slots = bpy.context.scene.transform_orientation_slots
    slots[0].type = kind
    slots[mod("ui.manipulator_frame").SLOT['TRANSLATE']].type = 'DEFAULT'


def plain():
    orient('GLOBAL')
    cube().rotation_euler = (0, 0, 0)
    rv3d = in_3d(lambda: bpy.context.region_data)
    if rv3d.view_perspective != 'PERSP' or rv3d.view_matrix != C["view"]:
        rv3d.view_perspective = 'PERSP'
        rv3d.view_matrix = C["view"]
    s = ts()
    s.use_snap = False
    s.snap_elements = {'INCREMENT'}
    s.use_snap_grid_absolute = False


def front():
    plain()
    in_3d(lambda: bpy.ops.view3d.view_axis(type='FRONT'))


def turned():
    plain()
    orient('LOCAL')
    cube().rotation_euler = (0, 0, TURN)


def edge_target():
    """pCube2 with a vertical edge on the X axis right under where the X arrow drag ends."""
    plain()
    cube().location = (0, 0, 0)
    bpy.context.view_layer.update()
    to = handle_point(Vector(), (1, 0, 0), 0.75) + Vector((90, 0))
    lo, hi = 0.0, 100.0 * k()
    for _ in range(60):                     # the X axis point drawn under the mouse
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if screen(Vector((mid, 0, 0))).x < to.x else (lo, mid)
    x = round(lo / k(), 1) * k()
    C["edge_x"] = x
    half = 0.5 * cube().dimensions.x
    bpy.data.objects["pCube2"].location = (x + half, half, 0)


def status_grid():
    plain()
    in_3d(lambda: bpy.ops.allset.snap_toggle(snap='GRID'))


def status_off():
    if ts().use_snap:
        in_3d(lambda: bpy.ops.allset.snap_toggle(snap='GRID'))


def active_x():
    """The X arrow is the active handle (what a click on it makes it) for the middle drag."""
    plain()
    mod("operators.manip").HANDLES['TRANSLATE'] = {"constraint_axis": (True, False, False), "orient_type": 'GLOBAL'}


def far_target():
    bpy.data.objects["pCube2"].location = (0, 0, -50 * k())


# --- one drag ------------------------------------------------------------------------------------------------

def case(name, direction, frac, drag, key=None, when="before", prep=plain, mods=(), button='LEFTMOUSE',
         expect="kit", checks=None, after=None):
    """A drag of pCube1 from the handle at ``direction`` (world, from the pivot) by ``drag`` px. ``key`` pressed
    before the press or during the drag; ``mods`` (e.g. 'ctrl') held from the press on; ``expect``: "kit" (the kit
    drag runs, no Blender transform), "none" (nothing moves the cube)."""
    kw = {m: True for m in mods}

    def ready():
        prep()                      # its own step: the manipulator draws the new view / frame before the press
        cube().location = (0, 0, 0)
        redraw()

    def aim():
        ob = cube()
        ob.location = (0, 0, 0)
        for o in bpy.context.view_layer.objects:
            o.select_set(o is ob)
        bpy.context.view_layer.objects.active = ob
        bpy.context.view_layer.update()
        redraw()
        d = Vector(direction)
        if prep is turned:
            d = Matrix.Rotation(TURN, 3, 'Z') @ d
        C["p"] = handle_point(Vector(), d, frac)
        C["to"] = C["p"] + Vector(drag)
        ev('MOUSEMOVE', 'NOTHING', x=int(C["p"].x), y=int(C["p"].y))
        ev('MOUSEMOVE', 'NOTHING', x=int(C["p"].x) + 1, y=int(C["p"].y))

    def press():
        if key and when == "before":
            ev(key, 'PRESS', x=int(C["p"].x), y=int(C["p"].y))
        if 'ctrl' in mods:
            ev('LEFT_CTRL', 'PRESS', x=int(C["p"].x), y=int(C["p"].y), ctrl=True)
        if 'alt' in mods:
            ev('LEFT_ALT', 'PRESS', x=int(C["p"].x), y=int(C["p"].y), alt=True)
        ev(button, 'PRESS', x=int(C["p"].x), y=int(C["p"].y), **kw)

    def mover(i):
        def move():
            q = C["p"] + (C["to"] - C["p"]) * (i / STEPS)
            if key and when == "during" and i == 2:
                ev(key, 'PRESS', x=int(q.x), y=int(q.y), **kw)
            ev('MOUSEMOVE', 'NOTHING', x=int(q.x), y=int(q.y), **kw)
        return move

    def middle():
        ops = running()
        if SHOTS:
            screenshot(os.path.join(SHOTS, f"gui_issue601_{name}.png"))
        if expect == "kit":
            check(f"{name}: the kit drag runs, Blender's move (which draws the axis line) does not ({ops})",
                  "ALLSET_OT_manip_move" in ops and not any(o.startswith("TRANSFORM_OT_") for o in ops))
        else:
            check(f"{name}: no move runs ({ops})",
                  "ALLSET_OT_manip_move" not in ops and not any(o.startswith("TRANSFORM_OT_") for o in ops))

    def release():
        ev(button, 'RELEASE', x=int(C["to"].x), y=int(C["to"].y), **kw)
        if key:
            ev(key, 'RELEASE', x=int(C["to"].x), y=int(C["to"].y), **kw)
        if 'ctrl' in mods:
            ev('LEFT_CTRL', 'RELEASE', x=int(C["to"].x), y=int(C["to"].y))
        if 'alt' in mods:
            ev('LEFT_ALT', 'RELEASE', x=int(C["to"].x), y=int(C["to"].y))

    def done():
        got = cube().location.copy()
        C[name] = got
        if expect == "none":
            check(f"{name}: pCube1 did not move ({tuple(round(v / k(), 3) for v in got)} cm)", got.length < 1e-6)
        else:
            check(f"{name}: the drag moved pCube1 ({tuple(round(v / k(), 3) for v in got)} cm)",
                  got.length > 0.01 * k())
        for label, ok in (checks(got) if checks else ()):
            check(f"{name}: {label}", ok)
        if key:
            check(f"{name}: snapping is back off after {key} is released", not ts().use_snap)
        if after:
            after()
        plain()

    fns = [ready, aim, press, *[mover(i) for i in range(1, STEPS + 1)], middle,
                                                   release, done]
    for fn in fns:
        step(fn)


def blender_ref(name, direction, frac, drag, elements, prep=plain, absolute=False, constraint=(True, False, False)):
    """The same mouse path run by Blender's own move with ``elements`` snapping, started where the kit drag starts
    (the first move past the drag threshold): pCube1's location is kept as C["ref_<name>"]."""
    def ready():
        prep()
        cube().location = (0, 0, 0)
        redraw()

    def aim():
        ob = cube()
        ob.location = (0, 0, 0)
        for o in bpy.context.view_layer.objects:
            o.select_set(o is ob)
        bpy.context.view_layer.objects.active = ob
        bpy.context.view_layer.update()
        d = Vector(direction)
        if prep is turned:
            d = Matrix.Rotation(TURN, 3, 'Z') @ d
        C["p"] = handle_point(Vector(), d, frac)
        C["to"] = C["p"] + Vector(drag)
        q = C["p"] + (C["to"] - C["p"]) * (1 / STEPS)
        ev('MOUSEMOVE', 'NOTHING', x=int(q.x), y=int(q.y))
        s = ts()
        s.snap_elements = elements
        s.snap_target = 'CENTER'
        s.use_snap_translate = True
        s.use_snap_grid_absolute = absolute
        s.use_snap = True

    def start():
        otype = mod("ui.manipulator_frame").slot_type(bpy.context.scene, 'TRANSLATE')
        in_3d(lambda: bpy.ops.transform.translate('INVOKE_DEFAULT', constraint_axis=constraint, orient_type=otype))

    def mover(i):
        def move():
            q = C["p"] + (C["to"] - C["p"]) * (i / STEPS)
            ev('MOUSEMOVE', 'NOTHING', x=int(q.x), y=int(q.y))
        return move

    def confirm():
        ev('LEFTMOUSE', 'PRESS', x=int(C["to"].x), y=int(C["to"].y))
        ev('LEFTMOUSE', 'RELEASE', x=int(C["to"].x), y=int(C["to"].y))

    def keep():
        C["ref_" + name] = cube().location.copy()
        print("GUI ref", name, tuple(round(v / k(), 5) for v in C["ref_" + name]), flush=True)
        plain()

    for fn in (ready, aim, start, *[mover(i) for i in range(2, STEPS + 1)], confirm, keep):
        step(fn)


def whole(step_cm=1.0):
    def checks(got):
        cm = [v / k() / step_cm for v in got]
        return ((f"lands on whole {step_cm} cm steps ({tuple(round(v * step_cm, 4) for v in cm)} cm)",
                 all(abs(v - round(v)) < 1e-4 for v in cm)),)
    return checks


def same_as(ref):
    def checks(got):
        want = C.get("ref_" + ref)
        return ((f"same place as Blender's move ({tuple(round(v / k(), 5) for v in got)} vs "
                 f"{tuple(round(v / k(), 5) for v in want) if want else None} cm)",
                 want is not None and (got - want).length < 1e-5 * k()),)
    return checks


def keep_plain_x(got):
    C["plain_x"] = got.x
    return ()


def on_edge(got):
    return ((f"lands on pCube2's edge x = {round(C['edge_x'] / k(), 4)} cm ({round(got.x / k(), 4)} cm)",
             abs(got.x - C["edge_x"]) < 1e-4 * k() and abs(got.y) < 1e-6 and abs(got.z) < 1e-6),)


def x_kept(got):
    return ((f"x stays 0 on the YZ plane move ({round(got.x / k(), 5)} cm)", abs(got.x) < 1e-6),)


def slower(got):
    plain_x = C.get("plain_x", 0.0)
    return ((f"a slower drag than without Shift ({round(got.x / k(), 3)} vs {round(plain_x / k(), 3)} cm)",
             0.0 < got.x < 0.6 * plain_x),)


case("x_arrow", (1, 0, 0), 0.75, (90, 0), checks=keep_plain_x)
case("xz_plane", (1, 0, 1), 0.6, (60, -40))
case("x_arrow_grid_before", (1, 0, 0), 0.75, (90, 0), key='X', checks=whole())
case("x_arrow_grid_during", (1, 0, 0), 0.75, (90, 0), key='X', when="during", checks=whole())
case("xz_plane_grid_during", (1, 0, 1), 0.6, (60, -40), key='X', when="during", checks=whole())
case("x_arrow_step_before", (1, 0, 0), 0.75, (90, 0), key='J', checks=whole())
case("x_arrow_step_during", (1, 0, 0), 0.75, (90, 0), key='J', when="during", checks=whole())
# C during the drag: onto the edge of pCube2 standing where the drag ends
case("x_arrow_curve_during", (1, 0, 0), 0.75, (90, 0), key='C', when="during", prep=edge_target, checks=on_edge,
     after=far_target)
# a Status Line snap button (the scene snapping) instead of a held key
case("x_arrow_status_grid", (1, 0, 0), 0.75, (90, 0), prep=status_grid, checks=whole(), after=status_off)
# Ctrl at the press: a plane handle snaps (Blender's Ctrl inversion); an axis moves in the other two axes' plane
case("xz_plane_ctrl", (1, 0, 1), 0.6, (60, -40), mods=('ctrl',), checks=whole())
case("x_arrow_ctrl_plane", (1, 0, 0), 0.75, (40, 60), mods=('ctrl',), checks=x_kept)
case("x_arrow_ctrl_during", (1, 0, 0), 0.75, (90, 0), key='LEFT_CTRL', when="during", checks=whole())
# Shift during the drag: precision
case("x_arrow_shift_during", (1, 0, 0), 0.75, (90, 0), key='LEFT_SHIFT', when="during", checks=slower)
# the middle drag along the active handle (the X arrow)
case("x_arrow_mmb", (1, 0, 0), 0.75, (90, 0), button='MIDDLEMOUSE', prep=active_x,
     checks=lambda got: ((f"moves along X only ({tuple(round(v / k(), 3) for v in got)} cm)",
                          abs(got.y) < 1e-6 and abs(got.z) < 1e-6),))
# Alt+LMB is the camera tumble, also on a handle
case("x_arrow_alt", (1, 0, 0), 0.75, (90, 0), mods=('alt',), expect="none")
# grid step that follows the zoom (front orthographic view) and a turned handle frame: compared with Blender's move
blender_ref("front_grid", (1, 0, 0), 0.75, (90, 0), {'GRID'}, prep=front)
case("front_grid", (1, 0, 0), 0.75, (90, 0), key='X', prep=front, checks=same_as("front_grid"))
blender_ref("front_step", (1, 0, 0), 0.75, (90, 0), {'INCREMENT'}, prep=front)
case("front_step", (1, 0, 0), 0.75, (90, 0), key='J', prep=front, checks=same_as("front_step"))
blender_ref("turned_step", (1, 0, 0), 0.75, (90, 0), {'INCREMENT'}, prep=turned)
case("turned_step", (1, 0, 0), 0.75, (90, 0), key='J', when="during", prep=turned, checks=same_as("turned_step"))
blender_ref("turned_grid", (1, 0, 0), 0.75, (90, 0), {'GRID'}, prep=turned)
case("turned_grid", (1, 0, 0), 0.75, (90, 0), key='X', when="during", prep=turned, checks=same_as("turned_grid"))

run()
