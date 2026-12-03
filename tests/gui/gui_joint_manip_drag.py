"""Move / Rotate / Scale manipulator drags on joints (Pose Mode and joint Edit Mode) use the Maya manipulator and run
as the kit's own drags, like on objects and mesh components: nothing but the manipulator is drawn (Blender's
transform draws a long line along the axis) and the snap keys work at any moment of the drag.

Skeleton joint1 > joint2 > joint3 up the Z axis, a target box off the X axis. Each case is a real LMB drag:
- joint Edit Mode, Move, joint2 picked, X arrow, V pressed during the drag: joint2 lands on a target corner's x,
  along X only;
- Pose Mode, Move, joint2, X arrow, X pressed during the drag: on a whole cm grid line, along X only;
- Pose Mode, Rotate (Local), joint1, Z ring, J pressed during the drag: the turn goes in whole steps about the
  joint's own Z;
- Pose Mode, Scale (Local), joint1, X handle: only joint1's X scale changes;
each drag is one undo step, and the manipulator sits on the joint."""

import math
import os
import sys
from importlib import import_module

import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d, region_2d_to_location_3d
from mathutils import Quaternion, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, run, step, setup, view3d, win, scale, load_maya_layout, screenshot  # noqa: E402

GUI_TIMEOUT = 360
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


def arm():
    return bpy.data.objects[C["arm"]]


def joint_world(name):
    """World matrix of joint ``name`` (its head and axes) in either mode."""
    ob = arm()
    if ob.mode == 'EDIT':
        return ob.matrix_world @ ob.data.edit_bones[name].matrix
    return ob.matrix_world @ ob.pose.bones[name].matrix


def corners():
    tgt = bpy.data.objects["tgt"]
    return [tgt.matrix_world @ v.co for v in tgt.data.vertices]


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_build():
    bpy.ops.allset.keymap_activate()
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    joints = mod("operators.joints")
    ob = in_3d(lambda: joints.new_skeleton(bpy.context))
    names, parent = [], None
    for z in (0.0, 2.0, 4.0):
        parent = joints.add_joint(ob, Vector((0.0, 0.0, z * k())), parent, length=0.5 * k())
        names.append(parent)
    in_3d(lambda: joints.finish(bpy.context, ob, names))
    if bpy.context.mode != 'OBJECT':
        in_3d(lambda: bpy.ops.object.mode_set(mode='OBJECT'))
    C.update(arm=ob.name, names=names)
    me = bpy.data.meshes.new("tgt")
    h = 0.25 * k()
    me.from_pydata([(x, y, z) for x in (-h, h) for y in (-h, h) for z in (-h, h)], [], [])
    tgt = bpy.data.objects.new("tgt", me)
    tgt.location = (1.37 * k(), 1.2 * k(), 2.4 * k())
    bpy.context.scene.collection.objects.link(tgt)


def prepare(mode, joint, idname, otype):
    """The skeleton in ``mode`` ('EDIT' joint Edit Mode, 'POSE') with ``joint`` picked, tool ``idname``."""
    def fn():
        ob = arm()
        if bpy.context.mode != 'OBJECT':
            in_3d(lambda: bpy.ops.object.mode_set(mode='OBJECT'))
        for pb in ob.pose.bones:
            pb.location = (0, 0, 0)
            pb.rotation_quaternion = (1, 0, 0, 0)
            pb.rotation_euler = (0, 0, 0)
            pb.scale = (1, 1, 1)
        name = C["names"][joint]
        if mode == 'EDIT':
            in_3d(lambda: mod("operators.joint_selection").select_edit(bpy.context, ob, name))
        else:
            for o in bpy.context.view_layer.objects:
                o.select_set(o is ob)
            bpy.context.view_layer.objects.active = ob
            in_3d(lambda: bpy.ops.object.mode_set(mode='POSE'), active_object=ob, object=ob)
            for pb in ob.pose.bones:
                pb.select = pb.name == name
            ob.data.bones.active = ob.data.bones[name]
        in_3d(lambda: bpy.ops.wm.tool_set_by_id(name=idname))
        if mode == 'EDIT':
            mod("operators.joint_selection").sync_joint_pivot(bpy.context)
        area, region = view3d()
        rv3d = region.data
        rv3d.view_perspective = 'PERSP'
        rv3d.view_rotation = Quaternion((0.88, 0.36, 0.11, 0.28)).normalized()
        rv3d.view_location = Vector((0.5, 0, 2)) * k()
        rv3d.view_distance = 10.0 * k()
        s = ts()
        s.use_snap = False
        s.snap_elements = {'INCREMENT'}
        slots = bpy.context.scene.transform_orientation_slots
        kind = {"builtin.move": 'TRANSLATE', "builtin.rotate": 'ROTATE', "builtin.scale": 'RESIZE'}[idname]
        slots[mod("ui.manipulator_frame").SLOT[kind]].type = otype
        mod("operators.manip").reset_handle(kind)
        bpy.context.view_layer.update()
        in_3d(lambda: bpy.ops.ed.undo_push(message="joint drag case"))
        C["name"] = name
        C["start"] = joint_world(name)
        for a in win().screen.areas:
            a.tag_redraw()
    return fn


