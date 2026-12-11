"""#712: Mesh > Mirror on a mesh that lies on one side of the mirror plane. With Cut Geometry on, turning Direction
(or Axis) to the side the mesh is on cuts the whole mesh away: like Maya that gives no error, the node keeps the
values and the mesh is empty; turning back mirrors it again. A drag preview of values the node can't build keeps
the mesh as it was instead of raising."""

from importlib import import_module

import bmesh
import bpy

import kit

units = import_module(kit.MODULE + ".operators.units")
extrude = import_module(kit.MODULE + ".operators.extrude")


def k():
    return units.maya_unit(bpy.context.scene)


def side_cube(x=3.0):
    """A 2-unit cube centred at x (world), on the +X side of the world YZ plane."""
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    extrude.RECORDS.clear()
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0 * k())
    me = bpy.data.meshes.new("pCubeShape1")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("pCube1", me)
    ob.location.x = x * k()
    bpy.context.scene.collection.objects.link(ob)
    for o in bpy.context.scene.objects:
        o.select_set(o is ob)
    bpy.context.view_layer.objects.active = ob
    return ob


def faces(ob):
    return len(ob.data.polygons)


def test_direction_to_the_mesh_side_cuts_it_all_without_error():
    ob = side_cube()
    assert bpy.ops.allset.mirror() == {'FINISHED'}
    assert faces(ob) == 12, faces(ob)                     # the cube and its copy across x = 0
    assert extrude.set_params(bpy.context, axis_direction=0) == {'FINISHED'}
    assert faces(ob) == 0, faces(ob)                      # all of it on the side the cut takes away
    rec = extrude.object_record(ob)
    assert rec is not None and int(rec.params["axis_direction"]) == 0
    assert extrude.set_params(bpy.context, axis_direction=1) == {'FINISHED'}
    assert faces(ob) == 12, faces(ob)


def test_axis_and_position_changes_give_no_error():
    ob = side_cube()
    assert bpy.ops.allset.mirror() == {'FINISHED'}
    for axis in (1, 2, 0):
        for direction in (0, 1):
            for position in (0, 1, 2):
                res = extrude.set_params(bpy.context, axis=axis, axis_direction=direction, mirror_axis=position)
                assert res == {'FINISHED'}, (axis, direction, position, res)
    assert faces(ob) >= 6


def test_edit_mode_round_trip_after_a_full_cut():
    ob = side_cube()
    assert bpy.ops.allset.mirror() == {'FINISHED'}
    assert extrude.set_params(bpy.context, axis_direction=0) == {'FINISHED'}
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.object.mode_set(mode='OBJECT')
    assert faces(ob) == 0
    assert extrude.set_params(bpy.context, axis_direction=1) == {'FINISHED'}
    assert faces(ob) == 12, faces(ob)


def test_plane_on_a_face_leaves_that_face():
    ob = side_cube(0.0)
    assert bpy.ops.allset.mirror() == {'FINISHED'}
    # the plane on the cube's +X face, the cut takes the -X side: only that face is left, its copy merges into it
    assert extrude.set_params(bpy.context, offset=1.0) == {'FINISHED'}
    assert faces(ob) == 1, faces(ob)
    assert extrude.set_params(bpy.context, offset=0.0) == {'FINISHED'}
    assert faces(ob) == 10, faces(ob)                     # two halves merged at x = 0
