"""Edit Mesh > Collapse like Maya: a face collapses edge by edge along its vertex order (the point moves half way to
each next vertex, so a quad a b c d ends at a/8 + b/8 + c/4 + d/2), faces go in index order with merged vertices
counting as their merged point, a face left with fewer than 3 points is skipped; edges collapse to their midpoint,
a chain of edges one after another."""

from importlib import import_module

import bmesh
import bpy
from mathutils import Vector

import kit

emi = import_module(kit.MODULE + ".operators.edit_mesh_items")


def _grid(n):
    """n x n quads on 0..n in X / Y, vertex i = (i % (n + 1), i // (n + 1)), faces row by row (a b c d counter-
    clockwise from the lower left corner)."""
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    w = n + 1
    verts = [(i % w, i // w, 0.0) for i in range(w * w)]
    faces = [(r * w + c, r * w + c + 1, (r + 1) * w + c + 1, (r + 1) * w + c) for r in range(n) for c in range(n)]
    me = bpy.data.meshes.new("grid")
    me.from_pydata(verts, [], faces)
    ob = bpy.data.objects.new("grid", me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    return ob, verts, faces


def _collapse(ob, mode, pick):
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_mode(type=mode)
    bm = bmesh.from_edit_mesh(ob.data)
    for el in (*bm.faces, *bm.edges, *bm.verts):
        el.select_set(False)
    for el in pick(bm):
        el.select_set(True)
    bmesh.update_edit_mesh(ob.data)
    try:
        assert bpy.ops.allset.menu_item(item="Edit Mesh/Collapse") == {'FINISHED'}
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')
    return [v.co.copy() for v in ob.data.vertices]


def _has(points, p):
    return any((q - Vector(p)).length < 1e-6 for q in points)


def _quad_point(verts, face):
    a, b, c, d = (Vector(verts[i]) for i in face)
    return a / 8 + b / 8 + c / 4 + d / 2


def test_one_face():
    ob, verts, faces = _grid(3)
    pts = _collapse(ob, 'FACE', lambda bm: [f for f in bm.faces if f.index == 4])
    assert len(pts) == 13
    assert _has(pts, _quad_point(verts, faces[4])), pts


def test_two_faces_in_index_order():
    ob, verts, faces = _grid(3)
    pts = _collapse(ob, 'FACE', lambda bm: [f for f in bm.faces if f.index in (4, 5)])
    p4 = _quad_point(verts, faces[4])
    # face 5 = (6, 7, 11, 10) -> (p4, 7, 11, p4): half way from p4 to 7, then to 11
    want = ((p4 + Vector(verts[7])) / 2 + Vector(verts[11])) / 2
    assert len(pts) == 11 and _has(pts, want), pts


def test_face_left_with_two_points_is_skipped():
    ob, verts, faces = _grid(4)
    # a 2 x 2 block: after three faces the fourth one has only one vertex of its own left
    pts = _collapse(ob, 'FACE', lambda bm: [f for f in bm.faces if f.index in (5, 6, 9, 10)])
    assert len(pts) == 25 - 9 + 1 + 1, len(pts)
    assert _has(pts, verts[18])


def test_edges_midpoint_and_chain():
    ob, verts, faces = _grid(3)
    pts = _collapse(ob, 'EDGE', lambda bm: [e for e in bm.edges if {v.index for v in e.verts} == {5, 6}])
    assert len(pts) == 15 and _has(pts, (1.5, 1.0, 0.0))
    # edge (5, 6) then (6, 7): the midpoint, then half way from it to 7
    groups = emi.collapse_points([], [[5, 6], [6, 7]], {i: Vector(v) for i, v in enumerate(verts)})
    assert len(groups) == 1 and (groups[0][1] - Vector((2.25, 1.0, 0.0))).length < 1e-9, groups
    groups = emi.collapse_points([], [[6, 7], [5, 6]], {i: Vector(v) for i, v in enumerate(verts)})
    assert (groups[0][1] - Vector((1.75, 1.0, 0.0))).length < 1e-9, groups
    ob, verts, faces = _grid(3)
    order = []

    def chain(bm):
        es = sorted((e for e in bm.edges if {v.index for v in e.verts} in ({5, 6}, {6, 7})), key=lambda e: e.index)
        order.extend(sorted(v.index for v in e.verts) for e in es)
        return es
    pts = _collapse(ob, 'EDGE', chain)
    want = (1.75, 1.0, 0.0) if order[0] == [6, 7] else (2.25, 1.0, 0.0)
    assert len(pts) == 14 and _has(pts, want), (order, pts)
