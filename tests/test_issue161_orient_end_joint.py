"""Issue #161: Skeleton > Orient Joint on joints that already have a frame. An end joint keeps its frame unless the
secondary axis is set with auto orient (then it takes its parent's frame); a joint whose aim lines up with the way
to its parent takes the axis of its own frame that is least along the aim. Joints made with the Joint Tool start
lined up with the world, so their end joint ends lined up with the world."""

from importlib import import_module

import bpy
from mathutils import Vector

import kit

joints = import_module(kit.MODULE + ".operators.joints")
jf = import_module(kit.MODULE + ".operators.joint_frames")


def _err(a, b):
    return max((a.col[i] - b.col[i]).length for i in range(3))


def _chain(heads, roll=0.7):
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    arm = bpy.data.armatures.new("skeleton1")
    ob = bpy.data.objects.new("skeleton1", arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    prev = None
    for i, h in enumerate(heads):
        eb = arm.edit_bones.new(f"j{i}")
        eb.head = Vector(h)
        nxt = heads[i + 1] if i + 1 < len(heads) else None
        eb.tail = Vector(nxt) if nxt is not None else eb.head + (eb.head - prev.head).normalized()
        eb.roll = roll * (i + 1)
        if prev is not None:
            eb.parent = prev
            eb.use_connect = True
        prev = eb
    bpy.ops.object.mode_set(mode='OBJECT')
    return ob


def _frames(ob):
    return {b.name: jf.maya_bone_frame(b).copy() for b in ob.data.bones}


HEADS = [(0, 0, 0), (3, 0, 2), (6, 0, 1), (8, 1, 2)]


def test_end_joint_keeps_its_frame_without_auto_orient():
    for sao in ("Z+", "NONE"):
        ob = _chain(HEADS)
        before = _frames(ob)
        assert joints.orient(ob, ["j0"], sao, True, "xyz", False) > 0
        after = _frames(ob)
        assert _err(after["j3"], before["j3"]) < 1e-5, sao
        assert _err(after["j1"], before["j1"]) > 1e-2, "the joints with a child are oriented"


def test_end_joint_takes_the_parent_frame_with_auto_orient():
    ob = _chain(HEADS)
    joints.orient(ob, ["j0"], "Z+", True, "xyz", True)
    after = _frames(ob)
    assert _err(after["j3"], after["j2"]) < 1e-5


def test_straight_traditional_joint_uses_its_own_frame():
    # j1 sits on its parent's line: the second axis comes from j1's own frame (the axis least along the aim)
    heads = [(0, 0, 0), (2, 0, 0), (4, 0, 0), (5, 0, 1)]
    ob = _chain(heads, roll=0.0)
    before = _frames(ob)
    joints.orient(ob, ["j0"], "NONE", True, "xyz", False)
    f = _frames(ob)["j1"]
    aim = f.col[0]
    own = before["j1"]
    k = max(range(3), key=lambda i: (-round(abs(own.col[i].dot(aim)), 6), i))
    e = own.col[k] - aim * aim.dot(own.col[k])
    assert (f.col[2] - e.normalized()).length < 1e-5, (f, own)
