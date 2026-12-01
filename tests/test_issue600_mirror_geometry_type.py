"""#600: Mirror's Geometry Type. Instance makes an instance of each selected object and Flip turns the object
itself; both scale -1 along the object's own axis about the mirror point (the far side of the selection's bounding
box, the object's pivot or the world origin), Flip UVs flips the UVs of a flipped object, Copy keeps the polyMirror
node."""

import math
from importlib import import_module

import bpy
from mathutils import Matrix, Vector

import kit

mesh_maya = import_module(kit.MODULE + ".operators.mesh_maya")


def _clear():
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)


def _cube(name, loc, rot_z=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=(0.0, 0.0, rot_z))
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = (1.0, 1.0, 2.0)
    bpy.context.view_layer.update()
    return ob


def _select(*obs):
    for o in bpy.context.scene.objects:
        o.select_set(o in obs)
    bpy.context.view_layer.objects.active = obs[0]


def _mirror(**kw):
    assert bpy.ops.allset.mirror('EXEC_DEFAULT', cut=False, **kw) == {'FINISHED'}
    bpy.context.view_layer.update()


def _reflect(p, u, c):
    return p - 2.0 * (p - c).dot(u) * u


def _world_verts(ob):
    return sorted(tuple(round(x, 4) for x in ob.matrix_world @ v.co) for v in ob.data.vertices)


def test_instance_shares_the_mesh_and_mirrors_about_the_world_origin():
    _clear()
    a = _cube("a", (1.0, 0.5, 2.0), math.radians(30))
    before = a.matrix_world.copy()
    _select(a)
    _mirror(geometry_type='INSTANCE', position='WORLD', axis='X')
    inst = [o for o in bpy.context.scene.objects if o is not a]
    assert len(inst) == 1 and inst[0].data is a.data, [o.name for o in inst]
    b = inst[0]
    assert a.matrix_world == before, "the original stays"
    assert b.select_get() and not a.select_get() and bpy.context.view_layer.objects.active is b
    u = before.to_3x3().col[0].normalized()
    want = _reflect(before.translation, u, Vector((0, 0, 0)))
    assert (b.matrix_world.translation - want).length < 1e-5, (tuple(b.matrix_world.translation), tuple(want))
    assert b.matrix_world.determinant() < 0 and abs(b.scale[0] + 1.0) < 1e-6, tuple(b.scale)
    # every point of the instance is the original's point reflected along the object's own X axis
    want_pts = sorted(tuple(round(x, 4) for x in _reflect(before @ v.co, u, Vector((0, 0, 0))))
                      for v in a.data.vertices)
    assert _world_verts(b) == want_pts


def test_flip_turns_the_object_itself_about_its_pivot_or_the_bounding_box():
    _clear()
    a = _cube("a", (1.0, 0.5, 2.0), math.radians(30))
    m = a.matrix_world.copy()
    _select(a)
    _mirror(geometry_type='FLIP', position='OBJECT', axis='Y')
    assert len(bpy.context.scene.objects) == 1
    assert (a.matrix_world.translation - m.translation).length < 1e-6     # about its own pivot: it stays in place
    assert abs(a.scale[1] + 1.0) < 1e-6 and a.select_get()
    # bounding box, + direction: the far + side of the box on the axis, other coordinates 0
    _clear()
    a = _cube("a", (1.0, 0.5, 2.0), math.radians(30))
    b = _cube("b", (-3.0, 0.0, 0.0))
    ma, mb = a.matrix_world.copy(), b.matrix_world.copy()
    xmax = max((o.matrix_world @ Vector(c)).x for o in (a, b) for c in o.bound_box)
    _select(a, b)
    _mirror(geometry_type='FLIP', position='BOUNDING_BOX', axis='X', direction='POSITIVE')
    c = Vector((xmax, 0.0, 0.0))
    for ob, m0 in ((a, ma), (b, mb)):
        want = _reflect(m0.translation, m0.to_3x3().col[0].normalized(), c)
        assert (ob.matrix_world.translation - want).length < 1e-5, (ob.name, tuple(ob.matrix_world.translation))
    assert len(bpy.context.scene.objects) == 2


