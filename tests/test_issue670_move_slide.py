"""Issue #670: Ctrl+Shift+drag with the Move tool slides the selection the Maya way: the drag moves it as the handle
would (its axis, its plane, the free move for the centre), every vertex picks one of its own edges by that move
(operators/edge_constraint.py, the same rule as Rotate / Scale), and the whole selection goes one fraction of its
edges, given by the lowest-numbered vertex that slides. GUI (real handle drags):
tests/gui/gui_issue670_slide_follows_handle.py."""

from importlib import import_module

import bmesh
import bpy
from mathutils import Vector

import kit

ec = import_module(kit.MODULE + ".operators.edge_constraint")

TOL = 1e-4


def _cylinder(raise_top=0.0):
    """An 8-sided cylinder (height 2) with a middle loop at z = 0, in edit mode with that loop selected; ``raise_top``
    lifts one top-ring point so the side edge above it is longer."""
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    me = bpy.data.meshes.new("cyl")
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=1, radius2=1, depth=2)
    sides = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 1.0]
    bmesh.ops.subdivide_edges(bm, edges=sides, cuts=1)
    if raise_top:
        top = max((v for v in bm.verts if v.co.z > 0.5), key=lambda v: (v.co.x, v.co.y))
        top.co.z += raise_top
    bm.to_mesh(me)
    ob = bpy.data.objects.new("cyl", me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_mode(type='EDGE')
    bm = bmesh.from_edit_mesh(ob.data)
    for e in bm.edges:
        e.select_set(all(abs(v.co.z) < 1e-4 for v in e.verts))
    bm.select_flush_mode()
    bmesh.update_edit_mesh(ob.data)
    return ob


def _coords(ob):
    bm = bmesh.from_edit_mesh(ob.data)
    return [v.co.copy() for v in bm.verts]


def _move(ob, d):
    """The selection moved by ``d`` (the handle's plain move), then the Move tool's edge placement."""
    prepared = ec.prepare(bpy.context)
    before = _coords(ob)
    bm = bmesh.from_edit_mesh(ob.data)
    for v in bm.verts:
        if v.select:
            v.co += d
    bmesh.update_edit_mesh(ob.data)
    ec.apply(prepared, shared=True)
    return before, _coords(ob)


def _loop(before):
    return [i for i, p in enumerate(before) if abs(p.z) < 1e-4]


def test_up_slides_the_loop_by_the_move():
    """The up handle moved 0.6: every loop point goes 0.6 up its side edge."""
    ob = _cylinder()
    before, after = _move(ob, Vector((0, 0, 0.6)))
    for i in _loop(before):
        d = after[i] - before[i]
        assert abs(d.z - 0.6) < TOL and d.xy.length < TOL, (i, tuple(d))


def test_sideways_move_leaves_the_loop():
    """A move across the loop (X, or a horizontal plane / free move) has no part along a side edge: nothing moves."""
    ob = _cylinder()
    for d in (Vector((0.7, 0, 0)), Vector((0, -0.5, 0)), Vector((0.4, 0.3, 0))):
        before, after = _move(ob, d)
        moved = [i for i in range(len(after)) if (after[i] - before[i]).length > TOL]
        assert not moved, (tuple(d), moved)


def test_one_fraction_for_edges_of_different_length():
    """One side edge above the loop is longer (2 instead of 1): its point goes the same fraction of it as the others
    go of theirs, so the loop keeps its shape along the edges."""
    ob = _cylinder(raise_top=1.0)
    before, after = _move(ob, Vector((0, 0, 0.5)))
    loop = _loop(before)
    bm = bmesh.from_edit_mesh(ob.data)
    bm.verts.ensure_lookup_table()
    fractions = {}
    for i in loop:
        d = after[i] - before[i]
        up = max((e.other_vert(bm.verts[i]) for e in bm.verts[i].link_edges), key=lambda u: before[u.index].z)
        length = (before[up.index] - before[i]).length
        fractions[i] = d.length / length
    lead = min(loop)
    assert all(abs(f - fractions[lead]) < TOL for f in fractions.values()), fractions
    lengths = sorted(round((after[i] - before[i]).length, 4) for i in loop)
    assert lengths[0] < lengths[-1] - 0.1, lengths     # the point under the longer edge goes further


def test_shared_off_keeps_each_points_own_amount():
    """Rotate / Scale (``shared`` off) keep each point's own amount: the longer edge's point goes the plain 0.5."""
    ob = _cylinder(raise_top=1.0)
    prepared = ec.prepare(bpy.context)
    before = _coords(ob)
    bm = bmesh.from_edit_mesh(ob.data)
    for v in bm.verts:
        if v.select:
            v.co.z += 0.5
    bmesh.update_edit_mesh(ob.data)
    ec.apply(prepared)
    after = _coords(ob)
    for i in _loop(before):
        assert abs((after[i] - before[i]).length - 0.5) < TOL, i


def test_move_clamped_at_the_edge_end():
    """A move longer than the edges stops every point at the end of its edge."""
    ob = _cylinder()
    before, after = _move(ob, Vector((0, 0, 3.0)))
    for i in _loop(before):
        assert abs(after[i].z - 1.0) < TOL, (i, tuple(after[i]))
