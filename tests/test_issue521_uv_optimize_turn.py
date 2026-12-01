"""#521: Optimize on a free shell, like Maya: quads split along their shorter 3D diagonal, the shell keeps one UV in
place (the first UV of the order Optimize visits the shell in) and is turned back by the mean change of the
directions between the UVs that follow each other in that order; that order comes from the shell's triangles and
their numbering only, not from the UV values."""

import math
import random
from importlib import import_module

import bpy
import numpy as np

import kit

om = import_module(kit.MODULE + ".operators.uv_optimize_math")


def _grid(n=10, size=2.0):
    """A flat n x n quad grid: 3D points, UVs (0-1), quads (corner order like a Maya plane)."""
    P, U, quads = [], [], []
    for j in range(n + 1):
        for i in range(n + 1):
            P.append((i * size / n, j * size / n, 0.0))
            U.append((i / n, j / n))
    for j in range(n):
        for i in range(n):
            a = j * (n + 1) + i
            quads.append((a, a + 1, a + n + 2, a + n + 1))
    return np.array(P), np.array(U), quads


def _squash_bend(U):
    """Squash along U and bend: a strongly distorted shell."""
    out = U.copy()
    out[:, 0] *= 0.35
    out[:, 1] += 0.4 * np.sin(out[:, 0] * math.pi * 2.5)
    return out


def _tris(P, quads):
    T = []
    for q in quads:
        T += om.quad_split(P, q)
    return np.array(T, int)


def _mean_turn(U0, U1, order):
    p, q = np.asarray(order[1:-1]), np.asarray(order[2:])
    d0, d1 = U0[p] - U0[q], U1[p] - U1[q]
    t = np.arctan2(d0[:, 1], d0[:, 0]) - np.arctan2(d1[:, 1], d1[:, 0])
    return float(np.mean((t + math.pi) % (2 * math.pi) - math.pi))


def test_quad_split_takes_the_shorter_3d_diagonal():
    P = np.array([(0, 0, 0), (2, 0, 0), (2.4, 1, 0), (0, 1, 0)], float)     # c1-c3 is the shorter diagonal
    assert om.quad_split(P, (0, 1, 2, 3)) == ((0, 1, 3), (3, 1, 2))
    P = np.array([(0, 0, 0), (2, 0, 0), (2, 1, 0), (-0.4, 1, 0)], float)    # c0-c2 is the shorter one
    assert om.quad_split(P, (0, 1, 2, 3)) == ((1, 2, 0), (0, 2, 3))
    P = np.array([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], float)       # equal: c1-c3
    assert om.quad_split(P, (0, 1, 2, 3)) == ((0, 1, 3), (3, 1, 2))


def test_visit_order_covers_every_uv_and_ignores_the_uv_values():
    P, U, quads = _grid(4)
    T = _tris(P, quads)
    order = om.visit_order(T, len(U))
    assert sorted(order) == list(range(len(U)))
    assert om.visit_order(T, len(U)) == order, "the same shell gives the same order"
    # renumbering the UVs changes the triangle set and so where the walk starts
    perm = list(range(len(U)))
    random.Random(5).shuffle(perm)
    T2 = np.array([[perm[v] for v in t] for t in T])
    order2 = om.visit_order(T2, len(U))
    assert sorted(order2) == list(range(len(U)))
    # a big grid (the triangle set grows past 512 buckets) still visits every UV
    P, U, quads = _grid(20)
    assert sorted(om.visit_order(_tris(P, quads), len(U))) == list(range(len(U)))


def test_free_shell_keeps_its_first_visited_uv_area_and_direction():
    P, U, quads = _grid(10)
    U0 = _squash_bend(U)
    T = _tris(P, quads)
    order = om.visit_order(T, len(U0))
    held = np.zeros(len(U0), bool)
    U1 = om.optimize(P, U0, T, held, iterations=1, order=order)
    r = order[0]
    assert np.linalg.norm(U1[r] - U0[r]) < 1e-12, "the first visited UV stays exactly in place"
    still = int((np.linalg.norm(U1 - U0, axis=1) < 1e-9).sum())
    assert still == 1, still
    a0 = np.abs(om._uv_signed_areas(U0, T)).sum()
    a1 = np.abs(om._uv_signed_areas(U1, T)).sum()
    assert abs(a1 - a0) < 1e-9 * a0, (a0, a1)
    assert abs(_mean_turn(U0, U1, order)) < 1e-9, "the shell is turned back: no mean turn along the visit order"
    # without the visit order the shell keeps the solve's own turn (a different place)
    U2 = om.optimize(P, U0, T, held, iterations=1)
    assert abs(_mean_turn(U0, U2, order)) > 1e-3
    assert np.max(np.linalg.norm(U2 - U1, axis=1)) > 1e-2


def test_turned_input_gives_the_same_shape_turned():
    P, U, quads = _grid(6)
    U0 = _squash_bend(U)
    T = _tris(P, quads)
    order = om.visit_order(T, len(U0))
    held = np.zeros(len(U0), bool)
    U1 = om.optimize(P, U0, T, held, iterations=1, order=order)
    c, s = math.cos(0.6), math.sin(0.6)
    R = np.array([[c, -s], [s, c]])
    U1r = om.optimize(P, U0 @ R.T, T, held, iterations=1, order=order)
    assert np.max(np.linalg.norm(U1r - U1 @ R.T, axis=1)) < 1e-5   # the solver stops at its tolerance


def test_menu_optimize_on_a_distorted_plane_moves_all_but_one_uv():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=10, y_subdivisions=10, size=2, calc_uvs=True)
    ob = bpy.context.active_object
    layer = ob.data.uv_layers.active.data
    for loop in ob.data.loops:
        u, v = layer[loop.index].uv
        u *= 0.35
        layer[loop.index].uv = (u, v + 0.4 * math.sin(u * math.pi * 2.5))
    before = {l.vertex_index: tuple(layer[l.index].uv) for l in ob.data.loops}
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.context.scene.tool_settings.use_uv_select_sync = True
    bpy.ops.mesh.select_all(action='SELECT')
    assert bpy.ops.allset.menu_item(item="UV Editor/Modify/Optimize") == {'FINISHED'}
    bpy.ops.object.mode_set(mode='OBJECT')
    layer = ob.data.uv_layers.active.data
    after = {l.vertex_index: tuple(layer[l.index].uv) for l in ob.data.loops}
    still = [i for i in before if math.dist(before[i], after[i]) < 1e-6]
    assert len(still) == 1, still
