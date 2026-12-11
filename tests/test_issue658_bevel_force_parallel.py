"""#658 polyBevel Force Parallel, like Maya: the two new points at each end of a bevelled edge on the same side sit
at the same distance from the edge, so the band's sides run parallel to it. Off keeps the bevel as before; on a
symmetric shape (a cube) nothing changes; the end with fewer new points (a border end) sets the distance."""

from importlib import import_module

import bmesh
import bpy
from mathutils import Vector

import kit


def _mod(name):
    return import_module(kit.MODULE + name)


bev = _mod(".operators.bevel_maya")
extrude = _mod(".operators.extrude")
in_view = _mod(".ui.in_view")
pins = _mod(".ui.in_view_pins")

STEP = 1.0 / 3.0


def _grid(bm, bumps=((1, 1, 0.3),)):
    """A 3 x 3 quad plane (4 x 4 points, side 1) with some points raised: {(col, row): vertex}."""
    at = {}
    for r in range(4):
        for c in range(4):
            at[(c, r)] = bm.verts.new((-0.5 + c * STEP, -0.5 + r * STEP, 0.0))
    for c, r, z in bumps:
        at[(c, r)].co.z += z
    for r in range(3):
        for c in range(3):
            bm.faces.new((at[(c, r)], at[(c + 1, r)], at[(c + 1, r + 1)], at[(c, r + 1)]))
    bm.normal_update()
    return at


def _bevel(bumps, pairs, **kw):
    """Bevel the grid edges ``pairs`` ((col, row) twice each); returns (old ends, new point positions, faces)."""
    bm = bmesh.new()
    at = _grid(bm, bumps)
    ends = [(at[a].co.copy(), at[b].co.copy()) for a, b in pairs]
    edges = [bm.edges.get((at[a], at[b])) for a, b in pairs]
    old = {v.co.to_tuple(6) for v in bm.verts}
    bev.bevel_edges(bm, edges, fraction=0.5, **kw)
    pts = [v.co.copy() for v in bm.verts]
    faces = [[v.index for v in f.verts] for f in bm.faces]
    new = {i for i, p in enumerate(pts) if p.to_tuple(6) not in old}
    bm.free()
    return ends, pts, faces, new


def _sides(ends, pts, faces, new):
    """For each bevelled edge: {(end 0 / 1, side 0 / 1): distance from the edge line} of the band's corners (the
    band = the faces of new points along the edge; a side = which way from the edge, in the plane's up view)."""
    out = []
    for a, b in ends:
        unit = (b - a).normalized()
        across = Vector((0.0, 0.0, 1.0)).cross(unit)

        def where(p):
            off = p - a
            t = off.dot(unit) / (b - a).length
            return t, off - unit * off.dot(unit)

        band = set()
        for f in faces:
            # Chamfer off: the profile's middle row stays on the old edge
            if all(i in new or where(pts[i])[1].length < 1e-6 for i in f):
                tq = [where(pts[i]) for i in f]
                if (all(-0.2 < t < 1.2 and q.length < 0.4 for t, q in tq) and min(t for t, _ in tq) < 0.3
                        and max(t for t, _ in tq) > 0.7):
                    band.update(f)
        corners = {}
        for i in band:
            t, q = where(pts[i])
            key = (0 if t < 0.5 else 1, 0 if q.dot(across) > 0.0 else 1)
            if key not in corners or q.length > corners[key]:
                corners[key] = q.length
        out.append(corners)
    return out


def _spread(sides):
    """The largest difference between a side's distances at the two ends of its edge."""
    worst = 0.0
    for corners in sides:
        for side in (0, 1):
            assert (0, side) in corners and (1, side) in corners, corners
            worst = max(worst, abs(corners[(0, side)] - corners[(1, side)]))
    return worst


# two lone edges from the border into the raised point's neighbourhood
LONE = (((2, 0), (2, 1)), ((0, 2), (1, 2)))


