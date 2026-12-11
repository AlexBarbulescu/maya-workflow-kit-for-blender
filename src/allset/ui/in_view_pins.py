# SPDX-License-Identifier: GPL-3.0-or-later
"""The In-View Editor's configure menu (the ≡ icon at the right end of its title), like Maya's:

- Copy Attributes / Paste Attributes: Copy keeps every value of the node shown; Paste sets them on the node shown
  (one undo step) when it is of the same node type, else it does nothing. Paste is there before any Copy.
- Layout: Size ▸ Small / Medium / Large (the whole box at 1x, 1.5x or 4x, its right edge where it was) and Reset
  (that node type's rows back to the kit's default rows).
- the node's attributes in Maya's attribute order, checked = a row of the box: checking one adds its row at the
  bottom, unchecking removes it.

A right click on a row opens Move to Top / Move Up / Move Down / Remove Attribute / Reset Attribute (the attribute
back to the node's start value, one undo step).

The rows are kept per node type (every polyExtrudeFace node shows the same rows, also in a new scene and after a
restart) with the size, in ``in_view_layout.json`` in the extension's user folder; like Maya's, choosing rows is
no scene change (no undo step). Attributes the kit doesn't compute are listed too: their rows show the node's
start value greyed out.

One code path for every In-View node: ``in_view.rows(rec)`` reads ``rows(rec)`` here.
"""

import json
import os

import bpy
from bpy.props import IntProperty, StringProperty

from .. import i18n

FILE = "in_view_layout.json"
SIZES = (1.0, 1.5, 4.0)                       # Small, Medium, Large: the box's scale
SIZE_NAMES = ("Small", "Medium", i18n.mark("Large"))

N, I, B, E = "NONE", "INT", "BOOL", "ENUM"
LOCAL_CENTER = ((i18n.mark("Middle"), "Start", "End"), (0, 1, 2))
EXP_LIN = ((i18n.mark("Exponential"), "Linear"), (0, 1))


def _xyz(prefix, label, default):
    return [(f"{prefix}_{a}", f"{label} {a.upper()}", default, N) for a in "xyz"]


# Maya's attribute order of each node type (the menu's list): (kit field, Maya name, start value, kind[, choices]).
# A field the node's kit spec doesn't have is listed with its start value and shows greyed out.
_MOVE = (_xyz("translate", "Translate", 0.0) + _xyz("rotate", "Rotate", 0.0) + _xyz("scale", "Scale", 1.0)
         + _xyz("pivot", "Pivot", 0.0) + [("random", "Random", 0.0, N)]
         + _xyz("local_translate", "Local Translate", 0.0)
         + [("local_direction_x", "Local Direction X", 1.0, N), ("local_direction_y", "Local Direction Y", 0.0, N),
            ("local_direction_z", "Local Direction Z", 0.0, N)]
         + _xyz("local_rotate", "Local Rotate", 0.0) + _xyz("local_scale", "Local Scale", 1.0)
         + [("local_center", i18n.mark("Local Center"), 0, E, LOCAL_CENTER)])
i18n.mark("Pivot X"), i18n.mark("Pivot Y"), i18n.mark("Pivot Z")
i18n.mark("Local Direction X"), i18n.mark("Local Direction Y"), i18n.mark("Local Direction Z")

