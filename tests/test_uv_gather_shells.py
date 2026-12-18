"""UV Editor / UV Toolkit Gather Shells: each selected shell moves by whole tiles into the 0-1 tile and keeps its size,
turn and place inside the tile, like Maya (it no longer packs and scales the shells)."""

import math
from importlib import import_module

import bmesh
import bpy

import kit

compat = import_module(kit.MODULE + ".compat")
emap = import_module(kit.MODULE + ".ui.editor_menu_map")

# one quad per shell: (min corner, size, turn in degrees)
SHELLS = (((2.3, 0.4), 0.3, 0.0), ((-1.7, -2.6), 0.4, 25.0), ((0.2, 0.3), 0.5, 10.0), ((0.6, 1.2), 0.2, 0.0))


def _quad(lo, size, deg):
    c = math.cos(math.radians(deg))
    s = math.sin(math.radians(deg))
    pts = ((0, 0), (size, 0), (size, size), (0, size))
    return [(lo[0] + x * c - y * s, lo[1] + x * s + y * c) for x, y in pts]


def _build():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    verts, faces = [], []
    for i in range(len(SHELLS)):
        base = len(verts)
        verts += [(i * 2.0, 0, 0), (i * 2.0 + 1, 0, 0), (i * 2.0 + 1, 1, 0), (i * 2.0, 1, 0)]
        faces.append((base, base + 1, base + 2, base + 3))
    me = bpy.data.meshes.new("g")
    me.from_pydata(verts, [], faces)
    uvl = me.uv_layers.new(name="map1")
    for poly, (lo, size, deg) in zip(me.polygons, SHELLS):
        for k, p in enumerate(_quad(lo, size, deg)):
            uvl.data[poly.loop_start + k].uv = p
    ob = bpy.data.objects.new("g", me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.context.scene.tool_settings.use_uv_select_sync = False
    return ob


def _uvs(ob):
    bm = bmesh.from_edit_mesh(ob.data)
    uv = bm.loops.layers.uv.verify()
    return [[tuple(l[uv].uv) for l in f.loops] for f in bm.faces]


def _pick(ob, faces):
    bm = bmesh.from_edit_mesh(ob.data)
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        f.select = True
        for l in f.loops:
            compat.set_uv_vert_selected(l, uv, f.index in faces)
            compat.set_uv_edge_selected(l, uv, f.index in faces)
    bmesh.update_edit_mesh(ob.data)


def _check_moved(before, after, i):
    """Shell i moved by whole tiles, unchanged otherwise, and its bounding-box centre is in the 0-1 tile."""
    d = (after[i][0][0] - before[i][0][0], after[i][0][1] - before[i][0][1])
    assert all(abs(x - round(x)) < 1e-5 for x in d), (i, d)
    for b, a in zip(before[i], after[i]):
        assert abs(a[0] - b[0] - d[0]) < 1e-5 and abs(a[1] - b[1] - d[1]) < 1e-5, (i, b, a)
    us = [p[0] for p in after[i]]
    vs = [p[1] for p in after[i]]
    cu, cv = (min(us) + max(us)) / 2, (min(vs) + max(vs)) / 2
    assert 0.0 <= cu < 1.0 and 0.0 <= cv < 1.0, (i, cu, cv)
    return d


def test_nothing_selected_gathers_every_shell_by_whole_tiles():
    ob = _build()
    _pick(ob, set())
    before = _uvs(ob)
    assert bpy.ops.allset.uv_gather() == {'FINISHED'}
    after = _uvs(ob)
    moves = [_check_moved(before, after, i) for i in range(len(SHELLS))]
    assert max(abs(moves[0][0] + 2), abs(moves[0][1])) < 1e-5, moves
    assert max(abs(moves[1][0] - 2), abs(moves[1][1] - 3)) < 1e-5, moves
    assert max(abs(x) for x in moves[2]) < 1e-5, "a shell already in the 0-1 tile stays"
    assert max(abs(moves[3][0]), abs(moves[3][1] + 1)) < 1e-5, moves


def test_only_the_selected_shells_move():
    ob = _build()
    _pick(ob, {1})
    before = _uvs(ob)
    assert bpy.ops.allset.uv_gather() == {'FINISHED'}
    after = _uvs(ob)
    _check_moved(before, after, 1)
    for i in (0, 2, 3):
        assert after[i] == before[i], i


def test_all_in_tile_finishes_without_change():
    ob = _build()
    _pick(ob, {2})
    before = _uvs(ob)
    assert bpy.ops.allset.uv_gather() == {'FINISHED'}
    assert _uvs(ob) == before


def test_menu_and_toolkit_run_gather():
    assert emap.MAP["UV Editor/Modify/Gather Shells"] == "allset.uv_gather"
