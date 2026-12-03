"""#628: pick an edge, then Shift+double-click a parallel edge on the same edge ring = the edges of the ring between
the two (both kept), like Maya; a closed ring takes the shorter way round, a border ends it, and edges on the same
loop still give the loop run."""

from importlib import import_module

import bmesh
import bpy

import kit

loop_pick = import_module(kit.MODULE + ".operators.loop_pick")


def _bm_grid(n=6):
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=n, y_segments=n, size=1.0)
    for seq in (bm.verts, bm.edges, bm.faces):
        seq.ensure_lookup_table()
    return bm


def _column_edges(bm, k):
    """The vertical edges of the k-th row of quads (from the bottom), sorted by x: one edge ring."""
    ys = sorted({round(v.co.y, 5) for v in bm.verts})
    lo, hi = ys[k], ys[k + 1]
    es = [e for e in bm.edges
          if abs(e.verts[0].co.x - e.verts[1].co.x) < 1e-5
          and {round(e.verts[0].co.y, 5), round(e.verts[1].co.y, 5)} == {lo, hi}]
    return sorted(es, key=lambda e: e.verts[0].co.x)


def _tube(segments=12):
    """An open tube of one row of quads: its vertical edges form one closed ring."""
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=False, segments=segments, radius=1.0)
    ret = bmesh.ops.extrude_edge_only(bm, edges=list(bm.edges))
    up = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=up, vec=(0.0, 0.0, 1.0))
    for seq in (bm.verts, bm.edges, bm.faces):
        seq.ensure_lookup_table()
    ring = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 0.5]
    import math
    return bm, sorted(ring, key=lambda e: math.atan2(e.verts[0].co.y, e.verts[0].co.x))


def test_ring_run_between_parallel_edges():
    bm = _bm_grid()
    col = _column_edges(bm, 2)                 # 7 edges, border to border
    assert len(col) == 7
    run = loop_pick.ring_run(col[1], col[5])
    assert run is not None and set(run) == set(col[1:6]), [e.index for e in run or []]
    assert set(loop_pick.ring_run(col[2], col[3])) == {col[2], col[3]}
    assert set(loop_pick.ring_run(col[0], col[6])) == set(col)          # border edges at both ends
    other = _column_edges(bm, 3)
    assert loop_pick.ring_run(col[1], other[4]) is None                  # different rings


def test_closed_ring_takes_the_shorter_way():
    bm, ring = _tube(12)
    assert len(ring) == 12
    run = loop_pick.ring_run(ring[0], ring[3])
    assert run is not None and len(run) == 4, len(run or [])
    run = loop_pick.ring_run(ring[0], ring[9])       # 3 steps the other way round
    assert run is not None and set(run) == {ring[0], ring[11], ring[10], ring[9]}, [e.index for e in run]


def test_select_run_on_a_ring_keeps_the_second_pick_active():
    bm = _bm_grid()
    col = _column_edges(bm, 2)
    for e in (col[1], col[4]):           # pick one, Shift+click the second (select history: first then second)
        e.select_set(True)
        bm.select_history.add(e)
    assert loop_pick.select_run(bm) == 4
    assert {e for e in bm.edges if e.select} == set(col[1:5])
    assert bm.select_history.active is col[4]


