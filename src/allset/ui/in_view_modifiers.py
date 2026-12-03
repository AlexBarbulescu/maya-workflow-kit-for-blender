# SPDX-License-Identifier: GPL-3.0-or-later
"""Mesh > Reduce and Mesh > Remesh as In-View Editor nodes over the Blender modifier that computes them (Decimate,
Remesh): ``ModifierNode`` shows Maya's rows (polyReduce: Reduction Method, Percentage, Vertex Count, Triangle Count;
polyRemesh: Max Edge Length, Collapse Threshold, Smooth Strength) and sets the modifier from them. Like Maya, the box
shows right after the command (object mode) and again with T while the modifier is the object's newest node.

What Blender computes: Decimate (Collapse) keeps a ratio of the triangles, so Percentage = 100 x (1 - ratio) and a
Vertex Count / Triangle Count sets the ratio from the mesh's own counts; Remesh (Voxel) builds faces about one voxel
across, so Max Edge Length = the voxel size in Maya units. Remesh has no collapse threshold or smoothing strength of
its own: those rows show their start values greyed out.

Like Maya: Mesh > Reduce starts at Percentage 50; switching Reduction Method to Vertex Count / Triangle Count fills
that count with the current result's, so the shape stays; Mesh > Remesh starts with Max Edge Length = the mesh's
average edge length.
"""

import bpy

from .. import i18n
from ..operators import units

STORE = "allset_reduce"        # object ID property: {modifier name: {"termination", "vertex_count", "triangle_count"}}


class _ModSpec:
    """The ``extrude_spec.Spec`` attributes the In-View Editor reads, for a modifier's node."""
    arrow = None
    in_view = True
    box = True
    component = None
    full_manip = False
    manip = ()
    view_labels = {}

    def __init__(self, node, fields, labels, kinds, choices=None, grey=None):
        self.node = self.node_type = node
        self.view_fields = self.fields = fields
        self.labels, self.kinds, self.choices, self.grey = labels, kinds, choices or {}, grey


REDUCE = _ModSpec(
    "polyReduce", ("termination", "percentage", "vertex_count", "triangle_count"),
    {"termination": i18n.mark("Reduction Method"), "percentage": i18n.mark("Percentage"),
     "vertex_count": i18n.mark("Vertex Count"), "triangle_count": i18n.mark("Triangle Count")},
    {"termination": "ENUM", "percentage": "NONE", "vertex_count": "INT", "triangle_count": "INT"},
    {"termination": ((i18n.mark("Percentage"), i18n.mark("Vertex Count"), i18n.mark("Triangle Count")), (0, 1, 2))},
    grey=lambda params, field: ((field == "vertex_count" and params["termination"] != 1)
                                or (field == "triangle_count" and params["termination"] != 2)))
REMESH = _ModSpec(
    "polyRemesh", ("max_edge_length", "collapse_threshold", "smooth_strength"),
    {"max_edge_length": i18n.mark("Max Edge Length"), "collapse_threshold": i18n.mark("Collapse Threshold"),
     "smooth_strength": i18n.mark("Smooth Strength")},
    {"max_edge_length": "NONE", "collapse_threshold": "NONE", "smooth_strength": "NONE"},
    grey=lambda params, field: field != "max_edge_length")
SPECS = {'DECIMATE': REDUCE, 'REMESH': REMESH}
# start values of the Remesh rows Blender has no setting for
REMESH_FIXED = {"collapse_threshold": 20.0, "smooth_strength": 0.0}


REDUCE_START = 50.0            # Mesh > Reduce: Percentage


def _counts(ob):
    """(vertices, triangles) of the mesh the modifier gets."""
    me = ob.data
    return len(me.vertices), sum(len(p.vertices) - 2 for p in me.polygons)


def _result_counts(ob):
    """(vertices, triangles) of the object's current result (its modifiers applied)."""
    me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    return len(me.vertices), sum(len(p.vertices) - 2 for p in me.polygons)


def mean_edge_length(me):
    """The average length of the mesh's edges (0 without edges)."""
    if not me.edges:
        return 0.0
    vs = me.vertices
    return sum((vs[e.vertices[0]].co - vs[e.vertices[1]].co).length for e in me.edges) / len(me.edges)