TABLE = {
    "polyExtrudeFace": _MOVE + [
        ("offset", "Offset", 0.0, N), ("keep_faces_together", "Keep Faces Together", True, B),
        ("divisions", "Divisions", 1, I), ("twist", "Twist", 0.0, N), ("taper", "Taper", 1.0, N),
        ("smoothing_angle", "Smoothing Angle", 30.0, N), ("thickness", "Thickness", 0.0, N),
        ("reverse_all_faces", i18n.mark("Reverse All Faces"), True, B)],
    "polyExtrudeEdge": _MOVE + [
        ("keep_faces_together", "Keep Faces Together", True, B), ("divisions", "Divisions", 1, I),
        ("twist", "Twist", 0.0, N), ("taper", "Taper", 1.0, N), ("offset", "Offset", 0.0, N),
        ("thickness", "Thickness", 0.0, N), ("smoothing_angle", "Smoothing Angle", 30.0, N)],
    "polyChipOff": _MOVE + [
        ("offset", "Offset", 0.0, N), ("keep_faces_together", "Keep Faces Together", True, B),
        ("duplicate", "Duplicate", True, B)],
    "polyExtrudeVertex": [("length", "Length", 1.0, N), ("width", "Width", 0.5, N), ("divisions", "Divisions", 1, I)],
    "polyChamfer": [("length", "Length", 0.0, N), ("width", "Width", 0.25, N), ("divisions", "Divisions", 1, I)],
    "polyBevel": [
        ("offset_as_fraction", "Offset As Fraction", True, B), ("force_parallel", i18n.mark("Force Parallel"), False, B),
        ("offset", "Offset", 0.2, N), ("fraction", "Fraction", 0.5, N), ("segments", "Segments", 1, I),
        ("depth", "Depth", 1.0, N), ("mitering", "Mitering", 0, E), ("miter_along", "Miter Along", 0, E),
        ("chamfer", "Chamfer", True, B), ("angle_tolerance", i18n.mark("Angle Tolerance"), 20.0, N),
        ("subdivide_ngons", i18n.mark("Subdivide Ngons"), True, B), ("merge_vertices", "Merge Vertices", True, B),
        ("merge_vertex_tolerance", i18n.mark("Merge Vertex Tolerance"), 0.0001, N),
        ("smoothing_angle", "Smoothing Angle", 30.0, N), ("filter_angle", i18n.mark("Filter Angle"), 30.0, N)],
    "polyMirror": [
        ("axis", "Axis", 0, E), ("axis_direction", "Axis Direction", 1, E), ("mirror_axis", "Mirror Axis", 2, E),
        ("offset", "Mirror Position", 0.0, N), ("merge_mode", "Merge Mode", 1, E),
        ("merge_threshold", "Merge Threshold", 0.001, N), ("smoothing_angle", "Smoothing Angle", 30.0, N),
        ("cut_mesh", "Cut Mesh", False, B), ("flip_uvs", "Flip UVs", 0, E),
        *_xyz("plane_center", "Mirror Plane Center", 0.0),
        *_xyz("plane_rotate", "Mirror Plane Rotate", 0.0)],
    "polyBridgeEdge": [
        ("twist_angle", "Twist", 0.0, N), ("taper", "Taper", 1.0, N), ("divisions", "Divisions", 5, I),
        ("bridge_offset", "Bridge Offset", 0, I), ("curve_type", "Curve Type", 0, E),
        ("source_direction", "Source Direction", 0, E), ("target_direction", "Target Direction", 0, E)],
    "polySmoothFace": [
        ("method", "Method", 0, E, EXP_LIN), ("continuity", "Continuity", 1.0, N), ("divisions", "Divisions", 1, I),
        ("smooth_uvs", "Smooth UVs", False, B), ("keep_border", "Keep Border", True, B),
        ("keep_selection_border", i18n.mark("Keep Selection Border"), True, B),
        ("keep_hard_edge", i18n.mark("Keep Hard Edge"), False, B),
        ("keep_map_borders", i18n.mark("Keep Map Borders"), 1, E, (("None", i18n.mark("Internal"), "All"), (0, 1, 2))),
        ("keep_tessellation", i18n.mark("Keep Tessellation"), True, B),
        ("subdivision_levels", "Subdivision Levels", 1, I), ("divisions_per_edge", i18n.mark("Divisions Per Edge"), 1, I),
        ("push_strength", i18n.mark("Push Strength"), 0.1, N), ("roundness", "Roundness", 1.0, N)],
    "polySubdFace": [
        ("divisions", "Divisions", 1, I), ("divisions_u", i18n.mark("Divisions U"), 1, I),
        ("divisions_v", i18n.mark("Divisions V"), 1, I),
        ("mode", "Mode", 0, E, ((i18n.mark("Quads"), i18n.mark("Triangles")), (0, 1))),
        ("subd_method", i18n.mark("Subd Method"), 0, E, EXP_LIN)],
    "polySubdEdge": [("divisions", "Divisions", 1, I), ("size", "Size", 0.0, N)],
    "polyAverageVertex": [("iterations", "Iterations", 10, I)],
    "polyMergeVert": [("distance", "Distance Threshold", 0.01, N),
                      ("always_two", i18n.mark("Always Merge Two Vertices"), True, B),
                      ("merge_uvs", "Merge UVs", True, B)],
    "polyWedgeFace": [("wedge_angle", "Wedge Angle", 90.0, N), ("divisions", "Divisions", 4, I),
                      *_xyz("center", "Center", 0.0), *_xyz("axis", "Axis", 0.0)],
    "polyEditEdgeFlow": [("edge_flow", "Edge Flow", True, B), ("adjust_edge_flow", "Adjust Edge Flow", 1.0, N)],
    "polyCircularize": [
        ("normal_orientation", "Normal Orientation", 0, E), ("normal_offset", "Normal Offset", 0.0, N),
        ("alignment", "Alignment", 0, E), ("evenly_distribute", "Evenly Distribute", True, B),
        ("radial_offset", "Radial Offset", 0.0, N), ("smoothing_angle", "Smoothing Angle", 30.0, N),
        ("divisions", "Divisions", 0, I), ("supporting_edges", "Supporting Edges", 0, E),
        ("twist", "Twist", 0.0, N), ("relax_interior", "Relax Interior", 1.0, N)],
    "polyReduce": [
        ("termination", "Reduction Method", 0, E), ("percentage", "Percentage", 50.0, N),
        ("vertex_count", "Vertex Count", 0, I), ("triangle_count", "Triangle Count", 0, I),
        ("keep_border", i18n.mark("Preserve Borders"), True, B),
        ("keep_border_weight", i18n.mark("Preserve Borders Weight"), 0.5, N),
        ("keep_map_border", i18n.mark("Preserve UV Borders"), True, B),
        ("keep_map_border_weight", i18n.mark("Preserve UV Borders Weight"), 0.5, N),
        ("keep_color_border", i18n.mark("Preserve Color Borders"), True, B),
        ("keep_color_border_weight", i18n.mark("Preserve Color Borders Weight"), 0.5, N),
        ("keep_face_group_border", i18n.mark("Preserve Material Borders"), True, B),
        ("keep_face_group_border_weight", i18n.mark("Preserve Material Borders Weight"), 0.5, N),
        ("keep_hard_edge", i18n.mark("Preserve Hard Edges"), True, B),
        ("keep_hard_edge_weight", i18n.mark("Preserve Hard Edges Weight"), 0.5, N),
        ("keep_crease_edge", i18n.mark("Preserve Crease Edges"), True, B),
        ("keep_crease_edge_weight", i18n.mark("Preserve Crease Edges Weight"), 0.5, N),
        ("keep_quads_weight", i18n.mark("Preserve Quads"), 0.0, N)],
    "polyRemesh": [("max_edge_length", "Max Edge Length", 1.0, N), ("collapse_threshold", "Collapse Threshold", 20.0, N),
                   ("smooth_strength", "Smooth Strength", 0.0, N),
                   ("tessellate_borders", i18n.mark("Tessellate Borders"), True, B)],
}
i18n.mark("Mirror Plane Center X"), i18n.mark("Mirror Plane Center Y"), i18n.mark("Mirror Plane Center Z")

