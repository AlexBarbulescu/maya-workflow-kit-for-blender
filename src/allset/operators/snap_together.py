# SPDX-License-Identifier: GPL-3.0-or-later
"""Maya Modify > Snap Together Tool.

Like Maya, the tool works in three steps and moves nothing until the last one:

1. Click a point on the object to move: an arrow along the surface normal marks it.
2. Click a point on another object, the target: a dashed curve runs from the first arrow to the target point and
   ends in an arrow that points into the target surface.
   Before confirming, a click on the first object picks its point again and a click on any other object picks the
   target point again; a click in empty space does nothing.
3. Enter: the first object moves so its point lands on the target point and (Move and rotate) turns so the two
   surfaces face each other. One undo step. Enter with only the first point leaves the tool without a change.

Esc clears the picked points and keeps the tool (Esc with no point, or a right click, leaves the tool); the Q / W /
E / R tool keys leave the tool without moving anything. Options (the Tool Settings of the option box): Move and
rotate object(s) / Move object(s) only, and Snap to polygon face (the point goes to the centre of the clicked face,
with that face's normal).
"""

import bpy
import gpu
from bpy.props import BoolProperty, EnumProperty
from bpy_extras import view3d_utils
from gpu_extras.batch import batch_for_shader
from mathutils import Matrix, Vector

from .. import i18n

COLOUR = (0.35, 0.82, 1.0, 1.0)
ARROW_PX = 40.0          # arrow length on screen
HEAD_PX = 9.0            # arrow head length
DASH_PX = 6.0            # dash and gap of the curve

HINT_FIRST = i18n.mark("Snap Together Tool: click a point on the object to move")
HINT_SECOND = i18n.mark("Snap Together Tool: click a point on the object to snap to")
HINT_READY = i18n.mark("Snap Together Tool: press Enter to snap, or click to pick either point again")


# --- picking ------------------------------------------------------------------------------------

def surface_hit(context, region, rv3d, coord, face_centre=False):
    """(object, world point, world normal) of the surface under ``coord`` (region pixels), else None. With
    ``face_centre`` the point is the centre of the hit face (Snap to polygon face)."""
    origin = view3d_utils.region_2d_to_origin_3d(region, rv3d, coord)
    direction = view3d_utils.region_2d_to_vector_3d(region, rv3d, coord)
    depsgraph = context.evaluated_depsgraph_get()
    ok, loc, normal, index, ob_eval, mw = context.scene.ray_cast(depsgraph, origin, direction)
    if not ok:
        return None
    ob = ob_eval.original if hasattr(ob_eval, "original") else ob_eval
    if face_centre and index >= 0:
        centre = _face_centre(ob_eval, index, mw)
        if centre is not None:
            loc = centre
    return ob, loc.copy(), normal.normalized()


def _face_centre(ob_eval, index, mw):
    try:
        mesh = ob_eval.to_mesh()
    except RuntimeError:
        return None
    try:
        if index >= len(mesh.polygons):
            return None
        return mw @ mesh.polygons[index].center
    finally:
        ob_eval.to_mesh_clear()


def pick(points, hit):
    """The points after a click that hit ``hit``: the first click picks the point to move, a click on that point's
    object picks it again, a click on any other object picks the target point."""
    first, second = points
    if first is None or hit[0] == first[0]:
        return [hit, second]
    return [first, hit]


def snap_together_matrix(src_point, src_normal, dst_point, dst_normal, orient=True):
    """World matrix that puts ``src_point`` on ``dst_point`` with the normals facing each other."""
    if not orient:
        return Matrix.Translation(dst_point - src_point)
    rot = src_normal.rotation_difference(-dst_normal).to_matrix().to_4x4()
    return Matrix.Translation(dst_point) @ rot @ Matrix.Translation(-src_point)


