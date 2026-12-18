"""Mesh > Smooth (Exponential) with Keep Border, like Maya's: on (the default) the vertices of the mesh border stay
where they are and the new border points sit at the middle of the old border edges; off they slide along the border
curve (the mesh's corners stay when the whole mesh is smoothed). Off with only some faces smoothed, the border of
those faces counts too: with Keep Selection Border off its vertices slide along it, mesh border and corners
included."""

import math
from importlib import import_module

import bmesh
from mathutils import Vector

import kit

ps = import_module(kit.MODULE + ".operators.poly_smooth")


def _tube():
    """An open six-sided tube of radius 1 from y = -1 to 1 (two rings of faces)."""
    bm = bmesh.new()
    rings = [[bm.verts.new((math.cos(a), y, math.sin(a))) for a in (i * math.pi / 3 for i in range(6))]
             for y in (-1.0, 0.0, 1.0)]
    for lo, hi in zip(rings, rings[1:]):
        for i in range(6):
            j = (i + 1) % 6
            bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    return bm


def _grid():
    """A flat 3 x 3 grid of quads from -1 to 1, its top-left corner lifted so its border isn't straight."""
    bm = bmesh.new()
    vs = [[bm.verts.new((-1.0 + 2.0 * i / 3, 0.0, 1.0 - 2.0 * j / 3)) for i in range(4)] for j in range(4)]
    vs[0][1].co.y = 0.4
    faces = [[bm.faces.new((vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i])) for i in range(3)]
             for j in range(3)]
    return bm, vs, faces


def _radii(bm):
    return sorted(round(Vector((v.co.x, v.co.z)).length, 4) for v in bm.verts if abs(abs(v.co.y) - 1.0) < 1e-6)


def test_keep_border_on_keeps_the_border_vertices():
    bm = _tube()
    ps.smooth(bm, list(bm.faces), 1)
    mid = round(math.cos(math.pi / 6), 4)
    assert _radii(bm) == [mid] * 12 + [1.0] * 12, _radii(bm)
    bm.free()


def test_keep_border_off_slides_them_along_the_border():
    bm = _tube()
    ps.smooth(bm, list(bm.faces), 1, keep_border=False)
    mid = round(math.cos(math.pi / 6), 4)
    assert _radii(bm) == [mid] * 12 + [0.875] * 12, _radii(bm)
    bm.free()


def test_whole_mesh_keeps_its_corners():
    for kb in (True, False):
        bm, vs, faces = _grid()
        corner = vs[0][0]
        ps.smooth(bm, list(bm.faces), 1, keep_border=kb)
        assert (corner.co - Vector((-1.0, 0.0, 1.0))).length < 1e-6, (kb, corner.co)
        bm.free()


def test_partial_selection_with_keep_border_off():
    # one corner face: its mesh corner slides along the border (its border neighbours stay: Keep Selection Border)
    bm, vs, faces = _grid()
    corner, a, b = vs[0][0], vs[0][1].co.copy(), vs[1][0].co.copy()
    want = corner.co * 0.75 + (a + b) * 0.125
    ps.smooth(bm, [faces[0][0]], 1, keep_border=False)
    assert (corner.co - want).length < 1e-6, (corner.co, want)
    assert (vs[0][1].co - a).length < 1e-6 and (vs[1][0].co - b).length < 1e-6
    bm.free()
    # Keep Border on: the corner stays
    bm, vs, faces = _grid()
    ps.smooth(bm, [faces[0][0]], 1)
    assert (vs[0][0].co - Vector((-1.0, 0.0, 1.0))).length < 1e-6
    bm.free()
    # Keep Selection Border off too: a vertex on both borders slides along the smoothed faces' border
    bm, vs, faces = _grid()
    v, n1, n2 = vs[1][0], vs[2][0].co.copy(), vs[1][1].co.copy()
    want = v.co * 0.75 + (n1 + n2) * 0.125
    ps.smooth(bm, [faces[1][0], faces[1][1]], 1, keep_selection_border=False, keep_border=False)
    assert (v.co - want).length < 1e-6, (v.co, want)
    bm.free()


def test_node_value_reaches_the_points():
    for kb, r in ((True, 1.0), (False, 0.875)):
        bm = _tube()
        ps._build_smooth(bm, dict(ps.DEFAULTS, keep_border=kb), 1.0)
        assert _radii(bm)[-1] == r, (kb, _radii(bm))
        bm.free()