# Maya's attribute order of the creation nodes (the menu lists no Axis): Maya attribute names = the kit's.
CREATION = {
    "polyCube": ("heightBaseline", "width", "height", "depth", "subdivisionsWidth", "subdivisionsHeight",
                 "subdivisionsDepth", "createUVs"),
    "polySphere": ("heightBaseline", "radius", "subdivisionsAxis", "subdivisionsHeight", "createUVs"),
    "polyCylinder": ("heightBaseline", "radius", "height", "subdivisionsAxis", "subdivisionsHeight",
                     "subdivisionsCaps", "createUVs", "roundCap", "roundCapHeightCompensation"),
    "polyCone": ("heightBaseline", "radius", "height", "subdivisionsAxis", "subdivisionsHeight", "subdivisionsCap",
                 "createUVs", "roundCap"),
    "polyTorus": ("heightBaseline", "radius", "sectionRadius", "twist", "subdivisionsAxis", "subdivisionsHeight",
                  "createUVs"),
    "polyPlane": ("heightBaseline", "width", "height", "subdivisionsWidth", "subdivisionsHeight", "createUVs"),
    "polyPyramid": ("heightBaseline", "sideLength", "numberOfSides", "subdivisionsHeight", "subdivisionsCaps",
                    "createUVs"),
    "polyPrism": ("heightBaseline", "length", "sideLength", "numberOfSides", "subdivisionsHeight",
                  "subdivisionsCaps", "createUVs"),
    "polyPipe": ("heightBaseline", "radius", "height", "thickness", "subdivisionsAxis", "subdivisionsHeight",
                 "subdivisionsCaps", "createUVs", "roundCap", "roundCapHeightCompensation"),
    "polyHelix": ("heightBaseline", "coils", "height", "width", "radius", "subdivisionsAxis", "subdivisionsCoil",
                  "subdivisionsCaps", "createUVs", "roundCap"),
    "polyPrimitiveMisc": ("heightBaseline", "radius", "sideLength", "createUVs"),
}
# start values of attributes the kit doesn't compute that differ per kit node
START = {}


