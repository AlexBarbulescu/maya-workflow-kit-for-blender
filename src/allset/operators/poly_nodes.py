# SPDX-License-Identifier: GPL-3.0-or-later
"""Edit Mesh commands kept as editable Maya history nodes, with their In-View Editor rows (Maya's rows, in Maya's
order): Merge and Merge to Center (polyMergeVert: Distance Threshold; Merge to Center's box shows only after T, like
Maya), Wedge (polyWedgeFace: Wedge Angle, Divisions), Edit Edge Flow (polyEditEdgeFlow: Edge Flow, Adjust Edge
Flow), Circularize (polyCircularize), Chamfer Vertices (polyChamfer: Width; Length and Divisions locked, its box after
T) and Extract (polyChipOff with Duplicate off: Offset, Local Translate Z, Keep Faces Together).

Each node is an ``extrude_spec.Spec`` whose ``build`` runs the kit's bmesh command (poly_maya, edit_mesh_items,
bevel_maya, duplicate_face) from the mesh before it, so a row drag or a typed value rebuilds it as one undo step
(operators/extrude_record.py). ``edit_operator`` makes the edit operator of a node from its fields.
"""

import bmesh
import bpy
from bpy.props import BoolProperty, FloatProperty, IntProperty, StringProperty
from mathutils import Vector

from .. import i18n, results, undo_steps
from . import duplicate_face, extrude, units


# --- the edit operator of a node --------------------------------------------------------------------------------

def _prop(spec, field):
    kind = spec.kinds.get(field, "NONE")
    label = spec.labels.get(field, field)
    default = spec.defaults.get(field)
    if kind == "BOOL":
        return BoolProperty(name=label, default=bool(default), options={'SKIP_SAVE'})
    if kind in {"INT", "ENUM"}:
        return IntProperty(name=label, default=int(default or 0), options={'SKIP_SAVE'})
    if kind == "STRING":
        return StringProperty(name=label, default=str(default or ""), options={'SKIP_SAVE', 'HIDDEN'})
    return FloatProperty(name=label, default=float(default or 0.0), options={'SKIP_SAVE'})


def edit_operator(spec, label):
    """The operator ``allset.<spec.edit_op>`` that rebuilds the last node of ``spec``'s kind with new values (one
    undo step, edit or object mode; Maya: edit the node). Every node sharing that edit operator is changed by it."""
    fields = tuple(dict.fromkeys(spec.all_fields + spec.hidden))
    op_name = spec.edit_op

    def execute(self, context):
        params = {f: getattr(self, f) for f in fields}
        if context.mode == 'OBJECT':
            ok = extrude.edit_from_object_mode(context, op_name, lambda _spec: params)
            return {'FINISHED'} if ok else {'CANCELLED'}
        unit = units.maya_unit(context.scene)
        done = 0
        for ob in context.objects_in_mode_unique_data:
            rec = extrude.RECORDS.get(ob.name)
            if rec is not None and rec.spec.edit_op == op_name and rec.pre is not None and (
                    rec.live or extrude.current(ob) is not None):
                done += bool(extrude.run(ob, rec, dict(rec.params, **params), unit))
        if not done:
            self.report({'WARNING'}, f"No {label} to change: " + extrude.NOTICE)
            return {'CANCELLED'}
        return {'FINISHED'}

    cls = type("ALLSET_OT_" + op_name, (bpy.types.Operator,), {
        "__doc__": f"Change the last {label} (Maya: edit the {spec.node_type} node). Blender keeps no history, "
                   "so only the last one can be changed",
        "bl_idname": "allset." + op_name, "bl_label": spec.node_type, "bl_options": {'REGISTER', 'UNDO'},
        "__annotations__": {f: _prop(spec, f) for f in fields},
        "poll": classmethod(lambda cls, context: context.mode in {'EDIT_MESH', 'OBJECT'}),
        "execute": execute,
    })
    return undo_steps.no_redo_panel(cls)       # no Adjust Last Operation (Maya has none)


def record(context, spec, params, objects=None):
    """Make ``spec``'s node from the selection of every mesh in edit mode (``objects``: these only). Returns the
    objects that got one."""
    unit = units.maya_unit(context.scene)
    made = []
    for ob in objects if objects is not None else context.objects_in_mode_unique_data:
        if ob.type != 'MESH':
            continue
        bm = bmesh.from_edit_mesh(ob.data)
        if extrude.record_new(context, ob, bm, spec, params, unit) is not None:
            made.append(ob)
    return made


