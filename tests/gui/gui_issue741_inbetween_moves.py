"""Manipulator drags follow the newest mouse position only (#741): in-between moves are not previewed one by one.

When a preview is slow (a heavy rig), the mouse moves queued meanwhile arrive as in-between moves followed by one
plain move. The kit's Move, Rotate and Scale drags preview only the plain move, so a drag never falls behind the
mouse, and the result is the same as a drag that saw every move. Cases (pCube1 at the origin, object mode), each for
the Move (X axis), Rotate (Z ring) and Scale (centre) drags:
- every move a plain move: the reference result;
- in-between moves change nothing until the plain move that follows them, which gives the reference result;
- in-between moves only, then the release: the release takes the mouse where the button is let go (the reference
  result)."""

import os
import sys
from importlib import import_module

import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, px, run, step, setup, view3d, win, load_maya_layout  # noqa: E402

GUI_TIMEOUT = 300
C = {}
STEPS = 8
TOL = 1e-5


def mod(name):
    return import_module(f"{MODULE}.{name}")


def in_3d(fn):
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        return fn()


def cube():
    return bpy.data.objects["pCube1"]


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
    rv3d = in_3d(lambda: bpy.context.region_data)
    C["view"] = (rv3d.view_perspective, rv3d.view_matrix.copy())


def reset():
    rv3d = in_3d(lambda: bpy.context.region_data)
    rv3d.view_perspective, rv3d.view_matrix = C["view"]
    ob = cube()
    ob.location = (0, 0, 0)
    ob.rotation_euler = (0, 0, 0)
    ob.scale = (1, 1, 1)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    s = bpy.context.scene.tool_settings
    s.use_snap = False
    s.snap_elements = {'INCREMENT'}
    for kind in ('TRANSLATE', 'ROTATE', 'RESIZE'):
        slots = bpy.context.scene.transform_orientation_slots
        slots[mod("ui.manipulator_frame").SLOT[kind]].type = 'GLOBAL'
    bpy.context.view_layer.update()
    in_3d(lambda: bpy.ops.ed.undo_push(message="inbetween case"))


def state():
    ob = cube()
    return tuple(ob.location) + tuple(ob.rotation_euler) + tuple(ob.scale)


def same(a, b):
    return all(abs(x - y) < TOL for x, y in zip(a, b))


def screen(world):
    _area, region = view3d()
    p = location_3d_to_region_2d(region, region.data, world)
    return Vector((region.x + p.x, region.y + p.y))


# the drags: operator, mouse start from the pivot and mouse path (px at effective scale 1.25)
KINDS = {
    "move": (lambda: bpy.ops.allset.manip_move('INVOKE_DEFAULT', mode='AXIS', axis='X',
                                               constraint_axis=(True, False, False), orient_type='GLOBAL',
                                               orient_matrix=((1, 0, 0), (0, 1, 0), (0, 0, 1)),
                                               orient_matrix_type='GLOBAL'),
             (20, 0), (140, 10), "ALLSET_OT_manip_move"),
    "rotate": (lambda: bpy.ops.allset.manip_rotate('INVOKE_DEFAULT', orient_axis='Z',
                                                   constraint_axis=(False, False, True), orient_type='GLOBAL',
                                                   orient_matrix_type='GLOBAL'),
               (0, -90), (110, 60), "ALLSET_OT_manip_rotate"),
    "scale": (lambda: bpy.ops.allset.manip_scale('INVOKE_DEFAULT', mode='CENTER'),
              (30, 30), (90, 40), "ALLSET_OT_manip_scale"),
}


def case(kind, how):
    """``how``: "plain" (every move a plain move), "batched" (in-between moves, then one plain move) or
    "inbetween_release" (in-between moves only, then the release)."""
    start_op, start, delta, idname = KINDS[kind]
    name = f"{kind}_{how}"

    def aim():
        reset()
        pivot = screen(Vector())
        p0 = pivot + Vector((px(start[0]), px(start[1])))
        C["pts"] = [p0 + Vector((px(delta[0]), px(delta[1]))) * (i / STEPS) for i in range(STEPS + 1)]
        ev('MOUSEMOVE', 'NOTHING', x=int(p0.x), y=int(p0.y))

    def begin():
        in_3d(start_op)
        C["start"] = state()

    def moves(first, last, plain_last):
        def fn():
            ops = running()
            check(f"{name}: the kit drag runs ({ops})", idname in ops)
            for k in range(first, last + 1):
                q = C["pts"][k]
                kind_ = 'MOUSEMOVE' if (how == "plain" or (plain_last and k == last)) else 'INBETWEEN_MOUSEMOVE'
                ev(kind_, 'NOTHING', x=int(q.x), y=int(q.y))
        return fn

    def unchanged():
        check(f"{name}: in-between moves preview nothing", same(state(), C["start"]))

    def release():
        q = C["pts"][-1]
        ev('LEFTMOUSE', 'RELEASE', x=int(q.x), y=int(q.y))

    def done():
        s = C[name] = state()
        print("GUI state", name, tuple(round(v, 5) for v in s), flush=True)
        check(f"{name}: the drag changed the cube", not same(s, C["start"]))
        if how != "plain":
            ref = C.get(f"{kind}_plain")
            check(f"{name}: the same result as a drag that saw every move", ref is not None and same(s, ref))
        ops = bpy.context.window_manager.operators
        check(f"{name}: one transform registered ({ops[-1].bl_idname if len(ops) else None})",
              len(ops) and ops[-1].bl_idname.startswith("TRANSFORM_OT_"))
        in_3d(lambda: bpy.ops.ed.undo())
        check(f"{name}: one undo takes it back", same(state(), C["start"]))

    if how == "plain":
        fns = [moves(1, STEPS, True)]
    elif how == "batched":
        fns = [moves(1, STEPS // 2, False), unchanged, moves(STEPS // 2 + 1, STEPS, True)]
    else:
        fns = [moves(1, STEPS, False), unchanged]
    for fn in (aim, begin, *fns, release, done):
        step(fn)


for _kind in KINDS:
    for _how in ("plain", "batched", "inbetween_release"):
        case(_kind, _how)


run()