def test_instance_of_several_objects_turns_every_instance():
    _clear()
    a = _cube("a", (1.0, 0.0, 0.0))
    b = _cube("b", (-3.0, 0.0, 2.0))
    _select(a, b)
    _mirror(geometry_type='INSTANCE', position='WORLD', axis='X')
    new = [o for o in bpy.context.scene.objects if o not in (a, b)]
    assert len(new) == 2
    for o in new:
        src = a if o.data is a.data else b
        assert (o.matrix_world.translation.x + src.matrix_world.translation.x) < 1e-6, o.name
        assert o.matrix_world.determinant() < 0


def test_flip_with_flip_uvs_flips_the_uvs():
    _clear()
    a = _cube("a", (0.0, 0.0, 0.0))
    uv = a.data.uv_layers.active.data
    us = [d.uv.x for d in uv]
    mid2 = min(us) + max(us)
    _select(a)
    _mirror(geometry_type='FLIP', position='WORLD', flip_uvs=True, flip_uv_direction='LOCAL_U')
    assert all(abs(d.uv.x - (mid2 - u0)) < 1e-6 for d, u0 in zip(a.data.uv_layers.active.data, us))
    vs = [d.uv.y for d in a.data.uv_layers.active.data]
    _mirror(geometry_type='FLIP', position='WORLD', flip_uvs=True, flip_uv_direction='WORLD_V')
    assert all(abs(d.uv.y + v0) < 1e-6 for d, v0 in zip(a.data.uv_layers.active.data, vs))
    # Instance leaves the UVs alone (Flip UVs is greyed for it)
    us = [d.uv.x for d in a.data.uv_layers.active.data]
    _mirror(geometry_type='INSTANCE', position='WORLD', flip_uvs=True)
    assert [d.uv.x for d in a.data.uv_layers.active.data] == us


def test_parented_object_flips_in_world_space():
    _clear()
    p = _cube("p", (2.0, 1.0, 0.0), math.radians(45))
    a = _cube("a", (3.0, 0.0, 1.0))
    a.parent = p
    a.matrix_parent_inverse = p.matrix_world.inverted()
    bpy.context.view_layer.update()
    m = a.matrix_world.copy()
    _select(a)
    _mirror(geometry_type='FLIP', position='WORLD', axis='Z')
    want = _reflect(m.translation, m.to_3x3().col[2].normalized(), Vector((0, 0, 0)))
    assert (a.matrix_world.translation - want).length < 1e-5, (tuple(a.matrix_world.translation), tuple(want))


def test_copy_still_records_the_mirror_node():
    _clear()
    a = _cube("a", (1.0, 0.0, 0.0))
    _select(a)
    n = len(a.data.vertices)
    _mirror(geometry_type='COPY', position='WORLD')
    assert len(bpy.context.scene.objects) == 1 and len(a.data.vertices) > n


def test_object_position_mirrors_across_the_objects_own_axis_plane():
    """Axis Position Object: the plane is the object's own axis plane through its pivot, so a turned object mirrors
    along its own axis (with the node and without Combine)."""
    for combine in (True, False):
        _clear()
        a = _cube("a", (2.0, 1.0, 0.5), math.radians(40))
        m = a.matrix_world.copy()
        local = [v.co.copy() for v in a.data.vertices]
        _select(a)
        _mirror(geometry_type='COPY', position='OBJECT', axis='X', offset=0.25, combine=combine,
                border='NONE')
        flip = Matrix.Diagonal((-1.0, 1.0, 1.0, 1.0))
        off = Matrix.Translation((0.25 * mesh_maya.units.maya_unit(bpy.context.scene), 0.0, 0.0))
        want = sorted(tuple(round(x, 4) for x in m @ off @ flip @ off.inverted() @ co) for co in local)
        got = []
        for o in bpy.context.scene.objects:
            got += _world_verts(o)
        missing = [p for p in want if p not in got]
        assert not missing, (combine, missing[:3])