def _mode(context):
    sel = context.tool_settings.mesh_select_mode
    return 'FACE' if sel[2] else 'VERT' if sel[0] and not sel[1] else 'EDGE'


# --- Merge / Merge to Center (polyMergeVert) ----------------------------------------------------------------------

def _build_merge(bm, params, unit):
    from . import poly_maya
    mode = params.get("mode", "VERT")
    poly_maya.merge_selection(bm, 'VERT' if mode == 'VERT' else 'EDGE', float(params["distance"]) * unit,
                              bool(params.get("always_two", True)))
    bm.normal_update()
    return [v for v in bm.verts if v.select]


def _build_merge_center(bm, params, unit):
    """Every selected component's vertices to their mean, merged into one vertex."""
    verts = [v for v in bm.verts if v.select and not v.hide]
    if len(verts) < 2:
        return []
    centre = sum((v.co for v in verts), Vector()) / len(verts)
    for v in verts:
        v.co = centre
    target = verts[0]
    bmesh.ops.weld_verts(bm, targetmap={v: target for v in verts[1:]})
    if target.is_valid:
        target.select = True
    bm.select_flush_mode()
    bm.normal_update()
    return [target] if target.is_valid else []


_MERGE_KINDS = {"distance": "NONE", "always_two": "BOOL", "mode": "STRING"}
_MERGE_LABELS = {"distance": i18n.mark("Distance Threshold"), "always_two": i18n.mark("Always Merge Two Vertices"),
                 "mode": "Mode"}
MERGE = extrude.add_spec(extrude.Spec(
    'MERGE', "polyMergeVert", ("distance", "always_two"), _MERGE_LABELS,
    {"distance": 0.01, "always_two": True, "mode": "VERT"}, _MERGE_KINDS, None, "merge_edit", _build_merge,
    hidden=("mode",), manip=("mode",), view_fields=("distance",)))
MERGE_CENTER = extrude.add_spec(extrude.Spec(
    'MERGE_CENTER', "polyMergeVert", ("distance", "always_two"), _MERGE_LABELS,
    {"distance": 0.0, "always_two": True, "mode": "VERT"}, _MERGE_KINDS, None, "merge_edit", _build_merge_center,
    hidden=("mode",), manip=("mode",), view_fields=("distance",), show_on_create=False))


class ALLSET_OT_merge_to_center(bpy.types.Operator):
    """Merge the selected components into one vertex at their centre (Maya Edit Mesh > Merge to Center): T shows
    its Distance Threshold in the In-View Editor (polyMergeVert)"""
    bl_idname = "allset.merge_to_center"
    bl_label = "Merge to Center"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'EDIT_MESH'

    def execute(self, context):
        if not record(context, MERGE_CENTER, {"distance": 0.0, "always_two": True, "mode": _mode(context)}):
            results.result(self, "No vertices were merged")
            return {'CANCELLED'}
        return {'FINISHED'}


# --- Wedge (polyWedgeFace) ----------------------------------------------------------------------------------------

def _build_wedge(bm, params, unit):
    from . import edit_mesh_items
    faces = [f for f in bm.faces if f.select]
    try:
        a, b = (int(i) for i in str(params.get("hinge", "")).split(","))
    except ValueError:
        return []
    bm.verts.ensure_lookup_table()
    if not faces or max(a, b) >= len(bm.verts):
        return []
    edge = bm.edges.get((bm.verts[a], bm.verts[b]))
    if edge is None:
        return []
    last = edit_mesh_items.wedge(bm, faces, edge, float(params["wedge_angle"]), int(params["divisions"]))
    for el in (*bm.verts, *bm.edges, *bm.faces):
        el.select = False
    for f in last:
        f.select = True
    bm.select_flush(True)
    return list({v for f in last for v in f.verts})


WEDGE = extrude.add_spec(extrude.Spec(
    'WEDGE', "polyWedgeFace", ("wedge_angle", "divisions"),
    {"wedge_angle": i18n.mark("Wedge Angle"), "divisions": "Divisions", "hinge": "Hinge"},
    {"wedge_angle": 90.0, "divisions": 4, "hinge": ""},
    {"wedge_angle": "ROTATION", "divisions": "INT", "hinge": "STRING"}, None, "wedge_edit", _build_wedge,
    hidden=("hinge",), manip=("hinge",)))


