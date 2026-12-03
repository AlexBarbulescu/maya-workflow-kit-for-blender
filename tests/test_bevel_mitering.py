"""Bevel Mitering (polyBevel3), like Maya: where two bevelled edges turn in one flat surface (one face on the inner
side, two unbevelled edges on the outer side) Auto / Uniform keep a sharp outer corner, Patch makes the corner a
parallelogram of Segments x Segments quads, Radial an arc of radius 2 W about the inner corner (the outer corner
kept), None no outer corner (each edge ends on the next unbevelled edge, an arc about the old vertex between them).
Also: Segments 2 and 3 keep a flat chain end straight (the old end vertex is a profile point), a two-edge box corner
keeps the Segments 1 corner at every Segments count, and the node carries Mitering and Miter Along (Channel Box
INPUTS and In-View rows Fraction, Segments, Depth, Mitering, Miter Along, Chamfer; Miter Along greyed at Auto)."""

import math
from importlib import import_module

import bmesh
import bpy
from mathutils import Vector

import kit

bev = import_module(kit.MODULE + ".operators.bevel_maya")
miter = import_module(kit.MODULE + ".operators.bevel_miter")
extrude = import_module(kit.MODULE + ".operators.extrude")
in_view = import_module(kit.MODULE + ".ui.in_view")
node_attributes = import_module(kit.MODULE + ".ui.node_attributes")

W = 0.3 * 0.9999          # Fraction 0.3 of the unit grid edges (the kit applies 0.9999 of it)
TOL = 1e-4


ORDERS = ("xy", "yx", "-xy", "-yx")


def _grid(bm, size=2, order="xy"):
    """A flat (2 size) x (2 size) grid of unit quads in the XY plane, facing +Z; ``order`` = the order its vertices
    are made in (x or y first, "-": from the far end)."""
    span = list(range(-size, size + 1))
    if order.startswith("-"):
        span.reverse()
    keys = [(a, b) if order.endswith("xy") else (b, a) for a in span for b in span]
    vs = {k: bm.verts.new((k[0], k[1], 0.0)) for k in keys}
    for x in range(-size, size):
        for y in range(-size, size):
            bm.faces.new([vs[x, y], vs[x + 1, y], vs[x + 1, y + 1], vs[x, y + 1]])
    return vs


def _turn(mitering, segments, fraction=0.3, order="xy"):
    """Bevel the flat turn (-1, 0) - (0, 0) - (0, 1). Returns the bmesh."""
    bm = bmesh.new()
    vs = _grid(bm, order=order)
    pick = [{vs[-1, 0], vs[0, 0]}, {vs[0, 0], vs[0, 1]}]
    edges = [e for e in bm.edges if set(e.verts) in pick]
    bev.bevel_edges(bm, edges, fraction=fraction, segments=segments, mitering=mitering)
    return bm


def _has(bm, p, tol=TOL):
    p = Vector(p)
    return any((v.co - p).length <= tol for v in bm.verts)


def _counts(bm):
    return len(bm.verts), len(bm.faces)


# vertex / face counts of the turn per Mitering (Auto, Uniform, Patch, Radial, None) and Segments 1..3
COUNTS = {1: [(30, 20), (30, 20), (32, 21), (32, 22), (31, 21)],
          2: [(33, 24), (33, 24), (39, 28), (38, 28), (37, 27)],
          3: [(36, 28), (36, 28), (48, 37), (45, 36), (44, 35)]}


def test_counts_per_mitering_and_segments():
    for seg, row in COUNTS.items():
        for mode, want in enumerate(row):
            bm = _turn(mode, seg)
            got = _counts(bm)
            bm.free()
            assert got == want, f"Mitering {miter.MITERING[mode]} Segments {seg}: {got} != {want}"


