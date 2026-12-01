# SPDX-License-Identifier: GPL-3.0-or-later
"""Mesh > Mirror as an editable ``polyMirror`` history node (#600).

Like Maya, Mirror leaves polyMirror1 on the mesh and shows its manipulator and In-View Editor at once (the Show
Manipulator tool), so the axis, offset, border and the other values can be changed while looking at the result;
Channel Box INPUTS shows the same node. ``MIRROR`` is its extrude_spec.Spec (an object-mode record, rebuilt from the
mesh before the mirror on every change), ``allset.mirror_edit`` changes it.

The node's values:
- Cut Geometry: the part of the mesh on the side the copy goes to is cut away first.
- Axis Position: the mirror plane goes through the world origin, the object's pivot or the side of the bounding box
  the copy goes to; Offset moves it along the axis. Axis X / Y / Z are the scene's axes, Direction + / - the side
  the copy goes to.
- Border: Merge border vertices = each open-border vertex that lies closer to its own mirror image than the Merge
  Threshold (Automatic: the diagonal of the border vertices' bounding box / sqrt 2) meets it on the mirror plane;
  the new seam edges are hard where their faces meet at more than the Smoothing Angle. Bridge border edges = every
  open-border edge is joined to its mirror image by a face (also when they touch). Do not merge borders = the copy
  stays loose at the seam.
- Flip UVs: the copy's UVs are mirrored in U or V about the middle of the copy's UV box (Local) or about 0 (World).
"""

import math

import bmesh
import bpy
from bpy.props import BoolProperty, FloatProperty, IntProperty
from mathutils import Matrix, Vector

from .. import undo_steps
from . import extrude

NODE = "polyMirror"
FIELDS = ("cut_mesh", "mirror_axis", "offset", "axis", "axis_direction", "merge_mode", "merge_threshold",
          "smoothing_angle", "flip_uvs")
HIDDEN = ("threshold_type",)
LABELS = {"cut_mesh": "Cut Geometry", "mirror_axis": "Axis Position", "offset": "Offset", "axis": "Axis",
          "axis_direction": "Direction", "merge_mode": "Border", "merge_threshold": "Merge Threshold",
          "smoothing_angle": "Smoothing Angle", "flip_uvs": "Flip UVs"}
DEFAULTS = {"cut_mesh": True, "mirror_axis": 2, "offset": 0.0, "axis": 0, "axis_direction": 1, "merge_mode": 1,
            "merge_threshold": 0.001, "smoothing_angle": 30.0, "flip_uvs": 0, "threshold_type": 0}
KINDS = {"cut_mesh": "BOOL", "mirror_axis": "ENUM", "offset": "NONE", "axis": "ENUM", "axis_direction": "ENUM",
         "merge_mode": "ENUM", "merge_threshold": "NONE", "smoothing_angle": "ROTATION", "flip_uvs": "ENUM",
         "threshold_type": "ENUM"}
MERGE, BRIDGE, NO_MERGE = 1, 2, 3
CHOICES = {"mirror_axis": (("Bounding Box", "Object", "World"), (0, 1, 2)),
           "axis": (("X", "Y", "Z"), (0, 1, 2)),
           "axis_direction": (("+", "-"), (0, 1)),
           "merge_mode": (("Merge border vertices", "Bridge border edges", "Do not merge borders"),
                          (MERGE, BRIDGE, NO_MERGE)),
           "flip_uvs": (("Off", "Local U", "Local V", "World U", "World V"), (0, 1, 2, 3, 4)),
           "threshold_type": (("Automatic", "Custom"), (0, 1))}
POSITIONS = ('BOUNDING_BOX', 'OBJECT', 'WORLD')


# --- geometry (bmesh in world space) ----------------------------------------------------------------

def plane(points, pivot, axis, position, offset, direction):
    """(point, direction the copy goes to) of the mirror plane in world space; ``offset`` in Blender units."""
    n = Vector((0.0, 0.0, 0.0))
    n[axis] = 1.0
    d = n if direction == 0 else -n
    if position == 2:
        p = n * offset
    elif position == 1:
        p = pivot + n * offset
    else:                       # the side of the bounding box the copy goes to
        far = max((c.dot(d) for c in points), default=0.0)
        p = n * (far * d.dot(n)) + n * offset
    return p, d


def _reflect(p, d):
    m = Matrix.Identity(4)
    for i in range(3):
        for j in range(3):
            m[i][j] -= 2.0 * d[i] * d[j]
    return Matrix.Translation(p) @ m @ Matrix.Translation(-p)


