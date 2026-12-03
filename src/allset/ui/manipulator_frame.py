# SPDX-License-Identifier: GPL-3.0-or-later
"""Where the Maya manipulator sits and how its axes point: the selected points in Object / Edit Mode (meshes,
lattices, curves and surfaces) and the joints in Pose Mode and armature Edit Mode, the centre for Blender's pivot point setting (``center_of``), the per-tool orientation
(``slot_type``, ``axes_of``, ``gimbal_axes``), pivot edit mode (``pivot_edit``, ``pivot_axes``) and ``pivot_frame``,
which operators use for Shift+MMB axis picks, snapping and scaling. Re-exported by manipulator.py.
"""

import bmesh
from mathutils import Matrix, Vector

# Orientation slot per tool kind (Blender: 0 default, 1 move, 2 rotate, 3 scale).
SLOT = {'TRANSLATE': 1, 'ROTATE': 2, 'RESIZE': 3}


# --- where and how the manipulator sits --------------------------------------------------------

def _lattice_points(ob):
    """Selected, shown points of a lattice in edit mode, in object space (where the transform moves them)."""
    return [p.co_deform.copy() for p in ob.data.points if p.select and not getattr(p, "hide", False)]


def _curve_points(ob):
    """Selected, shown control points of a curve / surface in edit mode, in object space: Bezier keys and handles
    (each by its own selection, like Blender's transform), NURBS / poly CVs."""
    out = []
    for spline in ob.data.splines:
        if spline.type == 'BEZIER':
            for bp in spline.bezier_points:
                if bp.hide:
                    continue
                for flag, co in ((bp.select_control_point, bp.co), (bp.select_left_handle, bp.handle_left),
                                 (bp.select_right_handle, bp.handle_right)):
                    if flag:
                        out.append(co.copy())
        else:
            out += [p.co.xyz for p in spline.points if p.select and not p.hide]
    return out


def _bone_shown(arm, bone):
    """A bone (or edit bone) of armature data ``arm`` that is drawn: not hidden, in a shown bone collection."""
    return not bone.hide and (not bone.collections or any(c.is_visible_effectively for c in bone.collections))


def _pose_moved(ob):
    """The pose bones of ``ob`` that Blender's transform moves: selected, shown, and no selected shown bone above
    them (a parent's move carries them)."""
    from .cb_nodes import bone_selected
    picked = {pb.name for pb in ob.pose.bones if bone_selected(pb) and _bone_shown(ob.data, pb.bone)}
    out = []
    for pb in ob.pose.bones:
        if pb.name in picked and not any(p.name in picked for p in pb.parent_recursive):
            out.append(pb)
    return out


def _armature_points(context):
    """World pivots of the joints a transform moves in Pose Mode (bone heads) or armature Edit Mode (the selected
    heads and tails, a connected head once), and the active bone's head (or None), as Blender's transform has them."""
    pts, active = [], None
    lead = context.active_object
    if context.mode == 'POSE':
        for ob in context.objects_in_mode_unique_data or ():
            if ob.type != 'ARMATURE' or ob.pose is None:
                continue
            mw = ob.matrix_world
            pts += [mw @ pb.matrix.translation for pb in _pose_moved(ob)]
            pb = ob.pose.bones.get(ob.data.bones.active.name) if ob.data.bones.active else None
            if ob == lead and pb is not None and _bone_shown(ob.data, pb.bone):
                active = mw @ pb.matrix.translation
        return pts, active
    for ob in context.objects_in_mode_unique_data or ():
        if ob.type != 'ARMATURE':
            continue
        mw = ob.matrix_world
        for eb in ob.data.edit_bones:
            if not _bone_shown(ob.data, eb):
                continue
            if eb.select_tail:
                pts.append(mw @ eb.tail)
            parent = eb.parent
            if eb.select_head and not (eb.use_connect and parent is not None and parent.select_tail
                                       and _bone_shown(ob.data, parent)):
                pts.append(mw @ eb.head)
        act = ob.data.edit_bones.active
        if ob == lead and act is not None:
            active = mw @ act.head
    return pts, active


