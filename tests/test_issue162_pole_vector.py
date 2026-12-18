"""#162: the default pole vector of a new RP IK handle, like Maya. It is worked out with every joint at its preferred
angle (a start joint turned by hand doesn't change it), in the start joint's parent space (an unevenly scaled
skeleton object), and a straight 2-bone chain whose middle joint has no jointOrient, rotate or preferred angle first
gets the preferred angle 90° about that joint's Y axis (its own frame, also when that frame is turned against its
bone)."""

import json
import math
from importlib import import_module

import bpy
from mathutils import Matrix, Quaternion, Vector

import kit

ik_rp = import_module(kit.MODULE + ".operators.ik_rp")
ik_handle = import_module(kit.MODULE + ".operators.ik_handle")
rig_maya = import_module(kit.MODULE + ".operators.rig_maya")
joints = import_module(kit.MODULE + ".operators.joints")

BENT = [(0.0, 0.0, 0.0), (1.0, 0.2, 0.6), (2.2, -0.1, 0.0)]


def _clean():
    if bpy.context.object is not None and bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)


def _skeleton(points):
    _clean()
    assert bpy.ops.allset.joint_tool(points=json.dumps(points)) == {'FINISHED'}
    arm = bpy.context.active_object
    assert arm.type == 'ARMATURE', arm
    bpy.ops.object.mode_set(mode='OBJECT')
    return arm, [b.name for b in arm.data.bones]


def _handle(arm, names):
    h = ik_handle.create_ik(bpy.context, arm, (names[0], 'HEAD'), (names[-1], 'HEAD'), "RP")
    assert h is not None
    return h, ik_rp.pole_vector(h)


def test_turned_start_joint_keeps_the_default_pole_vector():
    arm, names = _skeleton(BENT)
    _h, pv_rest = _handle(arm, names)
    arm, names = _skeleton(BENT)
    root = arm.pose.bones[names[0]]
    root.rotation_mode = 'XYZ'
    root.rotation_euler = (0.4, -0.7, 1.1)
    bpy.context.view_layer.update()
    _h, pv = _handle(arm, names)
    assert (pv - pv_rest).length < 1e-5, (tuple(pv), tuple(pv_rest))
    _clean()


def test_unevenly_scaled_skeleton_takes_the_pole_vector_in_its_own_space():
    arm, names = _skeleton(BENT)
    arm.scale = (1.0, 2.0, 0.5)
    bpy.context.view_layer.update()
    m = arm.matrix_world.to_3x3()
    p0, p1, p2 = (arm.data.bones[n].head_local for n in names)
    d = p2 - p0
    want = (m.inverted().transposed() @ d.cross((p1 - p0).cross(d))).normalized() * 2.0
    _h, pv = _handle(arm, names)
    assert (pv - want).length < 1e-5, (tuple(pv), tuple(want))
    world = [arm.matrix_world @ p for p in (p0, p1, p2)]
    dw = world[2] - world[0]
    plain = dw.cross((world[1] - world[0]).cross(dw)).normalized() * 2.0
    assert (pv - plain).length > 0.05, "differs from the plane of the world points"
    _clean()


def _two_bone(bend_deg):
    a = math.radians(bend_deg)
    return [(0.0, 0.0, 0.0), (2.0, 0.0, 0.0), (2.0 + 3.0 * math.cos(a), 3.0 * math.sin(a), 0.0)]


def test_straight_two_bone_chain_gets_the_preferred_angle():
    arm, names = _skeleton(_two_bone(0.0))
    _handle(arm, names)
    mid = arm.pose.bones[names[1]]
    assert [round(a, 6) for a in mid[rig_maya.PREFERRED_PROP]] == [0.0, 0.0, 90.0]
    # the Joint Tool aims each joint at the next one: a 0.2° bend is a 0.2° jointOrient on the middle joint
    arm, names = _skeleton(_two_bone(0.2))
    _handle(arm, names)
    assert rig_maya.PREFERRED_PROP not in arm.pose.bones[names[1]]
    _clean()


def test_auto_preferred_angle_turns_about_the_joint_y_axis():
    arm, names = _skeleton(_two_bone(0.0))
    q = Quaternion((0.0, 1.0, 0.0), math.radians(90.0))           # Maya frames turned 90° about the bones
    for n in names:
        arm.data.bones[n][joints.MAYA_FRAME] = list(q)
    _handle(arm, names)
    got = arm.pose.bones[names[1]][rig_maya.PREFERRED_PROP]
    from mathutils import Euler
    rot = Euler([math.radians(a) for a in got], 'XYZ').to_matrix()
    axis = joints.JOINT_AXES @ q.to_matrix() @ Vector((0.0, 1.0, 0.0))
    want = Matrix.Rotation(math.radians(90.0), 3, axis)
    assert max(abs(a - b) for ra, rb in zip(rot, want) for a, b in zip(ra, rb)) < 1e-6, got
    _clean()


def test_two_bone_elbow_stays_on_the_pole_vector_side():
    """A 2-bone RP chain bends toward its pole vector (Maya: the elbow on the pv side of start -> goal) for near and
    far goals, also when the upper bone is past 90° from start -> goal at rest or for the goal."""
    for bend in (60.0, 150.0):
        for dist in (1.5, 3.0, 4.5):
            for tilt in (0.0, 0.7, -1.2):
                arm, names = _skeleton(_two_bone(bend))
                h, _pv = _handle(arm, names)
                root = arm.matrix_world @ arm.pose.bones[names[0]].head
                h.location = root + Vector((math.cos(tilt), 0.3, math.sin(tilt))).normalized() * dist
                for _ in range(3):
                    bpy.context.view_layer.update()
                    ik_rp.update_handle(h)
                bpy.context.view_layer.update()
                elbow = arm.matrix_world @ arm.pose.bones[names[1]].head
                u = (h.matrix_world.translation - root).normalized()
                pv = ik_rp.pole_vector(h)
                v = pv - u * pv.dot(u)
                e = elbow - root
                e = e - u * e.dot(u)
                assert e.length > 1e-3 and e.normalized().dot(v.normalized()) > 0.999, (bend, dist, tilt, tuple(e), tuple(v))
    _clean()
