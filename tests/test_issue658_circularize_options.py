"""Issue #658: Circularize Normal Orientation and Alignment.

Normal Orientation picks the circle's plane: Face Average = the summed area normal of every face touching the moved
vertices; Edge Loop = the moved vertices taken in index order (each neighbouring pair adds the cross product of
their offsets from the centre, a term pointing 90 degrees or more away from the sum so far is skipped); Automatic =
Edge Loop on an edge selection, Face Average on faces and vertices. Alignment Surface puts every moved vertex back
onto the mesh as it was: Surface (average) along the circle's normal, Surface (per-vertex) along the vertex's own
normal (unit face normals weighted by the corner angle); with either, Normal Offset changes nothing."""

import math
from importlib import import_module

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import kit

poly = import_module(kit.MODULE + ".operators.poly_maya")
nodes = import_module(kit.MODULE + ".operators.poly_nodes")

BLOCK = (14, 15, 20, 21)          # a 2 x 2 block of faces in the middle of the 6 x 6 grid


def _bumpy():
    """A 6 x 6 grid of quads on a wavy, tilted surface (vertex r * 7 + c)."""
    bm = bmesh.new()
    vs = []
    for r in range(7):
        for c in range(7):
            x, y = c - 3.0, r - 3.0
            vs.append(bm.verts.new((x, y, 0.35 * math.sin(1.3 * x + 0.4) * math.cos(0.9 * y - 0.3) + 0.15 * x)))
    for r in range(6):
        for c in range(6):
            a = r * 7 + c
            bm.faces.new((vs[a], vs[a + 1], vs[a + 8], vs[a + 7]))
    bm.verts.index_update()
    bm.faces.index_update()
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    return bm


def _select(bm, kind):
    faces = [bm.faces[i] for i in BLOCK]
    if kind == 'FACE':
        for f in faces:
            f.select = True
            for v in f.verts:
                v.select = True
        return
    for e in bm.edges:
        if sum(f in faces for f in e.link_faces) == 1:
            e.select = True
            for v in e.verts:
                v.select = True


def _run(kind, orientation=0, alignment=0, normal_offset=0.0):
    bm = _bumpy()
    before = [v.co.copy() for v in bm.verts]
    _select(bm, kind)
    assert poly.circularize_loops(bm, kind, normal_offset=normal_offset, orientation=orientation,
                                  alignment=alignment) == 1
    after = [v.co.copy() for v in bm.verts]
    bm.free()
    return before, after


def _plane_normal(pts):
    c = sum(pts, Vector()) / len(pts)
    # the normal of a flat point set: the largest cross product of offsets from the centre
    n = max((((a - c).cross(b - c)) for a in pts for b in pts), key=lambda v: v.length)
    for p in pts:
        assert abs((p - c).dot(n.normalized())) < 1e-5, "the circle is not flat"
    return n.normalized()


def _picked(kind):
    """The vertices Circularize places: the block's vertices (faces) or its border loop (edges), in index order."""
    bm = _bumpy()
    faces = [bm.faces[i] for i in BLOCK]
    if kind == 'FACE':
        out = {v.index for f in faces for v in f.verts}
    else:
        out = {v.index for e in bm.edges if sum(f in faces for f in e.link_faces) == 1 for v in e.verts}
    bm.free()
    return sorted(out)


def _angle(a, b):
    a, b = a.normalized(), b.normalized()
    return math.degrees(math.atan2(a.cross(b).length, abs(a.dot(b))))


def _face_sum(before, moved):
    bm = _bumpy()
    bm.verts.ensure_lookup_table()
    touch = {f for i in moved for f in bm.verts[i].link_faces}
    n = sum((poly._newell([v.co for v in f.verts]) for f in touch), Vector())
    bm.free()
    return n


def _border_fit(before):
    """The plane that best fits the block's border loop (Normal Orientation Edge Loop)."""
    import numpy as np
    pts = np.array([tuple(before[i]) for i in _picked('EDGE')])
    return Vector(np.linalg.eigh(np.cov((pts - pts.mean(axis=0)).T))[1][:, 0])


def test_normal_orientation():
    for kind in ('FACE', 'EDGE'):
        res = {o: _run(kind, o) for o in (0, 1, 2)}
        normals = {}
        for o, (before, after) in res.items():
            moved = _picked(kind)
            normals[o] = _plane_normal([after[i] for i in moved])
            want = _face_sum(before, moved) if o == 1 else _border_fit(before)
            if o == 0:
                want = _border_fit(before) if kind == 'EDGE' else _face_sum(before, moved)
            assert _angle(normals[o], want) < 1e-3, (kind, o, _angle(normals[o], want))
        # the choices really differ on this surface
        assert _angle(normals[1], normals[2]) > 3.0, (kind, _angle(normals[1], normals[2]))
        same = 2 if kind == 'EDGE' else 1
        assert max((a - b).length for a, b in zip(res[0][1], res[same][1])) < 1e-6, kind


