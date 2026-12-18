# SPDX-License-Identifier: GPL-3.0-or-later
"""Mesh > Remesh (operators/poly_remesh.py): Maya's triangulation, splitting of long edges (longest first, at the
middle), collapse of short ones, Smooth Strength, and what the triangles keep (UVs, materials)."""

from importlib import import_module

import bmesh
from mathutils import Vector

import kit

remesh_mod = import_module(kit.MODULE + ".operators.poly_remesh")


def _bm(pts, faces):
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in pts]
    for f in faces:
        bm.faces.new([vs[i] for i in f])
    return bm


def _edges(bm):
    return sorted(e.calc_length() for e in bm.edges)


def _quad(w=1.0, h=1.0):
    return _bm([(0, 0, 0), (w, 0, 0), (w, h, 0), (0, h, 0)], [(0, 1, 2, 3)])


def test_long_edges_are_split_until_none_is_longer():
    bm = _quad()
    remesh_mod.remesh(bm, 0.45, 0.0, 0.0)
    assert all(len(f.verts) == 3 for f in bm.faces)
    assert _edges(bm)[-1] <= 0.45 + 1e-6
    # a unit square: halves of the sides and the quarters of the diagonals
    assert len(bm.verts) == 25 and len(bm.faces) == 32, (len(bm.verts), len(bm.faces))
    assert sorted({round(x, 4) for x in _edges(bm)}) == [0.25, 0.3536]
    bm.free()


def test_quad_splits_on_corner_1_to_corner_3():
    bm = _bm([(0, 0, 0), (3, 0, 0), (3, 1, 0), (0, 1, 0)], [(0, 1, 2, 3)])
    remesh_mod.remesh(bm, 100.0, 0.0, 0.0)
    assert len(bm.faces) == 2
    diag = [e for e in bm.edges if len(e.link_faces) == 2]
    assert len(diag) == 1
    ends = {tuple(round(c, 4) for c in v.co) for v in diag[0].verts}
    assert ends == {(3.0, 0.0, 0.0), (0.0, 1.0, 0.0)}, ends
    bm.free()


def test_larger_face_is_a_fan_from_its_last_corner():
    import math
    pts = [(math.cos(2 * math.pi * i / 6), math.sin(2 * math.pi * i / 6), 0.0) for i in range(6)]
    bm = _bm(pts, [tuple(range(6))])
    remesh_mod.remesh(bm, 100.0, 0.0, 0.0)
    last = Vector(pts[5])
    assert len(bm.faces) == 4
    assert all(any((v.co - last).length < 1e-6 for v in f.verts) for f in bm.faces)
    bm.free()


def test_short_edges_collapse_to_their_middle():
    bm = _bm([(0, 0, 0), (3, 0, 0), (3, 1, 0), (0, 1, 0)], [(0, 1, 2, 3)])
    # Collapse Threshold 20 % of 100: every edge is short; one triangle stays
    remesh_mod.remesh(bm, 100.0, 20.0, 0.0)
    assert len(bm.faces) == 1 and len(bm.verts) == 3
    cos = {tuple(round(c, 4) for c in v.co) for v in bm.verts}
    assert (0.0, 0.5, 0.0) in cos, cos          # the left side collapsed to its middle
    bm.free()


def test_smooth_strength_moves_inner_points_only():
    pts, faces = [], []
    for j in range(5):
        for i in range(5):
            jitter = 0.03 if (i, j) == (2, 2) else 0.0
            pts.append((i * 0.25 + jitter, j * 0.25, 0.0))
    for j in range(4):
        for i in range(4):
            a = j * 5 + i
            faces.append((a, a + 1, a + 6, a + 5))
    plain = _bm(pts, faces)
    remesh_mod.remesh(plain, 1.0, 0.0, 0.0)
    smooth = _bm(pts, faces)
    remesh_mod.remesh(smooth, 1.0, 0.0, 1.0)
    moved = [(a.co - b.co).length for a, b in zip(plain.verts, smooth.verts)]
    border = [len([e for e in v.link_edges if len(e.link_faces) == 1]) > 0 for v in plain.verts]
    assert max(moved) > 0.0
    assert all(m < 1e-9 for m, b in zip(moved, border) if b), "mesh-border points stay"
    plain.verts.ensure_lookup_table()
    smooth.verts.ensure_lookup_table()
    centre = next(i for i, v in enumerate(plain.verts) if (v.co - Vector((0.53, 0.5, 0.0))).length < 1e-6)
    v = plain.verts[centre]
    mean = sum((e.other_vert(v).co for e in v.link_edges), Vector()) / len(v.link_edges)
    want = v.co + remesh_mod.SMOOTH_RATE * (mean - v.co)
    assert (smooth.verts[centre].co - want).length < 1e-6
    plain.free()
    smooth.free()


def test_uvs_and_materials_follow_the_split():
    bm = _bm([(0, 0, 0), (1, 0, 0), (2, 0, 0), (2, 1, 0), (1, 1, 0), (0, 1, 0)], [(0, 1, 4, 5), (1, 2, 3, 4)])
    uv = bm.loops.layers.uv.new("map1")
    for f in bm.faces:
        for lp in f.loops:
            lp[uv].uv = (lp.vert.co.x / 2.0, lp.vert.co.y)
    bm.faces.ensure_lookup_table()
    bm.faces[1].material_index = 1
    remesh_mod.remesh(bm, 0.4, 0.0, 0.0)
    uv = bm.loops.layers.uv["map1"]
    for f in bm.faces:
        for lp in f.loops:
            assert (lp[uv].uv - Vector((lp.vert.co.x / 2.0, lp.vert.co.y))).length < 1e-6
        assert f.material_index == (1 if f.calc_center_median().x > 1.0 else 0)
    bm.free()
