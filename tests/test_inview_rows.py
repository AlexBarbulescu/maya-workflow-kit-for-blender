"""In-View Editor rows like Maya's: each node type has its own default rows in Maya's order (Duplicate: Offset,
Local Translate Z, Keep Faces Together as a working switch; extrude along a curve: the plain extrusion's five rows;
Bridge: Divisions ... Curve Type; primitives: only Maya's rows, Pyramid with Number Of Sides), Smooth, Add
Divisions (faces: polySubdFace, edges: polySubdEdge) and Bridge show a box, Transform, Disc, Platonic Solids,
Gear, Super Shape and NURBS primitives don't,
new nodes (Merge, Merge to Center, Wedge, Edit Edge Flow, Circularize, Chamfer Vertices, Extract, Reduce, Remesh)
keep their values editable, and a row drag changes a value 0.1 per px (and a whole number per 10 px, an
angle 0.02 radians per px, stopping at the attribute's limits)."""

import math
from importlib import import_module

import bmesh
import bpy
from mathutils import Vector

import kit


def _mod(name):
    return import_module(kit.MODULE + name)


extrude = _mod(".operators.extrude")
in_view = _mod(".ui.in_view")
target = _mod(".ui.in_view_target")
nodes = _mod(".operators.poly_nodes")
dup = _mod(".operators.duplicate_face")


def _clear():
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    extrude.clear()
    extrude.SHOWN.clear()


def _grid(cuts=2, mode='FACE'):
    """A subdivided cube in edit mode, nothing selected, in select mode ``mode``."""
    _clear()
    bpy.ops.mesh.primitive_cube_add(size=2.0)
    ob = bpy.context.active_object
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    if cuts:
        bpy.ops.mesh.subdivide(number_cuts=cuts)
    bpy.ops.mesh.select_mode(type=mode)
    bpy.ops.mesh.select_all(action='DESELECT')
    return ob


def _select(ob, faces=(), verts=(), edges=()):
    bm = bmesh.from_edit_mesh(ob.data)
    for seq, pick in ((bm.faces, faces), (bm.verts, verts), (bm.edges, edges)):
        seq.ensure_lookup_table()
        for i in pick:
            seq[i].select_set(True)
    bm.select_flush_mode()
    bmesh.update_edit_mesh(ob.data)
    return bm


def _top_faces(ob, n=None):
    bm = bmesh.from_edit_mesh(ob.data)
    faces = sorted((f for f in bm.faces if f.normal.z > 0.9), key=lambda f: tuple(f.calc_center_median()))
    return [f.index for f in faces[:n]]


def _node(ob):
    return extrude.current(ob) if ob.mode == 'EDIT' else extrude.object_record(ob)


# --- default rows ------------------------------------------------------------------------------------------------

def test_default_rows_per_node_type():
    assert dup.SPEC.view_fields == ("offset", "local_translate_z", "keep_faces_together")
    assert dup.SPEC.kinds["keep_faces_together"] == "BOOL" and dup.SPEC.defaults["keep_faces_together"] is True
    ec = _mod(".operators.extrude_curve")
    assert ec.SPEC.view_fields == ec.EDGE_SPEC.view_fields == extrude.FIELDS     # no Twist / Taper
    pan = _mod(".operators.poly_attribute_nodes")
    assert pan.BRIDGE.view_fields == ("divisions", "taper", "twist_angle", "source_direction", "target_direction",
                                      "bridge_offset", "curve_type")
    assert [in_view.row_label(type("R", (), {"spec": pan.BRIDGE})(), f) for f in pan.BRIDGE.view_fields] == [
        "Divisions", "Taper", "Twist", "Direction (Source)", "Direction (Target)", "Bridge Offset", "Curve Type"]
    assert _mod(".operators.bevel_maya").BEVEL.view_fields == ("fraction", "segments", "depth", "mitering",
                                                               "miter_along", "chamfer")
    assert _mod(".operators.poly_attribute_nodes").SUBDIVIDE.view_fields == ("divisions",)      # no smoothness
    rows = target.creation_rows
    assert rows("polyCylinder") == ("radius", "height", "subdivisionsAxis", "subdivisionsHeight", "subdivisionsCaps")
    assert rows("polyCone") == ("radius", "height", "subdivisionsAxis", "subdivisionsHeight", "subdivisionsCap")
    assert rows("polyTorus") == ("radius", "sectionRadius", "twist", "subdivisionsAxis", "subdivisionsHeight")
    assert rows("polyPipe") == ("radius", "height", "thickness", "subdivisionsAxis", "subdivisionsHeight",
                                "subdivisionsCaps")
    assert rows("polyHelix") == ("coils", "height", "width", "radius", "subdivisionsAxis", "subdivisionsCoil",
                                 "subdivisionsCaps")
    assert rows("polyPyramid") == ("sideLength", "numberOfSides", "subdivisionsHeight", "subdivisionsCaps")
    assert rows("polyCube") == ("width", "height", "depth", "subdivisionsWidth", "subdivisionsHeight",
                                "subdivisionsDepth")
    for none in ("makeNurbSphere", "makeNurbCube", "makeNurbCircle", "makeNurbsSquare", "polyDisc", "polyPlatonic",
                 "polyGear", "polySuperShape"):
        assert rows(none) == (), none