def _edit_points(context):
    """World positions of the selected vertices of the meshes (or points of the lattices, curves, joints) in edit
    mode or Pose Mode, and the active element's centre (or None)."""
    if context.mode in ('POSE', 'EDIT_ARMATURE'):
        return _armature_points(context)
    pts, active = [], None
    obs = context.objects_in_mode_unique_data or ([context.edit_object] if context.edit_object else [])
    for ob in obs:
        if ob is not None and ob.type in ('LATTICE', 'CURVE', 'SURFACE'):
            mw = ob.matrix_world
            pts += [mw @ co for co in (_lattice_points(ob) if ob.type == 'LATTICE' else _curve_points(ob))]
            continue
        if ob is None or ob.type != 'MESH':
            continue
        bm = bmesh.from_edit_mesh(ob.data)
        mw = ob.matrix_world
        pts += [mw @ v.co for v in bm.verts if v.select and not v.hide]
        if ob == context.edit_object and active is None:
            el = bm.select_history.active
            if isinstance(el, bmesh.types.BMVert):
                active = mw @ el.co
            elif isinstance(el, bmesh.types.BMEdge):
                active = mw @ ((el.verts[0].co + el.verts[1].co) / 2)
            elif isinstance(el, bmesh.types.BMFace):
                active = mw @ el.calc_center_median()
    return pts, active


def _object_points(context):
    from ..operators import group           # groups whose locator axes are hidden keep their handles
    obs = group.selected_objects(context)
    active = context.view_layer.objects.active
    act = active.matrix_world.translation.copy() if active is not None and active in obs else None
    return [ob.matrix_world.translation.copy() for ob in obs], act


def center_of(points, active, pivot_point, cursor):
    """Manipulator position for Blender's pivot point setting (what the transform uses)."""
    if not points:
        return None
    if pivot_point == 'CURSOR':
        return cursor.copy()
    if pivot_point == 'ACTIVE_ELEMENT' and active is not None:
        return active
    if pivot_point == 'BOUNDING_BOX_CENTER':
        lo = Vector(tuple(min(p[i] for p in points) for i in range(3)))
        hi = Vector(tuple(max(p[i] for p in points) for i in range(3)))
        return (lo + hi) / 2
    total = Vector()
    for p in points:
        total += p
    return total / len(points)


def slot_type(scene, kind):
    """Orientation type the manipulator of ``kind`` uses (a per-tool slot, else the default)."""
    slots = scene.transform_orientation_slots
    t = slots[SLOT[kind]].type
    return slots[0].type if t == 'DEFAULT' else t


def pivot_frame(context, kind):
    """(centre, 3x3 axes, orientation type) of the manipulator of ``kind``: where it draws and how its axes point
    (Shift+MMB picks one of these axes). Centre None = nothing selected."""
    scene = context.scene
    otype = slot_type(scene, kind)
    if context.mode != 'OBJECT':
        pts, act = _edit_points(context)
    else:
        pts, act = _object_points(context)
    center = follow_centre(context, center_of(pts, act, scene.tool_settings.transform_pivot_point,
                                              scene.cursor.location))
    if pivot_edit(context) and context.active_object is not None:
        from ..operators import pivot
        return center, pivot_axes(context), pivot.ORIENT_NAME
    return center, axes_of(context, otype, context.region_data), otype


def follow_centre(context, center):
    """``center`` plus the offset of a Move drag a placed component pivot has not followed yet (it moves with the
    components, operators/pivot_follow.py): the manipulator goes along with them during the drag."""
    from ..operators import hold
    if center is None or not hold.component_mode(context):
        return center
    from ..operators import pivot_follow
    offset = pivot_follow.pending(context)
    return center if offset is None else center + offset


def pivot_axes(context):
    """World axes of the pivot being edited: the lead object's pivot, or the component pivot (the 3D cursor)."""
    from ..operators import hold
    if hold.component_mode(context):
        return context.scene.cursor.matrix.to_3x3().normalized()
    from ..operators import pivot
    return pivot.axes_for(context.active_object)


