"""#691: the UV slide rule of the UV Editor's Move manipulator with Ctrl+Shift (operators/uv_manip_drag.uv_slide and
slide_points), and its Ctrl+Shift + middle drag key."""

import bmesh
import bpy
from mathutils import Vector

import kit

M = "bl_ext.user_default.allset.operators.uv_manip_drag"


def mod():
    import importlib
    return importlib.import_module(M)


def V(x, y):
    return Vector((x, y))


def close(a, b, eps=1e-6):
    return (a - b).length < eps


def test_one_point_takes_the_edge_most_along_the_drag():
    p = V(0.4, 0.4)
    nbs = [V(0.7, 0.5), V(0.2, 0.6), V(0.45, 0.1), V(0.4, 0.75)]
    d = V(0.1, 0.0)
    (got,) = mod().uv_slide([(p, nbs)], d)
    e = (nbs[0] - p).normalized()
    assert close(got, p + e * d.dot(e)), got


def test_stops_at_the_far_end():
    p = V(0.4, 0.4)
    nbs = [V(0.5, 0.4), V(0.4, 0.6)]
    (got,) = mod().uv_slide([(p, nbs)], V(0.5, 0.0))
    assert close(got, V(0.5, 0.4)), got


def test_a_drag_away_from_every_edge_leaves_it():
    p = V(0.0, 0.0)
    (got,) = mod().uv_slide([(p, [V(0.25, 0.0), V(0.0, 0.25)])], V(-0.1, -0.05))
    assert close(got, p), got


def test_points_share_the_first_sliding_points_fraction():
    # a row: the first point's best edge gives the fraction for all, each on its own best edge (a picked
    # neighbour's edge too)
    a, b, c = V(0.25, 0.55), V(0.43, 0.41), V(0.75, 0.47)
    pts = [(a, [V(0.0, 0.5), b, V(0.25, 0.25), V(0.25, 0.75)]),
           (b, [a, c, V(0.52, 0.22), V(0.5, 0.75)]),
           (c, [b, V(1.0, 0.5), V(0.75, 0.25), V(0.75, 0.75)])]
    d = V(0.1, 0.0)
    got = mod().uv_slide(pts, d)
    e = b - a
    f = d.dot(e.normalized()) / e.length
    assert close(got[0], a + f * (b - a)), got
    assert close(got[1], b + f * (c - b)), got
    assert close(got[2], c + f * (V(1.0, 0.5) - c)), got


def test_first_point_that_does_not_slide_gives_no_fraction():
    a, b = V(0.0, 0.0), V(0.5, 0.5)
    pts = [(a, [V(0.0, 0.25)]), (b, [V(0.75, 0.5)])]
    got = mod().uv_slide(pts, V(0.1, 0.0))
    assert close(got[0], a), got
    assert close(got[1], V(0.6, 0.5)), got       # b's own fraction: 0.1 / 0.25 of its edge


def test_slide_points_reads_uv_edges():
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=3, y_subdivisions=3, size=2.0)
    ob = bpy.context.active_object
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(ob.data)
    uv = bm.loops.layers.uv.active
    ls = [l for f in bm.faces for l in f.loops]
    saved = [tuple(l[uv].uv) for l in ls]
    centre = min(bm.verts, key=lambda v: (Vector(v.co.xy)).length)
    picked = [i for i, l in enumerate(ls) if l.vert is centre]
    pts, owners = mod().slide_points([(ob, bm, uv)], [ls], [saved], [picked], V(1.0, 1.0))
    assert len(pts) == 1 and sorted(owners[0][1]) == sorted(picked), owners
    p, nbs = pts[0]
    want = sorted(tuple(round(c, 5) for c in e.other_vert(centre).link_loops[0][uv].uv) for e in centre.link_edges)
    assert sorted(tuple(round(c, 5) for c in q) for q in nbs) == want, (nbs, want)
    bpy.ops.object.mode_set(mode='OBJECT')


def test_ctrl_shift_middle_drag_key():
    km = kit.maya_kc().keymaps["Image Editor Tool: Uv, Move"]
    items = [k for k in km.keymap_items if k.idname == "allset.uv_manip_drag" and k.type == 'MIDDLEMOUSE'
             and k.ctrl and k.shift]
    assert len(items) == 1 and items[0].properties.kind == 'TRANSLATE', items