def test_pyramid_number_of_sides_is_a_choice_row():
    spec = target._CreationSpec("polyPyramid")
    assert spec.kinds["numberOfSides"] == "ENUM" and spec.choices["numberOfSides"] == (["3", "4", "5"], [3, 4, 5])

    class Rec:
        creation = True

        def clamp(self, field, value):
            return value
    rec = Rec()
    rec.spec = spec
    assert in_view.drag_value(rec, "numberOfSides", 4, 100) == 5 and in_view.drag_value(rec, "numberOfSides", 4, 400) == 5
    assert in_view.drag_value(rec, "numberOfSides", 4, -100) == 3


def test_duplicate_keep_faces_together_is_a_working_row():
    ob = _grid(cuts=1)
    _select(ob, faces=_top_faces(ob, 2))
    assert bpy.ops.allset.duplicate_face(separate=False) == {'FINISHED'}
    rec = _node(ob)
    assert rec is not None and rec.spec is dup.SPEC and rec.params["keep_faces_together"] is True
    joined = len(bmesh.from_edit_mesh(ob.data).verts)
    assert extrude.set_params(bpy.context, keep_faces_together=False) == {'FINISHED'}
    rec = _node(ob)
    apart = len(bmesh.from_edit_mesh(ob.data).verts)
    assert rec.params["keep_faces_together"] is False and apart == joined + 2, (joined, apart)


# --- boxes on / off ----------------------------------------------------------------------------------------------

def test_smooth_add_divisions_and_bridge_show_a_box():
    pan = _mod(".operators.poly_attribute_nodes")
    smooth = _mod(".operators.poly_smooth")
    for spec in (pan.BRIDGE, pan.SUBDIVIDE, pan.SUBDIVIDE_EDGE, smooth.SMOOTH):
        assert spec.in_view and spec.box, spec.node
    ob = _grid(cuts=1)
    _select(ob, faces=_top_faces(ob, 1))
    assert bpy.ops.allset.subdivide() == {'FINISHED'}
    assert _node(ob).name.startswith("polySubdFace")
    ob = _grid(cuts=0, mode='EDGE')
    _select(ob, edges=[0])
    assert bpy.ops.allset.subdivide() == {'FINISHED'}
    rec = _node(ob)
    assert rec.name.startswith("polySubdEdge"), rec.name
    n = len(bmesh.from_edit_mesh(ob.data).verts)
    assert extrude.set_params(bpy.context, divisions=0) == {'FINISHED'}       # 0 is allowed: no new vertex
    assert len(bmesh.from_edit_mesh(ob.data).verts) == n - 1
    # object mode Smooth shows its node at once (still object mode)
    _clear()
    bpy.ops.mesh.primitive_cube_add(size=2.0)
    ob = bpy.context.active_object
    assert bpy.ops.allset.smooth() == {'FINISHED'}
    assert extrude.SHOWN.get("ob") == ob.name and target.object_node(ob).name.startswith("polySmoothFace")