def hinge_text(bm, edge):
    bm.verts.index_update()
    return f"{edge.verts[0].index},{edge.verts[1].index}"


# --- Edit Edge Flow (polyEditEdgeFlow) ----------------------------------------------------------------------------

def _build_edge_flow(bm, params, unit):
    from . import edit_mesh_items
    edges = [e for e in bm.edges if e.select]
    if not edges:
        return []
    if params.get("edge_flow", True):
        edit_mesh_items.edit_edge_flow(bm, edges, float(params["adjust_edge_flow"]))
        bm.normal_update()
    return list({v for e in edges for v in e.verts})


EDGE_FLOW = extrude.add_spec(extrude.Spec(
    'EDGE_FLOW', "polyEditEdgeFlow", ("edge_flow", "adjust_edge_flow"),
    {"edge_flow": i18n.mark("Edge Flow"), "adjust_edge_flow": i18n.mark("Adjust Edge Flow")},
    {"edge_flow": True, "adjust_edge_flow": 1.0}, {"edge_flow": "BOOL", "adjust_edge_flow": "NONE"},
    None, "edge_flow_edit", _build_edge_flow))


# --- Circularize (polyCircularize) --------------------------------------------------------------------------------
# Rows like Maya's box. The kit computes Normal Offset, Radial Offset, Twist, Relax Interior, Evenly Distribute and
# Add Divisions; Normal Orientation, Alignment and Supporting Edges show their default greyed out (the kit has no
# computation for their other choices).

CIRC_VIEW = ("normal_offset", "radial_offset", "normal_orientation", "twist", "relax_interior", "alignment",
             "evenly_distribute", "divisions", "supporting_edges")
CIRC_FIXED = ("supporting_edges",)


def _build_circularize(bm, params, unit):
    import math
    from . import poly_maya
    mode = params.get("mode", "EDGE")
    before = {v: v.co.copy() for v in bm.verts}
    count = poly_maya.circularize_loops(
        bm, mode, float(params["normal_offset"]) * unit, float(params["radial_offset"]) * unit,
        math.radians(float(params["twist"])), bool(params["evenly_distribute"]), int(params["divisions"]),
        relax=float(params.get("relax_interior", 1.0)), orientation=int(params.get("normal_orientation", 0)),
        alignment=int(params.get("alignment", 0)))
    if not count:
        return []
    bm.normal_update()
    # like Maya: every edge at a moved or new vertex is hard where its faces meet at Smoothing Angle or more
    moved = {v for v in bm.verts if v not in before or (v.co - before[v]).length_squared > 1e-18}
    extrude.apply_smoothing({e for v in moved for e in v.link_edges},
                            float(params.get("smoothing_angle", extrude.SMOOTHING_ANGLE)))
    return [v for v in bm.verts if v.select or v not in before]


CIRCULARIZE = extrude.add_spec(extrude.Spec(
    'CIRCULARIZE', "polyCircularize",
    ("normal_offset", "radial_offset", "twist", "relax_interior", "evenly_distribute", "divisions",
     "smoothing_angle"),
    {"normal_offset": i18n.mark("Normal Offset"), "radial_offset": i18n.mark("Radial Offset"),
     "normal_orientation": i18n.mark("Normal Orientation"), "twist": "Twist",
     "relax_interior": i18n.mark("Relax Interior"), "alignment": i18n.mark("Alignment"),
     "evenly_distribute": i18n.mark("Evenly Distribute"), "divisions": "Divisions",
     "supporting_edges": i18n.mark("Supporting Edges"), "mode": "Mode", "smoothing_angle": "Smoothing Angle"},
    {"normal_offset": 0.0, "radial_offset": 0.0, "normal_orientation": 0, "twist": 0.0, "relax_interior": 1.0,
     "alignment": 0, "evenly_distribute": True, "divisions": 0, "supporting_edges": 0, "mode": "EDGE",
     "smoothing_angle": 30.0},
    {"normal_offset": "NONE", "radial_offset": "NONE", "normal_orientation": "ENUM", "twist": "NONE",
     "relax_interior": "NONE", "alignment": "ENUM", "evenly_distribute": "BOOL", "divisions": "INT",
     "supporting_edges": "ENUM", "mode": "STRING", "smoothing_angle": "NONE"},
    None, "circularize_edit", _build_circularize, hidden=("mode", "normal_orientation", "alignment"),
    manip=("normal_orientation", "alignment") + CIRC_FIXED + ("mode",),
    view_fields=CIRC_VIEW, view_labels={"divisions": i18n.mark("Add Divisions")},
    choices={"normal_orientation": ((i18n.mark("Automatic"), i18n.mark("Face Average"), i18n.mark("Edge Loop")),
                                    (0, 1, 2)),
             "alignment": ((i18n.mark("Automatic"), i18n.mark("Surface (per-vertex)"),
                            i18n.mark("Surface (average)")), (0, 1, 2)),
             "supporting_edges": ((i18n.mark("Off"), i18n.mark("Exterior"), i18n.mark("Interior"),
                                   i18n.mark("Both sides")), (0, 1, 2, 3))},
    grey=lambda params, field: field in CIRC_FIXED, world_shape=True))