class Extra:
    """An attribute the kit doesn't compute: listed and shown greyed out with its start value."""
    __slots__ = ("field", "label", "value", "kind", "choices")

    def __init__(self, field, label, value, kind, choices=None):
        self.field, self.label, self.value, self.kind, self.choices = field, label, value, kind, choices


_state = {"loaded": False, "pins": {}, "size": 0, "clip": None}


# --- what a node lists ----------------------------------------------------------------------------------------

def node_type(rec):
    return getattr(rec.spec, "node", None) or getattr(rec.spec, "node_type", "")


def _creation(rec):
    return getattr(rec, "creation", False) and isinstance(getattr(rec, "node", None), dict)


def has_value(rec, field):
    """The kit computes ``field`` of node ``rec`` (a row that edits)."""
    spec = rec.spec
    if field in getattr(spec, "view_fields", ()):
        return True
    if _creation(rec):
        return field in getattr(spec, "fields", ())
    return field in (tuple(getattr(spec, "fields", ())) + tuple(getattr(spec, "manip", ()))
                     + tuple(getattr(spec, "hidden", ())))


def entries(rec):
    """The menu's list of node ``rec``: [(field, label)] in Maya's attribute order. Fields the kit doesn't compute
    stay in the list (their rows show greyed out)."""
    cache = getattr(rec.spec, "_pin_entries", None)
    if cache is not None:
        return cache
    nt = node_type(rec)
    out = []
    if _creation(rec):
        from ..operators import prim_shapes
        names = CREATION.get(nt) or tuple(f for f in rec.spec.view_fields)
        out = [(n, rec.spec.labels.get(n) or prim_shapes.spec(nt, n)[1]) for n in names if n in rec.spec.fields]
    elif nt in TABLE:
        out = [(e[0], e[1]) for e in TABLE[nt]]
    else:
        out = [(f, rec.spec.labels.get(f, f)) for f in rec.spec.fields]
    try:
        rec.spec._pin_entries = out
    except AttributeError:
        pass
    return out


def extra(rec, field):
    """The ``Extra`` of a listed field the kit doesn't compute, else None."""
    if has_value(rec, field):
        return None
    for e in TABLE.get(node_type(rec), ()):
        if e[0] == field:
            value = START.get((getattr(rec.spec, "kind", None), field), e[2])
            return Extra(field, e[1], value, e[3], e[4] if len(e) > 4 else None)
    return None