def test_transform_and_nurbs_primitives_show_no_box():
    mc = _mod(".operators.move_component")
    for spec in mc.SPECS.values():
        assert spec.in_view and not spec.box, spec.node       # the manipulator stays, the box doesn't


# --- new nodes ---------------------------------------------------------------------------------------------------

def test_merge_keeps_its_distance_threshold_editable():
    ob = _grid(cuts=0, mode='VERT')
    bm = bmesh.from_edit_mesh(ob.data)
    bm.verts.ensure_lookup_table()
    a = bm.verts[0]
    near = min((v for v in bm.verts if v is not a), key=lambda v: (v.co - a.co).length)
    for v in bm.verts:
        v.select_set(True)
    bmesh.update_edit_mesh(ob.data)
    assert bpy.ops.allset.merge(threshold=0.01) == {'FINISHED'}
    rec = _node(ob)
    assert rec is not None and rec.name == "polyMergeVert1" and rec.spec.view_fields == ("distance",)
    assert len(bmesh.from_edit_mesh(ob.data).verts) == 8, "nothing is that close"
    assert extrude.set_params(bpy.context, distance=(near.co - a.co).length + 0.5) == {'FINISHED'}
    assert len(bmesh.from_edit_mesh(ob.data).verts) < 8 and _node(ob).name == "polyMergeVert1"


def test_merge_to_center_box_only_after_t():
    ob = _grid(cuts=0, mode='VERT')
    _select(ob, verts=[0, 1, 2])
    assert bpy.ops.allset.merge_to_center() == {'FINISHED'}
    rec = _node(ob)
    assert rec is not None and rec.name.startswith("polyMergeVert") and rec.dismissed, "box waits for T"
    assert len(bmesh.from_edit_mesh(ob.data).verts) == 6
    assert _mod(".operators.modify_maya").show_last_input(bpy.context) and not rec.dismissed


def test_wedge_angle_and_divisions_stay_editable():
    ob = _grid(cuts=0, mode='FACE')
    bm = bmesh.from_edit_mesh(ob.data)
    top = next(f for f in bm.faces if f.normal.z > 0.9)
    top.select_set(True)
    edge = top.edges[0]
    bm.select_history.add(edge)
    bmesh.update_edit_mesh(ob.data)
    assert bpy.ops.allset.wedge(angle=90.0, divisions=4) == {'FINISHED'}
    rec = _node(ob)
    assert rec is not None and rec.name == "polyWedgeFace1", rec
    n4 = len(bmesh.from_edit_mesh(ob.data).faces)
    assert extrude.set_params(bpy.context, divisions=2) == {'FINISHED'}
    assert len(bmesh.from_edit_mesh(ob.data).faces) == n4 - 2 * 3, "two fewer steps of three faces"
    assert extrude.set_params(bpy.context, wedge_angle=180.0) == {'FINISHED'}
    assert _node(ob).params["wedge_angle"] == 180.0


def test_edit_edge_flow_rows():
    ob = _grid(cuts=1, mode='EDGE')
    bm = bmesh.from_edit_mesh(ob.data)
    ring = [e for e in bm.edges if abs(e.verts[0].co.z) < 1e-6 and abs(e.verts[1].co.z) < 1e-6]
    for e in ring:
        e.select_set(True)
    bmesh.update_edit_mesh(ob.data)
    before = [v.co.copy() for v in bmesh.from_edit_mesh(ob.data).verts]
    assert bpy.ops.allset.edge_flow() == {'FINISHED'}
    rec = _node(ob)
    assert rec is not None and rec.name == "polyEditEdgeFlow1" and rec.spec.view_fields == (
        "edge_flow", "adjust_edge_flow")
    flowed = [v.co.copy() for v in bmesh.from_edit_mesh(ob.data).verts]
    assert max((a - b).length for a, b in zip(before, flowed)) > 0.1
    assert extrude.set_params(bpy.context, edge_flow=False) == {'FINISHED'}
    off = [v.co.copy() for v in bmesh.from_edit_mesh(ob.data).verts]
    assert max((a - b).length for a, b in zip(before, off)) < 1e-6, "Edge Flow off leaves the edges"


