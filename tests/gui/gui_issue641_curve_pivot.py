"""#641 in a real UI: D / Insert edit the pivot of curve CVs and lattice points like mesh components. With the Move
tool and D held, the manipulator's X arrow moves only the pivot (the points stay); after D the pivot stays: the Rotate
ring turns the points about it, a Move drag takes it along, Ctrl+Z takes a pivot drag back. With D held a click on a
CV changes neither the pivot nor the selection, a click on a mesh vertex puts the pivot there. Insert toggles the same
edit."""

import os
import sys
from importlib import import_module

import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d, region_2d_to_location_3d
from mathutils import Matrix, Quaternion, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, load_maya_layout, run, scale, screenshot, setup, step, tap, view3d, win  # noqa

GUI_TIMEOUT = 420
C = {}
STEPS = 8
SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")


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


def tool_id():
    t = in_3d(lambda: bpy.context.workspace.tools.from_space_view3d_mode(bpy.context.mode, create=False))
    return t.idname if t else None


def cursor():
    return bpy.context.scene.cursor


def hold():
    return mod("operators.hold")


def r3(v):
    return tuple(round(x / k(), 3) for x in v)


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
    me.from_pydata([(x, y, z) for x in (-h, h) for y in (-h, h) for z in (-h, h)], [],
                   [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    tgt = bpy.data.objects.new("tgt", me)
    tgt.location = (0.2 * u, -2.2 * u, 0.0)
    bpy.context.scene.collection.objects.link(tgt)


def points(ob):
    mw = ob.matrix_world
    if ob.type == 'LATTICE':
        return [(mw @ p.co_deform, p.select) for p in ob.data.points]
    return [(mw @ p.co.xyz, p.select) for p in ob.data.splines[0].points]


def everything(ob):
    return [p.copy() for p, _s in points(ob)]


def selected(ob):
    return [p for p, s in points(ob) if s]


def flags(ob):
    return [s for _p, s in points(ob)]


def same(a, b, eps=1e-5):
    return len(a) == len(b) and all((p - q).length < eps for p, q in zip(a, b))


def enter(name, picks):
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
                p.co = ((i - 1.5) * k(), (0.4 if i % 2 else -0.4) * k(), 0, 1)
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
        rv3d.view_location = ob.matrix_world.translation + Vector((0, -0.8 * k(), 0))
        rv3d.view_distance = 9.0 * k()
        ts = bpy.context.scene.tool_settings
        ts.use_snap = False
        ts.transform_pivot_point = 'BOUNDING_BOX_CENTER'
        cursor().matrix = Matrix.Identity(4)
        slots = bpy.context.scene.transform_orientation_slots
        for kind in ('TRANSLATE', 'ROTATE', 'RESIZE'):
            slots[mod("ui.manipulator_frame").SLOT[kind]].type = 'GLOBAL'
        mod("operators.manip").reset_handle('TRANSLATE')
        in_3d(lambda: bpy.ops.wm.tool_set_by_id(name="builtin.move"))
        in_3d(lambda: bpy.ops.ed.undo_push(message="pivot case"))
        C["ob"] = name
        C["all0"] = everything(ob)
        C["flags0"] = flags(ob)
        for a in win().screen.areas:
            a.tag_redraw()
    return fn


def ob():
    return bpy.data.objects[C["ob"]]


def centre():
    mf = mod("ui.manipulator_frame")
    return in_3d(lambda: mf.pivot_frame(bpy.context, 'TRANSLATE')[0])


def drag(name, aim, to):
    """An LMB drag from ``aim()`` (window point) to ``to(start)``."""
    def s_aim():
        C[name] = aim()
        p = C[name]
        ev('MOUSEMOVE', 'NOTHING', x=int(p.x), y=int(p.y))
        ev('MOUSEMOVE', 'NOTHING', x=int(p.x) + 1, y=int(p.y))

    def s_press():
        p = C[name]
        ev('LEFTMOUSE', 'PRESS', x=int(p.x), y=int(p.y))

    def mover(i):
        def mv():
            p = C[name]
            q = p + (to(p) - p) * (i / STEPS)
            ev('MOUSEMOVE', 'NOTHING', x=int(q.x), y=int(q.y))
        return mv

    def s_look():
        C[name + "_ops"] = [op.bl_idname for op in win().modal_operators]

    def s_release():
        q = to(C[name])
        ev('LEFTMOUSE', 'RELEASE', x=int(q.x), y=int(q.y))

    for fn in (s_aim, s_press, *[mover(i) for i in range(1, STEPS + 1)], s_look, s_release):
        step(fn)


def click(name, where):
    def s_hover():
        C[name] = where()
        p = C[name]
        ev('MOUSEMOVE', 'NOTHING', x=int(p.x) - 1, y=int(p.y))
        ev('MOUSEMOVE', 'NOTHING', x=int(p.x), y=int(p.y))

    def s_press():
        p = C[name]
        ev('LEFTMOUSE', 'PRESS', x=int(p.x), y=int(p.y))

    def s_release():
        p = C[name]
        ev('LEFTMOUSE', 'RELEASE', x=int(p.x), y=int(p.y))

    for fn in (s_hover, s_press, s_release):
        step(fn)


def x_arrow():
    c = C["c0"] = centre()
    return handle_point(c, (1, 0, 0), 0.6)


def z_arrow():
    c = C["c1"] = centre()
    return handle_point(c, (0, 0, 1), 0.6)


def right(p):
    return p + (handle_point(C["c0"], (1, 0, 0), 1.0) - handle_point(C["c0"], (0, 0, 0), 1.0)).normalized() * 60


def up(p):
    return p + (handle_point(C["c1"], (0, 0, 1), 1.0) - screen(C["c1"])).normalized() * 50


def ring_z():
    c = C["c2"] = centre()
    _area, region = view3d()
    eye = region.data.view_matrix.inverted().translation - c
    d = Vector((eye.x, eye.y, 0)).normalized()
    return handle_point(c, d, mod("ui.manipulator").ROTATE_RING_R)


def along_ring(p):
    side = (p - screen(C["c2"])).normalized()
    return p + Vector((-side.y, side.x)) * 80 + side * 15


def case(tag, obname, picks, unpicked):
    step(enter(obname, picks))

    @step
    def s_d():
        C["sel0"] = selected(ob())
        _area, region = view3d()
        ev('MOUSEMOVE', 'NOTHING', x=region.x + int(region.width * 0.85), y=region.y + int(region.height * 0.85))
        tap('W')

    @step
    def s_d_press():
        check(f"{tag}: the Move tool is active ({tool_id()})", tool_id() == "builtin.move")
        ev('D', 'PRESS')

    @step
    def s_d_held():
        check(f"{tag}: D held starts the pivot edit, the Move tool stays", hold().COMPONENT.on)
        on = in_3d(lambda: mod("ui.manipulator").pivot_edit(bpy.context))
        check(f"{tag}: the manipulator shows the pivot handles", on)
        C["pivot0"] = cursor().location.copy()
        if SHOTS:
            screenshot(os.path.join(SHOTS, f"gui_issue641_{tag}_d_held.png"))

    drag(tag + "_pivx", x_arrow, right)

    @step
    def s_pivx():
        ops = C[tag + "_pivx_ops"]
        c = cursor().location
        d = c - C["pivot0"]
        check(f"{tag}: the X arrow with D held drags the pivot ({ops})", "ALLSET_OT_pivot_translate" in ops)
        check(f"{tag}: ... along X only {r3(d)}", d.x > 0.1 * k() and abs(d.y) < 1e-5 and abs(d.z) < 1e-5)
        check(f"{tag}: the points stay", same(everything(ob()), C["all0"]))
        ev('D', 'RELEASE')

    @step
    def s_released():
        ts = bpy.context.scene.tool_settings
        check(f"{tag}: D released: the placed pivot stays ({ts.transform_pivot_point})",
              hold().COMPONENT.custom and ts.transform_pivot_point == 'CURSOR' and not hold().COMPONENT.on)
        C["pivot1"] = cursor().location.copy()
        ev('Z', 'PRESS', ctrl=True)
        ev('Z', 'RELEASE', ctrl=True)

    @step
    def s_undo():
        check(f"{tag}: Ctrl+Z takes the pivot drag back ({r3(cursor().location)} vs {r3(C['pivot0'])})",
              (cursor().location - C["pivot0"]).length < 1e-5)
        check(f"{tag}: ... the points stay (undo)", same(everything(ob()), C["all0"]))
        ev('LEFT_SHIFT', 'PRESS', shift=True)
        ev('Z', 'PRESS', shift=True)
        ev('Z', 'RELEASE', shift=True)
        ev('LEFT_SHIFT', 'RELEASE')

    @step
    def s_redo():
        check(f"{tag}: Shift+Z brings it forward again ({r3(cursor().location)} vs {r3(C['pivot1'])})",
              (cursor().location - C["pivot1"]).length < 1e-5)
        cursor().location = C["pivot1"]
        tap('E')

    drag(tag + "_rot", ring_z, along_ring)

    @step
    def s_rotated():
        piv = cursor().location
        now = selected(ob())
        turned = max((a - b).length for a, b in zip(now, C["sel0"]))
        kept = max(abs((a - piv).length - (b - piv).length) for a, b in zip(now, C["sel0"]))
        check(f"{tag}: the Rotate ring turns the points ({turned / k():.3f})", turned > 0.05 * k())
        check(f"{tag}: ... about the placed pivot (distance change {kept / k():.6f})", kept < 1e-4 * k())
        check(f"{tag}: ... which stays ({r3(piv)})", (piv - C["pivot1"]).length < 1e-5)
        C["sel1"] = selected(ob())
        tap('W')

    drag(tag + "_movez", z_arrow, up)

    @step
    def s_wait():
        pass

    @step
    def s_moved():
        d = selected(ob())[0] - C["sel1"][0]
        c = cursor().location
        check(f"{tag}: a Move drag moves the points ({r3(d)})", d.length > 0.05 * k())
        check(f"{tag}: ... and takes the pivot along ({r3(C['pivot1'])} -> {r3(c)})",
              (c - (C["pivot1"] + d)).length < 1e-4 * k())
        C["pivot2"] = c.copy()
        C["all2"] = everything(ob())
        ev('D', 'PRESS')

    click(tag + "_cv", lambda: screen(everything(ob())[unpicked]))

    @step
    def s_cv():
        check(f"{tag}: D + click on a CV / point leaves the pivot ({r3(cursor().location)})",
              (cursor().location - C["pivot2"]).length < 1e-6)
        check(f"{tag}: ... and the selection", flags(ob()) == C["flags0"])
        check(f"{tag}: ... and the points", same(everything(ob()), C["all2"]))

    click(tag + "_mesh", lambda: screen(bpy.data.objects["tgt"].matrix_world
                                         @ bpy.data.objects["tgt"].data.vertices[1].co))

    @step
    def s_mesh():
        v = bpy.data.objects["tgt"].matrix_world @ bpy.data.objects["tgt"].data.vertices[1].co
        check(f"{tag}: D + click on a mesh vertex puts the pivot there ({r3(cursor().location)} vs {r3(v)})",
              (cursor().location - v).length < 1e-5)
        check(f"{tag}: ... the points and their selection stay", same(everything(ob()), C["all2"])
              and flags(ob()) == C["flags0"])
        if SHOTS:
            screenshot(os.path.join(SHOTS, f"gui_issue641_{tag}_mesh_pick.png"))
        ev('D', 'RELEASE')

    @step
    def s_insert():
        tap('INSERT')

    @step
    def s_insert_on():
        check(f"{tag}: Insert toggles the pivot edit on", hold().COMPONENT.on and hold().COMPONENT.toggled)
        tap('INSERT')

    @step
    def s_insert_off():
        check(f"{tag}: Insert again ends it", not hold().COMPONENT.on)


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_build():
    bpy.ops.allset.keymap_activate()
    build()


case("curve", "curve1", (1, 2), 0)
case("lattice", "ffd1Lattice", (1, 4), 6)


@step
def s_back():
    if bpy.context.mode != 'OBJECT':
        in_3d(lambda: bpy.ops.object.mode_set(mode='OBJECT'))


run()
