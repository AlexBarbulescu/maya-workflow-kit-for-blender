"""Scale manipulator: J (step snap) pressed or let go during the drag steps the scale on and off at once, as often as
the user likes, like the Move and Rotate drags. Cases: an object scaled by its X box handle (J pressed during the
drag, J held before the press and let go during it), and the middle drag along the active X handle."""

import os
import sys
from importlib import import_module

import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, run, step, setup, view3d, win, scale, load_maya_layout  # noqa: E402

GUI_TIMEOUT = 300
STEPS = 10
C = {}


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
    from bpy_extras.view3d_utils import region_2d_to_location_3d
    _area, region = view3d()
    p = location_3d_to_region_2d(region, region.data, at)
    w = region_2d_to_location_3d(region, region.data, p + Vector((1, 0)), at)
    return (w - at).length


def handle_point(frac):
    length = mod("ui.manipulator").ARROW_PX * bpy.context.preferences.view.gizmo_size / 75.0 * scale()
    c = Vector()
    return screen(c + Vector((1, 0, 0)) * length * frac * px_world(c))


def cube():
    return bpy.data.objects["pCube1"]


def running():
    return [op.bl_idname for op in win().modal_operators]


def on_step(f):
    return abs(f * 10 - round(f * 10)) < 1e-4


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_cube():
    bpy.ops.allset.keymap_activate()
    in_3d(lambda: bpy.ops.allset.create(kind='CUBE'))
    in_3d(lambda: bpy.ops.wm.tool_set_by_id(name="builtin.scale"))


def case(name, button='LEFTMOUSE', keys=None, before=None, want=None):
    keys = keys or {}
    want = want or {}

    def prepare():
        a = cube()
        a.location = (0, 0, 0)
        a.scale = (1, 1, 1)
        for o in bpy.context.view_layer.objects:
            o.select_set(o is a)
        bpy.context.view_layer.objects.active = a
        ts = bpy.context.scene.tool_settings
        ts.use_snap = False
        ts.snap_elements = {'INCREMENT'}
        manip = mod("operators.manip")
        manip.HANDLES['RESIZE'] = {"constraint_axis": (True, False, False), "orient_type": 'GLOBAL'}
        bpy.context.view_layer.update()

    def aim():
        C["p"] = handle_point(0.8) if button == 'LEFTMOUSE' else handle_point(0.8) + Vector((0, 160))
        C["to"] = C["p"] + Vector((170, 6))
        ev('MOUSEMOVE', 'NOTHING', x=int(C["p"].x), y=int(C["p"].y))
        ev('MOUSEMOVE', 'NOTHING', x=int(C["p"].x) + 1, y=int(C["p"].y))

    def press():
        x, y = int(C["p"].x), int(C["p"].y)
        if before:
            ev(before, 'PRESS', x=x, y=y)
        ev(button, 'PRESS', x=x, y=y)

    def mover(i):
        def fn():
            q = C["p"] + (C["to"] - C["p"]) * (i / STEPS)
            for key, value in keys.get(i, ()):
                ev(key, value, x=int(q.x), y=int(q.y))
            ev('MOUSEMOVE', 'NOTHING', x=int(q.x), y=int(q.y))
        return fn

    def look(i):
        def fn():
            if i == 3:
                check(f"{name} @3: the kit's Scale drag runs ({running()})", "ALLSET_OT_manip_scale" in running())
            if i in want:
                f = cube().scale.x
                check(f"{name} @{i}: {'in whole tenths' if want[i] else 'not stepped'} ({f:.4f})", on_step(f) == want[i])
        return fn

    def release():
        q = C["to"]
        ev(button, 'RELEASE', x=int(q.x), y=int(q.y))
        if 'J' in _held():
            ev('J', 'RELEASE', x=int(q.x), y=int(q.y))

    def done():
        f = cube().scale.x
        check(f"{name}: scaled along X ({f:.4f})", f > 1.2 and abs(cube().scale.y - 1) < 1e-6)
        check(f"{name}: step snapping off after J is let go", not bpy.context.scene.tool_settings.use_snap)

    fns = [prepare, aim, press]
    for i in range(1, STEPS + 1):
        fns += [mover(i), look(i)]
    fns += [release, done]
    for fn in fns:
        step(fn)


def _held():
    import sim
    return set(sim._down)


case("lmb_j_on_off_on", keys={3: [('J', 'PRESS')], 6: [('J', 'RELEASE')], 9: [('J', 'PRESS')]},
     want={2: False, 4: True, 5: True, 7: False, 9: True, 10: True})
case("lmb_j_before_off", before='J', keys={5: [('J', 'RELEASE')]}, want={3: True, 4: True, 7: False, 9: False})
case("mmb_j_during", button='MIDDLEMOUSE', keys={4: [('J', 'PRESS')]}, want={2: False, 5: True, 10: True})

run()
