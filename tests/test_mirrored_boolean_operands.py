"""Booleans with a mirrored object (a negative scale on one or three axes): the result is the same as with the same
shape unmirrored, for the cuts the kit builds itself (Slice, Hole Punch, Cut Out, Split Edges) and for Union /
Difference / Intersection. The cube and the cylinder are symmetric, so the mirrored copy has the same world shape."""

import bmesh
import bpy


def _run(kind, base_scale, cutter_scale):
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    bpy.ops.mesh.primitive_cube_add(size=2)
    base = bpy.context.active_object
    base.name = "Base"
    base.scale = base_scale
    bpy.ops.mesh.primitive_cylinder_add(radius=0.5, depth=4, location=(0.3, 0, 0))
    cut = bpy.context.active_object
    cut.scale = cutter_scale
    bpy.ops.object.select_all(action='DESELECT')
    base.select_set(True)
    cut.select_set(True)
    bpy.context.view_layer.objects.active = cut
    assert bpy.ops.allset.boolean(operation=kind) == {'FINISHED'}
    ob = bpy.data.objects["Base"]
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    bm = bmesh.new()
    bm.from_mesh(ev.to_mesh())
    ev.to_mesh_clear()
    bm.transform(ob.matrix_world)
    out = (len(bm.faces), round(sum(f.calc_area() for f in bm.faces), 3),
           sorted(tuple(round(c, 3) for c in v.co) for v in bm.verts))
    bm.free()
    return out


def test_mirrored_operands():
    for kind in ('HOLE_PUNCH', 'CUT_OUT', 'SLICE', 'SPLIT_EDGES', 'UNION', 'DIFFERENCE', 'INTERSECT'):
        plain = _run(kind, (1, 1, 1), (1, 1, 1))
        for base_scale, cutter_scale in (((1, 1, 1), (-1, 1, 1)), ((1, 1, 1), (-1, -1, -1)), ((-1, 1, 1), (1, 1, 1)),
                                         ((1, -1, 1), (-1, 1, 1))):
            got = _run(kind, base_scale, cutter_scale)
            assert got[:2] == plain[:2] and got[2] == plain[2], (kind, base_scale, cutter_scale, got[:2], plain[:2])
