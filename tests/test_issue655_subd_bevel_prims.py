"""#655 node values that change the mesh, like Maya's: Add Divisions (polySubdFace Divisions levels, Mode
Triangles, Subd Method Linear with Divisions U / V; polySubdEdge Size), Bevel (Subdivide Ngons, Merge Vertices,
Force Parallel) and the Pyramid / Prism / Pipe / Helix / Soccer
Ball creation nodes (Height Baseline, Create UVs, Pipe's Round Cap Height Compensation)."""

from importlib import import_module

import bmesh
import bpy

import kit


def _mod(name):
    return import_module(kit.MODULE + name)


extrude = _mod(".operators.extrude")
in_view = _mod(".ui.in_view")
pins = _mod(".ui.in_view_pins")
ps = _mod(".operators.prim_shapes")
prim_history = _mod(".operators.prim_history")


def _clear():
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    extrude.clear()
    extrude.SHOWN.clear()
    pins.forget_all()


def _plane():
    _clear()
    bpy.ops.mesh.primitive_plane_add(size=2.0)
    ob = bpy.context.active_object
    bpy.ops.object.mode_set(mode='EDIT')
    return ob


def _counts(ob):
    bm = bmesh.from_edit_mesh(ob.data)
    return len(bm.verts), len(bm.faces), sorted(len(f.verts) for f in bm.faces)


def test_add_divisions_levels_mode_and_linear():
    ob = _plane()
    bpy.ops.mesh.select_mode(type='FACE')
    bpy.ops.mesh.select_all(action='SELECT')
    assert bpy.ops.allset.subdivide() == {'FINISHED'}
    rec = extrude.current(ob)
    for field in ("divisions_u", "divisions_v", "mode", "subd_method"):
        assert field in rec.params and not in_view.greyed(rec, field), field
    assert _counts(ob)[:2] == (9, 4)
    assert extrude.set_params(bpy.context, divisions=2) == {'FINISHED'}
    assert _counts(ob)[:2] == (25, 16), "two levels: a 4 x 4 grid"
    assert extrude.set_params(bpy.context, divisions=1, mode=1) == {'FINISHED'}
    assert _counts(ob) == (5, 4, [3, 3, 3, 3]), "Triangles: a fan from the middle"
    assert extrude.set_params(bpy.context, mode=0, subd_method=1, divisions_u=3, divisions_v=2) == {'FINISHED'}
    assert _counts(ob)[:2] == (12, 6), "Linear: 3 x 2"
    assert in_view.value_text(extrude.current(ob), "subd_method") == "Linear"


def test_add_divisions_on_a_triangle_and_edge_size():
    ob = _plane()
    bpy.ops.mesh.select_mode(type='FACE')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.quads_convert_to_tris()
    bm = bmesh.from_edit_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    for f in bm.faces:
        f.select_set(f.index == 0)
    bmesh.update_edit_mesh(ob.data)
    assert bpy.ops.allset.subdivide() == {'FINISHED'}
    v, f, sizes = _counts(ob)
    # a triangle: three quads round its middle; the other triangle gets the middle of their shared edge
    assert (v, f, sizes) == (8, 4, [4, 4, 4, 4]), (v, f, sizes)
    # an edge 2 long: Size 0.7 cuts it into two pieces of 1 (whole pieces at least that long), at most Divisions + 1
    ob = _plane()
    bpy.ops.mesh.select_mode(type='EDGE')
    bpy.ops.mesh.select_all(action='DESELECT')
    bm = bmesh.from_edit_mesh(ob.data)
    bm.edges.ensure_lookup_table()
    bm.edges[0].select_set(True)
    bmesh.update_edit_mesh(ob.data)
    k = _mod(".operators.units").maya_unit(bpy.context.scene)
    assert bpy.ops.allset.subdivide(divisions=3) == {'FINISHED'}
    assert _counts(ob)[0] == 7
    assert extrude.set_params(bpy.context, size=0.7 * 2.0 / 2.0 / k) == {'FINISHED'}
    assert _counts(ob)[0] == 5
    assert extrude.set_params(bpy.context, size=2.5 / k) == {'FINISHED'}
    assert _counts(ob)[0] == 4, "longer than the edge: no cut"


