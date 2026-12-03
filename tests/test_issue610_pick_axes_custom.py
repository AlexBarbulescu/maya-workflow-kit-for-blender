# SPDX-License-Identifier: GPL-3.0-or-later
"""#610: in component mode a pivot pick gives the Move / Rotate axis orientation the picked component's axes (Maya
shows Custom), also when those axes are the World axes the pivot already had; a pivot edit with no pick, or a Reset
Pivot orientation after the pick, leaves the orientation as it was."""

from importlib import import_module

import bpy
from mathutils import Matrix, Vector

import kit

hold = import_module(kit.MODULE + ".operators.hold")
pivot = import_module(kit.MODULE + ".operators.pivot")
pivot_pick = import_module(kit.MODULE + ".operators.pivot_pick")


def _edit_cube(move_axis='GLOBAL', rotate_axis='LOCAL'):
    hold.unregister_cleanup()
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    bpy.ops.mesh.primitive_cube_add()
    sc = bpy.context.scene
    sc.tool_settings.transform_pivot_point = 'BOUNDING_BOX_CENTER'
    sc.cursor.matrix = Matrix.Identity(4)
    pivot.leave_custom_orientation(sc)
    slots = sc.transform_orientation_slots
    slots[pivot.MOVE_SLOT].type = move_axis
    slots[2].type = rotate_axis
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')


def _slot(index):
    return bpy.context.scene.transform_orientation_slots[index].type


def test_pick_with_world_axes_makes_the_orientation_custom():
    _edit_cube()
    hold.COMPONENT.start(bpy.context)
    # a face facing along World X whose first edge runs along Y: its axes are the World axes
    pivot_pick.apply_component(bpy.context, Vector((1, 0, 0)), Matrix.Identity(3))
    hold.COMPONENT.finish(bpy.context)
    assert _slot(pivot.MOVE_SLOT) == pivot.ORIENT_NAME, _slot(pivot.MOVE_SLOT)
    assert _slot(2) == pivot.ORIENT_NAME, _slot(2)


def test_pick_with_turned_axes_makes_the_orientation_custom():
    _edit_cube()
    hold.COMPONENT.start(bpy.context)
    turned = Matrix.Rotation(0.5, 3, 'Z')
    pivot_pick.apply_component(bpy.context, Vector((1, 0, 0)), turned)
    hold.COMPONENT.finish(bpy.context)
    assert _slot(pivot.MOVE_SLOT) == pivot.ORIENT_NAME


def test_position_only_pick_keeps_the_orientation():
    _edit_cube()
    hold.COMPONENT.start(bpy.context)
    pivot_pick.apply_component(bpy.context, Vector((1, 0, 0)), Matrix.Identity(3), shift=True)
    hold.COMPONENT.finish(bpy.context)
    assert _slot(pivot.MOVE_SLOT) == 'GLOBAL', _slot(pivot.MOVE_SLOT)
    assert _slot(2) == 'LOCAL', _slot(2)


def test_no_pick_keeps_the_orientation():
    _edit_cube()
    hold.COMPONENT.start(bpy.context)
    hold.COMPONENT.finish(bpy.context)
    assert _slot(pivot.MOVE_SLOT) == 'GLOBAL'
    assert _slot(2) == 'LOCAL'


def test_reset_orientation_after_the_pick_keeps_the_orientation():
    _edit_cube()
    hold.COMPONENT.start(bpy.context)
    pivot_pick.apply_component(bpy.context, Vector((1, 0, 0)), Matrix.Identity(3))
    hold.COMPONENT.reset(bpy.context, position=False, orientation=True)
    hold.COMPONENT.finish(bpy.context)
    assert _slot(pivot.MOVE_SLOT) == 'GLOBAL', _slot(pivot.MOVE_SLOT)
