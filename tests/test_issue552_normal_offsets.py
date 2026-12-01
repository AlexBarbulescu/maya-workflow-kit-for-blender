"""#552: the move along normals of selected edges / faces (Ctrl+middle-drag with the Move tool), per vertex.

A vertex of one selected component moves the drag distance along that component's normal; a vertex shared by
components at an angle moves along the sum of their normals by |sum| / sum(1 - angle / 90 deg): two cube
faces at a right angle move their shared corner the distance along both normals, all six faces move each corner
1 / (3 - 3 * 54.74 / 90) along (1, 1, 1), two top edges meeting at a corner move it 3/4 of their normals' sum, three
edges at a corner 1 / 1.8245 of it."""

import math
from importlib import import_module

import bmesh
from mathutils import Vector

import kit


def offsets(select, faces=False):
    xc = import_module(kit.MODULE + ".operators.xform_constraint")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    bm.normal_update()
    seq = bm.faces if faces else bm.edges
    for el in seq:
        el.select = select(el)
    bm.verts.ensure_lookup_table()
    out = {tuple(round(c) for c in bm.verts[i].co): d * f for i, (d, f) in xc.normal_offsets(bm, faces).items()}
    bm.free()
    return out


def close(a, b):
    return (Vector(a) - Vector(b)).length < 1e-5


def top(e):
    return all(v.co.z > 0.9 for v in e.verts)


def test_one_edge_moves_its_vertices_the_distance():
    got = offsets(lambda e: top(e) and all(v.co.x > 0.9 for v in e.verts))
    n = Vector((1, 0, 1)).normalized()
    assert len(got) == 2 and all(close(v, n) for v in got.values()), got


def test_two_edges_at_a_corner():
    got = offsets(lambda e: top(e) and (all(v.co.x > 0.9 for v in e.verts) or all(v.co.y > 0.9 for v in e.verts)))
    corner = got[(1, 1, 1)]
    want = (Vector((1, 0, 1)).normalized() + Vector((0, 1, 1)).normalized()) * 0.75
    assert close(corner, want), (corner, want)
    assert close(got[(1, -1, 1)], Vector((1, 0, 1)).normalized()), got


def test_three_edges_at_a_corner():
    def pick(e):
        return all(v.co.x > 0.9 and v.co.y > 0.9 for v in e.verts) or (
            top(e) and (all(v.co.x > 0.9 for v in e.verts) or all(v.co.y > 0.9 for v in e.verts)))
    got = offsets(pick)
    alpha = math.degrees(math.acos(math.sqrt(2.0 / 3.0)))       # each edge normal against (1, 1, 1)
    want = Vector((1, 1, 1)) * (2 / math.sqrt(2)) / (3 - 3 * alpha / 90)
    assert close(got[(1, 1, 1)], want), (got[(1, 1, 1)], want)


def test_two_faces_at_a_right_angle():
    got = offsets(lambda f: f.normal.z > 0.9 or f.normal.x > 0.9, faces=True)
    assert len(got) == 6, got
    assert close(got[(1, 1, 1)], (1, 0, 1)) and close(got[(1, -1, 1)], (1, 0, 1)), got
    assert close(got[(-1, 1, 1)], (0, 0, 1)) and close(got[(1, 1, -1)], (1, 0, 0)), got


def test_all_faces():
    got = offsets(lambda f: True, faces=True)
    alpha = math.degrees(math.acos(1 / math.sqrt(3)))
    k = 1 / (3 - 3 * alpha / 90)
    assert len(got) == 8 and all(close(v, Vector(c) * k) for c, v in got.items()), got
