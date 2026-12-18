# SPDX-License-Identifier: GPL-3.0-or-later
"""The Move manipulator's drag, run by the kit so that snapping works the Maya way during the drag (#597, #601).

Maya reads X / C / V / J (grid / curve / point / step snapping) on every update of a manipulator drag, so a user can
start dragging and press V on the way, and it draws nothing but the manipulator. Blender's ``transform.translate``
reads snapping only when it starts, takes every key while it runs and draws a long line along a constrained axis.
``allset.manip_move`` therefore moves the selection itself (the handle's axis, plane or the view plane through the
pivot, applied with ``transform.translate`` EXEC from the saved state, no undo step), snapping included:

- V: the pivot goes onto the vertex drawn nearest the mouse, however far it is (Maya point snapping has no radius),
  kept on the handle's axis or plane;
- C: the pivot goes onto the edge or curve drawn near the mouse; on an axis handle where that edge's line passes the
  axis, on a plane handle where it crosses the plane, as Blender's edge snap places it;
- X / J: each move is rounded the way Blender's grid / increment snap rounds it (the grid step of the view, also in
  an axis-aligned orthographic view where it follows the zoom; along the handle's own axes on a rotated frame).

The same snapping comes from the Status Line snap buttons (the scene snapping), and Ctrl inverts it while held, as
in Blender's move; Shift slows the drag to a tenth (Blender's precision). A press with a snap kind or option only
Blender's move has (faces, midpoints, aligned rotation, ...) runs Blender's transform at once, and any key other than
these hands the drag on to Blender's interactive ``transform.translate`` from where the selection is. A release
registers one ``transform.translate`` (one undo step, G repeats it). It runs in object mode and in the edit modes
of meshes, curves, surfaces and lattices; elsewhere Blender's transform runs, as before.
"""

import math

import bpy
from bpy_extras import view3d_utils
from mathutils import Matrix, Vector

from . import group, manip_scale

