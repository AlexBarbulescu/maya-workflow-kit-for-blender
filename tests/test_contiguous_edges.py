"""Select > Contiguous Edges: through each vertex the selection goes on along the straightest edge while it turns at
most 30 degrees in the vertex's tangent plane and at most 90 degrees in space."""
import math
from importlib import import_module

import bmesh
import bpy

import kit

ps = import_module(kit.MODULE + ".operators.prim_shapes")


def mesh(node, attrs, move=None):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    m = ps.build(node, attrs)
    verts = [tuple(v) for v in m.verts]
    if move:
        verts = [move(v) for v in verts]
    me = bpy.data.meshes.new(node)
    me.from_pydata(verts, [], [list(f) for f in m.faces])
    ob = bpy.data.objects.new(node, me)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.context.scene.tool_settings.mesh_select_mode = (False, True, False)
    return ob


def contiguous(ob, test):
    """Pick the first edge that passes ``test``, run the menu item and return the selected edges' vertex positions."""
    bm = bmesh.from_edit_mesh(ob.data)
    for el in (*bm.faces, *bm.edges, *bm.verts):
        el.select_set(False)
    next(e for e in bm.edges if test(e)).select_set(True)
    bmesh.update_edit_mesh(ob.data)
    bpy.ops.allset.select_loops(ring=False, contiguous=True)
    return [[v.co.copy() for v in e.verts] for e in bmesh.from_edit_mesh(ob.data).edges if e.select]


def mid(e):
    return (e.verts[0].co + e.verts[1].co) / 2


PLANE = ("polyPlane", {"width": 2.0, "height": 2.0, "subdivisionsWidth": 2, "subdivisionsHeight": 2})


def middle_left(e):
    m = mid(e)
    return abs(m.x + 0.5) < 1e-4 and abs(m.y) < 1e-4 and abs(m.z) < 1e-4


def test_bend_in_plane():
    for turn, goes_on in ((20, True), (29, True), (31, False), (45, False)):
        # the plane lies in XZ; the right end of the middle row (z = 0) swings round by ``turn``
        ob = mesh(*PLANE, move=lambda v, t=turn: (math.cos(math.radians(t)), v[1], math.sin(math.radians(t)))
                  if abs(v[0] - 1) < 1e-6 and abs(v[2]) < 1e-6 else v)
        got = contiguous(ob, middle_left)
        assert (len(got) == 2) == goes_on, (turn, len(got))
        bpy.ops.object.mode_set(mode='OBJECT')


def test_fold_in_space():
    for fold, goes_on in ((60, True), (85, True), (95, False), (120, False)):
        def move(v, a=math.radians(fold)):
            x, y, z = v
            return (math.cos(a) * x, math.sin(a) * x, z) if x > 1e-6 else v   # right column folds up
        ob = mesh(*PLANE, move=move)
        got = contiguous(ob, middle_left)
        assert (len(got) == 2) == goes_on, (fold, len(got))
        bpy.ops.object.mode_set(mode='OBJECT')


def test_sphere():
    attrs = {"radius": 1.0, "subdivisionsAxis": 8, "subdivisionsHeight": 6}
    ob = mesh("polySphere", attrs)
    # a ring at the equator: the whole ring
    assert len(contiguous(ob, lambda e: abs(e.verts[0].co.y) < 1e-4 and abs(e.verts[1].co.y) < 1e-4)) == 8
    # a ring next to a pole bends too much in the tangent plane: only the picked edge
    assert len(contiguous(ob, lambda e: abs(e.verts[0].co.y - e.verts[1].co.y) < 1e-4
                          and abs(abs(e.verts[0].co.y) - 0.866) < 1e-3)) == 1
    # an edge from pole to pole: over both poles, the opposite meridian too
    assert len(contiguous(ob, lambda e: abs(e.verts[0].co.x) < 1e-4 and abs(e.verts[1].co.x) < 1e-4
                          and e.verts[0].co.z < -1e-4 and e.verts[1].co.z < -1e-4)) == 12


def test_cube_rows_and_corners():
    attrs = {"width": 3.0, "height": 3.0, "depth": 3.0, "subdivisionsWidth": 3, "subdivisionsHeight": 3,
             "subdivisionsDepth": 3}
    ob = mesh("polyCube", attrs)
    # a row in the middle of a side goes round the cube
    assert len(contiguous(ob, lambda e: abs(mid(e).z - 1.5) < 1e-4 and abs(abs(mid(e).y) - 0.5) < 1e-4
                          and abs(mid(e).x) < 1e-4)) == 12
    # an edge on the cube's corner line stops at the corners (three edges there)
    assert len(contiguous(ob, lambda e: abs(mid(e).z - 1.5) < 1e-4 and abs(mid(e).y - 1.5) < 1e-4
                          and abs(mid(e).x) < 1e-4)) == 3


def test_plane_border_stops_at_corner():
    ob = mesh("polyPlane", {"width": 4.0, "height": 4.0, "subdivisionsWidth": 4, "subdivisionsHeight": 4})
    got = contiguous(ob, lambda e: abs(mid(e).z - 2.0) < 1e-4 and abs(mid(e).x + 1.5) < 1e-4)
    assert len(got) == 4 and all(abs(p.z - 2.0) < 1e-4 for vs in got for p in vs), len(got)


def test_menu_item_runs_it():
    menu_map = import_module(kit.MODULE + ".ui.menu_map")
    op, kw = menu_map.MAP["Select/Contiguous Edges"]
    assert op == "allset.select_loops" and kw.get("contiguous") is True, (op, kw)


# --- Select Contiguous Edges Options -------------------------------------------------------------------------

