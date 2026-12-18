"""Slide Edge (polySlideEdge) on caps, borders, corners and separate paths, like Maya: a rim loop doesn't slide into
its n-gon cap, a border path slides outward too, the outside corner of a bent path moves along both side edges, and
Absolute takes one distance per connected path."""

import math
from importlib import import_module

import bmesh
from mathutils import Vector

import kit

el = import_module(kit.MODULE + ".operators.edge_loops")


def _grid():
    """5 x 5 vertices in XY at x, y = -2 .. 2, rows of different height (y spacing 1, 1, 1.5, 0.5)."""
    bm = bmesh.new()
    ys = (-2.0, -1.0, 0.0, 1.5, 2.0)
    v = [[bm.verts.new((x, y, 0)) for x in (-2.0, -1.0, 0.0, 1.0, 2.0)] for y in ys]
    for j in range(4):
        for i in range(4):
            bm.faces.new((v[j][i], v[j][i + 1], v[j + 1][i + 1], v[j + 1][i]))
    return bm, v


def _edge(a, b):
    return next(e for e in a.link_edges if e.other_vert(a) is b)


def _slide(bm, edges, f, absolute, pick):
    """Slide towards the side whose first neighbour satisfies ``pick(direction)``; returns {vertex: move}."""
    frame = el.slide_frame(edges)
    origins = {v: v.co.copy() for v in bm.verts}
    side = None
    for v, ws in frame.items():
        for s in (0, 1):
            t = ws[s]
            if t is not None and t[0] and pick((t[0][0].co - v.co) * t[1]):
                side = s
                break
        if side is not None:
            break
    assert side is not None
    moved = el.slide_positions(frame, origins, side, f, absolute)
    return {v: co - origins[v] for v, co in moved.items() if (co - origins[v]).length > 1e-9}


def test_rim_loop_does_not_slide_into_its_cap():
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=8, radius1=1, radius2=1, depth=2)
    top = [e for e in bm.edges if all(v.co.z > 0.9 for v in e.verts)]
    frame = el.slide_frame(top)
    assert len(frame) == 8
    assert all(sum(ws[s] is not None and bool(ws[s][0]) for s in (0, 1)) == 1 for ws in frame.values())
    moved = _slide(bm, top, 0.25, False, lambda d: d.z < 0)
    assert len(moved) == 8 and all(abs(d.z + 0.5) < 1e-5 for d in moved.values())
    # part of the rim: only its two ends slide into the cap side, along the rim
    part = top[:1]
    frame = el.slide_frame(part)
    cap_side = [s for s in (0, 1) if all(ws[s] is None or not ws[s][0] or
                                         abs((ws[s][0][0].co - v.co).z) < 1e-6 for v, ws in frame.items())]
    assert cap_side
    bm.free()


def test_border_path_slides_outward_too():
    bm, v = _grid()
    path = [_edge(v[4][i], v[4][i + 1]) for i in (1, 2)]          # top border, x = -1 .. 1
    inward = _slide(bm, path, 0.4, False, lambda d: d.y < 0)
    assert len(inward) == 3 and all(abs(d.y + 0.2) < 1e-6 for d in inward.values())
    bm.free()
    bm, v = _grid()
    path = [_edge(v[4][i], v[4][i + 1]) for i in (1, 2)]
    outward = _slide(bm, path, 0.4, False, lambda d: d.y > 0)
    assert len(outward) == 3 and all(abs(d.y - 0.2) < 1e-6 for d in outward.values())
    bm.free()


def test_outside_corner_moves_along_both_side_edges():
    bm, v = _grid()
    # L path: along y = 0 from x = -1 to 1, then down to (1, -1); the corner is (1, 0)
    path = [_edge(v[2][1], v[2][2]), _edge(v[2][2], v[2][3]), _edge(v[2][3], v[1][3])]
    moved = _slide(bm, path, 0.5, False, lambda d: d.y > 0)
    corner = v[2][3]
    d = moved[corner]
    # side edges (1, 0) -> (2, 0) (length 1) and (1, 0) -> (1, 1.5) (length 1.5): along their sum, by their mean
    want = Vector((1.0, 1.5, 0.0)).normalized() * 0.5 * 1.25
    assert (d - want).length < 1e-6, d
    # the inside of the corner: the corner itself stays (its side edges there are the path's own edges)
    inside = _slide(bm, path, 0.5, False, lambda d: d.y < 0 and abs(d.x) < 1e-6)
    assert corner not in inside and len(inside) == 3
    bm.free()


def test_absolute_takes_one_distance_per_path():
    bm, v = _grid()
    # a on y = 1.5 (side edges 0.5 up, 1.5 down), b on y = -1 (side edges 1 on both sides): b keeps its own
    # distance (0.5 x 1) whatever a's side edges are
    a = _edge(v[3][0], v[3][1])
    b = _edge(v[1][3], v[1][4])
    moved = _slide(bm, [a, b], 0.5, True, lambda d: d.y > 0)
    assert all(abs(moved[x].length - 0.5) < 1e-6 for x in b.verts), [moved[x].length for x in b.verts]
    assert all(abs(moved[x].length - moved[a.verts[0]].length) < 1e-6 for x in a.verts)
    bm.free()


def test_absolute_stays_when_a_vertex_is_held():
    bm, v = _grid()
    path = [_edge(v[2][1], v[2][2]), _edge(v[2][2], v[2][3]), _edge(v[2][3], v[1][3])]
    frame = el.slide_frame(path)
    origins = {x: x.co.copy() for x in bm.verts}
    held = [s for s in (0, 1) if frame[v[2][3]][s] is not None and not frame[v[2][3]][s][0]]
    assert len(held) == 1
    moved = el.slide_positions(frame, origins, held[0], 0.5, True)
    assert all(math.isclose((co - origins[x]).length, 0.0, abs_tol=1e-9) for x, co in moved.items())
    bm.free()