def _edit_normal_axes(context):
    """Approximation of Blender's NORMAL orientation of the selection."""
    ob = context.edit_object
    if ob is None or ob.type != 'MESH':
        return None
    bm = bmesh.from_edit_mesh(ob.data)
    n = Vector()
    faces = [f for f in bm.faces if f.select]
    for f in faces:
        n += f.normal
    if n.length < 1e-9:
        for v in bm.verts:
            if v.select:
                n += v.normal
    if n.length < 1e-9:
        return None
    nm = ob.matrix_world.to_3x3().inverted_safe().transposed()
    z = (nm @ n).normalized()
    edges = [e for e in bm.edges if e.select] or [e for f in faces for e in f.edges]
    t = None
    if edges:
        e = max(edges, key=lambda e: e.calc_length())
        t = ob.matrix_world.to_3x3() @ (e.verts[1].co - e.verts[0].co)
        t = t - z * t.dot(z)
    if t is None or t.length < 1e-9:
        t = Vector((0, 0, 1)) if abs(z.z) < 0.9 else Vector((0, 1, 0))
        t = t - z * t.dot(z)
    y = t.normalized()
    x = y.cross(z).normalized()
    return Matrix((x, y, z)).transposed()


def axes_of(context, otype, rv3d=None):
    """3x3 world axes of an orientation type (columns = X, Y, Z)."""
    ident = Matrix.Identity(3)
    active = context.view_layer.objects.active
    if otype == 'GLOBAL':
        return ident
    if otype == 'VIEW' and rv3d is not None:
        return rv3d.view_rotation.to_matrix()
    if otype == 'CURSOR':
        return context.scene.cursor.matrix.to_3x3().normalized()
    if otype == 'NORMAL' and context.mode == 'EDIT_MESH':
        m = _edit_normal_axes(context)
        if m is not None:
            return m
    if context.mode in ('POSE', 'EDIT_ARMATURE') and active is not None and active.type == 'ARMATURE':
        bone_axes = _bone_axes(context, active, otype)
        if bone_axes is not None:
            return bone_axes
    if otype == 'PARENT':
        if active is not None and active.parent is not None:
            return active.parent.matrix_world.to_3x3().normalized()
        return ident
    if otype in ('LOCAL', 'NORMAL', 'GIMBAL'):
        return active.matrix_world.to_3x3().normalized() if active is not None else ident
    custom = context.scene.transform_orientation_slots[0].custom_orientation
    for slot in context.scene.transform_orientation_slots:
        if slot.type == otype and slot.custom_orientation is not None:
            custom = slot.custom_orientation
            break
    if custom is not None and custom.name == otype:
        return custom.matrix.copy().normalized()
    return ident


def _orthonormal(y, z):
    """Axes from a bone's Y (kept) and Z (made square to it), as Blender builds a bone orientation."""
    y = y.normalized()
    z = (z - y * z.dot(y))
    if y.length < 1e-9 or z.length < 1e-9:
        return None
    z.normalize()
    return Matrix((y.cross(z), y, z)).transposed()


def _bone_axes(context, ob, otype):
    """World axes Blender's transform uses for joints: Pose Mode Local / Normal / Gimbal = the active bone's axes
    (with another pivot than the active element, the sum of the moved bones' axes), Parent = its parent bone's;
    armature Edit Mode Normal = the bones' axes (Local stays the armature's). None: the general rule applies."""
    mw = ob.matrix_world.to_3x3()
    around_active = context.scene.tool_settings.transform_pivot_point == 'ACTIVE_ELEMENT'
    if context.mode == 'POSE':
        if otype not in ('LOCAL', 'NORMAL', 'GIMBAL', 'PARENT'):
            return None
        act = ob.data.bones.active
        pb = ob.pose.bones.get(act.name) if act is not None else None
        if otype == 'PARENT':
            if pb is not None and pb.parent is not None:
                return (mw @ pb.parent.matrix.to_3x3()).normalized()
            return None
        if around_active and pb is not None and _bone_shown(ob.data, pb.bone):
            bones = [pb]
        else:
            bones = _pose_moved(ob)
        if not bones:
            return None
        y = sum((b.matrix.to_3x3().col[1] for b in bones), Vector())
        z = sum((b.matrix.to_3x3().col[2] for b in bones), Vector())
        nm = mw.inverted_safe().transposed()        # normals: the transpose of the inverse
        return _orthonormal(nm @ y, nm @ z)
    if otype != 'NORMAL':
        return None
    ebs = ob.data.edit_bones
    if around_active and ebs.active is not None:
        bones = [ebs.active]
    else:
        bones = [eb for eb in ebs if eb.select and _bone_shown(ob.data, eb)]
        if not bones:
            bones = [eb for eb in ebs if _bone_shown(ob.data, eb) and (
                eb.select_tail or (eb.select_head and not (eb.parent is not None and eb.use_connect)))]
    if not bones:
        return None
    y = mw @ sum((eb.matrix.to_3x3().col[1] for eb in bones), Vector())
    z = mw @ sum((eb.matrix.to_3x3().col[2] for eb in bones), Vector())
    return _orthonormal(y, z)


