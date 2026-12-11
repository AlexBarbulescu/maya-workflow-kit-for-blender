"""#658: polySmoothFace Smooth UVs, Keep Map Borders and Keep Border. Off (the start value) the UVs are split evenly;
on, UV points inside a shell move like the mesh points, map border points stay (Internal / All) or slide along the
border (None), mesh border corners stay with Keep Border on. The rows are editable (not greyed out) with Method
Exponential."""

from importlib import import_module

import bmesh
import bpy
from mathutils import Vector

import kit

sm = import_module(kit.MODULE + ".operators.poly_smooth")
extrude = import_module(kit.MODULE + ".operators.extrude")
in_view = import_module(kit.MODULE + ".ui.in_view")


def grid(n=3):
    """An n x n plane of quads with UVs = its XY in 0..1 (one shell, its border = the mesh border)."""
    bm = bmesh.new()
    layer = bm.loops.layers.uv.new("map1")
    vs = [[bm.verts.new(Vector((i / n, j / n, 0.0))) for i in range(n + 1)] for j in range(n + 1)]
    for j in range(n):
        for i in range(n):
            f = bm.faces.new((vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i]))
            for lp in f.loops:
                lp[layer].uv = lp.vert.co.xy
    return bm, layer


def split_grid():
    """The 3 x 3 grid with a UV seam down x = 1/3 (the right part of the shell moved 0.5 in U) and its second row of
    UVs at v 0.2 instead of 1/3, so a point sliding along the seam moves."""
    bm, layer = grid()
    for f in bm.faces:
        right = f.calc_center_median().x > 1 / 3
        for lp in f.loops:
            if abs(lp.vert.co.y - 1 / 3) < 1e-6:
                lp[layer].uv.y = 0.2
            if right:
                lp[layer].uv.x += 0.5
    return bm, layer


def uv_at(bm, layer, x, y):
    return {(round(lp[layer].uv.x, 4), round(lp[layer].uv.y, 4)) for v in bm.verts
            if abs(v.co.x - x) < 1e-4 and abs(v.co.y - y) < 1e-4 for lp in v.link_loops}


def test_off_splits_uvs_evenly():
    bm, layer = grid()
    for v in bm.verts:            # one inner point off the grid (its UV stays on it)
        if (v.co.xy - Vector((1 / 3, 1 / 3))).length < 1e-6:
            v.co.x, v.co.y = 0.4, 0.3
    sm.smooth(bm, list(bm.faces), 1)
    # the points move, the UVs are the even split of the original square: every value a multiple of 1/6
    moved = any(abs(v.co.x * 6 - round(v.co.x * 6)) > 1e-3 for v in bm.verts)
    worst = max(abs(c * 6 - round(c * 6)) for f in bm.faces for lp in f.loops for c in lp[layer].uv)
    bm.free()
    assert moved and worst < 1e-4, (moved, worst)


def test_on_moves_inner_uvs_like_the_points():
    bm, layer = grid()
    sm.smooth(bm, list(bm.faces), 1, uvs=(1, True))
    # one shell whose UVs match XY: smoothed UVs land where the smoothed points are
    worst = max((lp[layer].uv - lp.vert.co.xy).length for f in bm.faces for lp in f.loops)
    assert worst < 1e-5, worst
    bm.free()


def test_map_borders_internal_keeps_the_seam_none_slides_it():
    want = {(round(1 / 3, 4), 0.2), (round(1 / 3 + 0.5, 4), 0.2)}
    bm, layer = split_grid()
    sm.smooth(bm, list(bm.faces), 1, uvs=(1, True))
    kept = uv_at(bm, layer, 1 / 3, 1 / 3)
    bm.free()
    assert kept == want, kept
    bm, layer = split_grid()
    sm.smooth(bm, list(bm.faces), 1, uvs=(0, True))
    slid = uv_at(bm, layer, 1 / 3, 1 / 3)
    bm.free()
    assert len(slid) == 2 and slid != want, slid


def test_keep_border_off_lets_mesh_border_corners_slide():
    bm, layer = grid()
    sm.smooth(bm, list(bm.faces), 1, uvs=(1, True))
    on = uv_at(bm, layer, 0.0, 0.0)
    bm.free()
    bm, layer = grid()
    sm.smooth(bm, list(bm.faces), 1, uvs=(1, False))
    off = uv_at(bm, layer, 0.0, 0.0)
    pts = {(round(v.co.x, 4), round(v.co.y, 4)) for v in bm.verts}
    bm.free()
    assert on == {(0.0, 0.0)} and off != on, (on, off)
    assert (0.0, 0.0) in pts, "the corner point itself stays"


def test_rows_edit_the_node():
    bpy.ops.object.select_all(action='DESELECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    extrude.RECORDS.clear()
    bm, layer = split_grid()
    me = bpy.data.meshes.new("pPlane1")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("pPlane1", me)
    bpy.context.scene.collection.objects.link(ob)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    assert bpy.ops.allset.smooth() == {'FINISHED'}
    rec = extrude.object_record(ob)
    assert rec is not None and rec.spec is sm.SMOOTH
    for f in ("smooth_uvs", "keep_border", "keep_map_borders"):
        assert f in rec.spec.fields and not in_view.greyed(rec, f), f
    before = {tuple(round(c, 4) for c in d.uv) for d in me.uv_layers[0].data}
    assert extrude.set_params(bpy.context, smooth_uvs=True) == {'FINISHED'}
    on = {tuple(round(c, 4) for c in d.uv) for d in ob.data.uv_layers[0].data}
    assert on != before
    assert extrude.set_params(bpy.context, keep_map_borders=0) == {'FINISHED'}
    none = {tuple(round(c, 4) for c in d.uv) for d in ob.data.uv_layers[0].data}
    assert none != on
    assert extrude.set_params(bpy.context, method=1) == {'FINISHED'}
    assert all(in_view.greyed(extrude.object_record(ob), f) for f in ("smooth_uvs", "keep_map_borders"))