def start_value(rec, field):
    """The value Reset Attribute gives ``field``: the node's start value."""
    if _creation(rec):
        from ..operators import prim_shapes
        return prim_shapes.defaults(node_type(rec)).get(field)
    start = getattr(rec, "start_values", None) or {}
    if field in start:
        return start[field]
    defaults = getattr(rec.spec, "defaults", None) or {}
    if field in defaults:
        return defaults[field]
    for e in TABLE.get(node_type(rec), ()):
        if e[0] == field:
            return e[2]
    return None


def default_rows(rec):
    return tuple(rec.spec.view_fields)


def rows(rec):
    """The rows the box shows for node ``rec``: the rows chosen for its node type, else its default rows."""
    _load()
    chosen = _state["pins"].get(node_type(rec))
    if chosen is None:
        return default_rows(rec)
    listed = {f for f, _l in entries(rec)} | set(default_rows(rec))
    return tuple(f for f in chosen if f in listed)


def label(rec, field):
    """The menu label of ``field``."""
    for f, text in entries(rec):
        if f == field:
            return text
    return field


# --- storage ---------------------------------------------------------------------------------------------------

def _package():
    return __package__.rpartition(".")[0]


def path():
    try:
        folder = bpy.utils.extension_path_user(_package(), create=True)
    except (ValueError, AttributeError):      # not installed as an extension (legacy add-on)
        return None
    return os.path.join(folder, FILE)