def guide_curve(p0, n0, p1, n1, steps=48):
    """World points of the guide from the first point (leaving along its normal) to the target point (arriving
    against the target normal)."""
    reach = max((p1 - p0).length * 0.4, 1e-6)
    c0, c1 = p0 + n0 * reach, p1 + n1 * reach
    out = []
    for i in range(steps + 1):
        t = i / steps
        s = 1.0 - t
        out.append(p0 * (s ** 3) + c0 * (3 * s * s * t) + c1 * (3 * s * t * t) + p1 * (t ** 3))
    return out


# --- drawing ------------------------------------------------------------------------------------

def _to_px(region, rv3d, p):
    return view3d_utils.location_3d_to_region_2d(region, rv3d, p)


def _screen_dir(region, rv3d, p, n):
    """Screen direction of the world normal ``n`` at ``p`` (None when it points straight at the view)."""
    a = _to_px(region, rv3d, p)
    b = _to_px(region, rv3d, p + n * max(rv3d.view_distance, 1e-3) * 0.01)
    if a is None or b is None or (b - a).length < 1e-3:
        return None
    return (b - a).normalized()


def _head(tip, d):
    side = Vector((-d.y, d.x))
    base = tip - d * HEAD_PX
    return [tuple(tip), tuple(base + side * HEAD_PX * 0.4), tuple(base - side * HEAD_PX * 0.4)]


def _dashes(px_points):
    """Line pairs of a dashed polyline (screen pixels)."""
    lines, on, left = [], True, DASH_PX
    for a, b in zip(px_points, px_points[1:]):
        seg = b - a
        length = seg.length
        t = 0.0
        while length > 1e-6 and t < length:
            step = min(left, length - t)
            if on:
                lines += [tuple(a + seg * (t / length)), tuple(a + seg * ((t + step) / length))]
            t += step
            left -= step
            if left <= 1e-6:
                on, left = not on, DASH_PX
    return lines


def draw_guides(points, region, rv3d):
    first, second = points
    if first is None:
        return
    lines, tris = [], []
    p0 = _to_px(region, rv3d, first[1])
    d0 = _screen_dir(region, rv3d, first[1], first[2])
    if p0 is not None and d0 is not None:
        tip = p0 + d0 * ARROW_PX
        lines += [tuple(p0), tuple(tip)]
        tris += _head(tip, d0)
    if second is not None:
        curve = [q for q in (_to_px(region, rv3d, w) for w in guide_curve(first[1], first[2], second[1], second[2]))
                 if q is not None]
        lines += _dashes(curve)
        if len(curve) >= 2 and (curve[-1] - curve[-2]).length > 1e-6:
            tris += _head(curve[-1], (curve[-1] - curve[-2]).normalized())
    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    gpu.state.blend_set('ALPHA')
    gpu.state.line_width_set(1.5)
    shader.uniform_float("color", COLOUR)
    if lines:
        batch_for_shader(shader, 'LINES', {"pos": lines}).draw(shader)
    if tris:
        batch_for_shader(shader, 'TRIS', {"pos": tris}).draw(shader)
    gpu.state.line_width_set(1.0)
    gpu.state.blend_set('NONE')


# --- the tool -----------------------------------------------------------------------------------

_TOOL_KEYS = {'Q', 'W', 'E', 'R'}
_NAV = ('WHEEL', 'MIDDLEMOUSE', 'MOUSEMOVE', 'TRACKPAD', 'INBETWEEN_MOUSEMOVE', 'TIMER', 'NDOF')