def test_lone_edges_get_parallel_sides():
    for segments in (1, 3):
        off = _sides(*_bevel(((1, 2, 0.3),), LONE, segments=segments))
        on = _sides(*_bevel(((1, 2, 0.3),), LONE, segments=segments, force_parallel=True))
        assert _spread(on) < 1e-5, (segments, on)
        if segments == 1:
            assert _spread(off) > 5e-3, off
        # the border end (two new points) sets the distance: its points stay where they were
        for a, b in zip(off, on):
            for side in (0, 1):
                assert abs(a[(0, side)] - b[(0, side)]) < 1e-6, (segments, a, b)


def test_chamfer_off_sides_parallel():
    on = _sides(*_bevel(((1, 2, 0.3),), LONE, segments=2, chamfer=False, force_parallel=True))
    assert _spread(on) < 1e-5, on


def test_off_unchanged_and_symmetric_shapes_unchanged():
    # off: the same result as a bevel without the value
    base = _bevel(((1, 2, 0.3),), LONE)
    off = _bevel(((1, 2, 0.3),), LONE, force_parallel=False)
    assert [p.to_tuple() for p in base[1]] == [p.to_tuple() for p in off[1]] and base[2] == off[2]
    # a flat plane and a cube: both ends already match, nothing moves
    flat = _bevel((), LONE)
    flat_on = _bevel((), LONE, force_parallel=True)
    assert [p.to_tuple() for p in flat[1]] == [p.to_tuple() for p in flat_on[1]]
    for segments in (1, 2):
        got = []
        for fp in (False, True):
            bm = bmesh.new()
            bmesh.ops.create_cube(bm, size=1.0)
            bm.normal_update()
            bev.bevel_edges(bm, list(bm.edges), fraction=0.5, segments=segments, force_parallel=fp)
            got.append(sorted(v.co.to_tuple(6) for v in bm.verts))
            bm.free()
        assert got[0] == got[1], segments


def test_node_row_edits_the_mesh():
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    extrude.clear()
    pins.forget_all()
    me = bpy.data.meshes.new("grid")
    bm = bmesh.new()
    at = _grid(bm, ((1, 2, 0.3),))
    for a, b in LONE:
        bm.edges.get((at[a], at[b])).select_set(True)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("grid", me)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_mode(type='EDGE', use_extend=False, use_expand=False)
    assert bpy.ops.allset.bevel() == {'FINISHED'}
    rec = extrude.current(ob)
    assert rec.params["force_parallel"] is False and not in_view.greyed(rec, "force_parallel")
    assert in_view.value_text(rec, "force_parallel") == "Off"

    def coords():
        return sorted(v.co.to_tuple(5) for v in bmesh.from_edit_mesh(ob.data).verts)

    before = coords()
    assert extrude.set_params(bpy.context, force_parallel=True) == {'FINISHED'}
    assert extrude.current(ob).params["force_parallel"] is True
    after = coords()
    assert len(after) == len(before) and after != before
    assert extrude.set_params(bpy.context, force_parallel=False) == {'FINISHED'}
    assert coords() == before



def test_chamfer_off_corner_spreads():
    # Chamfer off, an L of two edges meeting at a raised point: the corner's point inside the L takes the distance
    # where the outside point's parallel line meets the other edge (so the inside band is narrower), then both ends
    # follow; with Chamfer on the corner keeps its two distances
    ell = (((1, 1), (2, 1)), ((1, 1), (1, 2)))
    for chamfer in (True, False):
        off = _sides(*_bevel(((1, 1, 0.3),), ell, segments=2, chamfer=chamfer))
        on = _sides(*_bevel(((1, 1, 0.3),), ell, segments=2, chamfer=chamfer, force_parallel=True))
        assert _spread(on) < 1e-5, (chamfer, on)
        near = sorted(on[0][(0, side)] for side in (0, 1))
        before = sorted(off[0][(0, side)] for side in (0, 1))
        if chamfer:
            assert all(abs(a - b) < 1e-6 for a, b in zip(near, before)), (near, before)
        else:
            assert near[0] < 0.7 * near[1] and abs(near[1] - before[0]) < 1e-6, (near, before)
