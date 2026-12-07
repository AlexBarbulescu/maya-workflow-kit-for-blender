"""#685: Create > Polygon Type makes a new type like Maya: the text "3D Type", standing upright and readable from the
front view, with depth (not a flat outline)."""
from importlib import import_module

import bpy
from mathutils import Vector

import kit

create = import_module(kit.MODULE + ".operators.create")
units = import_module(kit.MODULE + ".operators.units")


def _type():
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    assert bpy.ops.allset.create(kind='TEXT') == {'FINISHED'}
    return bpy.context.view_layer.objects.active


def _world_bounds(ob):
    bpy.context.view_layer.update()
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = ev.to_mesh()
    try:
        pts = [ob.matrix_world @ v.co for v in mesh.vertices]
    finally:
        ev.to_mesh_clear()
    assert pts, "the type has geometry"
    return (Vector([min(p[i] for p in pts) for i in range(3)]), Vector([max(p[i] for p in pts) for i in range(3)]))


def test_default_text_and_depth():
    ob = _type()
    k = units.maya_unit(bpy.context.scene)
    assert ob.type == 'FONT' and ob.data.body == "3D Type", ob.data.body
    lo, hi = _world_bounds(ob)
    depth = hi.y - lo.y
    assert abs(depth - 2.5 * k) < 1e-3 * k, f"the type is 2.5 units deep, toward the front view ({depth / k})"


def test_upright_facing_front():
    ob = _type()
    k = units.maya_unit(bpy.context.scene)
    lo, hi = _world_bounds(ob)
    # reads left to right along X, its capitals standing up along Z from the base line at 0
    assert hi.x - lo.x > 30 * k, (lo, hi)
    assert -4.0 * k < lo.z < 0.0, lo           # only the descender of the "y" below the base line
    tall = hi.z
    assert 9.0 * k < tall < 10.0 * k, f"capitals about 9.4 units tall ({tall / k})"
    # the face of the letters looks at the front view (-Y in Blender)
    front = ob.matrix_world.to_3x3() @ Vector((0.0, 0.0, 1.0))
    assert front.y < -0.99, front
    assert tuple(round(v, 6) for v in ob.location) == (0.0, 0.0, 0.0)


def test_extrude_distance_row_is_whole_depth():
    """The Attribute Editor's Extrude Distance is the whole depth, front to back: a new Type shows 2.5
    and typing 4 makes the letters 4 deep."""
    ob = _type()
    k = units.maya_unit(bpy.context.scene)
    assert abs(ob.data.allset_extrude_distance - 2.5 * k) < 1e-6 * k, ob.data.allset_extrude_distance
    ob.data.allset_extrude_distance = 4.0 * k
    lo, hi = _world_bounds(ob)
    assert abs((hi.y - lo.y) - 4.0 * k) < 1e-3 * k, (hi.y - lo.y) / k