class ALLSET_OT_snap_together(bpy.types.Operator):
    """Click a point on the object to move, then a point on the target, then press Enter: the object moves
    there and turns so the surfaces face each other (Maya Modify > Snap Together Tool)"""
    bl_idname = "allset.snap_together"
    bl_label = "Snap Together Tool"
    bl_options = {'UNDO'}

    mode: EnumProperty(name="Mode", items=(
        ('MOVE_ROTATE', "Move and rotate object(s)", "Move the object and turn it so the surfaces face each other"),
        ('MOVE', "Move object(s) only", "Move the object without turning it")), default='MOVE_ROTATE')
    snap_polygon_face: BoolProperty(name="Snap to polygon face", default=False,
                                    description="Use the centre and normal of the clicked face")

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT'

    def _view(self, context, event):
        for area in context.window.screen.areas:
            if area.type != 'VIEW_3D':
                continue
            for region in area.regions:
                if (region.type == 'WINDOW' and region.x <= event.mouse_x < region.x + region.width
                        and region.y <= event.mouse_y < region.y + region.height):
                    return area, region, region.data
        return None, None, None

    def invoke(self, context, event):
        self.points = [None, None]
        self._handle = bpy.types.SpaceView3D.draw_handler_add(self._draw, (), 'WINDOW', 'POST_PIXEL')
        context.window_manager.modal_handler_add(self)
        self._hint(context)
        return {'RUNNING_MODAL'}

    def _draw(self):
        ctx = bpy.context
        if ctx.region is None or ctx.region_data is None:
            return
        try:
            draw_guides(self.points, ctx.region, ctx.region_data)
        except ReferenceError:      # a picked object was deleted meanwhile
            pass

    def _hint(self, context):
        first, second = self.points
        text = HINT_FIRST if first is None else HINT_SECOND if second is None else HINT_READY
        from .. import command_line
        command_line.MODAL_HELP[self.bl_idname] = text          # the Help Line while the tool runs
        context.workspace.status_text_set(i18n.iface(text))

    def _redraw(self, context):
        for area in context.window.screen.areas:
            if area.type == 'VIEW_3D':
                area.tag_redraw()

    def _end(self, context):
        if getattr(self, "_handle", None) is not None:
            bpy.types.SpaceView3D.draw_handler_remove(self._handle, 'WINDOW')
            self._handle = None
        from .. import command_line
        command_line.MODAL_HELP.pop(self.bl_idname, None)
        context.workspace.status_text_set(None)
        self._redraw(context)

    def apply(self):
        """Move the first point's object onto the target point (both points picked)."""
        (ob, p0, n0), (_ob1, p1, n1) = self.points
        ob.matrix_world = snap_together_matrix(p0, n0, p1, n1, self.mode == 'MOVE_ROTATE') @ ob.matrix_world

    def modal(self, context, event):
        if event.value == 'PRESS' and event.type in {'RET', 'NUMPAD_ENTER'}:
            done = self.points[0] is not None and self.points[1] is not None
            if done:
                self.apply()
            self._end(context)
            return {'FINISHED'} if done else {'CANCELLED'}
        if event.value == 'PRESS' and event.type == 'ESC':
            if self.points[0] is None:
                self._end(context)
                return {'CANCELLED'}
            self.points = [None, None]
            self._hint(context)
            self._redraw(context)
            return {'RUNNING_MODAL'}
        if event.value == 'PRESS' and event.type == 'RIGHTMOUSE':
            self._end(context)
            return {'CANCELLED'}
        if (event.value == 'PRESS' and event.type in _TOOL_KEYS
                and not (event.ctrl or event.shift or event.alt or event.oskey)):
            self._end(context)
            return {'CANCELLED', 'PASS_THROUGH'}      # the tool key still picks its tool
        if event.type == 'LEFTMOUSE' and event.value == 'PRESS' and not event.alt:
            _area, region, rv3d = self._view(context, event)
            if region is None or rv3d is None:
                return {'PASS_THROUGH'}
            coord = (event.mouse_x - region.x, event.mouse_y - region.y)
            hit = surface_hit(context, region, rv3d, coord, self.snap_polygon_face)
            if hit is not None:
                self.points = pick(self.points, hit)
                self._hint(context)
                self._redraw(context)
            return {'RUNNING_MODAL'}
        if event.type.startswith(_NAV) or event.alt:
            return {'PASS_THROUGH'}
        return {'RUNNING_MODAL'}


classes = (ALLSET_OT_snap_together,)
