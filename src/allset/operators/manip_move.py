# SPDX-License-Identifier: GPL-3.0-or-later
"""The Move manipulator's plain drag, run by the kit so that a snap key pressed during the drag snaps (#597).

Maya reads X / C / V / J (grid / curve / point / step snapping) on every update of a manipulator drag, so a user can
start dragging and press V on the way. Blender's ``transform.translate`` reads snapping only when it starts and
takes every key while it runs. ``allset.manip_move`` therefore moves the selection itself while only the mouse moves
(the handle's axis, plane or the view plane through the pivot, applied with ``transform.translate`` EXEC from the
saved state, no undo step). V held (before the press or during the drag) snaps in this drag too, the Maya way: the
pivot goes onto the vertex drawn nearest the mouse, however far it is, kept on the handle's axis or plane. X / J held
the same way round each move the way Blender's grid / increment snap does (whole grid steps along the moved world
axes, the pivot onto the grid for absolute snapping), so no modal transform runs and its axis line is never drawn
(#601); in an axis-aligned orthographic view (grid step from the zoom) or on a rotated handle frame they go to
Blender's transform. Any other key or button hands the drag on to Blender's
interactive ``transform.translate`` from where the selection is: C (or a mix of snap keys) first starts its hold, so
that transform snaps; any other key works as it does in that transform. A release
registers one ``transform.translate`` (one undo step, G repeats it). A press with other snapping on or with Ctrl /
Alt held, or outside object / mesh edit mode, runs Blender's transform at once, as before.
"""

import math

import bpy
from bpy_extras import view3d_utils
from mathutils import Matrix, Vector

from . import group, hold, manip_scale

