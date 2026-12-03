# SPDX-License-Identifier: GPL-3.0-or-later
"""Custom pivot component picking, in object mode and component mode.

Maya 2026, Change the pivot point:
https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Basics/files/GUID-150B390E-840B-4FE3-B8E9-8DEBCE7CEC97.htm

Click: position + orientation; Shift: position only; Ctrl: orientation only;
Ctrl+Shift: aim the active pivot axis. Picking changes the pivot, never the mesh
selection. The existing pre-selection cache supplies occlusion-aware V/E/F hits, on
every visible mesh (the selected objects and the others), like Maya.
Press and drag: the pivot slides over the meshes under the mouse (vertices, the closest
point of an edge, the point on a face), taking each one's orientation.
The picked frame is Maya's: X = the surface normal, Y = along an edge (an edge's own
direction, a face's first edge, a vertex's first edge), Z = X x Y.
In mesh component mode a click on empty space resets the pivot (selection centre, World axes).
Curve and surface CVs and lattice points (#641): a click on a mesh places their pivot too; a click on the CVs, the
curves or anything else leaves the pivot and the selection as they are.
"""

import bpy
from mathutils import Matrix, Vector, geometry
from bpy_extras import view3d_utils

from . import hold, pivot, preselect


def axes_from(tangent, normal):
    """Right-handed world frame (Maya's): X = the surface normal, Y follows the edge / tangent, Z = X x Y."""
    x = Vector(normal)
    if x.length < 1e-9:
        x = Vector((0, 0, 1))
    x.normalize()
    y = Vector(tangent) - x * Vector(tangent).dot(x)
    if y.length < 1e-9:
        helper = min((Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))), key=lambda v: abs(v.dot(x)))
        y = helper - x * helper.dot(x)
    y.normalize()
    z = x.cross(y).normalized()
    return Matrix((x, y, z)).transposed()


def component_frame(ob, bm, kind, index, mw=None):
    """World position/frame of a vertex, edge midpoint or face centre; no selection edits. ``mw``: the world matrix
    ``bm``'s coordinates belong to (a pre-selection cache's), default the object's."""
    bm.normal_update()
    for elements in (bm.verts, bm.edges, bm.faces):
        elements.ensure_lookup_table()
    mw = ob.matrix_world if mw is None else mw
    normal_matrix = mw.to_3x3().inverted_safe().transposed()
    linear = mw.to_3x3()
    if kind == 'VERT':
        element = bm.verts[index]
        point, normal = element.co.copy(), element.normal.copy()
        edge = element.link_edges[0] if element.link_edges else None
        tangent = None if edge is None else edge.other_vert(element).co - element.co
    elif kind == 'EDGE':
        element = bm.edges[index]
        point = (element.verts[0].co + element.verts[1].co) / 2
        normal = sum((f.normal for f in element.link_faces), Vector())
        tangent = element.verts[1].co - element.verts[0].co
    elif kind == 'FACE':
        element = bm.faces[index]
        point, normal = element.calc_center_median(), element.normal.copy()
        loop = element.loops[0]
        tangent = loop.link_loop_next.vert.co - loop.vert.co
    else:
        raise ValueError("Unknown pivot component: " + kind)
    tangent = linear.col[0] if tangent is None else linear @ tangent
    return mw @ point, axes_from(tangent, normal_matrix @ normal)


def slide_point(cache, kind, index, origin, direction, frame_point):
    """Where a pivot slide puts the pivot on a component under the mouse ray: a vertex itself, the point of an edge
    closest to the ray, the ray's hit on a face (its plane)."""
    if kind == 'EDGE':
        a, b = Vector(cache.co[cache.edges[index, 0]]), Vector(cache.co[cache.edges[index, 1]])
        hit = geometry.intersect_line_line(a, b, origin, origin + direction)
        if hit is None:
            return frame_point
        ab = b - a
        t = 0.0 if ab.length_squared < 1e-12 else max(0.0, min(1.0, (hit[0] - a).dot(ab) / ab.length_squared))
        return a + ab * t
    if kind == 'FACE':
        pts = [Vector(cache.co[v]) for v in cache.face_verts(index)]
        normal = geometry.normal(pts) if len(pts) >= 3 else Vector()
        hit = geometry.intersect_line_plane(origin, origin + direction, pts[0], normal) if normal.length else None
        return frame_point if hit is None else hit
    return frame_point


def _current_frame(context):
    if hold.component_mode(context):
        return context.scene.cursor.location.copy(), context.scene.cursor.matrix.to_3x3()
    ob = context.active_object
    return ob.matrix_world.translation.copy(), pivot_axes(context, ob)


def pivot_axes(context, ob):
    return pivot.axes_for(ob)


def apply_component(context, point, axes, shift=False, ctrl=False):
    """Apply a picked component while respecting Maya's position/orientation options."""
    from .pivot_menu import option
    position = option("SNAP_POS", context) and not ctrl
    orientation = option("SNAP_ORI", context) and not shift
    if shift and ctrl:
        origin, current = _current_frame(context)
        direction = Vector(point)-origin
        if direction.length < 1e-9:
            return
        from ..ui import manipulator
        handle = manipulator._active_handle('TRANSLATE')
        constraint = (handle or {}).get("constraint_axis", ())
        axis = next((i for i, enabled in enumerate(constraint) if enabled), 0)
        axes = current.col[axis].rotation_difference(direction.normalized()).to_matrix() @ current
        position, orientation = False, True

    if hold.component_mode(context):
        cursor = context.scene.cursor
        location = Vector(point) if position else cursor.location.copy()
        rotation = axes if orientation else cursor.matrix.to_3x3()
        cursor.matrix = Matrix.Translation(location) @ rotation.to_4x4()
        if orientation and hold.COMPONENT.on:
            hold.COMPONENT.picked_axes = True
    else:
        from . import freeze
        pivot.process(context)
        for ob in freeze.parents_first(list(context.selected_objects)):
            if position:
                pivot.match_pivot(ob, point)
            if orientation:
                ob[pivot.PROP] = tuple(ob.matrix_world.to_quaternion().inverted() @ axes.to_quaternion())
            context.view_layer.update()
        if orientation:
            pivot.set_custom_orientation(context, axes)
        pivot.process(context)
    hold._redraw()