def _surface(bm=None):
    """The unmoved mesh (the grid by default), each quad split on its shorter diagonal, other faces fanned."""
    own = bm is None
    bm = _bumpy() if own else bm
    bm.verts.index_update()
    tris = []
    for f in bm.faces:
        p = [v.co for v in f.verts]
        i = [v.index for v in f.verts]
        if len(i) != 4:
            tris += [(i[0], i[k], i[k + 1]) for k in range(1, len(i) - 1)]
        elif (p[0] - p[2]).length <= (p[1] - p[3]).length:
            tris += [(i[0], i[1], i[2]), (i[0], i[2], i[3])]
        else:
            tris += [(i[1], i[2], i[3]), (i[1], i[3], i[0])]
    tree = BVHTree.FromPolygons([v.co.copy() for v in bm.verts], tris, all_triangles=True)
    if own:
        bm.free()
    return tree


def test_alignment_surface():
    tree = _surface()
    for kind in ('FACE', 'EDGE'):
        before, flat = _run(kind)
        moved = _picked(kind)
        n = _plane_normal([flat[i] for i in moved])
        for alignment in (1, 2):
            _b, after = _run(kind, alignment=alignment)
            for i in moved:
                loc = tree.find_nearest(after[i])[0]
                assert (loc - after[i]).length < 1e-5, (kind, alignment, i)      # back on the surface
            if alignment == 2:       # moved along the circle's normal only
                for i in moved:
                    d = after[i] - flat[i]
                    assert (d - n * d.dot(n)).length < 1e-5, (kind, i)
            # Normal Offset changes nothing with a Surface alignment
            _b, offset = _run(kind, alignment=alignment, normal_offset=0.3)
            assert max((a - b).length for a, b in zip(after, offset)) < 1e-6, (kind, alignment)


def test_rows_editable():
    """On the node (In-View Editor / Channel Box INPUTS) both rows work; Supporting Edges stays greyed out."""
    extrude = import_module(kit.MODULE + ".operators.extrude")
    in_view = import_module(kit.MODULE + ".ui.in_view")
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8)
    ob = bpy.context.active_object
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.context.tool_settings.mesh_select_mode = (False, False, True)
    bpy.ops.mesh.select_all(action='DESELECT')
    bm = bmesh.from_edit_mesh(ob.data)
    for f in bm.faces:
        if f.calc_center_median().x > 0.55:
            f.select_set(True)
    bmesh.update_edit_mesh(ob.data)
    assert bpy.ops.allset.circularize() == {'FINISHED'}
    rec = extrude.current(ob)
    assert rec is not None and rec.name.startswith("polyCircularize")
    assert not in_view.greyed(rec, "normal_orientation") and not in_view.greyed(rec, "alignment")
    assert in_view.greyed(rec, "supporting_edges")
    flat = [v.co.copy() for v in bmesh.from_edit_mesh(ob.data).verts]
    results = {}
    for field, value in (("alignment", 2), ("alignment", 0), ("normal_orientation", 2)):
        assert extrude.set_params(bpy.context, **{field: value}) == {'FINISHED'}
        results[(field, value)] = [v.co.copy() for v in bmesh.from_edit_mesh(ob.data).verts]
    assert max((a - b).length for a, b in zip(flat, results[("alignment", 2)])) > 1e-3, "Surface moves the points"
    assert max((a - b).length for a, b in zip(flat, results[("alignment", 0)])) < 1e-6, "back to Automatic"
    # a symmetric cap: the plane fitted to its border is the faces' own plane, so Edge Loop keeps the same circle
    assert max((a - b).length for a, b in zip(flat, results[("normal_orientation", 2)])) < 1e-4, "Edge Loop"
    bpy.ops.object.mode_set(mode='OBJECT')


def test_operator_alignment():
    """Edit Mesh > Circularize with Alignment Surface (average) from the options keeps the points on the surface."""
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8)
    ob = bpy.context.active_object
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.context.tool_settings.mesh_select_mode = (False, False, True)
    bpy.ops.mesh.select_all(action='DESELECT')
    bm = bmesh.from_edit_mesh(ob.data)
    tree = _surface(bm)
    for f in bm.faces:
        if f.calc_center_median().x > 0.55:
            f.select_set(True)
    bmesh.update_edit_mesh(ob.data)
    assert bpy.ops.allset.circularize(alignment='2') == {'FINISHED'}
    for v in bmesh.from_edit_mesh(ob.data).verts:
        if v.select:
            assert (tree.find_nearest(v.co)[0] - v.co).length < 1e-5
    bpy.ops.object.mode_set(mode='OBJECT')