def auto_threshold(border):
    """Maya's Automatic merge threshold: the diagonal of the border vertices' bounding box / sqrt 2."""
    if not border:
        return 0.0
    lo = Vector((min(v.co[i] for v in border) for i in range(3)))
    hi = Vector((max(v.co[i] for v in border) for i in range(3)))
    return (hi - lo).length / math.sqrt(2.0)


def flip_uvs(bm, faces, mode):
    """Mirror the UVs of ``faces``: 1 / 2 = U / V about the middle of their UV box, 3 / 4 = U / V about 0."""
    if not mode or not faces:
        return
    k = 0 if mode in (1, 3) else 1
    for layer in bm.loops.layers.uv:
        loops = [lp for f in faces for lp in f.loops]
        if mode in (1, 2):
            vals = [lp[layer].uv[k] for lp in loops]
            mid2 = min(vals) + max(vals)
        else:
            mid2 = 0.0
        for lp in loops:
            uv = lp[layer].uv
            uv[k] = mid2 - uv[k]


def _face_angle(e):
    if len(e.link_faces) != 2:
        return 0.0
    a, b = e.link_faces
    if a.normal.length < 1e-12 or b.normal.length < 1e-12:
        return 0.0
    return a.normal.angle(b.normal, 0.0)


def mirror(bm, p, d, params, unit):
    """Mirror ``bm`` (world space) across the plane (p, d) with the node's values. Returns the copy's vertices."""
    if params["cut_mesh"]:
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=p, plane_no=d, clear_outer=True, dist=1e-6 * unit)
    if not bm.faces:
        return []
    border_edges = [e for e in bm.edges if e.is_boundary]
    border = list({v for e in border_edges for v in e.verts})
    dup = bmesh.ops.duplicate(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:])
    vmap = dup["vert_map"]
    copy_verts = [g for g in dup["geom"] if isinstance(g, bmesh.types.BMVert)]
    copy_faces = [g for g in dup["geom"] if isinstance(g, bmesh.types.BMFace)]
    bmesh.ops.transform(bm, matrix=_reflect(p, d), verts=copy_verts)
    bmesh.ops.reverse_faces(bm, faces=copy_faces)
    flip_uvs(bm, copy_faces, int(params["flip_uvs"]))
    mode = int(params["merge_mode"])
    n = d.normalized()
    if mode == MERGE:
        limit = (params["merge_threshold"] * unit if int(params.get("threshold_type", 0)) == 1
                 else auto_threshold(border))
        targets = {}
        for v in border:
            gap = 2.0 * abs((v.co - p).dot(n))
            if gap < limit or gap < 1e-7 * unit:
                v.co = v.co - n * (v.co - p).dot(n)
                targets[vmap[v]] = v
        if targets:
            bmesh.ops.weld_verts(bm, targetmap=targets)
            bm.normal_update()
            limit_angle = math.radians(params["smoothing_angle"])
            merged = set(targets.values())
            for e in bm.edges:
                if e.verts[0] in merged and e.verts[1] in merged and len(e.link_faces) == 2:
                    e.smooth = _face_angle(e) <= limit_angle + 1e-6
    elif mode == BRIDGE:
        for e in border_edges:
            f = e.link_faces[0]
            lp = next(lp for lp in f.loops if lp.edge is e)
            a, b = lp.vert, lp.link_loop_next.vert
            try:
                face = bm.faces.new((b, a, vmap[a], vmap[b]), f)
            except ValueError:
                continue
            face.select = False
        # the joined borders are soft; a bridge edge is hard when the mesh edge running in from its border vertex is
        for e in border_edges:
            e.smooth = True
        for v in border:
            inward = [x for x in v.link_edges if x.other_vert(v) is not vmap[v] and not x.is_boundary
                      and x not in border_edges]
            sharp = any(not x.smooth for x in inward)
            for x in v.link_edges:
                if x.other_vert(v) is vmap[v]:
                    x.smooth = not sharp
        for e in border_edges:
            ce = bm.edges.get((vmap[e.verts[0]], vmap[e.verts[1]]))
            if ce is not None:
                ce.smooth = True
    bm.normal_update()
    return [v for v in copy_verts if v.is_valid]


