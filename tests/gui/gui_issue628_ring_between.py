"""#628 in the Maya Workflow Kit layout: click an edge, Shift+double-click a parallel edge on the same edge ring =
the edges of the ring between the two (then Edit Mesh > Collapse takes that row of quads away). Shift+double-click
the edge right next to the picked one along its loop = the whole loop; the next one along its ring = the whole
ring; two border edges = the border between them.
Event simulation can't send DOUBLE_CLICK, so the double-click's operator (``allset.loop_pick``, the "Mesh"
LEFTMOUSE DOUBLE_CLICK item) is invoked at the simulated mouse after real select-tool clicks (click, Shift+click),
so the select history is the one a user makes."""

import os
import sys

import bmesh
import bpy
from bpy_extras import view3d_utils

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import check, ev, run, setup, step, view3d, win, load_maya_layout  # noqa: E402

C = {}


def edit():
    ob = bpy.context.edit_object
    return ob, bmesh.from_edit_mesh(ob.data)


def screen_of(ob, co):
    area, region = view3d()
    p = view3d_utils.location_3d_to_region_2d(region, area.spaces.active.region_3d, ob.matrix_world @ co)
    return region.x + int(p.x), region.y + int(p.y)


def front_ring():
    """Vertical edges of the cube's front face (-Y) in the middle row of quads, sorted by x (4 after 2 cuts)."""
    ob, bm = edit()
    zs = sorted({round(v.co.z, 6) for v in bm.verts})
    y = min(v.co.y for v in bm.verts)
    tol = (zs[1] - zs[0]) * 0.01
    es = [e for e in bm.edges if all(abs(v.co.y - y) < tol for v in e.verts)
          and {round(v.co.z, 6) for v in e.verts} == {zs[1], zs[2]}]
    return ob, sorted(es, key=lambda e: sum(v.co.x for v in e.verts))


def mid(e):
    return (e.verts[0].co + e.verts[1].co) / 2


def invoke(between):
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        return bpy.ops.allset.loop_pick('INVOKE_DEFAULT', True, between=between)


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_scene():
    bpy.ops.allset.keymap_activate()
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.allset.create(kind='CUBE')
        ob = bpy.context.active_object
        ob.scale = (4, 4, 4)
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')     # a kit primitive enters edit mode with nothing selected (Maya)
        bpy.ops.mesh.subdivide(number_cuts=2)
        bpy.context.tool_settings.mesh_select_mode = (False, True, False)
        bpy.ops.mesh.select_all(action='DESELECT')
        rv3d = area.spaces.active.region_3d
        rv3d.view_perspective = 'ORTHO'
        rv3d.view_rotation = (0.7071068, 0.7071068, 0.0, 0.0)      # front view: -Y faces the camera
        bpy.ops.view3d.view_selected()


@step
def s_pick_first():
    ob, ring = front_ring()
    check("the front row of quads has 4 vertical edges", len(ring) == 4)
    x, y = screen_of(ob, mid(ring[0]))
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)


@step
def s_click_first():
    ev('LEFTMOUSE', 'PRESS')
    ev('LEFTMOUSE', 'RELEASE')


@step
def s_pick_second():
    _ob, bm = edit()
    check("the first pick selected one edge", sum(1 for e in bm.edges if e.select) == 1)
    ob, ring = front_ring()
    x, y = screen_of(ob, mid(ring[2]))
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)


@step
def s_shift_click_second():
    ev('LEFTMOUSE', 'PRESS', shift=True)
    ev('LEFTMOUSE', 'RELEASE', shift=True)


@step
def s_between():
    _ob, bm = edit()
    check("Shift+click added the second edge", sum(1 for e in bm.edges if e.select) == 2)
    got = invoke(True)
    ob, ring = front_ring()
    sel = [e for e in bmesh.from_edit_mesh(ob.data).edges if e.select]
    check(f"#628: Shift+double-click a parallel edge selects the ring between ({got}, {len(sel)} edges)",
          len(sel) == 3 and all(e.select for e in ring[:3]) and not ring[3].select)
    C["faces"] = len(bmesh.from_edit_mesh(ob.data).faces)


@step
def s_collapse():
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.mesh.edge_collapse('EXEC_DEFAULT', True)
    _ob, bm = edit()
    check(f"Collapse removes the two quads between the three edges ({C['faces']} -> {len(bm.faces)} faces)",
          len(bm.faces) == C["faces"] - 2)