def _load():
    if _state["loaded"]:
        return
    _state["loaded"] = True
    p = path()
    if not p or not os.path.isfile(p):
        return
    try:
        with open(p, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return
    if not isinstance(data, dict):
        return
    pins = data.get("rows")
    if isinstance(pins, dict):
        _state["pins"] = {k: [f for f in v if isinstance(f, str)] for k, v in pins.items()
                          if isinstance(k, str) and isinstance(v, list)}
    size = data.get("size")
    if isinstance(size, int) and 0 <= size < len(SIZES):
        _state["size"] = size


def _save():
    p = path()
    if not p:
        return
    try:
        with open(p, "w", encoding="utf-8") as fh:
            json.dump({"rows": _state["pins"], "size": _state["size"]}, fh, indent=1)
    except OSError:
        pass


def reload():
    """Read the saved rows and size again (the next look-up reads the file)."""
    _state.update(loaded=False, pins={}, size=0)


def forget_all():
    """Every node type back to its default rows, Small (the saved file too)."""
    _state.update(loaded=True, pins={}, size=0)
    p = path()
    if p and os.path.isfile(p):
        try:
            os.remove(p)
        except OSError:
            pass


def set_rows(rec, fields):
    _load()
    _state["pins"][node_type(rec)] = list(fields)
    _save()


def reset_rows(rec):
    """Layout > Reset: this node type's default rows."""
    _load()
    _state["pins"].pop(node_type(rec), None)
    _save()


def size():
    _load()
    return _state["size"]


def size_scale():
    return SIZES[size()]


def set_size(index):
    _load()
    _state["size"] = max(0, min(len(SIZES) - 1, int(index)))
    _save()


def toggle(rec, field):
    """Check / uncheck ``field``: a checked one becomes the last row."""
    current = list(rows(rec))
    if field in current:
        current.remove(field)
    else:
        current.append(field)
    set_rows(rec, current)


def move(rec, field, where):
    """Move row ``field`` 'TOP', 'UP' or 'DOWN' (an end row stays where it is)."""
    current = list(rows(rec))
    if field not in current:
        return
    i = current.index(field)
    current.pop(i)
    j = 0 if where == 'TOP' else max(0, i - 1) if where == 'UP' else min(len(current), i + 1)
    current.insert(j, field)
    set_rows(rec, current)


# --- copy / paste ----------------------------------------------------------------------------------------------

def copy(rec):
    _state["clip"] = (node_type(rec), dict(rec.params))


def paste_changes(rec):
    """The values Paste sets on ``rec``: the copied node's computed values when it is of the same node type, else
    nothing."""
    clip = _state["clip"]
    if clip is None or clip[0] != node_type(rec):
        return {}
    values = clip[1]
    return {f: v for f, v in values.items() if has_value(rec, f) and f in rec.params and rec.params[f] != v
            and not (getattr(rec.spec, "grey", None) and rec.spec.grey(dict(rec.params, **values), f))}


def clear_clipboard():
    _state["clip"] = None


# --- operators and menus ---------------------------------------------------------------------------------------

def _target(context):
    from .in_view_target import target
    return target(context)


def _redraw(context):
    from .in_view_target import _redraw as redraw
    redraw(context)


class ALLSET_OT_inview_menu(bpy.types.Operator):
    """Configure the In-View Editor: copy / paste the node's values, its size, and which attributes it shows"""
    bl_idname = "allset.inview_menu"
    bl_label = "Configure In-View Editor"
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return _target(context)[1] is not None

    def invoke(self, context, event):
        # the menu opens when the button is let go (a release over a just-opened menu would pick its first row)
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            return self.execute(context)
        if event.type in {'ESC', 'RIGHTMOUSE'}:
            return {'CANCELLED'}
        return {'RUNNING_MODAL'}

    def execute(self, context):
        bpy.ops.wm.call_menu(name=ALLSET_MT_inview_configure.bl_idname)
        return {'FINISHED'}


class ALLSET_MT_inview_size(bpy.types.Menu):
    bl_idname = "ALLSET_MT_inview_size"
    bl_label = "Size"

    def draw(self, context):
        for i, name in enumerate(SIZE_NAMES):
            self.layout.operator(ALLSET_OT_inview_size.bl_idname, text=name,
                                 icon='RADIOBUT_ON' if size() == i else 'RADIOBUT_OFF').size = i


class ALLSET_MT_inview_configure(bpy.types.Menu):
    bl_idname = "ALLSET_MT_inview_configure"
    bl_label = ""

    def draw(self, context):
        layout = self.layout
        _ob, rec = _target(context)
        layout.operator(ALLSET_OT_inview_copy.bl_idname, text="Copy Attributes")
        layout.operator(ALLSET_OT_inview_paste.bl_idname, text="Paste Attributes")
        layout.separator(type='LINE')
        layout.label(text="Layout")
        layout.menu(ALLSET_MT_inview_size.bl_idname, text="Size")
        layout.operator(ALLSET_OT_inview_layout_reset.bl_idname, text="Reset")
        layout.separator(type='LINE')
        if rec is None:
            return
        shown = set(rows(rec))
        for field, text in entries(rec):
            layout.operator(ALLSET_OT_inview_pin.bl_idname, text=text,
                            icon='CHECKBOX_HLT' if field in shown else 'CHECKBOX_DEHLT').field = field


class ALLSET_OT_inview_size(bpy.types.Operator):
    """The size of the In-View Editor (kept for every node type)"""
    bl_idname = "allset.inview_size"
    bl_label = "In-View Editor Size"
    bl_options = {'INTERNAL'}           # a display setting: no undo step

    size: IntProperty(min=0, max=len(SIZES) - 1, options={'SKIP_SAVE'})

    def execute(self, context):
        set_size(self.size)
        _redraw(context)
        return {'FINISHED'}


class ALLSET_OT_inview_layout_reset(bpy.types.Operator):
    """Show the kit's default rows for this node type again"""
    bl_idname = "allset.inview_layout_reset"
    bl_label = "Reset In-View Editor Rows"
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return _target(context)[1] is not None

    def execute(self, context):
        reset_rows(_target(context)[1])
        _redraw(context)
        return {'FINISHED'}


class ALLSET_OT_inview_pin(bpy.types.Operator):
    """Show or hide this attribute in the In-View Editor (kept for every node of this type)"""
    bl_idname = "allset.inview_pin"
    bl_label = "Show In-View Attribute"
    bl_options = {'INTERNAL'}

    field: StringProperty(options={'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return _target(context)[1] is not None

    def execute(self, context):
        rec = _target(context)[1]
        if self.field not in {f for f, _l in entries(rec)} | set(default_rows(rec)):
            return {'CANCELLED'}
        toggle(rec, self.field)
        _redraw(context)
        return {'FINISHED'}


class ALLSET_OT_inview_copy(bpy.types.Operator):
    """Copy every value of this node"""
    bl_idname = "allset.inview_copy"
    bl_label = "Copy Attributes"
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return _target(context)[1] is not None

    def execute(self, context):
        copy(_target(context)[1])
        return {'FINISHED'}


class ALLSET_OT_inview_paste(bpy.types.Operator):
    """Set the copied values on this node (a node of another type keeps its values)"""
    bl_idname = "allset.inview_paste"
    bl_label = "Paste Attributes"
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return _target(context)[1] is not None

    def execute(self, context):
        rec = _target(context)[1]
        changes = paste_changes(rec)
        if not changes:
            return {'CANCELLED'}                # like Maya: nothing changes, no undo step
        from .in_view import commit
        res = commit(context, rec, changes)
        _redraw(context)
        return res


class ALLSET_OT_inview_row(bpy.types.Operator):
    """Move this In-View Editor row, remove it, or set its attribute back to the node's start value"""
    bl_idname = "allset.inview_row"
    bl_label = "In-View Editor Row"
    bl_options = {'INTERNAL'}

    field: StringProperty(options={'SKIP_SAVE'})
    action: StringProperty(options={'SKIP_SAVE'})      # TOP, UP, DOWN, REMOVE, RESET

    @classmethod
    def poll(cls, context):
        return _target(context)[1] is not None

    def execute(self, context):
        rec = _target(context)[1]
        if self.action in {'TOP', 'UP', 'DOWN'}:
            move(rec, self.field, self.action)
        elif self.action == 'REMOVE':
            current = [f for f in rows(rec) if f != self.field]
            set_rows(rec, current)
        elif self.action == 'RESET':
            if not has_value(rec, self.field) or self.field not in rec.params:
                return {'CANCELLED'}
            value = start_value(rec, self.field)
            if value is None or rec.params[self.field] == value:
                return {'CANCELLED'}
            from .in_view import commit
            res = commit(context, rec, {self.field: value})
            _redraw(context)
            return res
        else:
            return {'CANCELLED'}
        _redraw(context)
        return {'FINISHED'}


def row_menu(context, event):
    """A right click on an In-View Editor row: Maya's row menu. True when it opened (the event is used)."""
    from . import in_view
    rec, lay = in_view.current_layout(context)
    if lay is None:
        return False
    i = in_view.row_at(lay, event.mouse_region_x, event.mouse_region_y)
    if i < 0:
        return False
    field = lay["rows"][i][0]

    def draw(menu, _context):
        for action, text in (('TOP', "Move to Top"), ('UP', "Move Up"), ('DOWN', "Move Down"),
                             ('REMOVE', "Remove Attribute"), ('RESET', "Reset Attribute")):
            op = menu.layout.operator(ALLSET_OT_inview_row.bl_idname, text=text)
            op.field, op.action = field, action
    context.window_manager.popup_menu(draw, title="")
    return True


i18n.mark("Move to Top"), i18n.mark("Move Up"), i18n.mark("Move Down"), i18n.mark("Remove Attribute")
i18n.mark("Reset Attribute"), i18n.mark("Copy Attributes"), i18n.mark("Paste Attributes")

classes = (ALLSET_OT_inview_menu, ALLSET_MT_inview_size, ALLSET_MT_inview_configure, ALLSET_OT_inview_size,
           ALLSET_OT_inview_layout_reset, ALLSET_OT_inview_pin, ALLSET_OT_inview_copy, ALLSET_OT_inview_paste,
           ALLSET_OT_inview_row)