def test_circularize_rows_and_relax_interior():
    ob = _grid(cuts=2, mode='FACE')
    _select(ob, faces=_top_faces(ob))
    assert bpy.ops.allset.circularize() == {'FINISHED'}
    rec = _node(ob)
    assert rec is not None and rec.name == "polyCircularize1"
    assert rec.spec.view_fields == nodes.CIRC_VIEW
    assert in_view.row_label(rec, "divisions") == "Add Divisions"
    assert all(in_view.greyed(rec, f) == (f in nodes.CIRC_FIXED) for f in rec.spec.view_fields)
    bm = bmesh.from_edit_mesh(ob.data)
    centre = [v.co.copy() for v in bm.verts if v.select and abs(v.co.x) < 1e-6 and abs(v.co.y) < 1e-6]
    inner1 = sorted((v.co.copy() for v in bm.verts if v.select and v.co.z > 0.99), key=lambda c: tuple(c))
    assert extrude.set_params(bpy.context, relax_interior=0.0) == {'FINISHED'}
    bm = bmesh.from_edit_mesh(ob.data)
    inner0 = sorted((v.co.copy() for v in bm.verts if v.select and v.co.z > 0.99), key=lambda c: tuple(c))
    assert centre is not None and max((a - b).length for a, b in zip(inner1, inner0)) > 1e-4, \
        "Relax Interior changes where the inner vertices go"
    assert extrude.set_params(bpy.context, radial_offset=0.5) == {'FINISHED'}
    assert _node(ob).params["radial_offset"] == 0.5


def test_chamfer_vertices_width():
    ob = _grid(cuts=0, mode='VERT')
    _select(ob, verts=[0])
    assert bpy.ops.allset.chamfer_vertices() == {'FINISHED'}
    rec = _node(ob)
    assert rec is not None and rec.name == "polyChamfer1" and rec.dismissed and rec.spec.node_type == \
        "polyExtrudeVertex"
    assert in_view.greyed(rec, "length") and in_view.greyed(rec, "divisions") and not in_view.greyed(rec, "width")
    bm = bmesh.from_edit_mesh(ob.data)
    corner = Vector((-1.0, -1.0, -1.0))
    near = min((v.co - corner).length for v in bm.verts)
    assert abs(near - 0.5) < 1e-4, near           # a quarter of each 2-unit edge
    assert extrude.set_params(bpy.context, width=0.5) == {'FINISHED'}
    bm = bmesh.from_edit_mesh(ob.data)
    assert abs(min((v.co - corner).length for v in bm.verts) - 1.0) < 1e-4


def test_extract_separates_and_shows_its_poly_chip_off():
    ob = _grid(cuts=1, mode='FACE')
    _select(ob, faces=_top_faces(ob, 1))
    assert bpy.ops.allset.extract() == {'FINISHED'}
    assert bpy.context.mode == 'OBJECT'
    piece = bpy.context.active_object
    rec = extrude.object_record(piece)
    assert rec is not None and rec.spec is nodes.PIECE and rec.name.startswith("polyChipOff")
    assert extrude.SHOWN.get("ob") == piece.name and len(piece.data.polygons) == 1
    z = max(v.co.z for v in piece.data.vertices)
    assert extrude.set_params(bpy.context, local_translate_z=1.0) == {'FINISHED'}
    assert abs(max(v.co.z for v in piece.data.vertices) - z - 1.0) < 1e-4
    # Duplicate with Separate on: the copy piece keeps its polyChipOff and shows it, like Extract
    ob = _grid(cuts=1, mode='FACE')
    _select(ob, faces=_top_faces(ob, 1))
    assert bpy.ops.allset.duplicate_face(offset=0.1) == {'FINISHED'}
    piece = bpy.context.active_object
    rec = extrude.object_record(piece)
    assert rec is not None and rec.name.startswith("polyChipOff") and extrude.SHOWN.get("ob") == piece.name
    xs = sorted(round(v.co.x, 4) for v in piece.data.vertices)
    k = _mod(".operators.units").maya_unit(bpy.context.scene)
    assert abs(xs[-1] - xs[0] - (1.0 - 0.2 * k)) < 1e-4, xs        # a 1-unit face inset by the Offset once
    # Separate off: the faces are cut free in the mesh
    ob = _grid(cuts=1, mode='FACE')
    _select(ob, faces=_top_faces(ob, 1))
    n = len(bmesh.from_edit_mesh(ob.data).verts)
    assert bpy.ops.allset.extract(separate=False) == {'FINISHED'}
    rec = _node(ob)
    assert rec is not None and rec.spec is nodes.EXTRACT and len(bmesh.from_edit_mesh(ob.data).verts) == n + 4


