# SPDX-License-Identifier: GPL-3.0-or-later
"""The Rotate manipulator's ring drag, run by the kit so that nothing but the manipulator is drawn, like the Move
drag (#601, #623).

Blender's ``transform.rotate`` draws a long line through the pivot along the rotation axis (and a dashed line to the
cursor) for as long as a constrained rotation runs, and takes every key while it runs. Maya draws only the
manipulator. ``allset.manip_rotate`` turns the selection itself about the ring's axis: the angle the mouse sweeps
around the pivot on screen, counted the way Blender's rotate counts it (the turn follows the mouse, a tenth while
Shift is held), applied with ``transform.rotate`` EXEC from the saved state (no undo step until the release).

- J (step snap, or the Status Line step snap / Ctrl inverting it, as in Blender's rotate) rounds the angle to the
  rotate step; pressed or released during the drag it takes effect at once;
- a press with another snap kind on (points, edges, grid, ...) runs Blender's rotate from the start, and any other key
  or button during the drag hands the drag on to Blender's interactive rotate from where the selection is;
- the release registers one ``transform.rotate`` (one undo step, the active handle and G repeat read it).
It runs in object mode and in the edit modes of meshes, curves, surfaces and lattices; elsewhere Blender's rotate
runs, as before.
"""

import math

import bpy
from bpy_extras import view3d_utils
from mathutils import Matrix, Vector

from . import group, manip_move, manip_scale

PRECISION = 0.1             # Shift: a tenth of the mouse turn (Blender's precision)


def sweep(prev, cur, center):
    """Angle the mouse turned around ``center`` from ``prev`` to ``cur`` (screen points), with Blender's rotate sign
    (counter-clockwise on screen is negative); None when either point is on the centre."""
    a = Vector((prev[0] - center[0], prev[1] - center[1]))
    b = Vector((cur[0] - center[0], cur[1] - center[1]))
    if a.length < 1e-6 or b.length < 1e-6:
        return None
    a.normalize()
    b.normalize()
    d = math.acos(max(-1.0, min(1.0, a.dot(b))))
    return -d if a.x * b.y - a.y * b.x > 0.0 else d


def facing(rv3d, center, axis):
    """True when ``axis`` points towards the viewer at ``center`` (Blender's rotate then turns the other way)."""
    view = rv3d.view_matrix.inverted()
    if rv3d.is_perspective:
        vec = view.translation - center
    else:
        vec = view.col[2].to_3d()
    return axis.dot(vec) > 0.0


def snap_kinds(ts, ctrl=False):
    """The snapping a Rotate drag does now (``manip_move.snap_kinds`` for rotations): {"step"} or an empty set; None or
    other kinds when a snap only Blender's rotate does is on."""
    if not ts.use_snap_rotate:
        return {"step"} if ctrl else set()
    if bool(ts.use_snap) == bool(ctrl):
        return set()
    elements = set(ts.snap_elements)
    if not elements <= set(manip_move.SNAP_KINDS) or ts.use_snap_align_rotation:
        return None
    return {manip_move.SNAP_KINDS[e] for e in elements}


def step_angle(angle, step):
    """``angle`` rounded to whole ``step``s (Blender's increment snap of a rotation)."""
    if step <= 0.0:
        return angle
    return round(angle / step) * step


