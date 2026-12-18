"""UV Editor Modify > Linear Align / UV Toolkit Linear Align: the selected UVs go onto one straight line whose direction
is that of the two UVs farthest apart turned toward U to whole degrees, half-way between the UVs farthest out on
either side; each UV moves straight across onto it, like Maya (no longer Blender's Straighten between the end UVs)."""

import math
from importlib import import_module

import bmesh
import bpy

import kit

compat = import_module(kit.MODULE + ".compat")
ops = import_module(kit.MODULE + ".operators.uv_toolkit_ops")
emap = import_module(kit.MODULE + ".ui.editor_menu_map")


def _row(pts):
    """A strip of quads; the bottom-row UVs are ``pts`` (left to right), the top row at v = 2."""
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    n = len(pts)
    verts = [(i, 0, 0) for i in range(n)] + [(i, 1, 0) for i in range(n)]
    faces = [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)]
    me = bpy.data.meshes.new("r")
    me.from_pydata(verts, [], faces)
    uvl = me.uv_layers.new(name="map1")
    for poly in me.polygons:
        for k in range(poly.loop_total):
            v = me.loops[poly.loop_start + k].vertex_index
            uvl.data[poly.loop_start + k].uv = pts[v] if v < n else (pts[v - n][0], 2.0)
    ob = bpy.data.objects.new("r", me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    ts = bpy.context.scene.tool_settings
    ts.use_uv_select_sync = False
    ts.uv_select_mode = 'VERTEX'
    bm = bmesh.from_edit_mesh(ob.data)
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        f.select = True
        for l in f.loops:
            compat.set_uv_vert_selected(l, uv, l.vert.index < n)
            compat.set_uv_edge_selected(l, uv, False)
    bmesh.update_edit_mesh(ob.data)
    return ob, n


def _bottom(ob, n):
    bm = bmesh.from_edit_mesh(ob.data)
    uv = bm.loops.layers.uv.verify()
    out = {}
    for f in bm.faces:
        for l in f.loops:
            if l.vert.index < n:
                p = tuple(l[uv].uv)
                assert out.setdefault(l.vert.index, p) == p or max(
                    abs(a - b) for a, b in zip(out[l.vert.index], p)) < 1e-6, "a UV's corners stay together"
    return [out[i] for i in range(n)]


def _check_line(got, deg):
    a = math.radians(deg)
    nrm = (-math.sin(a), math.cos(a))
    offs = [p[0] * nrm[0] + p[1] * nrm[1] for p in got]
    assert max(offs) - min(offs) < 1e-5, offs
    return offs[0]


def test_bump_goes_half_way():
    ob, n = _row([(0, 0), (0.25, 0.1), (0.5, 0.0), (0.75, 0.1), (1, 0.0)])
    assert bpy.ops.allset.uv_linear_align() == {'FINISHED'}
    got = _bottom(ob, n)
    assert abs(_check_line(got, 0) - 0.05) < 1e-5
    assert [round(p[0], 6) for p in got] == [0, 0.25, 0.5, 0.75, 1.0], "a level line: U stays"


def test_slanted_line_turns_to_whole_degrees():
    pts = [(0, 0), (0.5, 0.1), (1, 0.2)]            # 11.3 degrees -> 11
    ob, n = _row(pts)
    assert bpy.ops.allset.uv_linear_align() == {'FINISHED'}
    got = _bottom(ob, n)
    _check_line(got, 11)
    assert max(abs(a - b) for a, b in zip(got[1], pts[1])) < 1e-6, "the middle UV is on the line already"


def test_negative_angle_turns_toward_u():
    ob, n = _row([(0, 0.1), (0.5, 0.0), (1, 0.0)])  # -5.7 degrees -> -5
    assert bpy.ops.allset.uv_linear_align() == {'FINISHED'}
    _check_line(_bottom(ob, n), -5)


def test_vertical_and_too_few():
    loops = [[{"uv": type("U", (), {"uv": p})()}] for p in ((0, 0), (0.1, 0.5), (0.0, 1.0))]
    assert ops.linear_align(loops, "uv") == 3
    assert all(abs(lp[0]["uv"].uv[0] - 0.05) < 1e-6 for lp in loops)
    assert ops.linear_align(loops[:1], "uv") == 0


def test_unselected_uvs_stay_and_menu_runs_it():
    ob, n = _row([(0, 0), (0.5, 0.1), (1, 0)])
    bm = bmesh.from_edit_mesh(ob.data)
    uv = bm.loops.layers.uv.verify()
    top = sorted({tuple(l[uv].uv) for f in bm.faces for l in f.loops if l.vert.index >= n})
    assert bpy.ops.allset.uv_linear_align() == {'FINISHED'}
    bm = bmesh.from_edit_mesh(ob.data)
    uv = bm.loops.layers.uv.verify()
    assert sorted({tuple(l[uv].uv) for f in bm.faces for l in f.loops if l.vert.index >= n}) == top
    assert emap.MAP["UV Editor/Modify/Linear Align"] == "allset.uv_linear_align"
