"""Move / Rotate / Scale manipulator drags on curve CVs and lattice points run as the kit's own drags, like on
objects and mesh components: nothing but the manipulator is drawn (Blender's transform draws a long line along the
axis) and the snap keys work at any moment of the drag.

Cases (a NURBS curve and a lattice in edit mode, a target box off the X axis), each a real LMB drag on the
manipulator:
- Move, X arrow: V pressed during the drag puts the point on a target corner's x; X pressed during the drag rounds
  the move to the grid; along X only;
- Rotate, Z ring: J pressed during the drag steps the angle;
- Scale, X handle: the kit scale drag runs, along X only;
and each drag is one undo step."""

import math
import os
import sys
from importlib import import_module

import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d, region_2d_to_location_3d
from mathutils import Quaternion, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, run, step, setup, view3d, win, scale, load_maya_layout, screenshot  # noqa: E402

GUI_TIMEOUT = 420
C = {}
STEPS = 10
SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
KIT_DRAGS = ("ALLSET_OT_manip_move", "ALLSET_OT_manip_rotate", "ALLSET_OT_manip_scale")


def mod(name):
    return import_module(f"{MODULE}.{name}")


def k():
    return mod("operators.units").maya_unit()


def in_3d(fn, **kw):
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region, **kw):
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


def handle_point(c, direction, frac):
    length = mod("ui.manipulator").ARROW_PX * bpy.context.preferences.view.gizmo_size / 75.0 * scale()
    return screen(c + Vector(direction) * length * frac * px_world(c))


def running():
    return [op.bl_idname for op in win().modal_operators]


def ts():
    return bpy.context.scene.tool_settings


def build():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    u = k()
    cu = bpy.data.curves.new("crv", 'CURVE')
    cu.dimensions = '3D'
    sp = cu.splines.new('NURBS')
    sp.points.add(3)
    crv = bpy.data.objects.new("curve1", cu)
    bpy.context.scene.collection.objects.link(crv)
    lat = bpy.data.objects.new("ffd1Lattice", bpy.data.lattices.new("lat"))
    lat.scale = (u, u, u)
    bpy.context.scene.collection.objects.link(lat)
    me = bpy.data.meshes.new("tgt")
    h = 0.25 * u
    me.from_pydata([(x, y, z) for x in (-h, h) for y in (-h, h) for z in (-h, h)], [], [])
    tgt = bpy.data.objects.new("tgt", me)
    tgt.location = (1.37 * u, 1.2 * u, 0.4 * u)
    bpy.context.scene.collection.objects.link(tgt)


def corners():
    tgt = bpy.data.objects["tgt"]
    return [tgt.matrix_world @ v.co for v in tgt.data.vertices]


def points(ob):
    """(world position, selected) of every point of ``ob`` (in edit mode: the edit data)."""
    mw = ob.matrix_world
    if ob.type == 'LATTICE':
        return [(mw @ p.co_deform, p.select) for p in ob.data.points]
    return [(mw @ p.co.xyz, p.select) for p in ob.data.splines[0].points]


def selected(ob):
    return [p for p, s in points(ob) if s]


def enter(name, picks):
    """``name`` in edit mode with the points ``picks`` selected, the view looking down at them."""
    def fn():
        if bpy.context.mode != 'OBJECT':
            in_3d(lambda: bpy.ops.object.mode_set(mode='OBJECT'))
        ob = bpy.data.objects[name]
        if ob.type == 'LATTICE':
            for i, p in enumerate(ob.data.points):
                p.co_deform = p.co
                p.select = i in picks
        else:
            for i, p in enumerate(ob.data.splines[0].points):
                p.co = ((i - 1.5) * k(), 0, 0, 1)
                p.select = i in picks
        for o in bpy.context.view_layer.objects:
            o.select_set(o is ob)
        bpy.context.view_layer.objects.active = ob
        area, region = view3d()
        with bpy.context.temp_override(window=win(), area=area, region=region, active_object=ob, object=ob):
            bpy.ops.object.mode_set(mode='EDIT')
        rv3d = region.data
        rv3d.view_perspective = 'PERSP'
        rv3d.view_rotation = Quaternion((0.88, 0.36, 0.11, 0.28)).normalized()
        rv3d.view_location = ob.matrix_world.translation
        rv3d.view_distance = 8.0 * k()
        s = ts()
        s.use_snap = False
        s.snap_elements = {'INCREMENT'}
        slots = bpy.context.scene.transform_orientation_slots
        for kind in ('TRANSLATE', 'ROTATE', 'RESIZE'):
            slots[mod("ui.manipulator_frame").SLOT[kind]].type = 'GLOBAL'
        mod("operators.manip").reset_handle('TRANSLATE')
        in_3d(lambda: bpy.ops.ed.undo_push(message="drag case"))
        C["before"] = [p.copy() for p, _s in points(ob)]
        for a in win().screen.areas:
            a.tag_redraw()
    return fn


def tool(idname):
    def fn():
        in_3d(lambda: bpy.ops.wm.tool_set_by_id(name=idname))
        for a in win().screen.areas:
            a.tag_redraw()
    return fn


def centre():
    mf = mod("ui.manipulator_frame")
    return in_3d(lambda: mf.pivot_frame(bpy.context, 'TRANSLATE')[0])