HOLD_KEYS = {"X": "grid", "C": "curve", "V": "point", "J": "step"}
MOVES = {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE', 'NOTHING'}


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


def snap_points(context):
    """World positions point snapping can land on, as an (n, 3) array: the vertices of the visible meshes, except
    what the drag moves (the selected objects; in Edit Mode the selected vertices of the meshes being edited)."""
    import numpy as np
    depsgraph = context.evaluated_depsgraph_get()
    edit = context.mode == 'EDIT_MESH'
    out = []
    for ob in context.visible_objects:
        if ob.type != 'MESH':
            continue
        if edit and ob.mode == 'EDIT':
            ob.update_from_editmode()
            me = ob.data
            n = len(me.vertices)
            co = np.empty(n * 3)
            me.vertices.foreach_get("co", co)
            sel = np.empty(n, dtype=bool)
            me.vertices.foreach_get("select", sel)
            co = co.reshape(-1, 3)[~sel]
        else:
            if ob.select_get():
                continue
            me = ob.evaluated_get(depsgraph).data
            n = len(me.vertices)
            co = np.empty(n * 3)
            me.vertices.foreach_get("co", co)
            co = co.reshape(-1, 3)
        if len(co):
            mw = np.array(ob.matrix_world)
            out.append(co @ mw[:3, :3].T + mw[:3, 3])
    return np.concatenate(out) if out else np.empty((0, 3))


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


def grid_step(context):
    """The grid step Blender's grid / increment snap uses in this view (the overlay grid scaled by the scene unit), or
    None in an axis-aligned orthographic view, where Blender picks the step from the zoom (its own transform snaps
    there)."""
    rv3d, space = context.region_data, context.space_data
    if rv3d is None or space is None or (not rv3d.is_perspective and rv3d.is_orthographic_side_view):
        return None
    step = space.overlay.grid_scale_unit
    return step if step > 1e-12 else None


def snap_offset(delta, center, axes, step, absolute):
    """``delta`` rounded the way Blender's grid / increment snap rounds a world-axis move: each moved axis in whole
    steps, and with ``absolute`` the pivot ``center`` put on the grid as well."""
    out = Vector()
    for i in range(3):
        if not axes[i]:
            continue
        v = round(delta[i] / step) * step
        if absolute:
            v += round(center[i] / step) * step - center[i]
        out[i] = v
    return out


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

    def _kit_grid(self, context):
        """The grid step when this drag can do the held X / J snapping itself (a world-axis handle or the centre, in
        a view whose grid step does not follow the zoom), else None."""
        if self.mode != 'CENTER':
            if self.orient_type not in ('', 'GLOBAL'):
                return None
            m = Matrix(self.orient_matrix).to_3x3()
            if any(abs(m[r][c] - (r == c)) > 1e-6 for r in range(3) for c in range(3)):
                return None
        return grid_step(context)

    def _blender(self, context, extra=None):
        """Blender's interactive move with this handle's settings (from the current mouse and selection)."""
        kw = self._kwargs()
        kw.update(extra or {})
        try:
            return bpy.ops.transform.translate('INVOKE_DEFAULT', **kw)
        except (RuntimeError, TypeError):
            return {'CANCELLED'}

    def invoke(self, context, event):
        with group.selection_context(context):
            return self._invoke(context, event)

    def _invoke(self, context, event):
        from ..ui import manipulator
        ts = context.scene.tool_settings
        region, rv3d = context.region, context.region_data
        # snapping already on, or a modifier held at the press (Ctrl: snap while dragging, Alt: precision):
        # Blender's own move from the start. Shift at the press is Smart Duplicate / Extrude
        # (manip.ALLSET_OT_manip_duplicate), whose copies this drag moves.
        if (region is None or rv3d is None or not manip_scale.supported(context)
                or (ts.use_snap and not (hold.point_snap_only()
                                         or (hold.increment_snap_only() and self._kit_grid(context))))
                or event.ctrl or event.alt):
            return self._blender(context)
        center, frame, _otype = manipulator.pivot_frame(context, 'TRANSLATE')
        if center is None:
            return self._blender(context)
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
        self._state = manip_scale.save_state(context)
        self._delta = Vector()
        self._points = None
        context.window_manager.modal_handler_add(self)
        self._update(context, event)
        return {'RUNNING_MODAL'}

    def _offset(self, context, x, y):
        """World offset of the drag for the mouse at window (x, y); X / J held round it to the grid."""
        delta = self._mouse_offset(context, x, y)
        step = self._kit_grid(context) if hold.increment_snap_only() else None
        if step is None:
            return delta
        ts = context.scene.tool_settings
        absolute = "grid" in hold.active_holds().get("snap", ()) or ts.use_snap_grid_absolute
        axes = (True, True, True) if self.mode == 'CENTER' else tuple(self.constraint_axis)
        return snap_offset(delta, self._center, axes, step, absolute)

    def _mouse_offset(self, context, x, y):
        """World offset of the drag for the mouse at window (x, y), unsnapped (V: onto the nearest vertex)."""
        region, rv3d = context.region, context.region_data
        rx, ry = region.x, region.y
        p0 = view3d_utils.region_2d_to_location_3d(region, rv3d, (self._press[0] - rx, self._press[1] - ry),
                                                   self._center)
        p1 = view3d_utils.region_2d_to_location_3d(region, rv3d, (x - rx, y - ry), self._center)
        inp = p1 - p0                                   # the mouse offset in the view plane through the pivot
        if hold.point_snap_only():
            # V held: the pivot goes onto the vertex nearest the mouse on screen (along the handle's axis / plane)
            if self._points is None:
                self._points = snap_points(context)
            target = nearest_on_screen(region, rv3d, self._points, (x - rx, y - ry))
            if target is not None:
                inp = target - self._center
                if self.mode == 'AXIS':
                    axis = self._frame.col['XYZ'.index(self.axis)].to_3d().normalized()
                    return axis * inp.dot(axis)
                if self.mode == 'PLANE':
                    normal = self._frame.col['XYZ'.index({'XY': 'Z', 'YZ': 'X', 'XZ': 'Y'}[self.plane])].to_3d()
                    normal.normalize()
                    return inp - normal * inp.dot(normal)
                return inp
        if self.mode == 'AXIS':
            return axis_offset(rv3d, self._center, self._frame.col['XYZ'.index(self.axis)].to_3d(), inp)
        if self.mode == 'PLANE':
            normal = self._frame.col['XYZ'.index({'XY': 'Z', 'YZ': 'X', 'XZ': 'Y'}[self.plane])].to_3d()
            return plane_offset(rv3d, self._center, normal, inp)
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
        if context.mode == 'EDIT_MESH':
            ts = context.scene.tool_settings
            kw.update(mirror=True, use_proportional_edit=ts.use_proportional_edit,
                      proportional_edit_falloff=ts.proportional_edit_falloff,
                      proportional_size=ts.proportional_size,
                      use_proportional_connected=ts.use_proportional_connected,
                      use_proportional_projected=ts.use_proportional_projected)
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

    def _update(self, context, event):
        delta = self._offset(context, event.mouse_x, event.mouse_y)
        if (delta - self._delta).length < 1e-9:
            return
        self._delta = delta
        manip_scale.restore(self._state)
        try:
            self._apply(context, delta)
        except RuntimeError as ex:
            print("allset: move preview failed", ex)
        if context.area is not None:
            d = delta
            context.area.header_text_set(f"D: {d.x:.4f}  {d.y:.4f}  {d.z:.4f}")
            context.area.tag_redraw()

    def _end(self, context):
        if context.area is not None:
            context.area.header_text_set(None)
            context.area.tag_redraw()

    def modal(self, context, event):
        with group.selection_context(context):
            return self._modal(context, event)

    def _modal(self, context, event):
        if event.type in MOVES or event.type.startswith('TIMER'):
            if event.type != 'NOTHING' and not event.type.startswith('TIMER'):
                self._update(context, event)
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            manip_scale.restore(self._state)
            self._end(context)
            if self._delta.length < 1e-12:
                return {'CANCELLED'}
            try:
                self._apply(context, self._delta, final=True)
            except RuntimeError as ex:
                print("allset: move failed", ex)
                return {'CANCELLED'}
            return {'FINISHED'}
        if event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
            manip_scale.restore(self._state)
            self._end(context)
            return {'CANCELLED'}
        if event.value != 'PRESS' or event.is_repeat:
            return {'RUNNING_MODAL'}
        name = HOLD_KEYS.get(event.type)
        if (name is not None and not (event.ctrl or event.alt or event.oskey)
                and ((name == "point" and not context.scene.tool_settings.use_snap)
                     or (name in ("grid", "step") and self._kit_grid(context)
                         and (not context.scene.tool_settings.use_snap or hold.increment_snap_only())))):
            # V: this drag snaps to points itself from now on (Maya: the nearest vertex on screen, however far);
            # X / J: it rounds its moves with Blender's grid / increment snap
            try:
                bpy.ops.allset.hold('INVOKE_DEFAULT', name=name)
            except RuntimeError:
                pass
            self._delta = Vector((1e9, 0.0, 0.0))     # re-apply at this mouse position with the new snapping
            self._update(context, event)
            if (hold.point_snap_only() or hold.increment_snap_only()
                    or not context.scene.tool_settings.use_snap):
                return {'RUNNING_MODAL'}
            # the hold did not start (or mixed snaps): Blender's transform carries on
            self._end(context)
            self._blender(context)
            return {'FINISHED'}
        # any other key or button: Blender's transform carries the drag on from here (snap keys start their hold first)
        self._end(context)
        if name is not None and not (event.ctrl or event.alt or event.oskey):
            try:
                bpy.ops.allset.hold('INVOKE_DEFAULT', name=name)
            except RuntimeError:
                pass
            self._blender(context)
            return {'FINISHED'}
        self._blender(context)
        return {'FINISHED', 'PASS_THROUGH'}


classes = (ALLSET_OT_manip_move,)