def build(bm, params, unit, ob=None):
    """The polyMirror node on ``bm`` (``ob``'s mesh, local space). Returns the copy's vertices. Axis Position Object
    mirrors across the object's own axis plane through its pivot (like Maya), the others across a world plane."""
    mw = ob.matrix_world.copy() if ob is not None and int(params["mirror_axis"]) != 1 else Matrix.Identity(4)
    bmesh.ops.transform(bm, matrix=mw, verts=bm.verts[:])
    pivot = mw.translation.copy()
    p, d = plane([v.co for v in bm.verts], pivot, int(params["axis"]), int(params["mirror_axis"]),
                 params["offset"] * unit, int(params["axis_direction"]))
    for el in (*bm.verts, *bm.edges, *bm.faces):
        el.select = False
    made = mirror(bm, p, d, params, unit)
    bmesh.ops.transform(bm, matrix=mw.inverted_safe(), verts=bm.verts[:])
    bm.normal_update()
    return made


def manip_frame(ob, rec):
    """The polyMirror manipulator: on the mirror plane at the object's middle, its arrow along the axis (+) drags
    Offset (one arrow unit = one scene unit)."""
    from . import units
    params = rec.params
    unit = units.maya_unit(bpy.context.scene)
    mw = ob.matrix_world
    pre = rec.pre
    points = ()
    if int(params["mirror_axis"]) == 0:         # the bounding box of the mesh before the mirror
        points = ([mw @ v.co for v in pre.verts] if pre is not None and pre.is_valid
                  else [mw @ Vector(c) for c in ob.bound_box])
    n = Vector((0.0, 0.0, 0.0))
    n[int(params["axis"])] = 1.0
    if int(params["mirror_axis"]) == 1:         # the object's own axis plane
        p = mw @ (n * (params["offset"] * unit))
        n = (mw.to_3x3() @ n).normalized()
    else:
        p, _d = plane(points, mw.translation, int(params["axis"]), int(params["mirror_axis"]),
                      params["offset"] * unit, int(params["axis_direction"]))
    corners = [mw @ Vector(c) for c in ob.bound_box]
    centre = sum(corners, Vector()) / len(corners)
    centre -= n * (centre - p).dot(n)
    return centre, n, 1.0


MIRROR = extrude.add_spec(extrude.Spec(
    'MIRROR', NODE, FIELDS, LABELS, DEFAULTS, KINDS, "offset", "mirror_edit", build, hidden=HIDDEN, manip=HIDDEN,
    with_object=True, choices=CHOICES, frame=manip_frame,
    enabled=lambda params, name: name != "merge_threshold" or int(params.get("merge_mode", MERGE)) == MERGE,
    atomic=True))


class _MirrorProps:
    cut_mesh: BoolProperty(name="Cut Geometry", default=True, options={'SKIP_SAVE'})
    mirror_axis: IntProperty(name="Axis Position", default=2, min=0, max=2, options={'SKIP_SAVE'})
    offset: FloatProperty(name="Offset", default=0.0, precision=4, options={'SKIP_SAVE'})
    axis: IntProperty(name="Axis", default=0, min=0, max=2, options={'SKIP_SAVE'})
    axis_direction: IntProperty(name="Direction", default=1, min=0, max=1, options={'SKIP_SAVE'})
    merge_mode: IntProperty(name="Border", default=1, min=1, max=3, options={'SKIP_SAVE'})
    merge_threshold: FloatProperty(name="Merge Threshold", default=0.001, min=0.0, precision=4,
                                   options={'SKIP_SAVE'})
    smoothing_angle: FloatProperty(name="Smoothing Angle", default=30.0, min=0.0, max=180.0, options={'SKIP_SAVE'})
    flip_uvs: IntProperty(name="Flip UVs", default=0, min=0, max=4, options={'SKIP_SAVE'})
    threshold_type: IntProperty(name="Merge Threshold Type", default=0, min=0, max=1, options={'SKIP_SAVE'})


@undo_steps.no_redo_panel      # no Adjust Last Operation (Maya has none)
class ALLSET_OT_mirror_edit(_MirrorProps, extrude._ExtrudeEdit, bpy.types.Operator):
    """Change the last Mirror (Maya: edit the polyMirror node)"""
    bl_idname = "allset.mirror_edit"
    bl_label = "polyMirror"
    _op = "mirror_edit"


def record(context, objects, params):
    """Mirror each of ``objects`` as a polyMirror node; returns how many were mirrored."""
    from . import units
    unit = units.maya_unit(context.scene)
    done, seen = 0, set()
    for ob in objects:
        if ob.type != 'MESH' or ob.data in seen:
            continue
        seen.add(ob.data)
        if ob.data.users > 1:
            ob.data = ob.data.copy()
        if extrude.record_object(context, ob, MIRROR, params, unit) is not None:
            done += 1
    return done


classes = (ALLSET_OT_mirror_edit,)