# --- Chamfer Vertices (polyChamfer) -------------------------------------------------------------------------------

def _build_chamfer(bm, params, unit):
    from . import bevel_maya
    # Width 0 would leave no face to keep: the smallest chamfer instead
    return bevel_maya.chamfer_vertices(bm, [v for v in bm.verts if v.select], max(1e-4, float(params["width"])))


CHAMFER = extrude.add_spec(extrude.Spec(
    'CHAMFER', "polyChamfer", ("width", "length", "divisions"),
    {"width": "Width", "length": "Length", "divisions": "Divisions"},
    {"width": 0.25, "length": 0.0, "divisions": 1}, {"width": "NONE", "length": "NONE", "divisions": "INT"},
    None, "chamfer_edit", _build_chamfer, node_type="polyExtrudeVertex", show_on_create=False))
CHAMFER.locked = ("length", "divisions")       # Maya locks them on a chamfer (blue-grey fields)


class ALLSET_OT_chamfer_vertices(bpy.types.Operator):
    """Cut each selected vertex off with a face a quarter of each edge in (Maya Edit Mesh > Chamfer Vertices): T
    shows its Width in the In-View Editor (polyChamfer)"""
    bl_idname = "allset.chamfer_vertices"
    bl_label = "Chamfer Vertices"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'EDIT_MESH'

    def execute(self, context):
        if not record(context, CHAMFER, dict(CHAMFER.defaults)):
            self.report({'WARNING'}, "Select vertices to chamfer.")
            return {'CANCELLED'}
        return {'FINISHED'}


# --- Extract (polyChipOff with Duplicate off) ----------------------------------------------------------------------

def _build_extract(bm, params, unit, ob=None):
    """The selected faces cut out of the mesh as pieces of their own (the Duplicate copies without the faces they
    were copied from), placed by the node's values."""
    return duplicate_face.chip(bm, dict(params, duplicate=False), unit, ob.matrix_world if ob is not None else None)


def _piece_grey(_params, field):
    return field == "duplicate"


def _piece_enabled(_params, field):
    return field != "duplicate"


# Extract with Separate off: the faces leave the mesh (the node's Duplicate switches it to a copy, like Maya's)
EXTRACT = extrude.add_spec(extrude.Spec(
    'EXTRACT', "polyChipOff", duplicate_face.FIELDS, dict(duplicate_face.SPEC.labels),
    dict(duplicate_face.DEFAULTS, duplicate=False), dict(duplicate_face.KINDS), "local_translate_z",
    "duplicate_face_edit", duplicate_face._build, with_object=True, view_fields=duplicate_face.IN_VIEW,
    component='FACE', full_manip=True, start=duplicate_face.start_pivot, world_shape=True))
# a separated piece of Duplicate / Extract (an object of its own): its node takes the piece's faces out of the piece
# and places them; the faces it was copied from are in another object, so Duplicate shows greyed out
PIECE = extrude.add_spec(extrude.Spec(
    'CHIP_PIECE', "polyChipOff", duplicate_face.FIELDS, dict(duplicate_face.SPEC.labels), dict(duplicate_face.DEFAULTS),
    dict(duplicate_face.KINDS), "local_translate_z", "duplicate_face_edit", _build_extract, with_object=True,
    view_fields=duplicate_face.IN_VIEW, component='FACE', full_manip=True, start=duplicate_face.start_pivot,
    grey=_piece_grey, enabled=_piece_enabled, world_shape=True))