class ALLSET_OT_manip_rotate(bpy.types.Operator):
    """Drag a Rotate manipulator ring: only the manipulator is drawn and J during the drag steps the angle, like
    Maya"""
    bl_idname = "allset.manip_rotate"
    bl_label = "Rotate Manipulator Drag"
    bl_options = {'INTERNAL'}

    orient_axis: bpy.props.EnumProperty(items=[(a, a, "") for a in 'XYZ'], default='Z', options={'SKIP_SAVE'})
    # the ring's own transform.rotate settings (ui/manipulator.py _bind_ops), used as they are by the transform
    constraint_axis: bpy.props.BoolVectorProperty(size=3, options={'SKIP_SAVE'})
    orient_type: bpy.props.StringProperty(default="", options={'SKIP_SAVE'})
    orient_matrix_type: bpy.props.StringProperty(default="", options={'SKIP_SAVE'})
    orient_matrix: bpy.props.FloatVectorProperty(size=(3, 3), subtype='MATRIX', options={'SKIP_SAVE'})
    release_confirm: bpy.props.BoolProperty(default=True, options={'SKIP_SAVE'})
    ctrl_kept: bpy.props.BoolProperty(default=False, options={'SKIP_SAVE'})
    button: bpy.props.EnumProperty(items=(('LEFTMOUSE', "Left", ""), ('MIDDLEMOUSE', "Middle", "")),
                                   default='LEFTMOUSE', options={'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return context.area is not None and context.area.type == 'VIEW_3D'

    def _matrix(self):
        """The ring's orient_matrix (identity when none was given)."""
        m = Matrix(self.orient_matrix)
        return m if any(any(row) for row in m) else Matrix.Identity(3)

    def _kwargs(self):
        kw = {"orient_axis": self.orient_axis, "constraint_axis": tuple(self.constraint_axis)}
        if self.orient_type:
            kw["orient_type"] = self.orient_type
            kw["orient_matrix"] = self._matrix()
            kw["orient_matrix_type"] = self.orient_matrix_type or 'GLOBAL'
        return kw

    def _blender(self, context, ctrl_kept=False):
        """Blender's interactive rotate with this ring's settings (from the current mouse and selection)."""
        kw = self._kwargs()
        kw["release_confirm"] = self.release_confirm

        def start():
            return bpy.ops.transform.rotate('INVOKE_DEFAULT', **kw)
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

    def _kinds(self, ts):
        return snap_kinds(ts, self._ctrl)

    def _invoke(self, context, event):
        from ..ui import manipulator
        ts = context.scene.tool_settings
        region, rv3d = context.region, context.region_data
        self._ctrl = bool(event.ctrl and not self.ctrl_kept)
        kinds = self._kinds(ts)
        if (region is None or rv3d is None or not manip_scale.supported(context) or kinds is None
                or kinds - {"step"}):
            # a snap kind only Blender's rotate does (it turns towards a snapped point): its rotate from the start
            return self._blender(context, ctrl_kept=event.ctrl and self.ctrl_kept)
        center, frame, _otype = manipulator.pivot_frame(context, 'ROTATE')
        if center is None:
            return self._blender(context, ctrl_kept=event.ctrl and self.ctrl_kept)
        i = 'XYZ'.index(self.orient_axis)
        if self.orient_type in ('', 'GLOBAL'):
            axis = self._matrix().col[i].to_3d()
        else:
            axis = frame.to_3x3().col[i].to_3d()
        if axis.length < 1e-9:
            return self._blender(context)
        c2d = view3d_utils.location_3d_to_region_2d(region, rv3d, center)
        if c2d is None:
            return self._blender(context)
        self._center2d = (c2d.x + region.x, c2d.y + region.y)
        self._flip = facing(rv3d, center, axis.normalized())
        self._prev = (event.mouse_x, event.mouse_y)
        self._turn = 0.0
        self._precise = False
        self._state = manip_scale.save_state(context)
        self._angle = 0.0
        self._holds = manip_move.hold_items(context)
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def _value(self, context):
        """The rotation angle of the drag now: the mouse turn, stepped while step snapping is on."""
        angle = self._turn
        if self._flip:
            angle = -angle
        kinds = self._kinds(context.scene.tool_settings) or set()
        if "step" in kinds:
            ts = context.scene.tool_settings
            step = ts.snap_angle_increment_3d_precision if self._precise else ts.snap_angle_increment_3d
            angle = step_angle(angle, step)
        return angle

    def _apply(self, context, angle, final=False):
        kw = self._kwargs()
        kw.update(value=angle, snap=False)
        kw.update(manip_scale.edit_kwargs(context))
        if final:
            return bpy.ops.transform.rotate('EXEC_DEFAULT', True, **kw)
        with manip_scale._Quiet(context.scene.tool_settings):
            return bpy.ops.transform.rotate('EXEC_DEFAULT', **kw)

    def _update(self, context, force=False):
        angle = self._value(context)
        if not force and abs(angle - self._angle) < 1e-12:
            return
        self._angle = angle
        manip_scale.restore(self._state)
        try:
            self._apply(context, angle)
        except RuntimeError as ex:
            print("allset: rotate preview failed", ex)
        if context.area is not None:
            context.area.header_text_set(f"Rotation: {math.degrees(angle):.2f}")
            context.area.tag_redraw()

    def _end(self, context):
        if context.area is not None:
            context.area.header_text_set(None)
            context.area.tag_redraw()

    def modal(self, context, event):
        with group.selection_context(context):
            return self._modal(context, event)

    def _hand_over(self, context):
        self._end(context)
        self._blender(context)
        return {'FINISHED'}

    def _follow(self, event):
        """Add the turn of the mouse from the previous event to this one."""
        cur = (event.mouse_x, event.mouse_y)
        d = sweep(self._prev, cur, self._center2d)
        if d is not None:
            self._turn += d * (PRECISION if self._precise else 1.0)
            self._prev = cur

    def _modal(self, context, event):
        if event.type in manip_move.MOVES or event.type.startswith('TIMER'):
            if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
                self._follow(event)
                if event.type == 'MOUSEMOVE':
                    # the in-between moves only add their turn: one preview for the newest mouse position (#741)
                    self._update(context)
            return {'RUNNING_MODAL'}
        if event.type == self.button and event.value == 'RELEASE':
            self._follow(event)
            self._angle = self._value(context)
            manip_scale.restore(self._state)
            self._end(context)
            if abs(self._angle) < 1e-9:
                return {'CANCELLED'}
            try:
                self._apply(context, self._angle, final=True)
            except RuntimeError as ex:
                print("allset: rotate failed", ex)
                return {'CANCELLED'}
            return {'FINISHED'}
        if event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
            manip_scale.restore(self._state)
            self._end(context)
            return {'CANCELLED'}
        ts = context.scene.tool_settings
        if event.type in manip_move.CTRL_KEYS and event.value in {'PRESS', 'RELEASE'}:
            # Ctrl inverts the snapping while it is held, as in Blender's rotate
            self._ctrl = event.value == 'PRESS'
            kinds = self._kinds(ts)
            if kinds is None or kinds - {"step"}:
                return self._hand_over(context)
            self._update(context, force=True)
            return {'RUNNING_MODAL'}
        if event.type in manip_move.SHIFT_KEYS and event.value in {'PRESS', 'RELEASE'}:
            self._precise = event.value == 'PRESS'
            self._update(context, force=True)
            return {'RUNNING_MODAL'}
        if event.type in manip_move.ALT_KEYS:
            return {'RUNNING_MODAL'}
        if event.value == 'RELEASE':
            name = manip_move.hold_for(self._holds, event, release=True)
            if name is not None:
                from . import hold
                hold.end(ts, name)
                self._update(context, force=True)
                return {'PASS_THROUGH'}
            return {'RUNNING_MODAL'}
        if event.value != 'PRESS' or event.is_repeat:
            return {'RUNNING_MODAL'}
        name = manip_move.hold_for(self._holds, event)
        if name is not None:
            if name != "step":
                return {'RUNNING_MODAL'}     # grid / curve / point snapping turn no rotation, as in Maya
            try:
                bpy.ops.allset.hold('INVOKE_DEFAULT', name=name)
            except RuntimeError:
                pass
            self._update(context, force=True)
            return {'RUNNING_MODAL'}
        # any other key or button: Blender's rotate carries the drag on from here
        self._end(context)
        self._blender(context)
        return {'FINISHED', 'PASS_THROUGH'}


classes = (ALLSET_OT_manip_rotate,)
