"""PR #592: Mesh Display normals like Maya.

Average works on every selected mesh at once with the distance in world space (vertices of two meshes that touch are
averaged together; a group whose normals cancel out gets Replace Zero Normals By). Set to Face gives the chosen
corners their face normal: the faces' edges become hard, and with Set user normal they are locked; without it they are
computed (unlocked) face normals. Normals drawn by the kit: every normals kind has its theme colour,
and the line ends are the points moved along their world normals."""

from importlib import import_module

import bmesh
import bpy
from mathutils import Matrix, Vector

import kit

nm = import_module(kit.MODULE + ".operators.normals_maya")
on = import_module(kit.MODULE + ".ui.object_normals")
units = import_module(kit.MODULE + ".operators.units")


def _fresh():
    if bpy.context.active_object is not None and bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    for me in list(bpy.data.meshes):
        bpy.data.meshes.remove(me)


def _cube(name, location=(0.0, 0.0, 0.0), size=1.0, smooth=True):
    """A cube (size per side) with smooth faces and no sharp edges."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=size)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = smooth
    ob = bpy.data.objects.new(name, me)
    ob.location = location
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _select(*obs):
    for o in bpy.context.scene.objects:
        o.select_set(o in obs)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.context.view_layer.update()


def _corner(ob, co_world):
    """Corner normals (world directions) at the vertex at ``co_world``."""
    me = ob.data
    m = ob.matrix_world
    v = next(v.index for v in me.vertices if (m @ v.co - Vector(co_world)).length < 1e-5)
    r = m.to_3x3().inverted().transposed()
    return [(r @ me.corner_normals[li].vector).normalized() for li, lp in enumerate(me.loops) if lp.vertex_index == v]


def _near(a, b, tol=2e-3):
    return (Vector(a) - Vector(b)).length < tol


def test_average_joins_touching_vertices_of_two_meshes():
    _fresh()
    a = _cube("a")
    b = _cube("b", location=(1.0, 0.0, 0.0))
    _select(a, b)
    assert bpy.ops.allset.average_normals(distance=0.0) == {'FINISHED'}
    want = Vector((0.0, 1.0, 1.0)).normalized()        # the corner at (0.5, 0.5, 0.5): +x and -x cancel out
    for ob in (a, b):
        for n in _corner(ob, (0.5, 0.5, 0.5)):
            assert _near(n, want), (ob.name, tuple(n))
    far = Vector((-1.0, 1.0, 1.0)).normalized()        # a's outer corner keeps its own average
    assert all(_near(n, far) for n in _corner(a, (-0.5, 0.5, 0.5)))
    assert all(nm.locked_corners(ob.data)[0] for ob in (a, b))


def test_average_distance_is_world_space_and_zero_sums_are_replaced():
    _fresh()
    s = _cube("s")
    s.scale = (0.001, 0.001, 0.001)                     # every vertex within the distance of the others
    _select(s)
    d = 0.01 / units.maya_unit(bpy.context.scene)       # 0.01 Blender units, in Maya units
    assert bpy.ops.allset.average_normals(distance=d) == {'FINISHED'}
    for n in (s.data.corner_normals[i].vector for i in range(len(s.data.loops))):
        assert _near(n, (1.0, 0.0, 0.0)), tuple(n)


def _edit_select_face(ob, normal):
    _select(ob)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.context.tool_settings.mesh_select_mode = (False, False, True)
    bm = bmesh.from_edit_mesh(ob.data)
    for el in (*bm.verts, *bm.edges, *bm.faces):
        el.select = False
    face = max(bm.faces, key=lambda f: f.normal.dot(Vector(normal)))
    face.select_set(True)
    bm.select_flush_mode()
    bmesh.update_edit_mesh(ob.data)
    return face.index


def test_set_to_face_user_normal_locks_the_face_and_hardens_its_edges():
    _fresh()
    c = _cube("c")
    fi = _edit_select_face(c, (0, 0, 1))
    assert bpy.ops.allset.set_to_face_normal(user_normal=True) == {'FINISHED'}
    bpy.ops.object.mode_set(mode='OBJECT')
    me = c.data
    poly = me.polygons[fi]
    locked = nm.locked_corners(me)
    for li in poly.loop_indices:
        assert _near(me.corner_normals[li].vector, (0, 0, 1)) and locked[li], li
    keys = set(poly.edge_keys)
    assert all(e.use_edge_sharp == (e.key in keys) for e in me.edges)


def test_set_to_face_without_user_normal_gives_computed_face_normals():
    _fresh()
    c = _cube("c")
    fi = _edit_select_face(c, (0, 0, 1))
    assert bpy.ops.allset.set_to_face_normal(user_normal=False) == {'FINISHED'}
    bpy.ops.object.mode_set(mode='OBJECT')
    me = c.data
    poly = me.polygons[fi]
    locked = nm.locked_corners(me)
    for li in poly.loop_indices:
        assert _near(me.corner_normals[li].vector, (0, 0, 1)) and not locked[li], li
    keys = set(poly.edge_keys)
    assert all(e.use_edge_sharp == (e.key in keys) for e in me.edges)


def test_set_to_face_on_a_mesh_with_a_locked_normal_gives_unlocked_face_normals():
    _fresh()
    c = _cube("c")
    _select(c)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.context.tool_settings.mesh_select_mode = (True, False, False)
    bm = bmesh.from_edit_mesh(c.data)
    for el in (*bm.verts, *bm.edges, *bm.faces):
        el.select = False
    low = min(bm.verts, key=lambda v: v.co.z + v.co.x * 1e-3 + v.co.y * 1e-6)    # a vertex not on the top face
    low.select = True
    bmesh.update_edit_mesh(c.data)
    assert bpy.ops.allset.lock_normals() == {'FINISHED'}
    fi = _edit_select_face(c, (0, 0, 1))
    assert bpy.ops.allset.set_to_face_normal(user_normal=False) == {'FINISHED'}
    bpy.ops.object.mode_set(mode='OBJECT')
    me = c.data
    poly = me.polygons[fi]
    locked = nm.locked_corners(me)
    for li in poly.loop_indices:
        assert _near(me.corner_normals[li].vector, (0, 0, 1)) and not locked[li], li
    keys = set(poly.edge_keys)
    assert all(e.use_edge_sharp for e in me.edges if e.key in keys)


class _Theme:
    normal = (0.1, 0.2, 0.3)
    vertex_normal = (0.4, 0.5, 0.6)


def test_every_normals_kind_has_its_colour():
    got = on.colours(_Theme)
    assert set(got) == set(on.PROPS), got
    assert got["VERTEX"] == _Theme.vertex_normal and got["FACE"] == _Theme.normal


def test_segments_follow_the_world_normal():
    import numpy as np
    m = Matrix.Translation((1, 2, 3)) @ Matrix.Diagonal((2, 1, 1, 1))
    pts = np.array([[0, 0, 0]], dtype=np.float32)
    dirs = np.array([[1, 1, 0]], dtype=np.float32)
    out = on.segments(pts, dirs, m, 0.5)
    assert _near(out[0], (1, 2, 3))
    want = Vector((1, 2, 3)) + Vector((0.5, 1, 0)).normalized() * 0.5   # inverse transpose of the scale
    assert _near(out[1], want, 1e-4), (out[1], want)


def test_two_sided_lighting_row():
    data = import_module(kit.MODULE + ".ui.panel_menu_data")
    state = import_module(kit.MODULE + ".ui.panel_state")
    assert ("set", "TWO_SIDED", "Two Sided Lighting") in data.LIGHTING
    assert "TWO_SIDED" in state.TIPS