HOLD_KEYS = {"X": "grid", "C": "curve", "V": "point", "J": "step"}
MODIFIERS = ("ctrl", "shift", "alt", "oskey")
MOVES = {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE', 'NOTHING'}
CTRL_KEYS = {'LEFT_CTRL', 'RIGHT_CTRL'}
SHIFT_KEYS = {'LEFT_SHIFT', 'RIGHT_SHIFT'}
ALT_KEYS = {'LEFT_ALT', 'RIGHT_ALT'}
# Blender snap elements the drag does itself -> its snap kinds (the hold names)
SNAP_KINDS = {'VERTEX': "point", 'EDGE': "curve", 'GRID': "grid", 'INCREMENT': "step"}
EDGE_SNAP_PX = 30.0         # C: an edge this close to the mouse on screen (Blender's snap distance)
CONSTRAIN_EPSILON = 0.0001  # an edge this close to parallel with the axis / plane: straight projection instead
PRECISION = 0.1             # Shift: the drag (and the grid step) at a tenth
# the length units of Blender's unit systems from the smallest (metres), the grid levels of an orthographic view
UNIT_LENGTHS = {
    'METRIC': (1e-6, 1e-3, 1e-2, 1e-1, 1.0, 10.0, 100.0, 1000.0),
    'IMPERIAL': (0.0000254, 0.0254, 0.3048, 0.9144, 20.1168, 201.168, 1609.344),
}


def hold_items(context):
    """[(event type, {modifier: wanted}, hold name)] of the 3D View snap holds: X / C / V / J, or the keys the
    Hotkey Editor gave them."""
    out = []
    kc = context.window_manager.keyconfigs.user
    km = kc.keymaps.get("3D View") if kc is not None else None
    for it in km.keymap_items if km is not None else ():
        name = getattr(it.properties, "name", "") if it.idname == "allset.hold" else ""
        if it.active and name in HOLD_KEYS.values() and it.value == 'PRESS':
            out.append((it.type, {m: getattr(it, m) for m in MODIFIERS}, name))
    if not out:
        out = [(key, {m: -1 if m == "shift" else 0 for m in MODIFIERS}, name) for key, name in HOLD_KEYS.items()]
    return out


def hold_for(items, event, release=False):
    """The snap hold that ``event`` presses (or, ``release``, lets go of), or None."""
    for key, mods, name in items:
        if key != event.type:
            continue
        if release or all(want == -1 or bool(want) == bool(getattr(event, m)) for m, want in mods.items()):
            return name
    return None


def view_vector(rv3d, point):
    """Direction of the view ray through ``point`` (towards it)."""
    if rv3d.is_perspective:
        return (point - rv3d.view_matrix.inverted().translation).normalized()
    return (rv3d.view_rotation @ Vector((0.0, 0.0, -1.0))).normalized()


def axis_center(rv3d, center):
    """The point the axis line is taken through: ``center``, moved back along the view when it lies closer than
    one unit in front of the viewer (as Blender's constrained move does)."""
    view_z = (rv3d.view_rotation @ Vector((0.0, 0.0, 1.0))).normalized()
    d = center - rv3d.view_matrix.inverted().translation
    depth = abs(d.dot(view_z))
    if depth < 1.0:
        return center - view_z * (1.0 - depth)
    return center.copy()


def axis_offset(rv3d, center, axis, inp):
    """The offset along ``axis`` for the view-plane offset ``inp`` at ``center``, the way Blender's constrained
    move maps it: the part of ``inp`` across the axis is dropped in the plane of the view ray and the axis, and the
    view ray through the rest meets the axis line (taken through ``axis_center``)."""
    if inp.length < 1e-12:
        return Vector()
    axis = axis.normalized()
    view_z = rv3d.view_rotation @ Vector((0.0, 0.0, 1.0))
    angle = axis.angle(view_z, 0.0)
    if angle > math.pi / 2:
        angle = math.pi - angle
    if angle < math.radians(5.0):         # the axis points at the viewer: the vertical drag moves along it
        view_y = rv3d.view_rotation @ Vector((0.0, 1.0, 0.0))
        factor = view_y.dot(inp) * 2.0
        return axis * -(factor * abs(factor))
    center = axis_center(rv3d, center)
    plane = view_vector(rv3d, center).cross(axis)
    if plane.length < 1e-12:
        return axis * inp.dot(axis)
    plane.normalize()
    v = center + (inp - plane * inp.dot(plane))
    norm = view_vector(rv3d, v)
    if 1.0 - abs(axis.dot(norm)) < 0.0002:
        return axis * inp.dot(axis)
    # closest points of the axis line (center, axis) and the ray (v, norm)
    w = center - v
    b = axis.dot(norm)
    t = (b * norm.dot(w) - axis.dot(w)) / (1.0 - b * b)
    return axis * t


def plane_offset(rv3d, center, normal, inp):
    """The offset in the plane through ``center`` for the view-plane offset ``inp``: where the view ray through
    ``center + inp`` meets the plane."""
    normal = normal.normalized()
    out = inp - normal * inp.dot(normal)
    norm = view_vector(rv3d, center + inp)
    vec = out - inp
    factor = vec.dot(norm)
    if abs(factor) < 1e-12:
        return out
    return inp + norm * (vec.dot(vec) / factor)


def snap_kinds(ts, ctrl=False):
    """The snapping a Move drag does now, a set of "point" / "curve" / "grid" / "step": the scene snapping (held
    X / C / V / J, the Status Line snap buttons), inverted while Ctrl is held as in Blender's move (with snapping
    off for moves, Ctrl gives step snapping). None when a snap kind or option that only Blender's move has is on."""
    if not ts.use_snap_translate:
        return {"step"} if ctrl else set()
    if bool(ts.use_snap) == bool(ctrl):
        return set()
    elements = set(ts.snap_elements)
    if not elements <= set(SNAP_KINDS) or ts.use_snap_align_rotation:
        return None
    return {SNAP_KINDS[e] for e in elements}


def snap_geometry(context, edges=False):
    """What snapping can land on, in world space: the vertices of the visible meshes as an (n, 3) array, or with
    ``edges`` the two ends of each edge of the visible meshes and curves ((m, 3) arrays a, b). What the drag moves is
    left out: the selected objects; in Edit Mode the selected vertices (and their edges) of the meshes being
    edited and the selected points of the curves and lattices being edited (their other points are snap targets)."""
    import numpy as np
    depsgraph = context.evaluated_depsgraph_get()
    edit = context.mode == 'EDIT_MESH'
    pts, ea, eb = [], [], []
    for ob in context.visible_objects:
        if not edges and ob.mode == 'EDIT' and context.mode in manip_scale.POINT_MODES:
            # the curve / lattice being edited: its points the drag doesn't move
            own = own_points(ob)
            if len(own):
                pts.append(own)
            continue
        if ob.type != 'MESH' and not (edges and ob.type == 'CURVE'):
            continue
        if edit and ob.mode == 'EDIT':
            ob.update_from_editmode()
            me = ob.data
            n = len(me.vertices)
            co = np.empty(n * 3)
            me.vertices.foreach_get("co", co)
            co = co.reshape(-1, 3)
            sel = np.empty(n, dtype=bool)
            me.vertices.foreach_get("select", sel)
            e = np.empty(len(me.edges) * 2, dtype=np.int64)
            me.edges.foreach_get("vertices", e)
            e = e.reshape(-1, 2)
            e = e[~(sel[e[:, 0]] | sel[e[:, 1]])]
            co_pts = co[~sel]
        else:
            if ob.select_get():
                continue
            ev = ob.evaluated_get(depsgraph)
            try:
                me = ev.to_mesh()
            except RuntimeError:
                continue
            try:
                n = len(me.vertices)
                co = np.empty(n * 3)
                me.vertices.foreach_get("co", co)
                co = co.reshape(-1, 3)
                e = np.empty(len(me.edges) * 2, dtype=np.int64)
                me.edges.foreach_get("vertices", e)
                e = e.reshape(-1, 2)
            finally:
                ev.to_mesh_clear()
            co_pts = co
        mw = np.array(ob.matrix_world)
        if edges:
            if len(e):
                w = co @ mw[:3, :3].T + mw[:3, 3]
                ea.append(w[e[:, 0]])
                eb.append(w[e[:, 1]])
        elif len(co_pts):
            pts.append(co_pts @ mw[:3, :3].T + mw[:3, 3])
    cat = (lambda parts: np.concatenate(parts) if parts else np.empty((0, 3)))
    return (cat(ea), cat(eb)) if edges else cat(pts)


def own_points(ob):
    """World positions of the unselected, shown points of a curve / surface / lattice in edit mode ((n, 3) array)."""
    import numpy as np
    out = []
    if ob.type == 'LATTICE':
        out = [p.co_deform for p in ob.data.points if not p.select and not getattr(p, "hide", False)]
    elif ob.type in ('CURVE', 'SURFACE'):
        for spline in ob.data.splines:
            if spline.type == 'BEZIER':
                out += [bp.co for bp in spline.bezier_points if not bp.hide and not bp.select_control_point]
            else:
                out += [p.co.xyz for p in spline.points if not p.hide and not p.select]
    if not out:
        return np.empty((0, 3))
    mw = np.array(ob.matrix_world)
    return np.array([tuple(v) for v in out], dtype=float) @ mw[:3, :3].T + mw[:3, 3]


def nearest_edge(region, rv3d, a, b, mouse, radius):
    """(point, direction) of the edge a[i]-b[i] drawn nearest the region position ``mouse``, if it is within
    ``radius`` px: the point on that edge under the nearest screen point; else None."""
    import numpy as np
    from .curve_snap import segment_world_param
    from .preselect import project, segment_distance
    if not len(a):
        return None
    persp = np.array(rv3d.perspective_matrix)
    xa, fa = project(a, persp, region.width, region.height)
    xb, fb = project(b, persp, region.width, region.height)
    dist, t = segment_distance(mouse, xa, xb)
    dist = np.where(fa & fb, dist, np.inf)
    i = int(np.argmin(dist))
    if not dist[i] <= radius:
        return None
    wa = float(np.append(a[i], 1.0) @ persp[3])
    wb = float(np.append(b[i], 1.0) @ persp[3])
    s = float(segment_world_param(t[i], wa, wb))
    pa, pb = Vector(a[i]), Vector(b[i])
    return pa + (pb - pa) * s, (pb - pa).normalized()


def axis_meets_line(center, axis, point, direction):
    """Offset from ``center`` along ``axis`` to where the axis line passes closest to the line through ``point``
    along ``direction`` (None when they are parallel)."""
    axis, direction = axis.normalized(), direction.normalized()
    b = axis.dot(direction)
    if abs(b) > 1.0 - CONSTRAIN_EPSILON:
        return None
    w = center - point
    s = (b * direction.dot(w) - axis.dot(w)) / (1.0 - b * b)
    return axis * s


def line_meets_plane(center, normal, point, direction):
    """Offset from ``center`` to where the line through ``point`` along ``direction`` crosses the plane through
    ``center`` (None when the line runs along the plane)."""
    normal, direction = normal.normalized(), direction.normalized()
    d = direction.dot(normal)
    if abs(d) < CONSTRAIN_EPSILON:
        return None
    return point + direction * ((center - point).dot(normal) / d) - center


GRID_STEPS = 8      # how many grid levels Blender offers in an axis-aligned orthographic view


def view_grid_step(scene, space, region, rv3d):
    """The grid step Blender's grid / increment snap uses in an axis-aligned orthographic view: the smallest grid
    level (each length unit of the scene's unit system, or the grid subdivisions) wider than 12 pixels."""
    unit = scene.unit_settings
    grid = space.overlay.grid_scale
    scalars = UNIT_LENGTHS.get(unit.system)
    if scalars:
        scale = unit.scale_length or 1.0
        steps = [s * grid / scale for s in scalars]
    else:
        sub = max(1, space.overlay.grid_subdivisions)
        base = grid / sub ** 3
        steps = [base * sub ** i for i in range(GRID_STEPS)]
    wm = rv3d.window_matrix[0][0]
    if region.width <= 0 or abs(wm) < 1e-12:
        return steps[-1]
    dist = 12.0 / (region.width * wm)
    return next((st for st in steps if st > dist), steps[-1])


def grid_step(context):
    """The grid step Blender's grid / increment snap uses in this view (the overlay grid scaled by the scene unit;
    in an axis-aligned orthographic view the level that follows the zoom), or None."""
    rv3d, space, region = context.region_data, context.space_data, context.region
    if rv3d is None or space is None or region is None:
        return None
    if not rv3d.is_perspective and rv3d.is_orthographic_side_view:
        step = view_grid_step(context.scene, space, region, rv3d)
    else:
        step = space.overlay.grid_scale_unit
    return step if step > 1e-12 else None


def round_in(vec, frame, step):
    """``vec`` with its coordinates along the columns of ``frame`` rounded to whole ``step``."""
    try:
        inv = frame.inverted()
    except ValueError:
        inv, frame = Matrix.Identity(3), Matrix.Identity(3)
    local = inv @ vec
    return frame @ Vector([round(v / step) * step for v in local])


def step_offset(delta, center, frame, step, absolute, constrain=None):
    """``delta`` rounded the way Blender's increment snap (J) rounds a move: in whole steps along the axes of
    ``frame``; ``absolute`` puts the pivot ``center`` on that grid as well, and ``constrain`` (vector -> vector) then
    keeps the sum on the handle's axis or plane."""
    out = round_in(delta, frame, step)
    if absolute:
        out = out + round_in(center, frame, step) - center
        if constrain is not None:
            out = constrain(out)
    return out


def grid_offset(delta, center, step, project=None):
    """The offset that puts the pivot ``center`` on the world grid point nearest ``center + delta`` (Blender's grid
    snap, X), kept on the handle's axis or plane by ``project`` (vector -> vector)."""
    target = round_in(center + delta, Matrix.Identity(3), step)
    out = target - center
    return project(out) if project is not None else out


def nearest_on_screen(region, rv3d, points, mouse):
    """The point of ``points`` drawn nearest the region position ``mouse``, however far (Maya point snapping has no
    radius), or None. Points behind the viewer are left out."""
    import numpy as np
    if not len(points):
        return None
    pm = np.array(rv3d.perspective_matrix)
    clip = points @ pm[:3, :3].T + pm[:3, 3]
    w = points @ pm[3, :3] + pm[3, 3]
    front = w > 1e-6
    if not front.any():
        return None
    xy = clip[front, :2] / w[front, None]
    px = (xy + 1.0) * 0.5 * np.array((region.width, region.height))
    i = int(np.argmin(((px - np.array(mouse)) ** 2).sum(axis=1)))
    return Vector(points[front][i])


def frame_value(delta, frame):
    """``transform.translate``'s value for the world offset ``delta``: it reads the value in ``frame``."""
    try:
        return frame.inverted() @ delta
    except ValueError:
        return delta


class ALLSET_OT_manip_move(bpy.types.Operator):
    """Drag the Move manipulator: X / C / V / J pressed during the drag snap it, like Maya"""
    bl_idname = "allset.manip_move"
    bl_label = "Move Manipulator Drag"
    bl_options = {'INTERNAL'}

    mode: bpy.props.EnumProperty(items=(('AXIS', "Axis", ""), ('PLANE', "Plane", ""), ('CENTER', "Centre", "")),
                                 default='CENTER', options={'SKIP_SAVE'})
    axis: bpy.props.EnumProperty(items=[(a, a, "") for a in 'XYZ'], default='X', options={'SKIP_SAVE'})
    plane: bpy.props.EnumProperty(items=[(p, p, "") for p in ('XY', 'YZ', 'XZ')], default='XY',
                                  options={'SKIP_SAVE'})
    # the handle's own transform.translate settings (ui/manipulator.py _bind_ops), used as they are by the transform
    constraint_axis: bpy.props.BoolVectorProperty(size=3, options={'SKIP_SAVE'})
    orient_type: bpy.props.StringProperty(default="", options={'SKIP_SAVE'})
    orient_matrix_type: bpy.props.StringProperty(default="", options={'SKIP_SAVE'})
    orient_matrix: bpy.props.FloatVectorProperty(size=(3, 3), subtype='MATRIX', options={'SKIP_SAVE'})
    release_confirm: bpy.props.BoolProperty(default=True, options={'SKIP_SAVE'})
    # a Ctrl held at the press does not invert snapping (Ctrl+drag on an axis: the plane of the other two axes,
    # operators/manip.py); pressing Ctrl again during the drag does
    ctrl_kept: bpy.props.BoolProperty(default=False, options={'SKIP_SAVE'})
    # the button whose release ends the drag (MIDDLEMOUSE: the middle drag along the active handle)
    button: bpy.props.EnumProperty(items=(('LEFTMOUSE', "Left", ""), ('MIDDLEMOUSE', "Middle", "")),
                                   default='LEFTMOUSE', options={'SKIP_SAVE'})
    # Ctrl+Shift (Maya's edge transform constraint): the selection moves as in a plain drag, then every vertex is
    # put on one of its own edges, all by the same fraction of their edges (operators/edge_constraint.py)
    edge: bpy.props.BoolProperty(default=False, options={'SKIP_SAVE'})
    # Maya's surface transform constraint: the selection moves as in a plain drag, then every vertex is put on the
    # nearest point of the surface as it was before the drag (operators/surface_constraint.py)
    surface: bpy.props.BoolProperty(default=False, options={'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return context.area is not None and context.area.type == 'VIEW_3D'

    def _kwargs(self):
        kw = {"release_confirm": self.release_confirm}
        if self.mode != 'CENTER':
            kw["constraint_axis"] = tuple(self.constraint_axis)
            if self.orient_type:
                kw["orient_type"] = self.orient_type
                kw["orient_matrix"] = Matrix(self.orient_matrix)
                kw["orient_matrix_type"] = self.orient_matrix_type or 'GLOBAL'
        return kw

    def _blender(self, context, extra=None, ctrl_kept=False):
        """Blender's interactive move with this handle's settings (from the current mouse and selection)."""
        kw = self._kwargs()
        kw.update(extra or {})

        def start():
            return bpy.ops.transform.translate('INVOKE_DEFAULT', **kw)
        try:
            if ctrl_kept:
                from .manip import without_ctrl_snap
                return without_ctrl_snap(context, start)
            return start()
        except (RuntimeError, TypeError):
            return {'CANCELLED'}

    def invoke(self, context, event):
        with group.selection_context(context):
            return self._invoke(context, event)

    def _invoke(self, context, event):
        from ..ui import manipulator
        ts = context.scene.tool_settings
        region, rv3d = context.region, context.region_data
        # Ctrl held at the press inverts the snapping, as in Blender's move (Shift at the press is Smart Duplicate /
        # Extrude, manip.ALLSET_OT_manip_duplicate, whose copies this drag moves)
        self._ctrl = bool(event.ctrl and not self.ctrl_kept)
        if (region is None or rv3d is None or not manip_scale.supported(context)
                or snap_kinds(ts, self._ctrl) is None):
            # a snap kind or option only Blender's move has: Blender's move from the start (the edge slide: the
            # caller's own slide)
            if self.edge or self.surface:
                return {'CANCELLED'}
            return self._blender(context, ctrl_kept=event.ctrl and self.ctrl_kept)
        center, frame, _otype = manipulator.pivot_frame(context, 'TRANSLATE')
        if center is None:
            if self.edge or self.surface:
                return {'CANCELLED'}
            return self._blender(context, ctrl_kept=event.ctrl and self.ctrl_kept)
        self._edge = self._surface = None
        if self.edge or self.surface:
            if context.mode != 'EDIT_MESH':
                return {'CANCELLED'}
            from . import edge_constraint, surface_constraint
            # the mesh as it is before the drag
            if self.edge:
                self._edge = edge_constraint.prepare(context)
            else:
                self._surface = surface_constraint.prepare(context)
        self._center = center.copy()
        self._frame = (frame.copy() if self.mode != 'CENTER' else Matrix.Identity(3)).to_3x3()
        # the frame transform.translate reads its value in: GLOBAL = the handle's orient_matrix (identity, or the
        # custom component frame), any other built-in orientation = its own axes (the frame the handles show)
        if self.mode == 'CENTER':
            self._value_frame = Matrix.Identity(3)
        elif self.orient_type in ('', 'GLOBAL'):
            self._value_frame = Matrix(self.orient_matrix).to_3x3()
        else:
            self._value_frame = self._frame
        # the offset counts from the mouse where the drag starts (past the drag threshold), as in Blender's move
        self._press = (event.mouse_x, event.mouse_y)
        # Shift during the drag (Blender's precision): the mouse moves count a tenth from where Shift went down
        self._precise = False
        self._anchor = self._base = self._press
        self._state = manip_scale.save_state(context)
        self._delta = Vector()
        self._points = self._edges = None
        self._holds = hold_items(context)
        context.window_manager.modal_handler_add(self)
        self._update(context, event)
        return {'RUNNING_MODAL'}

    # --- the drag's geometry ---------------------------------------------------------------------------------

    def _axis(self):
        return self._frame.col['XYZ'.index(self.axis)].to_3d().normalized()

    def _normal(self):
        return self._frame.col['XYZ'.index({'XY': 'Z', 'YZ': 'X', 'XZ': 'Y'}[self.plane])].to_3d().normalized()

    def _project(self, off):
        """``off`` straight onto the handle's axis or plane (the centre keeps it whole)."""
        if self.mode == 'AXIS':
            axis = self._axis()
            return axis * off.dot(axis)
        if self.mode == 'PLANE':
            normal = self._normal()
            return off - normal * off.dot(normal)
        return off

    def _constrain(self, context, off):
        """``off`` onto the handle's axis or plane through the view, as Blender's constrained move maps a vector."""
        rv3d = context.region_data
        if self.mode == 'AXIS':
            return axis_offset(rv3d, self._center, self._axis(), off)
        if self.mode == 'PLANE':
            normal = self._normal()
            if abs(normal.dot(view_vector(rv3d, self._center))) < 0.001:     # the plane seen edge-on
                return self._project(off)
            return plane_offset(rv3d, self._center, normal, off)
        return off

    def _virtual(self, x, y):
        """The mouse position the move follows: the real one, slowed to a tenth while Shift is held."""
        f = PRECISION if self._precise else 1.0
        return (self._base[0] + (x - self._anchor[0]) * f, self._base[1] + (y - self._anchor[1]) * f)

    def _offset(self, context, x, y):
        """World offset of the drag for the mouse at window (x, y), snapped as the held keys / Status Line say."""
        region, rv3d = context.region, context.region_data
        kinds = snap_kinds(context.scene.tool_settings, self._ctrl) or set()
        mouse = (x - region.x, y - region.y)
        if "point" in kinds:
            # V: the pivot goes onto the vertex nearest the mouse on screen (along the handle's axis / plane)
            if self._points is None:
                self._points = snap_geometry(context)
            target = nearest_on_screen(region, rv3d, self._points, mouse)
            if target is not None:
                return self._project(target - self._center)
        if "curve" in kinds:
            # C: the pivot goes onto the edge / curve drawn near the mouse
            if self._edges is None:
                self._edges = snap_geometry(context, edges=True)
            hit = nearest_edge(region, rv3d, *self._edges, mouse, EDGE_SNAP_PX)
            if hit is not None:
                point, direction = hit
                if self.mode == 'AXIS':
                    off = axis_meets_line(self._center, self._axis(), point, direction)
                elif self.mode == 'PLANE':
                    off = line_meets_plane(self._center, self._normal(), point, direction)
                else:
                    off = point - self._center
                return off if off is not None else self._project(point - self._center)
        delta = self._mouse_offset(context, *self._virtual(x, y))
        if not kinds & {"grid", "step"}:
            return delta
        step = grid_step(context)
        if step is None:
            return delta
        if self._precise:
            step *= PRECISION
        if "grid" in kinds:
            # X: the pivot onto the world grid point nearest the mouse (on the handle's axis / plane)
            return grid_offset(self._mouse_offset(context, x, y, from_pivot=True), self._center, step,
                               self._project)
        # J: whole steps along the handle's axes (world axes for the centre)
        frame = self._value_frame if self.mode != 'CENTER' else Matrix.Identity(3)
        return step_offset(delta, self._center, frame, step, context.scene.tool_settings.use_snap_grid_absolute,
                           lambda v: self._constrain(context, v))

    def _mouse_offset(self, context, x, y, from_pivot=False):
        """World offset of the drag for the mouse at window (x, y), unsnapped; ``from_pivot``: the offset that puts
        the pivot under the mouse (on the handle's axis / plane) instead of following the mouse from the press."""
        region, rv3d = context.region, context.region_data
        rx, ry = region.x, region.y
        if from_pivot:
            p0 = self._center
        else:
            p0 = view3d_utils.region_2d_to_location_3d(region, rv3d, (self._press[0] - rx, self._press[1] - ry),
                                                       self._center)
        p1 = view3d_utils.region_2d_to_location_3d(region, rv3d, (x - rx, y - ry), self._center)
        inp = p1 - p0                                   # the mouse offset in the view plane through the pivot
        if self.mode == 'AXIS':
            return axis_offset(rv3d, self._center, self._axis(), inp)
        if self.mode == 'PLANE':
            return plane_offset(rv3d, self._center, self._normal(), inp)
        return inp

    def _apply(self, context, delta, final=False):
        kw = {"value": frame_value(delta, self._value_frame), "snap": False}
        if self.mode != 'CENTER':
            kw["constraint_axis"] = tuple(self.constraint_axis)
            if self.orient_type:
                kw.update(orient_type=self.orient_type, orient_matrix=Matrix(self.orient_matrix),
                          orient_matrix_type=self.orient_matrix_type or 'GLOBAL')
        else:
            kw["orient_type"] = 'GLOBAL'
        kw.update(manip_scale.edit_kwargs(context))
        if final:
            res = bpy.ops.transform.translate('EXEC_DEFAULT', True, **kw)
            ops = context.window_manager.operators
            if 'FINISHED' in res and len(ops) and ops[-1].bl_idname == "TRANSFORM_OT_translate":
                # an EXEC move registers all three axes whatever it was given: write the handle's constraint back,
                # which the active handle (manip.remember_last_op) and G repeat read
                ops[-1].properties.constraint_axis = kw.get("constraint_axis", (False, False, False))
            return res
        with manip_scale._Quiet(context.scene.tool_settings):
            return bpy.ops.transform.translate('EXEC_DEFAULT', **kw)

    def _update(self, context, event, force=False):
        delta = self._offset(context, event.mouse_x, event.mouse_y)
        if not force and (delta - self._delta).length < 1e-9:
            return
        self._delta = delta
        manip_scale.restore(self._state)
        try:
            self._apply(context, delta)
            self._constrain()
        except RuntimeError as ex:
            print("allset: move preview failed", ex)
        if context.area is not None:
            d = delta
            context.area.header_text_set(f"D: {d.x:.4f}  {d.y:.4f}  {d.z:.4f}")
            context.area.tag_redraw()

    def _constrain(self):
        """The transform constraint after the plain move: every vertex onto its edge / the surface as it was."""
        if self._edge:
            from . import edge_constraint
            edge_constraint.apply(self._edge, shared=True)
        elif self._surface:
            from . import surface_constraint
            surface_constraint.apply(self._surface)

    def _end(self, context):
        if context.area is not None:
            context.area.header_text_set(None)
            context.area.tag_redraw()

    def modal(self, context, event):
        with group.selection_context(context):
            return self._modal(context, event)

    def _hand_over(self, context):
        """Blender's transform carries the drag on from here."""
        self._end(context)
        self._carry_on(context)
        return {'FINISHED'}

    def _carry_on(self, context):
        """Blender's move from the current mouse (the edge constraint: Blender's slide from where the drag began)."""
        if not (self._edge or self._surface):
            return self._blender(context)
        manip_scale.restore(self._state)
        from . import xform_constraint
        try:
            return xform_constraint.slide(context, 'EDGE' if self._edge else 'SURFACE')
        except RuntimeError:
            return {'CANCELLED'}

    def _modal(self, context, event):
        if event.type in MOVES or event.type.startswith('TIMER'):
            if event.type == 'MOUSEMOVE':
                # in-between moves (queued while a preview ran) are skipped: one preview for the newest mouse
                # position, so a slow preview in a heavy scene does not pile up behind the mouse (#741)
                self._update(context, event)
            return {'RUNNING_MODAL'}
        if event.type == self.button and event.value == 'RELEASE':
            self._update(context, event)        # the mouse where the button is let go
            manip_scale.restore(self._state)
            self._end(context)
            if self._delta.length < 1e-12:
                return {'CANCELLED'}
            try:
                if self._edge or self._surface:
                    # the edge slide / surface changes the points after the move: one undo step for both
                    self._apply(context, self._delta)
                    self._constrain()
                    bpy.ops.ed.undo_push(message="Move")
                else:
                    self._apply(context, self._delta, final=True)
            except RuntimeError as ex:
                print("allset: move failed", ex)
                return {'CANCELLED'}
            return {'FINISHED'}
        if event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
            manip_scale.restore(self._state)
            self._end(context)
            return {'CANCELLED'}
        ts = context.scene.tool_settings
        if event.type in CTRL_KEYS and event.value in {'PRESS', 'RELEASE'}:
            # Ctrl inverts the snapping while it is held, as in Blender's move
            self._ctrl = event.value == 'PRESS'
            if snap_kinds(ts, self._ctrl) is None:
                return self._hand_over(context)
            self._update(context, event, force=True)
            return {'RUNNING_MODAL'}
        if event.type in SHIFT_KEYS and event.value in {'PRESS', 'RELEASE'}:
            precise = event.value == 'PRESS'
            if precise != self._precise:
                self._base = self._virtual(event.mouse_x, event.mouse_y)
                self._anchor = (event.mouse_x, event.mouse_y)
                self._precise = precise
            return {'RUNNING_MODAL'}
        if event.type in ALT_KEYS:
            return {'RUNNING_MODAL'}            # Alt does nothing to a Maya manipulator drag
        if event.value == 'RELEASE':
            name = hold_for(self._holds, event, release=True)
            if name is not None:
                # a snap key held since before the press let go of during the drag: the drag stops snapping that
                # way at once; its hold (waiting below this drag) gets the release too and ends
                from . import hold
                hold.end(ts, name)
                self._update(context, event, force=True)
                return {'PASS_THROUGH'}
            return {'RUNNING_MODAL'}
        if event.value != 'PRESS' or event.is_repeat:
            return {'RUNNING_MODAL'}
        name = hold_for(self._holds, event)
        if name is not None:
            # X / C / V / J: this drag snaps that way from now on, until the key is released
            try:
                bpy.ops.allset.hold('INVOKE_DEFAULT', name=name)
            except RuntimeError:
                pass
            if snap_kinds(ts, self._ctrl) is None:
                return self._hand_over(context)
            self._update(context, event, force=True)
            return {'RUNNING_MODAL'}
        # any other key or button: Blender's transform carries the drag on from here
        self._end(context)
        self._carry_on(context)
        return {'FINISHED', 'PASS_THROUGH'}


classes = (ALLSET_OT_manip_move,)
