"""#658 Mesh > Smooth with Method Linear, like Maya's: every smoothed face is split into (Divisions Per Edge + 1)^2
pieces per Subdivision Level, the whole mesh is smoothed on the split, Push Strength pushes the points back out and
Roundness evens that push; n-gons are split into triangles first; faces next to a partial selection take the new edge
points as extra corners; UVs follow the even split. The In-View Editor's Method row edits, and the rows of the method
the node doesn't use show greyed out. Exponential results are unchanged."""

from importlib import import_module

import bmesh
import bpy

import kit


def _mod(name):
    return import_module(kit.MODULE + name)


extrude = _mod(".operators.extrude")
in_view = _mod(".ui.in_view")
pins = _mod(".ui.in_view_pins")
ow = _mod(".operators.option_windows")
linear = _mod(".operators.poly_smooth_linear")

LINEAR_ROWS = ("subdivision_levels", "divisions_per_edge", "push_strength", "roundness")
EXPONENTIAL_ROWS = ("continuity", "divisions", "keep_selection_border", "keep_hard_edge")


def _clear():
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    extrude.clear()
    extrude.SHOWN.clear()
    pins.forget_all()


def _edit(add, **kw):
    _clear()
    add(**kw)
    ob = bpy.context.active_object
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_mode(type='FACE')
    bpy.ops.mesh.select_all(action='SELECT')
    return ob


def _cube():
    return _edit(bpy.ops.mesh.primitive_cube_add, size=2.0)


def _counts(ob):
    bm = bmesh.from_edit_mesh(ob.data)
    return len(bm.verts), len(bm.faces)


def _points(ob):
    return [v.co.copy() for v in bmesh.from_edit_mesh(ob.data).verts]


def _same_points(a, b, tol=1e-5):
    return len(a) == len(b) and all(min((p - q).length for q in b) < tol for p in a)


def _linear(ob, **values):
    assert bpy.ops.allset.smooth(method=1, **values) == {'FINISHED'}
    return extrude.current(ob)


def test_counts_per_divisions_and_levels():
    # a cube: 8 points, 12 edges, 6 faces; each level splits every face into (d + 1)^2
    for d, levels, verts, faces in ((1, 1, 26, 24), (2, 1, 56, 54), (3, 1, 98, 96), (4, 1, 152, 150),
                                    (1, 2, 98, 96), (2, 2, 488, 486), (0, 1, 8, 6)):
        ob = _cube()
        _linear(ob, subdivision_levels=levels, divisions_per_edge=d)
        assert _counts(ob) == (verts, faces), (d, levels, _counts(ob))
    ob = _cube()
    _linear(ob, subdivision_levels=0, divisions_per_edge=3)
    assert _counts(ob) == (8, 6), "Subdivision Levels 0 changes nothing"


def test_divisions_per_edge_1_without_push_is_catmull_clark():
    ob = _cube()
    assert bpy.ops.allset.smooth() == {'FINISHED'}
    exponential = _points(ob)
    ob = _cube()
    _linear(ob, push_strength=0.0)
    assert _same_points(_points(ob), exponential)


def test_push_moves_points_out_and_roundness_evens_them():
    def radii(push, roundness, d=2):
        ob = _cube()
        _linear(ob, divisions_per_edge=d, push_strength=push, roundness=roundness)
        return sorted(p.length for p in _points(ob))
    flat = radii(0.0, 1.0)
    pushed = radii(0.5, 0.0)
    assert len(flat) == len(pushed) and all(b > a - 1e-6 for a, b in zip(flat, pushed)), "push moves outward"
    assert sum(pushed) > sum(flat) + 1.0
    assert radii(0.0, 0.0) == flat, "Roundness does nothing without Push Strength"
    round_ = radii(0.5, 1.0)
    assert round_ != pushed
    assert round_[-1] - round_[0] < pushed[-1] - pushed[0], "Roundness 1 gives a rounder result"
    inward = radii(-0.5, 0.0)
    assert sum(inward) < sum(flat) - 1.0, "a negative Push Strength pulls in"


def test_whole_mesh_is_smoothed_and_neighbours_take_the_edge_points():
    ob = _edit(bpy.ops.mesh.primitive_grid_add, x_subdivisions=3, y_subdivisions=3, size=3.0)
    bm = bmesh.from_edit_mesh(ob.data)
    assert len(bm.faces) == 9, len(bm.faces)
    centre = next(f for f in bm.faces if f.calc_center_median().length < 1e-6)
    for f in bm.faces:
        f.select_set(f is centre)
    bmesh.update_edit_mesh(ob.data)
    corner = max(bm.verts, key=lambda v: (v.co.x, v.co.y))
    index, before = corner.index, corner.co.copy()
    _linear(ob, divisions_per_edge=2, push_strength=0.0)
    bm = bmesh.from_edit_mesh(ob.data)
    assert len(bm.faces) == 9 + 8, len(bm.faces)
    sides = sorted(len(f.verts) for f in bm.faces if not f.select)
    assert sides == [4, 4, 4, 4, 6, 6, 6, 6], sides
    assert sum(1 for f in bm.faces if f.select) == 9
    assert all(abs(p.z) < 1e-6 for p in _points(ob)), "a flat grid stays flat"
    bm.verts.ensure_lookup_table()
    after = bm.verts[index].co
    assert after.x < before.x - 0.1 and after.y < before.y - 0.1, "the whole mesh is smoothed, its corners too"