def drag(name, obname, kind, keys=None, checks=()):
    """An LMB drag of ``kind`` ('move': X arrow, 'rotate': Z ring, 'scale': X handle); ``keys`` = {move index:
    [(key, value)]} sent before that mouse move; ``checks`` = functions(ob, start points) -> (label, ok)."""
    keys = keys or {}

    def aim():
        c = C["c"] = centre()
        if kind == 'move':
            C["p"] = handle_point(c, (1, 0, 0), 0.55)
            C["to"] = screen(c + Vector((1.8 * k(), 0, 0)))
        elif kind == 'scale':
            C["p"] = handle_point(c, (1, 0, 0), mod("ui.manipulator").CUBE_AT)
            C["to"] = C["p"] + (C["p"] - screen(c)).normalized() * 60
        else:       # the Z ring on its near side
            _area, region = view3d()
            eye = region.data.view_matrix.inverted().translation - c
            d = Vector((eye.x, eye.y, 0)).normalized()
            C["p"] = handle_point(c, d, mod("ui.manipulator").ROTATE_RING_R)
            side = (C["p"] - screen(c)).normalized()
            C["to"] = C["p"] + Vector((-side.y, side.x)) * 90 + side * 20
        C["start"] = selected(bpy.data.objects[obname])
        ev('MOUSEMOVE', 'NOTHING', x=int(C["p"].x), y=int(C["p"].y))
        ev('MOUSEMOVE', 'NOTHING', x=int(C["p"].x) + 1, y=int(C["p"].y))

    def press():
        ev('LEFTMOUSE', 'PRESS', x=int(C["p"].x), y=int(C["p"].y))

    def mover(i):
        def mv():
            q = C["p"] + (C["to"] - C["p"]) * (i / STEPS)
            for key, value in keys.get(i, ()):
                ev(key, value, x=int(q.x), y=int(q.y))
            ev('MOUSEMOVE', 'NOTHING', x=int(q.x), y=int(q.y))
        return mv

    def look():
        ops = running()
        if SHOTS:
            screenshot(os.path.join(SHOTS, f"gui_curve_lattice_{name}.png"))
        check(f"{name}: the kit drag runs, Blender's transform (its axis line) does not ({ops})",
              any(o in KIT_DRAGS for o in ops) and not any(o.startswith("TRANSFORM_OT_") for o in ops))

    def release():
        q = C["to"]
        ev('LEFTMOUSE', 'RELEASE', x=int(q.x), y=int(q.y))
        import sim
        for key in ('V', 'X', 'J'):
            if key in sim._down:
                ev(key, 'RELEASE', x=int(q.x), y=int(q.y))

    def done():
        ob = bpy.data.objects[obname]
        now = selected(ob)
        moved = max((a - b).length for a, b in zip(now, C["start"]))
        check(f"{name}: the drag changed the points ({moved / k():.4f} cm)", moved > 0.01 * k())
        for fn in checks:
            label, ok = fn(ob, C["start"])
            check(f"{name}: {label}", ok)
        check(f"{name}: snapping off after the keys are released", not ts().use_snap)
        in_3d(lambda: bpy.ops.ed.undo())
        ob = bpy.data.objects[obname]          # an undo can give the object new memory
        back = max((p - q).length for (p, _s), q in zip(points(ob), C["before"]))
        check(f"{name}: one undo puts the points back ({back / k():.5f} cm)", back < 1e-6)

    for fn in (aim, press, *[mover(i) for i in range(1, STEPS + 1)], look, release, done):
        step(fn)


def along_x(ob, start):
    now = selected(ob)
    off = max(max(abs(a.y - b.y), abs(a.z - b.z)) for a, b in zip(now, start))
    return f"along X only ({off / k():.6f} cm off)", off < 1e-6


def on_point_x(ob, _start):
    """V: onto the x of a point to snap to (a target corner, or an unselected point of the curve / lattice)."""
    x = selected(ob)[0].x
    targets = corners() + [p for p, s in points(ob) if not s]
    return (f"V during the drag puts it on the x of a point ({x / k():.4f} cm)",
            any(abs(x - c.x) < 1e-5 for c in targets))


def on_grid(ob, start):
    x = selected(ob)[0].x / k()
    return f"X during the drag puts it on a whole cm grid line ({x:.4f} cm)", abs(x - round(x)) < 1e-4


def turned_in_steps(ob, start):
    a0 = start[1] - start[0]
    now = selected(ob)
    a1 = now[1] - now[0]
    ang = math.degrees(math.atan2(a1.y, a1.x) - math.atan2(a0.y, a0.x))
    stp = math.degrees(ts().snap_angle_increment_3d)
    return (f"J during the drag steps the turn ({ang:.4f} deg, steps of {stp:.2f})",
            abs(ang) > 1 and abs(ang / stp - round(ang / stp)) < 1e-3)


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_build():
    bpy.ops.allset.keymap_activate()
    build()


for obname, picks, pair, wide in (("curve1", (1,), (1, 2), (1, 2)), ("ffd1Lattice", (1,), (1, 3), (0, 3))):
    tag = "curve" if obname == "curve1" else "lattice"
    step(tool("builtin.move"))
    step(enter(obname, picks))
    drag(f"{tag}_move_v_during", obname, 'move', keys={4: [('V', 'PRESS')]}, checks=(along_x, on_point_x))
    step(enter(obname, picks))
    drag(f"{tag}_move_x_during", obname, 'move', keys={4: [('X', 'PRESS')]}, checks=(along_x, on_grid))
    step(tool("builtin.rotate"))
    step(enter(obname, pair))
    drag(f"{tag}_rotate_j_during", obname, 'rotate', keys={3: [('J', 'PRESS')]}, checks=(turned_in_steps,))
    step(tool("builtin.scale"))
    step(enter(obname, wide))
    drag(f"{tag}_scale_x", obname, 'scale', checks=(along_x,))


@step
def s_back():
    if bpy.context.mode != 'OBJECT':
        in_3d(lambda: bpy.ops.object.mode_set(mode='OBJECT'))


run()