@step
def s_undo():
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.ed.undo()
        bpy.ops.ed.undo()
    _ob, bm = edit()
    n = sum(1 for e in bm.edges if e.select)
    check(f"undo steps back over the collapse, then over the ring pick ({len(bm.faces)} faces, {n} edges)",
          len(bm.faces) == C["faces"] and n == 2)


def front_loop():
    """Horizontal edges of the cube's front face (-Y) at the lower cut, sorted by x (3), and that whole loop."""
    ob, bm = edit()
    zs = sorted({round(v.co.z, 6) for v in bm.verts})
    y = min(v.co.y for v in bm.verts)
    tol = (zs[1] - zs[0]) * 0.01
    ring = [e for e in bm.edges if all(abs(v.co.z - zs[1]) < tol for v in e.verts)]
    front = [e for e in ring if all(abs(v.co.y - y) < tol for v in e.verts)]
    return ob, sorted(front, key=lambda e: sum(v.co.x for v in e.verts)), ring


def loop_indices():
    ob, bm = edit()
    zs = sorted({round(v.co.z, 6) for v in bm.verts})
    tol = (zs[1] - zs[0]) * 0.01
    return {e.index for e in bm.edges if all(abs(v.co.z - zs[1]) < tol for v in e.verts)}


@step
def s_neighbour_first():
    _ob, bm = edit()
    for e in bm.edges:
        e.select_set(False)
    bm.select_history.clear()
    bmesh.update_edit_mesh(_ob.data)
    ob, front, ring = front_loop()
    check(f"the lower loop has 3 front edges of {len(ring)}", len(front) == 3 and len(ring) == 12)
    x, y = screen_of(ob, mid(front[0]))
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)


@step
def s_neighbour_click():
    ev('LEFTMOUSE', 'PRESS')
    ev('LEFTMOUSE', 'RELEASE')


@step
def s_neighbour_second():
    ob, front, _ring = front_loop()
    check("the first pick selected one loop edge", sum(1 for e in edit()[1].edges if e.select) == 1)
    x, y = screen_of(ob, mid(front[1]))
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)


@step
def s_neighbour_shift_click():
    ev('LEFTMOUSE', 'PRESS', shift=True)
    ev('LEFTMOUSE', 'RELEASE', shift=True)


@step
def s_neighbour_loop():
    check("Shift+click added the neighbouring edge", sum(1 for e in edit()[1].edges if e.select) == 2)
    got = invoke(True)
    want = loop_indices()
    _ob, bm = edit()
    sel = {e.index for e in bm.edges if e.select}
    others = len(sel - want)
    check(f"Shift+double-click the neighbouring loop edge selects the whole loop ({got}, {len(sel)} edges)",
          len(sel) == 12 and sel == want and others == 0)


def grid_edges():
    """The grid's edges by kind: vertical edges of its middle row (one ring, by x), and its left border (by y)."""
    ob, bm = edit()
    xs = sorted({round(v.co.x, 5) for v in bm.verts})
    ys = sorted({round(v.co.y, 5) for v in bm.verts})
    lo, hi = ys[3], ys[4]
    col = sorted((e for e in bm.edges if abs(e.verts[0].co.x - e.verts[1].co.x) < 1e-5
                  and {round(e.verts[0].co.y, 5), round(e.verts[1].co.y, 5)} == {lo, hi}),
                 key=lambda e: e.verts[0].co.x)
    left = sorted((e for e in bm.edges if e.is_boundary and all(abs(v.co.x - xs[0]) < 1e-5 for v in e.verts)),
                  key=lambda e: sum(v.co.y for v in e.verts))
    return ob, col, left


@step
def s_grid():
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.object.mode_set(mode='OBJECT')
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o)
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=7, y_subdivisions=7, size=8.0)
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.context.tool_settings.mesh_select_mode = (False, True, False)
        bpy.ops.mesh.select_all(action='DESELECT')
        rv3d = area.spaces.active.region_3d
        rv3d.view_perspective = 'ORTHO'
        rv3d.view_rotation = (1.0, 0.0, 0.0, 0.0)       # top view
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.view3d.view_selected()
        bpy.ops.mesh.select_all(action='DESELECT')