def test_reduce_box_drives_the_modifier():
    _clear()
    bpy.ops.mesh.primitive_uv_sphere_add()
    ob = bpy.context.active_object
    assert bpy.ops.allset.reduce() == {'FINISHED'}
    node = target.object_node(ob)
    assert node is not None and node.name == "polyReduce1" and extrude.SHOWN.get("ob") == ob.name
    assert node.spec.view_fields == ("termination", "percentage", "vertex_count", "triangle_count")
    assert in_view.greyed(node, "vertex_count") and not in_view.greyed(node, "percentage")
    assert node.params["percentage"] == 50.0, "Mesh > Reduce starts at Percentage 50"
    result = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    now = len(result.vertices)
    assert node.apply(bpy.context, {"termination": 1})
    assert node.params["vertex_count"] == now, ("Vertex Count starts at the current result's", now, node.params)
    assert node.apply(bpy.context, {"termination": 0})
    assert node.apply(bpy.context, {"percentage": 40.0})
    assert abs(ob.modifiers[-1].ratio - 0.6) < 1e-6 and node.params["percentage"] == 40.0
    assert in_view.drag_value(node, "percentage", 40.0, 10) == 41.0
    assert node.apply(bpy.context, {"termination": 2, "triangle_count": 100})
    assert not in_view.greyed(node, "triangle_count") and node.params["termination"] == 2


def test_remesh_is_an_editable_node():
    _clear()
    bpy.ops.mesh.primitive_uv_sphere_add()
    ob = bpy.context.active_object
    me = ob.data
    mean = sum((me.vertices[e.vertices[0]].co - me.vertices[e.vertices[1]].co).length for e in me.edges) / len(me.edges)
    assert bpy.ops.allset.remesh() == {'FINISHED'}
    assert not ob.modifiers, "Mesh > Remesh builds real triangles"
    node = target.object_node(ob)
    assert node is not None and node.name == "polyRemesh1" and extrude.SHOWN.get("ob") == ob.name
    assert node.spec.view_fields == ("max_edge_length", "collapse_threshold", "smooth_strength")
    unit = _mod(".operators.units").maya_unit(bpy.context.scene)
    rec = extrude.RECORDS[ob.name]
    assert abs(rec.params["max_edge_length"] * unit - mean) < 1e-5, "Mesh > Remesh starts at the mean edge length"
    assert all(len(p.vertices) == 3 for p in me.polygons)
    n = len(me.vertices)
    assert bpy.ops.allset.remesh_edit(max_edge_length=rec.params["max_edge_length"] * 0.5) == {'FINISHED'}
    assert len(ob.data.vertices) > n and extrude.RECORDS[ob.name].name == "polyRemesh1"


# --- row drag like Maya ------------------------------------------------------------------------------------------