def test_auto_and_uniform_keep_a_sharp_corner_and_a_straight_profile():
    for mode in (miter.AUTO, miter.UNIFORM):
        for seg in (1, 2, 3):
            bm = _turn(mode, seg)
            inner, outer = Vector((-W, W, 0)), Vector((W, -W, 0))
            for k in range(seg + 1):
                assert _has(bm, inner.lerp(outer, k / seg)), (mode, seg, k)
            bm.free()


def test_patch_is_a_square_grid():
    for seg in (1, 2, 3):
        bm = _turn(miter.PATCH, seg)
        for i in range(seg + 1):
            for j in range(seg + 1):
                p = (-W + 2 * W * j / seg, W - 2 * W * i / seg, 0.0)
                assert _has(bm, p), (seg, p)
        assert not _has(bm, (0.0, 0.0, 0.0)) if seg % 2 else _has(bm, (0.0, 0.0, 0.0))
        bm.free()


def test_radial_arc_about_the_inner_corner():
    for seg in (1, 2, 3):
        bm = _turn(miter.RADIAL, seg)
        inner = Vector((-W, W, 0.0))
        assert _has(bm, (W, -W, 0.0)), "the outer corner stays"
        for k in range(seg + 1):
            a = math.radians(-90.0 + 90.0 * k / seg)
            assert _has(bm, inner + Vector((math.cos(a), math.sin(a), 0.0)) * 2 * W), (seg, k)
        for k in range(seg + 1):          # the inner sides split evenly
            assert _has(bm, (-W, W - 2 * W * k / seg, 0.0)) and _has(bm, (-W + 2 * W * k / seg, W, 0.0))
        bm.free()


def test_none_ends_on_the_unbevelled_edges():
    for seg in (1, 2, 3):
        bm = _turn(miter.NONE, seg)
        assert not _has(bm, (W, -W, 0.0)), "no outer corner"
        assert _has(bm, (0.0, -W, 0.0)) and _has(bm, (W, 0.0, 0.0))
        for k in range(1, seg):
            a = math.radians(-90.0 + 90.0 * k / seg)
            assert _has(bm, (W * math.cos(a), W * math.sin(a), 0.0)), (seg, k)
            # each edge's end runs straight from the inner corner
            assert _has(bm, Vector((-W, W, 0)).lerp(Vector((0, -W, 0)), k / seg))
            assert _has(bm, Vector((-W, W, 0)).lerp(Vector((W, 0, 0)), k / seg))
        bm.free()


def test_flat_chain_end_stays_straight():
    """The chain end (0, 1): its profile runs straight across, the old end vertex is its middle point (whatever
    order the mesh's vertices were made in)."""
    for order in ORDERS:
        for seg in (2, 3):
            bm = _turn(miter.AUTO, seg, order=order)
            assert _counts(bm) == COUNTS[seg][0], (order, seg, _counts(bm))
            for k in range(seg + 1):
                assert _has(bm, (-W + 2 * W * k / seg, 1.0, 0.0)), (order, seg, k)
            assert _has(bm, (0.0, 1.0 + W, 0.0))
            bm.free()


# a 2 x 1 x 2 box (Y up) cut 2 x 2, one top quarter lowered to the bottom: the top is an L
L_V = [(-1.0, -0.5, 1.0), (0.0, -0.5, 1.0), (1.0, -0.5, 1.0), (-1.0, 0.5, 1.0), (0.0, -0.499, 1.0), (1.0, -0.499, 1.0),
       (-1.0, 0.5, 0.0), (0.0, -0.499, 0.0), (1.0, -0.499, 0.0), (-1.0, 0.5, -1.0), (0.0, 0.5, -1.0), (1.0, 0.5, -1.0),
       (-1.0, -0.5, -1.0), (0.0, -0.5, -1.0), (1.0, -0.5, -1.0), (-1.0, -0.5, 0.0), (0.0, -0.5, 0.0), (1.0, -0.5, 0.0)]