def pair_case(name, pick, want):
    """Click edge pick()[1], Shift+click pick()[2], then the Shift+double-click operator; want() = the edge indices
    expected."""
    def first():
        _ob, bm = edit()
        for e in bm.edges:
            e.select_set(False)
        bm.select_history.clear()
        bmesh.update_edit_mesh(_ob.data)
        ob, a, _b = pick()
        x, y = screen_of(ob, mid(a))
        ev('MOUSEMOVE', 'NOTHING', x=x, y=y)

    def click():
        ev('LEFTMOUSE', 'PRESS')
        ev('LEFTMOUSE', 'RELEASE')

    def second():
        ob, _a, b = pick()
        x, y = screen_of(ob, mid(b))
        ev('MOUSEMOVE', 'NOTHING', x=x, y=y)

    def shift_click():
        ev('LEFTMOUSE', 'PRESS', shift=True)
        ev('LEFTMOUSE', 'RELEASE', shift=True)

    def result():
        check(f"{name}: the clicks picked two edges", sum(1 for e in edit()[1].edges if e.select) == 2)
        got = invoke(True)
        exp = want()
        ob, bm = edit()
        sel = {e.index for e in bm.edges if e.select}
        check(f"{name}: Shift+double-click selects {len(exp)} edges ({got}, {len(sel)})", sel == exp)
    for fn in (first, click, second, shift_click, result):
        step(fn)


def ring_pair():
    ob, col, _left = grid_edges()
    return ob, col[3], col[4]


def border_pair():
    ob, _col, left = grid_edges()
    return ob, left[1], left[5]


def grid_indices(kind):
    ob, bm = edit()
    xs = sorted({round(v.co.x, 5) for v in bm.verts})
    ys = sorted({round(v.co.y, 5) for v in bm.verts})
    if kind == 'ring':
        return {e.index for e in bm.edges if abs(e.verts[0].co.x - e.verts[1].co.x) < 1e-5
                and {round(e.verts[0].co.y, 5), round(e.verts[1].co.y, 5)} == {ys[3], ys[4]}}
    left = sorted((e for e in bm.edges if e.is_boundary and all(abs(v.co.x - xs[0]) < 1e-5 for v in e.verts)),
                  key=lambda e: sum(v.co.y for v in e.verts))
    return {e.index for e in left[1:6]}


def ring_all():
    return grid_indices('ring')


def border_between():
    return grid_indices('border')


pair_case("ring neighbours", ring_pair, ring_all)
pair_case("border edges apart", border_pair, border_between)


def column_indices(*ks):
    """Every vertical edge at the x of the middle row's vertical edges ``ks`` (their whole loops across the grid)."""
    _ob, bm = edit()
    ys = sorted({round(v.co.y, 5) for v in bm.verts})
    col = sorted((e for e in bm.edges if abs(e.verts[0].co.x - e.verts[1].co.x) < 1e-5
                  and {round(e.verts[0].co.y, 5), round(e.verts[1].co.y, 5)} == {ys[3], ys[4]}),
                 key=lambda e: e.verts[0].co.x)
    xs = {round(col[k].verts[0].co.x, 5) for k in ks}
    return {e.index for e in bm.edges if abs(e.verts[0].co.x - e.verts[1].co.x) < 1e-5
            and round(e.verts[0].co.x, 5) in xs}


@step
def s_loop_first():
    _ob, bm = edit()
    for e in bm.edges:
        e.select_set(False)
    bm.select_history.clear()
    bmesh.update_edit_mesh(_ob.data)
    ob, col, _left = grid_edges()
    x, y = screen_of(ob, mid(col[3]))
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)


@step
def s_loop_click():
    ev('LEFTMOUSE', 'PRESS')
    ev('LEFTMOUSE', 'RELEASE')


@step
def s_loop_double():
    invoke(False)
    want = column_indices(3)
    sel = {e.index for e in edit()[1].edges if e.select}
    check(f"#687: double-click selects the edge's whole loop ({len(sel)} edges)", sel == want and len(want) > 2)
    ob, col, _left = grid_edges()
    x, y = screen_of(ob, mid(col[4]))
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)


@step
def s_loop_shift_click():
    ev('LEFTMOUSE', 'PRESS', shift=True)
    ev('LEFTMOUSE', 'RELEASE', shift=True)


@step
def s_loop_shift_double():
    got = invoke(True)
    want = column_indices(3, 4)
    sel = {e.index for e in edit()[1].edges if e.select}
    check(f"#687: after a loop, Shift+double-click the next loop adds that whole loop, not the ring ({got}, "
          f"{len(sel)} of {len(want)} edges)", sel == want)


run()