def test_shift_double_click_operator_selects_the_ring_run():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    me = bpy.data.meshes.new("grid")
    bm = _bm_grid()
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("grid", me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.context.tool_settings.mesh_select_mode = (False, True, False)
    bpy.ops.mesh.select_all(action='DESELECT')
    bm = bmesh.from_edit_mesh(ob.data)
    bm.edges.ensure_lookup_table()
    col = _column_edges(bm, 2)
    for e in (col[0], col[3]):
        e.select_set(True)
        bm.select_history.add(e)
    bmesh.update_edit_mesh(ob.data)
    assert bpy.ops.allset.loop_pick(between=True) == {'FINISHED'}
    bm = bmesh.from_edit_mesh(ob.data)
    sel = {e.index for e in bm.edges if e.select}
    want = {e.index for e in _column_edges(bm, 2)[0:4]}
    assert sel == want, (sorted(sel), sorted(want))
    # the Collapse that the run is picked for: one row of quads goes, the rest stays
    faces = len(bm.faces)
    bpy.ops.mesh.edge_collapse()
    bm = bmesh.from_edit_mesh(ob.data)
    assert len(bm.faces) == faces - 3, (faces, len(bm.faces))
    bpy.ops.object.mode_set(mode='OBJECT')


def _row_edges(bm, k):
    """The horizontal edges at the k-th grid line (from the bottom), sorted by x: one edge loop."""
    y = sorted({round(v.co.y, 5) for v in bm.verts})[k]
    es = [e for e in bm.edges if all(abs(v.co.y - y) < 1e-5 for v in e.verts)]
    return sorted(es, key=lambda e: sum(v.co.x for v in e.verts))


def test_neighbouring_edges_on_a_loop_take_the_whole_loop():
    # like two neighbouring faces: the second pick only gives the direction, the whole loop through both is taken
    bm = _bm_grid()
    row = _row_edges(bm, 2)
    for e in (row[2], row[3]):
        e.select_set(True)
        bm.select_history.add(e)
    assert loop_pick.select_run(bm) == len(row)
    assert {e for e in bm.edges if e.select} == set(row)
    bm, _ring = _tube(12)                  # a closed loop: the middle circle of a two-row tube
    top = [e for e in bm.edges if all(abs(v.co.z - 1.0) < 1e-5 for v in e.verts)]
    ret = bmesh.ops.extrude_edge_only(bm, edges=top)
    bmesh.ops.translate(bm, verts=[g for g in ret["geom"] if isinstance(g, bmesh.types.BMVert)], vec=(0, 0, 1))
    mid = [e for e in bm.edges if all(abs(v.co.z - 1.0) < 1e-5 for v in e.verts)]
    assert len(mid) == 12 and set(loop_pick.edge_loop(mid[0])) == set(mid)


def _select_pair(bm, a, b):
    for e in bm.edges:
        e.select_set(False)
    bm.select_history.clear()
    for e in (a, b):
        e.select_set(True)
        bm.select_history.add(e)


def test_neighbouring_edges_on_a_ring_take_the_whole_ring():
    # like neighbouring edges on a loop: across one quad the second pick gives the direction, the whole ring is taken
    bm = _bm_grid()
    col = _column_edges(bm, 2)
    _select_pair(bm, col[2], col[3])
    assert loop_pick.select_run(bm) == len(col)
    assert {e for e in bm.edges if e.select} == set(col)
    assert bm.select_history.active is col[3]
    bm, ring = _tube(12)
    assert set(loop_pick.edge_ring(ring[4])) == set(ring)       # closed: round once


def _border(bm):
    return [e for e in bm.edges if e.is_boundary]


def _side(bm, x):
    """The border edges on the side at ``x`` (left / right), sorted by y."""
    es = [e for e in _border(bm) if all(abs(v.co.x - x) < 1e-5 for v in e.verts)]
    return sorted(es, key=lambda e: sum(v.co.y for v in e.verts))


def test_two_border_edges_take_the_border_between():
    bm = _bm_grid()
    left = _side(bm, -1.0)
    assert len(left) == 6
    _select_pair(bm, left[0], left[4])
    assert loop_pick.select_run(bm) == 5
    assert {e for e in bm.edges if e.select} == set(left[:5])
    # round a corner: the last left edge and the second edge of the top side
    top = sorted((e for e in _border(bm) if all(abs(v.co.y - 1.0) < 1e-5 for v in e.verts)),
                 key=lambda e: sum(v.co.x for v in e.verts))
    run = loop_pick.border_run(left[4], top[1])
    assert run is not None and set(run) == {left[4], left[5], top[0], top[1]}, [e.index for e in run or []]
    # the shorter way round the closed border
    right = _side(bm, 1.0)
    run = loop_pick.border_run(left[5], right[5])
    assert run is not None and len(run) == 8, len(run or [])


def test_neighbouring_border_edges_take_the_whole_border():
    bm = _bm_grid()
    left = _side(bm, -1.0)
    _select_pair(bm, left[1], left[2])
    assert loop_pick.select_run(bm) == len(_border(bm)) == 24
    assert {e for e in bm.edges if e.select} == set(_border(bm))