def test_row_drag_rates_and_limits():
    class Rec:
        def __init__(self, spec):
            self.spec = spec
    face = Rec(extrude.FACE)
    assert in_view.drag_value(face, "thickness", 0.0, 10) == 1.0          # 0.1 per px
    assert in_view.drag_value(face, "thickness", 0.0, -600) == -60.0       # open
    assert in_view.drag_value(face, "thickness", 0.0, 100, ctrl=True) == 1.0
    assert in_view.drag_value(face, "thickness", 0.0, 100, shift=True) == 100.0
    assert abs(in_view.drag_value(face, "thickness", 0.0, 100, ctrl=True, shift=True) - 0.1) < 1e-9
    assert in_view.drag_value(face, "divisions", 1, 10) == 2 and in_view.drag_value(face, "divisions", 1, 30) == 4
    assert in_view.drag_value(face, "divisions", 1, 600) == 25 and in_view.drag_value(face, "divisions", 1, -600) == 1
    bevel = Rec(_mod(".operators.bevel_maya").BEVEL)
    assert in_view.drag_value(bevel, "fraction", 0.5, 10) == 1.0 and in_view.drag_value(bevel, "segments", 1, 600) == 12
    assert in_view.drag_value(bevel, "depth", 1.0, -600) == -1.0
    assert in_view.drag_value(bevel, "mitering", 0, 100) == 1 and in_view.drag_value(bevel, "mitering", 0, 300) == 3
    assert in_view.drag_value(bevel, "mitering", 0, 900) == 4 and in_view.drag_value(bevel, "mitering", 2, -600) == 0
    mirror = Rec(_mod(".operators.poly_mirror").MIRROR)
    assert in_view.drag_value(mirror, "merge_threshold", 4.0, 10) == 1.0     # even from above the slider end
    cube = target.CreationNode.__new__(target.CreationNode)
    cube.node, cube.spec = {"type": "polyCube"}, target._CreationSpec("polyCube")
    assert in_view.drag_value(cube, "width", 1.0, 600) == 61.0 and in_view.drag_value(cube, "width", 61.0, 600) == 100
    assert in_view.drag_value(cube, "width", 1.0, -600) == 0.01                     # the attribute's minimum
    assert in_view.drag_value(cube, "subdivisionsWidth", 1, 6000) == 50             # the slider end
    assert in_view.drag_value(cube, "width", 150.0, 10) == 100                      # outside: jumps in
    assert in_view.drag_value(mirror, "smoothing_angle", 30.0, 10) == 31.0   # dragged as a plain number
    bridge = Rec(_mod(".operators.poly_attribute_nodes").BRIDGE)
    assert abs(in_view.drag_value(bridge, "twist_angle", 0.0, 10) - math.degrees(0.2)) < 1e-3   # an angle
    assert in_view.drag_value(bridge, "twist_angle", 0.0, 600) == 180.0
    assert in_view.drag_value(bridge, "divisions", 0, -600) == 0 and in_view.drag_value(bridge, "divisions", 0, 600) == 60
    assert in_view.drag_value(bridge, "bridge_offset", 0, -100) == 0
    assert in_view.drag_value(Rec(nodes.MERGE), "distance", 0.01, 100) == 1.0
    assert in_view.drag_value(Rec(_mod(".operators.poly_average").AVERAGE), "iterations", 10, -600) == 0
    wedge = Rec(nodes.WEDGE)
    assert abs(in_view.drag_value(wedge, "wedge_angle", 90.0, -600) - (90.0 - 600 * math.degrees(0.02))) < 1e-3
    sub = Rec(_mod(".operators.poly_attribute_nodes").SUBDIVIDE)
    assert in_view.drag_value(sub, "divisions", 1, -600) == 0 and in_view.drag_value(sub, "divisions", 1, 600) == 4



def test_soccer_ball_radius_and_side_length_move_together():
    _clear()
    assert bpy.ops.allset.create(kind='SOCCER_BALL') == {'FINISHED'}
    ob = bpy.context.view_layer.objects.active
    ph = _mod(".operators.prim_history")
    values = ph.rebuild(bpy.context, ob, {"radius": 2.0})
    assert abs(values["sideLength"] - 0.8072) < 1e-6, values
    values = ph.rebuild(bpy.context, ob, {"sideLength": 1.0})
    assert abs(values["radius"] - 1.0 / 0.4036) < 1e-6 and abs(values["sideLength"] - 1.0) < 1e-6, values
