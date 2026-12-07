"""#687: double-click an edge (its whole loop), then Shift+double-click an edge of another loop = that whole loop is
added, like Maya, whether the loops are side by side or further apart; an edge of the same loop changes nothing.
After a single picked edge the ring rules still hold (#628)."""

from importlib import import_module

import bmesh

import kit

loop_pick = import_module(kit.MODULE + ".operators.loop_pick")


def _bm_grid(n=6):
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=n, y_segments=n, size=1.0)
    for seq in (bm.verts, bm.edges, bm.faces):
        seq.ensure_lookup_table()
    return bm


def _row_of_vertical_edges(bm, k):
    """The vertical edges of the k-th row of quads, sorted by x: one edge ring (each edge on its own loop)."""
    ys = sorted({round(v.co.y, 5) for v in bm.verts})
    lo, hi = ys[k], ys[k + 1]
    es = [e for e in bm.edges
          if abs(e.verts[0].co.x - e.verts[1].co.x) < 1e-5
          and {round(e.verts[0].co.y, 5), round(e.verts[1].co.y, 5)} == {lo, hi}]
    return sorted(es, key=lambda e: e.verts[0].co.x)


def _pick(bm, edge, extend=True):
    """A click on ``edge``: selected and last in the select history."""
    if not extend:
        for e in bm.edges:
            e.select_set(False)
        bm.select_history.clear()
    edge.select_set(True)
    bm.select_history.add(edge)


def _pick_loop(bm, edge):
    """A double-click on ``edge``: its whole loop, the clicked edge last in the history."""
    _pick(bm, edge, extend=False)
    for e in loop_pick.edge_loop(edge):
        e.select_set(True)
    bm.select_history.add(edge)


def _selected(bm):
    return {e for e in bm.edges if e.select}


def test_loop_then_neighbouring_loop_is_added_whole():
    for gap in (1, 2, 3):
        bm = _bm_grid()
        ring = _row_of_vertical_edges(bm, 2)
        _pick_loop(bm, ring[2])
        first = set(loop_pick.edge_loop(ring[2]))
        assert len(first) == 6, len(first)
        _pick(bm, ring[2 + gap])
        # no run between them: the double-click goes on to Blender's loop pick, which adds the second loop
        assert loop_pick.select_run(bm) == 0, gap
        assert _selected(bm) == first | {ring[2 + gap]}, "nothing of the ring between is selected"


def test_loop_then_edge_of_the_same_loop_changes_nothing():
    bm = _bm_grid()
    ring = _row_of_vertical_edges(bm, 2)
    _pick_loop(bm, ring[2])
    before = _selected(bm)
    other = next(e for e in loop_pick.edge_loop(ring[2]) if e is not ring[2])
    _pick(bm, other)
    loop_pick.select_run(bm)
    assert _selected(bm) == before


def test_single_edge_keeps_the_ring_rules():
    bm = _bm_grid()
    ring = _row_of_vertical_edges(bm, 2)
    _pick(bm, ring[2], extend=False)
    _pick(bm, ring[4])
    assert loop_pick.select_run(bm) == 3
    assert _selected(bm) == set(ring[2:5]), "two apart: the ring between"
    bm = _bm_grid()
    ring = _row_of_vertical_edges(bm, 2)
    _pick(bm, ring[2], extend=False)
    _pick(bm, ring[3])
    assert loop_pick.select_run(bm) == 7
    assert _selected(bm) == set(ring), "side by side: the whole ring"