LONG = ("polyPlane", {"width": 20.0, "height": 2.0, "subdivisionsWidth": 20, "subdivisionsHeight": 2})


def middle_of_long(e):
    m = mid(e)
    return abs(m.x - 0.5) < 1e-4 and abs(m.z) < 1e-4


def _contiguous_with(ob, test, **kw):
    bm = bmesh.from_edit_mesh(ob.data)
    for el in (*bm.faces, *bm.edges, *bm.verts):
        el.select_set(False)
    next(e for e in bm.edges if test(e)).select_set(True)
    bmesh.update_edit_mesh(ob.data)
    bpy.ops.allset.select_loops(ring=False, contiguous=True, **kw)
    return [(e.verts[0].co + e.verts[1].co) / 2 for e in bmesh.from_edit_mesh(ob.data).edges if e.select]


def test_option_window():
    ow = import_module(kit.MODULE + ".operators.option_windows")
    menu_sets = import_module(kit.MODULE + ".ui.menu_sets")
    w = ow.find_path("Select/Contiguous Edges")
    assert w is not None and w.title == "Select Contiguous Edges Options" and w.action == "Select", w
    assert menu_sets.option_kind("Select/Contiguous Edges") == "window"
    assert w.defaults() == {"max_2d": 30.0, "max_3d": 90.0, "limit": False, "either_side": 10}, w.defaults()
    assert w.enabled({"limit": False}, "either_side") is False and w.enabled({"limit": True}, "either_side") is True
    assert w.enabled({"limit": False}, "max_2d") is True


def test_limit_edges_either_side():
    ob = mesh(*LONG)
    assert len(_contiguous_with(ob, middle_of_long)) == 20          # the whole middle row
    for n in (1, 3, 8):
        got = _contiguous_with(ob, middle_of_long, limit=True, either_side=n)
        assert len(got) == 2 * n + 1, (n, len(got))
        assert all(abs(m.z) < 1e-4 and abs(m.x - 0.5) <= n + 1e-4 for m in got), n
    # near the end of the row: the other side stops at the border
    got = _contiguous_with(ob, lambda e: abs(mid(e).x - 8.5) < 1e-4 and abs(mid(e).z) < 1e-4, limit=True, either_side=3)
    assert len(got) == 5, len(got)
    # off: Edges either side is ignored
    assert len(_contiguous_with(ob, middle_of_long, limit=False, either_side=2)) == 20
    bpy.ops.object.mode_set(mode='OBJECT')


def test_angles_from_the_options():
    for turn, max_2d, goes_on in ((40, 30.0, False), (40, 45.0, True), (20, 10.0, False), (20, 25.0, True)):
        ob = mesh(*PLANE, move=lambda v, t=turn: (math.cos(math.radians(t)), v[1], math.sin(math.radians(t)))
                  if abs(v[0] - 1) < 1e-6 and abs(v[2]) < 1e-6 else v)
        got = _contiguous_with(ob, middle_left, max_2d=max_2d)
        bent = [m for m in got if m.x > 0.1 and abs(m.y) < 1e-4]       # the middle row's bent right edge
        assert bool(bent) == goes_on, (turn, max_2d, len(got))
        bpy.ops.object.mode_set(mode='OBJECT')
    for fold, max_3d, goes_on in ((60, 90.0, True), (60, 45.0, False), (120, 90.0, False), (120, 150.0, True)):
        def move(v, a=math.radians(fold)):
            x, y, z = v
            return (math.cos(a) * x, math.sin(a) * x, z) if x > 1e-6 else v
        ob = mesh(*PLANE, move=move)
        got = _contiguous_with(ob, middle_left, max_3d=max_3d)
        folded = [m for m in got if abs(m.y) > 0.1 and abs(m.z) < 1e-4]     # the middle row's folded right edge
        assert bool(folded) == goes_on, (fold, max_3d, len(got))
        bpy.ops.object.mode_set(mode='OBJECT')


def test_never_forks():
    # wide open angles: from an inner edge that meets the border, the selection goes one way round the border only,
    # one edge at a time, and comes back round to where it started
    ob = mesh("polyPlane", {"width": 4.0, "height": 4.0, "subdivisionsWidth": 4, "subdivisionsHeight": 4})
    got = _contiguous_with(ob, lambda e: abs(mid(e).x + 1.0) < 1e-4 and abs(mid(e).z - 1.5) < 1e-4,
                           max_2d=180.0, max_3d=180.0, limit=True, either_side=3)
    # the picked edge, 3 edges down its column and 3 edges along the border from the top end (one way only)
    border = [m for m in got if abs(abs(m.z) - 2.0) < 1e-4 or abs(abs(m.x) - 2.0) < 1e-4]
    assert len(got) == 7 and len(border) == 3, (len(got), len(border))
    bpy.ops.object.mode_set(mode='OBJECT')


def test_plain_click_uses_saved_options():
    ow = import_module(kit.MODULE + ".operators.option_windows")
    ob = mesh(*LONG)
    bm = bmesh.from_edit_mesh(ob.data)
    for el in (*bm.faces, *bm.edges, *bm.verts):
        el.select_set(False)
    next(e for e in bm.edges if middle_of_long(e)).select_set(True)
    bmesh.update_edit_mesh(ob.data)
    ow.store("contiguous_edges", {"max_2d": 30.0, "max_3d": 90.0, "limit": True, "either_side": 2})
    try:
        assert bpy.ops.allset.menu_item(item="Select/Contiguous Edges") == {'FINISHED'}
        assert sum(e.select for e in bmesh.from_edit_mesh(ob.data).edges) == 5
    finally:
        ow.store("contiguous_edges", None)
    bpy.ops.object.mode_set(mode='OBJECT')