def drag(label, kind, keys=None, checks=()):
    keys = keys or {}

    def aim():
        mf = mod("ui.manipulator_frame")
        c = C["c"] = in_3d(lambda: mf.pivot_frame(bpy.context, 'TRANSLATE')[0])
        head = C["start"].translation
        check(f"{label}: the manipulator sits on the joint ({None if c is None else round((c - head).length / k(), 5)}"
              " cm away)", c is not None and (c - head).length < 1e-5)
        if c is None:
            c = C["c"] = head
        frame = in_3d(lambda: mf.pivot_frame(bpy.context, {'move': 'TRANSLATE', 'rotate': 'ROTATE',
                                                            'scale': 'RESIZE'}[kind])[1])
        C["frame"] = frame
        if kind == 'move':
            C["p"] = handle_point(c, (1, 0, 0), 0.55)
            C["to"] = screen(c + Vector((1.8 * k(), 0, 0)))
        elif kind == 'scale':
            xa = frame.col[0].to_3d()
            C["p"] = handle_point(c, xa, mod("ui.manipulator").CUBE_AT)
            C["to"] = C["p"] + (C["p"] - screen(c)).normalized() * 60
        else:       # the joint's Z ring on its near side
            _area, region = view3d()
            eye = region.data.view_matrix.inverted().translation - c
            z = frame.col[2].to_3d().normalized()
            d = (eye - z * eye.dot(z)).normalized()
            C["p"] = handle_point(c, d, mod("ui.manipulator").ROTATE_RING_R)
            side = (C["p"] - screen(c)).normalized()
            C["to"] = C["p"] + Vector((-side.y, side.x)) * 90 + side * 20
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
            screenshot(os.path.join(SHOTS, f"gui_joint_manip_{label}.png"))
        check(f"{label}: the kit drag runs, Blender's transform (its axis line) does not ({ops})",
              any(o in KIT_DRAGS for o in ops) and not any(o.startswith("TRANSFORM_OT_") for o in ops))

    def release():
        q = C["to"]
        ev('LEFTMOUSE', 'RELEASE', x=int(q.x), y=int(q.y))
        import sim
        for key in ('V', 'X', 'J'):
            if key in sim._down:
                ev(key, 'RELEASE', x=int(q.x), y=int(q.y))

    def done():
        bpy.context.view_layer.update()
        now = joint_world(C["name"])
        for fn in checks:
            text, ok = fn(C["start"], now)
            check(f"{label}: {text}", ok)
        check(f"{label}: snapping off after the keys are released", not ts().use_snap)
        in_3d(lambda: bpy.ops.ed.undo())
        bpy.context.view_layer.update()
        back = joint_world(C["name"])
        diff = max(abs(a - b) for ra, rb in zip(back, C["start"]) for a, b in zip(ra, rb))
        check(f"{label}: one undo puts the joint back ({diff:.6f})", diff < 1e-5)

    for fn in (aim, press, *[mover(i) for i in range(1, STEPS + 1)], look, release, done):
        step(fn)


def along_x(a, b):
    d = b.translation - a.translation
    return (f"moved along X only ({tuple(round(v / k(), 4) for v in d)} cm)",
            abs(d.x) > 0.01 * k() and abs(d.y) < 1e-6 and abs(d.z) < 1e-6)


def on_corner_x(_a, b):
    x = b.translation.x
    return (f"V during the drag puts it on a target corner's x ({x / k():.4f} cm)",
            any(abs(x - c.x) < 1e-5 for c in corners()))


def on_grid(_a, b):
    x = b.translation.x / k()
    return f"X during the drag puts it on a whole cm grid line ({x:.4f} cm)", abs(x - round(x)) < 1e-4


def turned_steps_about_z(a, b):
    r = (a.to_3x3().inverted() @ b.to_3x3()).to_quaternion()
    ang = math.degrees(r.angle)
    axis = r.axis
    stp = math.degrees(ts().snap_angle_increment_3d)
    return (f"turned in whole {stp:.1f} deg steps about its own Z ({ang:.4f} deg, axis "
            f"{tuple(round(v, 4) for v in axis)})",
            ang > 1 and abs(ang / stp - round(ang / stp)) < 1e-3 and abs(abs(axis.z) - 1) < 1e-4)


def scaled_x_only(_a, _b):
    s = arm().pose.bones[C["name"]].scale
    return (f"only the X scale changed ({tuple(round(v, 4) for v in s)})",
            abs(s.x - 1) > 0.01 and abs(s.y - 1) < 1e-6 and abs(s.z - 1) < 1e-6)


step(prepare('EDIT', 1, "builtin.move", 'GLOBAL'))
drag("edit_move_v_during", 'move', keys={4: [('V', 'PRESS')]}, checks=(along_x, on_corner_x))
step(prepare('POSE', 1, "builtin.move", 'GLOBAL'))
drag("pose_move_x_during", 'move', keys={4: [('X', 'PRESS')]}, checks=(along_x, on_grid))
step(prepare('POSE', 0, "builtin.rotate", 'LOCAL'))
drag("pose_rotate_j_during", 'rotate', keys={3: [('J', 'PRESS')]}, checks=(turned_steps_about_z,))
step(prepare('POSE', 0, "builtin.scale", 'LOCAL'))
drag("pose_scale_x", 'scale', checks=(scaled_x_only,))


@step
def s_back():
    if bpy.context.mode != 'OBJECT':
        in_3d(lambda: bpy.ops.object.mode_set(mode='OBJECT'))


run()