def _target_cache(context, target):
    """(object, cache) of a picked target, from the pre-selection caches."""
    cache = preselect._cache_of(target[0])
    if cache is None:
        return None, None
    ob = next((o for o in context.view_layer.objects if o.as_pointer() == target[0]), None)
    return (ob, cache) if ob is not None else (None, None)


class ALLSET_OT_pivot_pick(bpy.types.Operator):
    """Place and align the custom pivot on a vertex, edge or face without changing the selection"""
    bl_idname = "allset.pivot_pick"
    bl_label = "Set Custom Pivot from Component"
    bl_options = {'UNDO', 'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return (getattr(context.area, "type", None) == 'VIEW_3D'
                and context.region_data is not None and preselect.pivot_picking(context))

    def _apply(self, context, target, mouse, slide):
        ob, cache = _target_cache(context, target)
        if cache is None:
            return False
        point, axes = component_frame(ob, cache.bm, target[1], target[2], cache.mw)
        if slide:
            region, rv3d = context.region, context.region_data
            origin = view3d_utils.region_2d_to_origin_3d(region, rv3d, mouse)
            direction = view3d_utils.region_2d_to_vector_3d(region, rv3d, mouse)
            point = slide_point(cache, target[1], target[2], origin, direction, point)
        apply_component(context, point, axes, self._shift, self._ctrl)
        return True

    def invoke(self, context, event):
        if event.alt or event.oskey:
            return {'PASS_THROUGH'}
        from .manip import from_xform_gizmo
        if from_xform_gizmo(context):
            return {'PASS_THROUGH'}
        region, rv3d = context.region, context.region_data
        mouse = (event.mouse_region_x, event.mouse_region_y)
        cs = preselect.caches(context)
        if preselect._handles_block(context, region, rv3d, mouse, cs):
            return {'PASS_THROUGH'}
        target = preselect.pick(context, region, rv3d, mouse)
        if target is None:
            if (context.mode == 'EDIT_MESH' and hold.COMPONENT.on
                    and not preselect._extrude_block(context, region, rv3d, mouse)):
                # Maya: a click on empty space puts the component pivot back on the selection (World axes)
                before = context.scene.cursor.matrix.copy()
                hold.COMPONENT.reset(context)
                from . import pivot_follow
                pivot_follow.record_step(self, context, before)
                return {'FINISHED'}
            if hold.component_mode(context) and hold.COMPONENT.on:
                # Maya, CVs and lattice points: the click changes neither the pivot nor the selection
                self._target = None
                context.window_manager.modal_handler_add(self)
                return {'RUNNING_MODAL'}
            return {'CANCELLED'}
        self._shift, self._ctrl = event.shift, event.ctrl
        self._before = context.scene.cursor.matrix.copy()
        if not self._apply(context, target, mouse, False):
            return {'CANCELLED'}
        # Maya: keep the button down and drag, and the pivot slides over the meshes under the mouse
        self._target, self._press = target, mouse
        self._sliding = False
        preselect.freeze_caches(True)
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def _end(self, context):
        preselect.freeze_caches(False)
        hold._redraw()
        from . import pivot_follow
        pivot_follow.record_step(self, context, self._before)      # component mode: Ctrl+Z takes the pivot back
        return {'FINISHED'}

    def modal(self, context, event):
        if getattr(self, "_target", None) is None:          # a click that places nothing: swallow it
            if (event.type == 'LEFTMOUSE' and event.value == 'RELEASE') or (
                    event.type in {'RIGHTMOUSE', 'ESC'} and event.value == 'PRESS'):
                return {'CANCELLED'}
            return {'RUNNING_MODAL'} if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'} else {'PASS_THROUGH'}
        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            return self._end(context)
        if event.type == 'RIGHTMOUSE':
            return self._end(context)
        if event.type == 'ESC':
            return {'RUNNING_MODAL'}        # Maya: Esc doesn't stop the slide, the release ends it
        if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
            mouse = (event.mouse_region_x, event.mouse_region_y)
            drag = context.preferences.inputs.drag_threshold_mouse
            if not self._sliding and max(abs(mouse[0] - self._press[0]), abs(mouse[1] - self._press[1])) < drag:
                return {'RUNNING_MODAL'}
            self._sliding = True
            try:
                target = preselect.pick(context, context.region, context.region_data, mouse, handles=False)
            except ReferenceError:
                target = None
            if target is not None:
                self._target = target
                self._apply(context, target, mouse, True)
            return {'RUNNING_MODAL'}
        if event.value == 'RELEASE' or event.type.startswith('TIMER'):
            return {'PASS_THROUGH'}         # a hold key (D) let go during the slide still ends its hold
        return {'RUNNING_MODAL'}


classes = (ALLSET_OT_pivot_pick,)