class ModifierNode:
    """A Decimate / Remesh modifier as the In-View Editor shows it: ``name`` (Maya's polyReduce1 ...), ``spec``,
    ``params`` (Maya units), ``apply`` sets the modifier (no undo step), ``clamp`` and ``format`` like a creation
    node's."""
    creation = True             # values are set directly (the In-View Editor's creation-node path)
    dismissed = False
    live = False

    def __init__(self, ob, md):
        from .ae_nodes import modifier_node
        self.ob, self.md_name = ob, md.name
        self.name = modifier_node(ob, md)[0]
        self.key = "mod:" + md.name           # its Channel Box INPUTS key (cb_inputs.mod_node)
        self.spec = SPECS[md.type]

    @property
    def md(self):
        return self.ob.modifiers.get(self.md_name)

    def _store(self):
        data = self.ob.get(STORE)
        entry = data.get(self.md_name) if data is not None else None
        return entry.to_dict() if entry is not None else {}

    @property
    def params(self):
        md = self.md
        if md is None:
            return {f: 0 for f in self.spec.fields}
        if self.spec is REMESH:
            return dict(REMESH_FIXED, max_edge_length=round(md.voxel_size / units.maya_unit(), 6))
        verts, tris = _counts(self.ob)
        stored = self._store()
        return {"termination": int(stored.get("termination", 0)), "percentage": round((1.0 - md.ratio) * 100.0, 4),
                "vertex_count": int(stored.get("vertex_count", round(verts * md.ratio))),
                "triangle_count": int(stored.get("triangle_count", round(tris * md.ratio)))}

    @params.setter
    def params(self, _values):
        pass

    def clamp(self, field, value):
        if self.spec is REMESH:
            return max(0.1, float(value)) if field == "max_edge_length" else float(value)     # the slider's low end
        if field == "termination":
            return max(0, min(2, int(value)))
        if field == "percentage":
            return max(0.0, min(100.0, float(value)))
        return max(0, int(value))

    def drag_clamp(self, field, value):
        return self.clamp(field, value)

    def format(self, field):
        value = self.params[field]
        if field in self.spec.choices:
            labels, values = self.spec.choices[field]
            return labels[values.index(value)] if value in values else str(value)
        if self.spec.kinds[field] == "INT":
            return str(int(value))
        from . import cb_entry
        return cb_entry.fmt_number(value)

    def apply(self, context, changes):
        """Set the modifier from ``changes`` (no undo step); True when it is still there."""
        md = self.md
        if md is None:
            return False
        if self.spec is REMESH:
            if "max_edge_length" in changes:
                md.voxel_size = self.clamp("max_edge_length", changes["max_edge_length"]) * units.maya_unit()
            return True
        values = dict(self.params, **{k: self.clamp(k, v) for k, v in changes.items()})
        verts, tris = _counts(self.ob)
        method = values["termination"]
        if "termination" in changes and method != self.params["termination"]:
            # like Maya: the new method's count starts at the current result's, so the shape stays
            now_v, now_t = _result_counts(self.ob)
            if method == 1 and "vertex_count" not in changes:
                values["vertex_count"] = now_v
            elif method == 2 and "triangle_count" not in changes:
                values["triangle_count"] = now_t
        if "percentage" in changes or (method == 0 and "termination" in changes):
            md.ratio = 1.0 - values["percentage"] / 100.0
        elif method == 1 and verts:
            md.ratio = min(1.0, values["vertex_count"] / verts)
        elif method == 2 and tris:
            md.ratio = min(1.0, values["triangle_count"] / tris)
        data = self.ob.get(STORE)
        data = data.to_dict() if data is not None else {}
        data[self.md_name] = {"termination": method, "vertex_count": values["vertex_count"],
                              "triangle_count": values["triangle_count"]}
        self.ob[STORE] = data
        return True


def node_of(ob, picked=None):
    """The object's Decimate / Remesh modifier node: the one picked in Channel Box INPUTS (key ``picked``), else the
    last modifier when it is one; else None."""
    if not isinstance(ob, bpy.types.Object) or ob.type != 'MESH' or not ob.modifiers:
        return None
    for md in ob.modifiers:
        if md.type in SPECS and picked == "mod:" + md.name:
            return ModifierNode(ob, md)
    md = ob.modifiers[-1]
    return ModifierNode(ob, md) if md.type in SPECS else None


def _add(op, context, kind):
    from ..operators import maya_errors
    try:
        maya_errors.check_modifier(context, kind)      # Maya's error for a selection the command doesn't take
        res = bpy.ops.object.modifier_add(type=kind)
    except RuntimeError as ex:
        maya_errors.report_nested(op, ex)
        return {'CANCELLED'}
    if 'FINISHED' not in res:
        return res
    ob = context.active_object
    md = ob.modifiers[-1] if ob is not None and ob.modifiers else None
    if md is not None and md.type == 'DECIMATE':
        md.ratio = 1.0 - REDUCE_START / 100.0
    elif md is not None and md.type == 'REMESH':
        length = mean_edge_length(ob.data)
        if length > 0.0:
            md.voxel_size = length
    from ..operators import extrude
    extrude.SHOWN.clear()      # like Maya: the new node's In-View Editor shows at once
    extrude.SHOWN["ob"] = ob.name
    return {'FINISHED'}


class ALLSET_OT_reduce(bpy.types.Operator):
    """Reduce the number of faces of the selected mesh (Maya Mesh > Reduce): a Decimate modifier, its Percentage in
    the In-View Editor (polyReduce)"""
    bl_idname = "allset.reduce"
    bl_label = "Reduce"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT'

    def execute(self, context):
        return _add(self, context, 'DECIMATE')


class ALLSET_OT_remesh(bpy.types.Operator):
    """Rebuild the selected mesh with even faces (Maya Mesh > Remesh): a Remesh modifier, its Max Edge Length in the
    In-View Editor (polyRemesh)"""
    bl_idname = "allset.remesh"
    bl_label = "Remesh"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT'

    def execute(self, context):
        return _add(self, context, 'REMESH')


classes = (ALLSET_OT_reduce, ALLSET_OT_remesh)