L_F = [(0, 1, 4, 3), (1, 2, 5, 4), (3, 4, 7, 6), (4, 5, 8, 7), (6, 7, 10, 9), (7, 8, 11, 10), (9, 10, 13, 12),
       (10, 11, 14, 13), (12, 13, 16, 15), (13, 14, 17, 16), (15, 16, 1, 0), (16, 17, 2, 1), (17, 14, 11, 8),
       (2, 17, 8, 5), (12, 15, 6, 9), (15, 0, 3, 6)]
L_SEL = ((9, 10), (10, 11), (3, 6), (6, 9))      # the outline through the box corner 9


def test_two_edge_box_corner_keeps_its_corner_at_every_segments():
    """The box corner where two bevelled edges meet: its two profile ends are where Segments 1 puts them for
    Segments 2 and 3 too (the profile runs between them)."""
    def run(seg):
        bm = bmesh.new()
        vs = [bm.verts.new(p) for p in L_V]
        for f in L_F:
            bm.faces.new([vs[i] for i in f])
        picks = [{vs[a], vs[b]} for a, b in L_SEL]
        edges = [e for e in bm.edges if set(e.verts) in picks]
        bev.bevel_edges(bm, edges, fraction=0.3, segments=seg)
        corner = Vector(L_V[9])
        near = [v.co.copy() for v in bm.verts if (v.co - corner).length < 0.5]
        bm.free()
        return near
    one = run(1)
    assert len(one) == 2
    for seg in (2, 3):
        got = run(seg)
        assert len(got) == seg + 1
        assert all(any((p - q).length < TOL for q in got) for p in one), (seg, one, got)


def test_node_rows_and_channel_box():
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    extrude.clear()
    me = bpy.data.meshes.new("turn")
    bm = bmesh.new()
    _grid(bm)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("turn", me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_mode(type='EDGE')
    bpy.ops.mesh.select_all(action='DESELECT')
    bm = bmesh.from_edit_mesh(me)
    for e in bm.edges:
        ends = {tuple(round(c) for c in v.co[:2]) for v in e.verts}
        e.select_set(ends in ({(-1, 0), (0, 0)}, {(0, 0), (0, 1)}))
    bm.select_flush_mode()
    bmesh.update_edit_mesh(me)
    assert bpy.ops.allset.bevel() == {'FINISHED'}
    rec = extrude.current(ob)
    assert rec is not None and rec.spec.node_type == "polyBevel3"
    assert rec.spec.view_fields == ("fraction", "segments", "depth", "mitering", "miter_along", "chamfer")
    assert [in_view.row_label(rec, f) for f in rec.spec.view_fields] == [
        "Fraction", "Segments", "Depth", "Mitering", "Miter Along", "Chamfer"]
    assert in_view.value_text(rec, "mitering") == "Auto" and in_view.value_text(rec, "miter_along") == "Auto"
    assert in_view.greyed(rec, "miter_along") and not in_view.greyed(rec, "mitering")
    assert "mitering" in rec.spec.fields and "miter_along" in rec.spec.fields      # Channel Box INPUTS rows
    node = node_attributes.for_record(bpy.context, ob, rec)
    assert node_attributes.editable(node, "mitering") and not node_attributes.editable(node, "miter_along")
    before = len(bmesh.from_edit_mesh(me).verts)
    assert extrude.set_params(bpy.context, fraction=0.3) == {'FINISHED'}
    base = len(bmesh.from_edit_mesh(me).verts)
    assert extrude.set_params(bpy.context, mitering=miter.PATCH) == {'FINISHED'}
    assert extrude.current(ob).params["mitering"] == miter.PATCH
    assert len(bmesh.from_edit_mesh(me).verts) == base + 2, (before, base)
    assert extrude.set_params(bpy.context, mitering=miter.NONE) == {'FINISHED'}
    assert len(bmesh.from_edit_mesh(me).verts) == base + 1
    bpy.ops.object.mode_set(mode='OBJECT')