def test_bevel_subdivide_ngons_and_merge_vertices():
    _clear()
    bpy.ops.mesh.primitive_cube_add(size=2.0)
    ob = bpy.context.active_object
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_mode(type='EDGE')
    bpy.ops.mesh.select_all(action='SELECT')
    assert bpy.ops.allset.bevel(segments=2, fraction=0.3) == {'FINISHED'}
    rec = extrude.current(ob)
    for field in ("subdivide_ngons", "merge_vertices", "merge_vertex_tolerance"):
        assert field in rec.params and not in_view.greyed(rec, field), field
    assert "force_parallel" in rec.params and not in_view.greyed(rec, "force_parallel")
    quads = _counts(ob)
    assert extrude.set_params(bpy.context, subdivide_ngons=False) == {'FINISHED'}
    whole = _counts(ob)
    # every corner of three bevelled edges: one polygon instead of three quads round a middle vertex
    assert whole[0] == quads[0] - 8 and whole[1] == quads[1] - 16, (quads[:2], whole[:2])
    # Fraction 1 on every edge of a cube: merged, the corners meet (8 faces); apart, every face keeps its own
    bev = _mod(".operators.bevel_maya")
    from mathutils import Vector

    def bevel(merge):
        shape = ps.build("polyCube", {})
        bm = bmesh.new()
        verts = [bm.verts.new(Vector(p)) for p in shape.verts]
        for a, b in shape.edges:
            bm.edges.new((verts[a], verts[b]))
        for f in shape.faces:
            bm.faces.new([verts[i] for i in f])
        bm.normal_update()
        bev.bevel_edges(bm, list(bm.edges), fraction=1.0, segments=1, merge_vertices=merge)
        n = len(bm.verts), len(bm.faces)
        bm.free()
        return n
    merged, apart = bevel(True), bevel(False)
    assert merged[0] < apart[0], (merged, apart)


def _span(node_type, **attrs):
    ys = [p[1] for p in ps.build(node_type, attrs).verts]
    return round(min(ys), 4), round(max(ys), 4)


def test_creation_nodes_height_baseline_create_uvs_and_round_cap_compensation():
    for node_type in ("polyPyramid", "polyPrism", "polyPipe", "polyHelix", "polyPrimitiveMisc"):
        names = [a[0] for a in ps.NODES[node_type]]
        assert "heightBaseline" in names and "createUVs" in names, node_type
        lo, hi = _span(node_type)
        assert abs(lo + hi) < 1e-3, (node_type, lo, hi)
        lo1, hi1 = _span(node_type, heightBaseline=1.0)
        assert abs(hi1) < 1e-3 or node_type == "polyHelix", (node_type, lo1, hi1)
        lo2, hi2 = _span(node_type, heightBaseline=-1.0)
        assert abs(lo2 + lo1 - (lo + lo)) < 1e-3, node_type          # the same shift either way
    # the helix moves by half its Height (not by its tube's radius)
    lo, hi = _span("polyHelix", height=2.0)
    lo1, hi1 = _span("polyHelix", height=2.0, heightBaseline=1.0)
    assert abs((hi - hi1) - 1.0) < 1e-3
    # Pipe: the round caps stay inside the height with Round Cap Height Compensation
    plain = _span("polyPipe", roundCap=True, subdivisionsCaps=2)
    kept = _span("polyPipe", roundCap=True, subdivisionsCaps=2, roundCapHeightCompensation=True)
    assert kept[1] - kept[0] < plain[1] - plain[0] and abs(kept[1] - 0.5) < 1e-3, (plain, kept)
    # Create UVs None: no UVs; the Soccer Ball keeps its UVs whatever the value
    assert not prim_history.uvs_on({"createUVs": 0}, {}, "polyPyramid")
    assert prim_history.uvs_on({"createUVs": 0}, {}, "polyPrimitiveMisc")