class ALLSET_OT_extract(bpy.types.Operator):
    """Cut the selected faces out of the mesh (Maya Edit Mesh > Extract): with Separate extracted faces on, they
    become an object of their own; move them with the polyChipOff manipulator and In-View Editor"""
    bl_idname = "allset.extract"
    bl_label = "Extract"
    bl_options = {'REGISTER', 'UNDO'}

    separate: BoolProperty(name="Separate extracted faces", default=True, options={'SKIP_SAVE'},
                           description="Make the extracted faces an object of their own")
    offset: FloatProperty(name="Offset", default=0.0, options={'SKIP_SAVE'},
                          description="Move the edges of the extracted faces inward (negative: outward)")

    @classmethod
    def poll(cls, context):
        return context.mode == 'EDIT_MESH'

    def execute(self, context):
        obs = [ob for ob in context.objects_in_mode_unique_data if ob.type == 'MESH'
               and any(f.select and not f.hide for f in bmesh.from_edit_mesh(ob.data).faces)]
        if not obs:
            self.report({'WARNING'}, duplicate_face.NOTHING)
            return {'CANCELLED'}
        params = dict(duplicate_face.DEFAULTS, offset=self.offset, duplicate=False)
        if self.separate:
            # like Maya: a mesh the cut leaves in one piece is not separated; its faces stay selected with the node
            whole = [ob for ob in obs if _extract_pieces(bmesh.from_edit_mesh(ob.data)) < 2]
            if whole:
                self.report({'WARNING'}, "Separate: the mesh has only one piece")
                record(context, EXTRACT, params, whole)
                obs = [ob for ob in obs if ob not in whole]
                if not obs:
                    return {'FINISHED'}
        if not self.separate:
            record(context, EXTRACT, params, obs)
            return {'FINISHED'}
        unit = units.maya_unit(context.scene)
        for ob in obs:          # the faces cut free in place, marked, then each piece an object (Mesh > Separate)
            bm = bmesh.from_edit_mesh(ob.data)
            _build_extract(bm, dict(duplicate_face.DEFAULTS), unit, ob)
            mark = bm.faces.layers.int.get(duplicate_face.COPY) or bm.faces.layers.int.new(duplicate_face.COPY)
            for f in bm.faces:
                f[mark] = int(f.select)
            bmesh.update_edit_mesh(ob.data)
        show_pieces(context, duplicate_face._separate_copies(context, obs), params)
        return {'FINISHED'}


def _extract_pieces(bm):
    """How many pieces Extract leaves the mesh in: the shells of the selected faces and of the other faces (faces
    sharing a vertex are one shell)."""
    count = 0
    for picked in (True, False):
        todo = {f for f in bm.faces if not f.hide and f.select == picked}
        while todo:
            count += 1
            stack = [todo.pop()]
            while stack:
                for v in stack.pop().verts:
                    for f in v.link_faces:
                        if f in todo:
                            todo.remove(f)
                            stack.append(f)
    return count


def show_pieces(context, pieces, params):
    """Separated Extract / Duplicate pieces: each keeps a polyChipOff node placing its faces by ``params`` (object
    mode). Like Maya, the rest of each separated mesh is selected with the pieces, the last piece is the lead
    (active), and the node's manipulator and In-View Editor show on it."""
    unit = units.maya_unit(context.scene)
    made = [p for p in pieces if extrude.record_object(context, p, PIECE, params, unit) is not None]
    from . import pick_order
    for p in pieces:            # the rest first, then the pieces: Maya's pick order, so the last piece stays the lead
        p.select_set(False)
    for grp in {p.parent for p in pieces if p.parent is not None}:
        for child in grp.children:
            if child.type == 'MESH' and child.visible_get() and child not in pieces:
                child.select_set(True)
    pick_order.ordered(context)
    for p in pieces:
        p.select_set(True)
    if made:
        view_layer = context.view_layer
        view_layer.objects.active = made[-1]
        pick_order.ordered(context)
        extrude.SHOWN.clear()
        extrude.SHOWN["ob"] = view_layer.objects.active.name
    return made


EDIT_OPERATORS = (edit_operator(MERGE, "Merge"), edit_operator(WEDGE, "Wedge"),
                  edit_operator(EDGE_FLOW, "Edit Edge Flow"), edit_operator(CIRCULARIZE, "Circularize"),
                  edit_operator(CHAMFER, "Chamfer Vertices"))

classes = (ALLSET_OT_merge_to_center, ALLSET_OT_chamfer_vertices, ALLSET_OT_extract, *EDIT_OPERATORS)