def gimbal_rings(context):
    """World axes of the Rotate rings with the Gimbal orientation: the Euler channels of the active pose bone in
    Pose Mode, else of the active object."""
    ob = context.view_layer.objects.active
    if ob is None:
        return None
    if context.mode == 'POSE' and ob.type == 'ARMATURE' and ob.data.bones.active is not None:
        pb = ob.pose.bones.get(ob.data.bones.active.name)
        if pb is not None:
            return _gimbal(ob.matrix_world @ pb.matrix, pb.matrix_basis, pb.rotation_mode, pb.rotation_euler)
    return gimbal_axes(ob)


def _axis_rot(axis):
    """Rotation taking local +Z to the frame axis ``axis``."""
    if axis == 'X':
        return Matrix.Rotation(1.5707963267948966, 3, 'Y')
    if axis == 'Y':
        return Matrix.Rotation(-1.5707963267948966, 3, 'X')
    return Matrix.Identity(3)


def _ring_rot(axes, axis):
    """Rotation taking local +Z to column ``axis`` of ``axes`` (which need not be orthogonal: Gimbal rings)."""
    z = axes.col['XYZ'.index(axis)].normalized()
    return z.to_track_quat('Z', 'Y').to_matrix()


def gimbal_axes(ob):
    """World axes (columns X, Y, Z) of ``ob``'s Euler rotation channels: each axis turned by the rotations applied
    after it. Quaternion / axis-angle rotations have no gimbal: the object's own axes."""
    return _gimbal(ob.matrix_world, ob.matrix_basis, ob.rotation_mode, ob.rotation_euler)


def _gimbal(world, basis, mode, e):
    """Gimbal axes of something at ``world`` whose own channels make ``basis`` (see gimbal_axes)."""
    if mode not in ('XYZ', 'XZY', 'YXZ', 'YZX', 'ZXY', 'ZYX'):
        return world.to_3x3().normalized()
    parent = (world @ basis.inverted_safe()).to_3x3().normalized()
    cols = [None, None, None]
    m = parent.copy()
    for axis in reversed(mode):          # the last applied rotation turns the earlier axes
        i = 'XYZ'.index(axis)
        cols[i] = m.col[i].copy()
        m = m @ Matrix.Rotation(e[i], 3, axis)
    return Matrix((cols[0], cols[1], cols[2])).transposed()


def pivot_edit(context):
    """A pivot is being edited (D / Insert): the object pivot (Affect Only Origins) or the component pivot."""
    if context.mode == 'OBJECT':
        return context.scene.tool_settings.use_transform_data_origin
    from ..operators import hold
    if hold.component_mode(context):
        return hold.COMPONENT.on
    return False


def _has_selection(context):
    if context.mode == 'OBJECT':
        from ..operators import group
        return bool(group.selected_objects(context))
    if context.mode in ('POSE', 'EDIT_ARMATURE'):
        return bool(_armature_points(context)[0])
    for ob in context.objects_in_mode_unique_data or ():
        if ob.type == 'MESH' and ob.data.total_vert_sel:
            return True
        if ob.type == 'LATTICE' and _lattice_points(ob):
            return True
        if ob.type in ('CURVE', 'SURFACE') and _curve_points(ob):
            return True
    return False
