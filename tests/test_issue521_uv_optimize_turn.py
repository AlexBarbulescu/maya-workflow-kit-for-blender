"""#521: Optimize on a free shell: quads split along their shorter 3D diagonal (1-3 on a tie); the shell keeps its UV area and is
turned and moved as one piece to lie as close to its old UVs as possible (place and direction kept)."""

import math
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


def _area(U, T):
    return float(np.abs(om._uv_signed_areas(U, T)).sum())


def _fit_turn(U0, U1):
    """The turn that best lays U1 over U0 (0 = U1 already faces the same way)."""
    A, B = U1 - U1.mean(axis=0), U0 - U0.mean(axis=0)
    h = A.T @ B
    return math.atan2(h[0, 1] - h[1, 0], h[0, 0] + h[1, 1])


def test_quad_split_takes_the_shorter_3d_diagonal():
    P = np.array([(0, 0, 0), (1, 0, 0), (1.2, 1, 0), (0, 1, 0)], float)   # 1-3 shorter
    assert om.quad_split(P, (0, 1, 2, 3)) == ((0, 1, 3), (1, 2, 3))
    P = np.array([(0, 0, 0), (1, 0, 0), (0.8, 1, 0), (-0.3, 1, 0)], float)   # 0-2 shorter
    assert om.quad_split(P, (0, 1, 2, 3)) == ((0, 1, 2), (0, 2, 3))
    P = np.array([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], float)     # tie: 1-3
    assert om.quad_split(P, (0, 1, 2, 3)) == ((0, 1, 3), (1, 2, 3))


def test_free_shell_keeps_its_area_place_and_direction():
    P, U, quads = _grid()
    U0 = _squash_bend(U)
    T = _tris(P, quads)
    U1 = om.optimize(P, U0, T, np.zeros(len(U0), bool), iterations=1)
    assert abs(_area(U1, T) - _area(U0, T)) < 1e-9 * _area(U0, T)
    assert np.linalg.norm(U1.mean(axis=0) - U0.mean(axis=0)) < 1e-12, "the shell's centre stays"
    assert abs(_fit_turn(U0, U1)) < 1e-9, "no turn is left between the old and new UVs"
    assert np.max(np.linalg.norm(U1 - U0, axis=1)) > 1e-2, "the shell relaxed"


def test_turned_input_gives_the_same_shape_turned():
    P, U, quads = _grid(6)
    U0 = _squash_bend(U)
    T = _tris(P, quads)
    held = np.zeros(len(U0), bool)
    U1 = om.optimize(P, U0, T, held, iterations=1)
    c, s = math.cos(0.6), math.sin(0.6)
    R = np.array([[c, -s], [s, c]])
    U1r = om.optimize(P, U0 @ R.T, T, held, iterations=1)
    assert np.max(np.linalg.norm(U1r - U1 @ R.T, axis=1)) < 1e-5   # the solver stops at its tolerance


def test_menu_optimize_on_a_distorted_plane_keeps_place_and_direction():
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
    keys = sorted(before)
    U0 = np.array([before[i] for i in keys])
    U1 = np.array([after[i] for i in keys])
    assert np.max(np.linalg.norm(U1 - U0, axis=1)) > 1e-2, "the UVs moved"
    assert np.linalg.norm(U1.mean(axis=0) - U0.mean(axis=0)) < 1e-6
    assert abs(_fit_turn(U0, U1)) < 1e-6
