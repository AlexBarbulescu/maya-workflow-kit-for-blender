"""#626: Delete / Backspace with joints picked in Pose Mode or skeleton Edit Mode deletes them with the joints below
them (Maya Edit > Delete). GUI (keys, undo): tests/gui/gui_issue626_pose_delete.py."""

from importlib import import_module

import bpy
from mathutils import Vector

import kit

joints = import_module(kit.MODULE + ".operators.joints")


def _chain():
    bpy.ops.wm.read_homefile(use_empty=True)
    ctx = bpy.context
    arm = joints.new_skeleton(ctx)
    names, parent = [], None
    for z in (0.0, 1.0, 2.0):
        parent = joints.add_joint(arm, Vector((0, 0, z)), parent, length=0.5)
        names.append(parent)
    joints.finish(ctx, arm, names)
    ctx.view_layer.objects.active = arm
    return arm, names


def test_delete_keys_in_pose_and_skeleton_edit_mode():
    km = kit.maya_kc().keymaps
    for name in ("Pose", "Armature"):
        for key in ("DEL", "BACK_SPACE"):
            items = [k for k in km[name].keymap_items if k.type == key and not (k.ctrl or k.shift or k.alt)]
            assert items and items[0].idname == "allset.delete_joints", (name, key, [k.idname for k in items])


def test_picked_joints_are_deleted_with_the_joints_below():
    for mode in ('POSE', 'EDIT'):
        arm, n = _chain()
        if arm.mode != mode:
            bpy.ops.object.mode_set(mode=mode)
        if mode == 'POSE':
            for pb in arm.pose.bones:
                pb.select = pb.name == n[1]
        else:
            for eb in arm.data.edit_bones:
                eb.select = eb.select_head = eb.select_tail = eb.name == n[1]
        assert bpy.ops.allset.delete_joints() == {'FINISHED'}
        bones = arm.data.edit_bones if arm.mode == 'EDIT' else arm.data.bones
        assert [b.name for b in bones] == [n[0]], (mode, [b.name for b in bones])
    bpy.ops.object.mode_set(mode='OBJECT')
    assert not bpy.ops.allset.delete_joints.poll()
