"""#626: Delete with joints picked in Pose Mode and in skeleton Edit Mode over the viewport deletes the picked joints
with the joints below them, like Maya; Ctrl+Z brings them back."""

import os
import sys
from importlib import import_module

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, load_maya_layout, run, setup, step, win  # noqa: E402

C = {}


def v3d():
    area = max((a for a in win().screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)
    return area, next(r for r in area.regions if r.type == 'WINDOW')


def over_view():
    _a, r = v3d()
    ev('MOUSEMOVE', 'NOTHING', x=r.x + r.width // 2, y=r.y + r.height // 3)


def key(t, **m):
    ev(t, 'PRESS', **m)
    ev(t, 'RELEASE', **m)


def chain():
    ctx = bpy.context
    if ctx.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        if ob.type == 'ARMATURE':
            bpy.data.objects.remove(ob)
    joints = import_module(MODULE + ".operators.joints")
    a = joints.new_skeleton(ctx)
    names, parent = [], None
    for z in (0.0, 1.0, 2.0):
        parent = joints.add_joint(a, Vector((0, 0, z)), parent, length=0.5)
        names.append(parent)
    joints.finish(ctx, a, names)
    ctx.view_layer.objects.active = a
    a.select_set(True)
    C.update(arm=a.name, names=names)
    return a, names


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_pose():
    bpy.ops.allset.keymap_activate()
    a, n = chain()
    if a.mode != 'POSE':
        bpy.ops.object.mode_set(mode='POSE')
    for pb in a.pose.bones:
        pb.select = pb.name == n[1]
    a.data.bones.active = a.data.bones[n[1]]
    bpy.ops.ed.undo_push(message="setup")
    over_view()
    key('DEL')


@step
def s_pose_check():
    a = bpy.data.objects[C["arm"]]
    bones = [b.name for b in a.data.bones]
    check(f"Delete with joint2 picked in Pose Mode deletes joint2 and joint3 ({bones})", bones == [C["names"][0]])
    over_view()
    key('Z', ctrl=True)


@step
def s_pose_undo():
    a = bpy.data.objects[C["arm"]]
    check(f"Ctrl+Z brings them back ({[b.name for b in a.data.bones]})", len(a.data.bones) == 3)
    a, n = chain()
    bpy.ops.object.mode_set(mode='EDIT')
    for eb in a.data.edit_bones:
        eb.select = eb.select_head = eb.select_tail = eb.name == n[1]
    over_view()
    key('DEL')


@step
def s_edit_check():
    a = bpy.data.objects[C["arm"]]
    bones = [b.name for b in (a.data.edit_bones if a.mode == 'EDIT' else a.data.bones)]
    check(f"Delete with joint2 picked in skeleton Edit Mode deletes joint2 and joint3 ({bones})",
          bones == [C["names"][0]])
    key('ESC')


run()