def test_ngons_are_split_into_triangles_first():
    ob = _edit(bpy.ops.mesh.primitive_cylinder_add, vertices=8, radius=1.0, depth=2.0)
    _linear(ob)       # 8 quads, 2 octagons (6 triangles each): 8 * 4 + 12 * 4 faces
    assert _counts(ob)[1] == 8 * 4 + 12 * 4, _counts(ob)
    bm = bmesh.from_edit_mesh(ob.data)
    assert max(len(f.verts) for f in bm.faces) == 4
    # a regular n-gon becomes a fan from its last corner
    from mathutils import Vector
    import math
    n = 7
    cos = [Vector((math.cos(2 * math.pi * i / n), math.sin(2 * math.pi * i / n), 0.0)) for i in range(n)]
    tris = {frozenset(t) for t in linear.ear_triangles(cos)}
    assert tris == {frozenset((i, i + 1, n - 1)) for i in range(n - 2)}, tris
    # a concave polygon: no triangle outside it
    cos = [Vector(p) for p in ((0, 0, 0), (4, 0, 0), (4, 4, 0), (2, 1, 0), (0, 4, 0))]
    tris = linear.ear_triangles(cos)
    assert len(tris) == 3 and all(frozenset((1, 2, 4)) != frozenset(t) for t in tris)


def test_uvs_follow_the_even_split():
    ob = _edit(bpy.ops.mesh.primitive_plane_add, size=2.0)
    _linear(ob, divisions_per_edge=3, push_strength=0.3)
    bm = bmesh.from_edit_mesh(ob.data)
    layer = bm.loops.layers.uv.active
    uvs = sorted({(round(lp[layer].uv.x, 5), round(lp[layer].uv.y, 5)) for f in bm.faces for lp in f.loops})
    grid = sorted({(round(i / 4, 5), round(j / 4, 5)) for i in range(5) for j in range(5)})
    assert uvs == grid, uvs


def test_in_view_rows_follow_the_method():
    ob = _cube()
    assert bpy.ops.allset.smooth() == {'FINISHED'}
    rec = extrude.current(ob)
    assert rec.params["method"] == 0
    assert not in_view.greyed(rec, "method")
    for field in LINEAR_ROWS:
        assert in_view.greyed(rec, field), field
    for field in EXPONENTIAL_ROWS:
        assert not in_view.greyed(rec, field), field
    listed = [f for f, _l in pins.entries(rec)]
    assert all(f in listed for f in ("method",) + LINEAR_ROWS)
    assert extrude.set_params(bpy.context, method=1) == {'FINISHED'}
    rec = extrude.current(ob)
    assert rec.params["method"] == 1 and _counts(ob) == (26, 24)
    for field in LINEAR_ROWS:
        assert not in_view.greyed(rec, field) and pins.has_value(rec, field), field
    for field in ("continuity", "divisions"):
        assert in_view.greyed(rec, field), field
    assert extrude.set_params(bpy.context, divisions_per_edge=2) == {'FINISHED'}
    assert _counts(ob) == (56, 54)
    assert extrude.set_params(bpy.context, subdivision_levels=2, divisions_per_edge=1) == {'FINISHED'}
    assert _counts(ob) == (98, 96)
    assert extrude.set_params(bpy.context, method=0) == {'FINISHED'}
    assert _counts(ob) == (26, 24), "back to Exponential Divisions 1"


def test_edit_in_object_mode_and_undo():
    _clear()
    bpy.ops.mesh.primitive_cube_add(size=2.0)
    ob = bpy.context.active_object
    name = ob.name
    assert bpy.ops.allset.smooth(method=1, divisions_per_edge=2) == {'FINISHED'}
    assert (len(ob.data.vertices), len(ob.data.polygons)) == (56, 54)
    bpy.ops.ed.undo_push(message="smoothed")
    assert extrude.set_params(bpy.context, divisions_per_edge=3) == {'FINISHED'}
    ob = bpy.data.objects[name]
    assert (len(ob.data.vertices), len(ob.data.polygons)) == (98, 96)
    bpy.ops.ed.undo()
    ob = bpy.data.objects[name]
    assert (len(ob.data.vertices), len(ob.data.polygons)) == (56, 54)


def test_option_window_linear():
    ob = _cube()
    window = ow._BY_KEY["smooth"]
    names = [f.name for f in window.fields]
    assert names[0] == "method" and all(f in names for f in LINEAR_ROWS)
    assert window.enabled({"method": "Linearly"}, "divisions_per_edge")
    assert not window.enabled({"method": "Exponentially"}, "divisions_per_edge")
    assert not window.enabled({"method": "Linearly"}, "levels")
    res = ow.run(window, bpy.context, {"method": "Linearly", "subdivision_levels": 1, "divisions_per_edge": 2})
    assert res == {'FINISHED'}, res
    rec = extrude.current(ob)
    assert rec.params["method"] == 1 and rec.params["divisions_per_edge"] == 2 and _counts(ob) == (56, 54)
    assert abs(rec.params["push_strength"] - 0.1) < 1e-6 and abs(rec.params["roundness"] - 1.0) < 1e-6
    ob = _cube()
    assert ow.run(window, bpy.context, {"levels": 2}) == {'FINISHED'}
    assert extrude.current(ob).params["method"] == 0 and _counts(ob) == (98, 96)
