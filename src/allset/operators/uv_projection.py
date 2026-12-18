# SPDX-License-Identifier: GPL-3.0-or-later
"""UV projections: Maya UV > Automatic (``auto_project``: plane choice, shells and their packed layout, with
operators/autoproj_layout.py; ``allset.uv_automatic``) and its editable polyAutoProj node (the ``AUTOPROJ`` spec of
operators/extrude_spec.py, ``allset.uv_automatic_edit``), and UV > Contour Stretch (``allset.uv_contour``: Follow Active
Quads, then 0-1) and UV > Cylindrical / Spherical (``allset.uv_cylindrical`` / ``allset.uv_spherical``,
``round_project``). From object mode they act on every face of the selected meshes (``_ObjectFaces``); in the kit's
UV component mode on the picked UV faces only (``UVPickedFaces``).
"""

import math

import bmesh
import bpy
from bpy.props import EnumProperty, FloatProperty, IntProperty
from mathutils import Vector

from .. import compat, i18n, undo_steps
from . import units
from .uv_islands import _edit_meshes, _with_faces, restore_selection, selection_state


_WHOLE_MESH = []      # non-empty while a command runs on whole meshes picked in object mode


class whole_mesh:
    """While on, projections take every face of the meshes (a command run on an object selection): the UV component
    mode kept for the next edit mode does not narrow it, like Maya, where an object selection is the whole mesh."""

    def __enter__(self):
        _WHOLE_MESH.append(True)
        return self

    def __exit__(self, *exc):
        _WHOLE_MESH.pop()
        return False


class UVPickedFaces:
    """Projections work on faces, like Maya. In the kit's UV component mode (UV Sync Selection off, the UV selection is
    what is picked) the faces are the picked UV faces: with only UVs / UV edges picked no face is projected. Meanwhile
    the mesh selection is those faces; afterwards it is put back. Elsewhere (UV Sync Selection, the 3D View outside UV
    mode, UV Shell picking, a run on whole meshes from object mode) nothing changes."""

    def __init__(self, context):
        self.context = context
        self.saved = []

    def __enter__(self):
        context = self.context
        if context.mode != 'EDIT_MESH' or _WHOLE_MESH:
            return self
        from . import uv_shell_select
        from .uv_components import mesh_selection_wanted
        ts = context.scene.tool_settings
        if mesh_selection_wanted(context) or compat.uv_island_mode(ts) or uv_shell_select.active(context):
            return self
        face_mode = ts.uv_select_mode == 'FACE'
        for ob in _edit_meshes(context):
            bm = bmesh.from_edit_mesh(ob.data)
            uv = bm.loops.layers.uv.active
            keep = [f for f in bm.faces if face_mode and uv is not None and f.select and not f.hide
                    and all(compat.uv_vert_selected(lp, uv) for lp in f.loops)]
            self.saved.append((ob, selection_state(bm)))
            for f in bm.faces:
                f.select_set(False)
            for f in keep:
                f.select_set(True)
            bmesh.update_edit_mesh(ob.data)
        return self

    def __exit__(self, *exc):
        for ob, state in self.saved:
            if ob.mode == 'EDIT':
                restore_selection(bmesh.from_edit_mesh(ob.data), state)
                bmesh.update_edit_mesh(ob.data)
        return False


# --- Automatic / Contour Stretch -------------------

def _maya_shells(faces, k_unit, optimize=True, planes=6):
    """The plane of each face and the shells (autoproj_layout.assign_planes) for one of the plane counts in
    ``autoproj_layout.PLANE_SETS``, fed with the faces in index order and the points in Maya axes and units
    (Blender (x, y, z) = Maya (x, -z, y)). Returns ``[(projector, faces)]``; a projector maps a Blender point to the plane's (u, v)."""
    from . import autoproj_layout
    faces = sorted(faces, key=lambda f: f.index)
    ids = {}
    for f in faces:
        for v in f.verts:
            ids.setdefault(v, len(ids))
    points = [(v.co.x * k_unit, v.co.z * k_unit, -v.co.y * k_unit) for v in ids]
    shells = autoproj_layout.assign_planes(points, [[ids[v] for v in f.verts] for f in faces], optimize=optimize,
                                           planes=planes)
    frames = autoproj_layout.PLANE_SETS[planes].frames
    out = []
    for plane, group in shells:
        _n, mu, mv = frames[plane]
        # Maya (x, y, z) of a Blender point = (x, z, -y): the frame vectors in Blender axes
        u = Vector((mu[0], -mu[2], mu[1])) * k_unit
        v = Vector((mv[0], -mv[2], mv[1])) * k_unit
        out.append(((lambda co, u=u, v=v: (co.dot(u), co.dot(v))), [faces[i] for i in group]))
    return out


def auto_project(bm, uv, faces, planes=6, spacing=0.2, unit=1.0, optimize=True):
    """UV > Automatic on ``faces`` (object space) with its start options: each face takes the plane closest to
    its normal and faces on one plane that share an edge form a shell (``_maya_shells``). Shells are laid out in 0-1
    at one scale with ``spacing`` percent between them ("Into square", operators/autoproj_layout.py). ``unit`` = Blender length of one Maya unit
    (``units.maya_unit``): Maya projects and packs in Maya units. Returns the shell count."""
    from . import autoproj_layout
    faces = [f for f in faces if not f.hide]
    k_unit = 1.0 / (unit or 1.0)
    planes = int(planes) if int(planes) in autoproj_layout.PLANE_SETS else 6
    shells = _maya_shells(faces, k_unit, optimize, planes)
    # Maya's shell order for the layout = ascending lowest face index
    shells.sort(key=lambda s: min(f.index for f in s[1]))
    flat = [{lp: proj(lp.vert.co) for g in group for lp in g.loops} for proj, group in shells]
    if not flat:
        return 0
    lay = autoproj_layout.layout([autoproj_layout.bbox_of(pts.values()) for pts in flat], max(0.0, spacing))
    for i, pts in enumerate(flat):
        for lp, (x, y) in pts.items():
            lp[uv].uv = lay.transform(i, x, y)
    return len(flat)


def fit_unit(loops, uv):
    """Stretch the UVs of ``loops`` to fill 0-1 (Maya Contour Stretch: a strip of faces fills the square)."""
    pts = [lp[uv].uv.copy() for lp in loops]
    if not pts:
        return
    x0, y0 = min(p.x for p in pts), min(p.y for p in pts)
    w = (max(p.x for p in pts) - x0) or 1.0
    h = (max(p.y for p in pts) - y0) or 1.0
    for lp, p in zip(loops, pts):
        lp[uv].uv = ((p.x - x0) / w, (p.y - y0) / h)


class _ObjectFaces:
    """From object mode: the selected meshes in edit mode with every face selected (Maya converts an object selection
    to its faces for UV projections), back to
    object mode afterwards. In edit mode: the meshes in edit mode (``UVPickedFaces`` meanwhile)."""

    def __init__(self, context):
        self.context = context
        self.entered = False
        self.picked = None

    def __enter__(self):
        context = self.context
        if context.mode == 'EDIT_MESH':
            self.picked = UVPickedFaces(context).__enter__()
            return [o for o in context.objects_in_mode_unique_data if o.type == 'MESH']
        meshes = [o for o in context.selected_objects if o.type == 'MESH']
        if not meshes:
            return []
        if context.view_layer.objects.active not in meshes:
            context.view_layer.objects.active = meshes[0]
        bpy.ops.object.mode_set(mode='EDIT')
        self.entered = True
        bpy.ops.mesh.select_mode(type='FACE')
        bpy.ops.mesh.select_all(action='SELECT')
        return [o for o in bpy.context.objects_in_mode_unique_data if o.type == 'MESH']

    def __exit__(self, *exc):
        if self.picked is not None:
            self.picked.__exit__(*exc)
        if self.entered:
            bpy.ops.object.mode_set(mode='OBJECT')
        return False


def _mesh_poll(context):
    if context.mode == 'EDIT_MESH':
        return True
    return context.mode == 'OBJECT' and any(o.type == 'MESH' for o in context.selected_objects)


PLANE_ITEMS = [(n, n, f"{n} projection planes") for n in ("3", "4", "5", "6", "8", "12")]


class ALLSET_OT_uv_automatic(bpy.types.Operator):
    """Project UVs from several planes at once (Maya UV > Automatic): the selected faces, or every face of the
    selected meshes in object mode"""
    bl_idname = "allset.uv_automatic"
    bl_label = "Automatic"
    bl_options = {'REGISTER', 'UNDO'}

    planes: EnumProperty(name="Planes", items=PLANE_ITEMS, default="6")
    spacing: FloatProperty(name="Percentage Space", default=0.2, min=0.0, max=5.0)

    poll = classmethod(lambda cls, context: _mesh_poll(context))

    def execute(self, context):
        n = 0
        from . import extrude
        unit = units.maya_unit(context.scene)
        params = dict(AUTOPROJ.defaults, planes=int(self.planes), percentage_space=self.spacing)
        made = []
        object_mode = context.mode == 'OBJECT'
        with _ObjectFaces(context) as obs:
            for ob in obs:
                bm = bmesh.from_edit_mesh(ob.data)
                if not any(f.select and not f.hide for f in bm.faces):
                    continue
                # the polyAutoProj history node (#150): Channel Box INPUTS / AE, editable values
                if extrude.record_new(context, ob, bm, AUTOPROJ, params, unit) is not None:
                    n += 1
                    made.append(ob)
        if object_mode:
            for ob in made:
                note_object_state(ob)
        if not n:
            self.report({'WARNING'}, "Select faces (or a mesh) to project.")
            return {'CANCELLED'}
        return {'FINISHED'}


# --- polyAutoProj history node (Issue #150) ------------------------------------------------
# Maya's UV > Automatic leaves a polyAutoProj node whose Channel Box INPUTS rows can be edited
# (Planes, Optimize, Layout, Percentage Space, Scale Mode, Layout Method
# after the projection's Translate / Rotate / Scale / Pivot). The kit's node shows the rows it rebuilds with
# (Planes, Optimize = 1 Fewer pieces / 0 Less distortion, Percentage Space); the others stay at their
# defaults (Into square, Uniform, Bounding box, no projection transform). Like the kit's extrude / bevel
# nodes it is the last kit operation on the mesh (operators/extrude_record.py records); a UV > Automatic run from object
# mode stays editable there while the mesh's UVs are the ones it made.

PLANE_COUNTS = (3, 4, 5, 6, 8, 12)


def _build_autoproj(bm, params, unit):
    faces = [f for f in bm.faces if f.select and not f.hide]
    if not faces:
        return []
    planes = min(PLANE_COUNTS, key=lambda n: abs(n - int(round(params["planes"]))))
    uv = bm.loops.layers.uv.verify()
    auto_project(bm, uv, faces, planes, max(0.0, params["percentage_space"]), unit,
                 optimize=int(round(params["optimize"])) >= 1)
    return list({v for f in faces for v in f.verts})


def _uv_state(me):
    import numpy as np
    layer = me.uv_layers.active
    if layer is None:
        return None
    a = np.empty(len(layer.data) * 2, dtype=np.float32)
    layer.data.foreach_get("uv", a)
    return (len(me.vertices), len(me.polygons), layer.name, hash(a.tobytes()))


def note_object_state(ob):
    """Remember the UVs a UV projection (Automatic, Planar, Cylindrical, Spherical) left on ``ob`` (object mode): its
    node stays while they are unchanged."""
    from . import extrude
    rec = extrude.RECORDS.get(ob.name)
    if rec is not None and rec.spec.pre_uv:
        rec.object_state = _uv_state(ob.data)


def object_state_ok(ob, rec):
    st = getattr(rec, "object_state", None)
    return st is not None and st == _uv_state(ob.data)


def _autoproj_spec():
    from . import extrude
    return extrude.add_spec(extrude.Spec(
        'AUTOPROJ', "polyAutoProj", ("planes", "optimize", "percentage_space"),
        {"planes": "Planes", "optimize": "Optimize", "percentage_space": "Percentage Space"},
        {"planes": 6, "optimize": 1.0, "percentage_space": 0.2},
        {"planes": "INT", "optimize": "NONE", "percentage_space": "NONE"},
        None, "uv_automatic_edit", _build_autoproj, in_view=False, object_check=object_state_ok,
        object_note=note_object_state, pre_uv=True))


AUTOPROJ = _autoproj_spec()


@undo_steps.no_redo_panel      # no Adjust Last Operation (Maya has none)
class ALLSET_OT_uv_automatic_edit(bpy.types.Operator):
    """Change the last UV > Automatic (Maya: edit the polyAutoProj node). Blender keeps no history, so only the
    last one can be changed"""
    bl_idname = "allset.uv_automatic_edit"
    bl_label = "polyAutoProj"
    bl_options = {'REGISTER', 'UNDO'}

    planes: IntProperty(name="Planes", default=6, min=3, max=12, options={'SKIP_SAVE'})
    optimize: FloatProperty(name="Optimize", default=1.0, min=0.0, max=1.0, options={'SKIP_SAVE'},
                            description="1 = Fewer pieces, 0 = Less distortion")
    percentage_space: FloatProperty(name="Percentage Space", default=0.2, min=0.0, max=5.0, options={'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return context.mode in {'EDIT_MESH', 'OBJECT'}

    def execute(self, context):
        from . import extrude
        unit = units.maya_unit(context.scene)
        params = {"planes": self.planes, "optimize": self.optimize, "percentage_space": self.percentage_space}
        if context.mode == 'EDIT_MESH':
            done = 0
            for ob in context.objects_in_mode_unique_data:
                rec = extrude.RECORDS.get(ob.name)
                if rec is not None and rec.spec is AUTOPROJ and rec.pre is not None and (
                        rec.live or extrude.current(ob) is not None):
                    done += bool(extrude.run(ob, rec, params, unit))
            return {'FINISHED'} if done else {'CANCELLED'}
        ob = context.active_object
        rec = extrude.object_record(ob)
        if rec is None or rec.spec is not AUTOPROJ:
            return {'CANCELLED'}
        sel = list(context.selected_objects)
        for o in sel:
            o.select_set(o == ob)
        bpy.ops.object.mode_set(mode='EDIT')
        try:
            ok = extrude.run(ob, rec, params, unit)
        finally:
            bpy.ops.object.mode_set(mode='OBJECT')
            for o in sel:
                o.select_set(True)
        note_object_state(ob)
        return {'FINISHED'} if ok else {'CANCELLED'}


# --- Planar / Cylindrical / Spherical projection nodes (Issues #442, #748) ----------------------------
# The three projections are worked out from the attributes of Maya's polyPlanarProj / polyCylProj / polySphProj
# nodes (``params``, keys = PROJ_FIELDS; lengths in Maya units, angles in degrees, positions in Maya's Y-up axes):
# a point goes into the projection's own axes, l = R(rotate, XYZ order)^T (p - projection centre); Planar takes
# (l.x / width, l.y / height), Cylindrical (angle around l.y from l.z / horizontal sweep, l.y / height), Spherical
# (the same angle, the angle up from the l.xz plane / vertical sweep); then image scale, the rotation angle
# (counter-clockwise) and the image centre place it in UV space.
#
# UV > Cylindrical / Spherical start on the centre of the selection's world bounding box with the axis along the
# scene's up axis and the 3D View's angle playing no part: a half turn spans one UV tile (horizontal sweep 180), the
# front (Maya +Z = Blender -Y) in the middle of the tile. Cylindrical spans the tile's height over the selection's
# height; Spherical spans one tile over a quarter turn up or down (vertical sweep 90), the equator in the middle.

PLANAR, CYLINDRICAL, SPHERICAL = 'PLANAR', 'CYLINDRICAL', 'SPHERICAL'

_COMMON_FIELDS = ("projection_center_x", "projection_center_y", "projection_center_z", "rotate_x", "rotate_y",
                  "rotate_z")
_IMAGE_FIELDS = ("image_center_x", "image_center_y", "image_scale_u", "image_scale_v", "rotation_angle")
PROJ_FIELDS = {
    PLANAR: _COMMON_FIELDS + ("projection_width", "projection_height") + _IMAGE_FIELDS,
    CYLINDRICAL: _COMMON_FIELDS + ("projection_horizontal_sweep", "projection_height") + _IMAGE_FIELDS,
    SPHERICAL: _COMMON_FIELDS + ("projection_horizontal_sweep", "projection_vertical_sweep") + _IMAGE_FIELDS,
}
_IMAGE_START = {"image_center_x": 0.5, "image_center_y": 0.5, "image_scale_u": 1.0, "image_scale_v": 1.0,
                "rotation_angle": 0.0}

HORIZONTAL_SWEEP = 180.0
VERTICAL_SWEEP = 90.0


def to_maya(p, unit=1.0):
    """A Blender scene position in Maya's Y-up axes and length units."""
    return Vector((p.x, p.z, -p.y)) / unit


def from_maya(p, unit=1.0):
    return Vector((p[0], -p[2], p[1])) * unit


def _rotation(params):
    from mathutils import Euler
    return Euler([math.radians(params[k]) for k in ("rotate_x", "rotate_y", "rotate_z")], 'XYZ').to_matrix()


def _frame_rotation(u, v, n):
    """rotate_x / y / z (degrees) of a projection whose own X / Y / Z axes are the Blender directions u / v / n."""
    from mathutils import Matrix
    m = Matrix([to_maya(u), to_maya(v), to_maya(n)]).transposed()
    return {k: math.degrees(a) for k, a in zip(("rotate_x", "rotate_y", "rotate_z"), m.to_euler('XYZ'))}


def _bbox(points):
    lo = Vector([min(p[i] for p in points) for i in range(3)])
    hi = Vector([max(p[i] for p in points) for i in range(3)])
    return lo, hi


def planar_frame(normal):
    """The projection's U / V directions for a plane of ``normal`` (Blender axes): U = the world axis most
    perpendicular to the normal, flattened onto the plane, so a face looking along Z gets U = X and V = Y."""
    n = Vector(normal).normalized() if Vector(normal).length > 1e-9 else Vector((0, 0, 1))
    axis = min((Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))), key=lambda a: abs(a.dot(n)))
    u = (axis - n * axis.dot(n)).normalized()
    return u, n.cross(u).normalized(), n


def planar_start(points, normal, unit=1.0):
    """Planar node attributes fitting ``points`` (Blender scene positions) on the plane of ``normal`` in 0-1 keeping
    the aspect ratio: the longer side spans 0-1 and the shorter side is centred on 0.5."""
    u, v, n = planar_frame(normal)
    flat = [(p.dot(u), p.dot(v)) for p in points]
    x0, x1 = min(f[0] for f in flat), max(f[0] for f in flat)
    y0, y1 = min(f[1] for f in flat), max(f[1] for f in flat)
    size = max(x1 - x0, y1 - y0) or 1.0
    lo, hi = _bbox(points)
    c = u * (x0 + x1) / 2 + v * (y0 + y1) / 2 + n * ((lo + hi) / 2).dot(n)
    mc = to_maya(c, unit)
    params = {"projection_center_x": mc.x, "projection_center_y": mc.y, "projection_center_z": mc.z,
              "projection_width": size / unit, "projection_height": size / unit}
    params.update(_frame_rotation(u, v, n))
    params.update(_IMAGE_START)
    return params


def round_start(points, spherical=False, unit=1.0):
    """Cylindrical / Spherical node attributes for ``points`` (Blender scene positions): centre of their bounding box,
    axis along the scene's up axis, Cylindrical height = their height."""
    lo, hi = _bbox(points)
    mc = to_maya((lo + hi) / 2, unit)
    height = hi.z - lo.z
    params = {"projection_center_x": mc.x, "projection_center_y": mc.y, "projection_center_z": mc.z,
              "rotate_x": 0.0, "rotate_y": 0.0, "rotate_z": 0.0, "projection_horizontal_sweep": HORIZONTAL_SWEEP}
    if spherical:
        params["projection_vertical_sweep"] = VERTICAL_SWEEP
    else:
        # a flat selection has no height: every point sits on the middle row
        params["projection_height"] = height / unit if height > max((hi - lo).length, 1e-9) * 1e-6 else 0.0
    params.update(_IMAGE_START)
    return params


def _to_local(params, unit):
    rt = _rotation(params).transposed()
    c = Vector([params[k] for k in ("projection_center_x", "projection_center_y", "projection_center_z")])
    return lambda p: rt @ (to_maya(p, unit) - c)


def _to_image(params):
    """(du, dv) -> UV: image scale, then the rotation angle (counter-clockwise), then the image centre."""
    g = math.radians(params["rotation_angle"])
    cg, sg = math.cos(g), math.sin(g)
    su, sv = params["image_scale_u"], params["image_scale_v"]
    cu, cv = params["image_center_x"], params["image_center_y"]

    def image(du, dv):
        du *= su
        dv *= sv
        return cu + cg * du - sg * dv, cv + sg * du + cg * dv
    return image


def _planar_uv(p, params):
    w, h = params["projection_width"], params["projection_height"]
    return p.x / w if w else 0.0, p.y / h if h else 0.0


def planar_point_uvs(points, params, unit=1.0):
    """Planar UVs of Blender scene positions ``points``."""
    local, image = _to_local(params, unit), _to_image(params)
    return [image(*_planar_uv(local(p), params)) for p in points]


def project(kind, faces, uv, matrix, params, unit=1.0):
    """UVs on ``faces`` (of a mesh with world ``matrix``) from projection node attributes ``params``. Around a
    Cylindrical / Spherical axis a point on the axis has angle 0 (the image centre's column, like Maya) and a face
    keeps its corners within half a turn of its own centre, so faces across the back seam stay whole."""
    faces = [f for f in faces if not f.hide]
    if not faces:
        return 0
    to_local, image = _to_local(params, unit), _to_image(params)
    local = {v: to_local(matrix @ v.co) for f in faces for v in f.verts}
    if kind == PLANAR:
        for f in faces:
            for lp in f.loops:
                lp[uv].uv = image(*_planar_uv(local[lp.vert], params))
        return len(faces)
    lo, hi = _bbox(list(local.values()))
    tiny = max((hi - lo).length, 1e-9) * 1e-6
    hsweep = math.radians(params["projection_horizontal_sweep"]) or 1e-9
    height = params.get("projection_height", 0.0)
    vsweep = math.radians(params.get("projection_vertical_sweep", 0.0)) or 1e-9
    for f in faces:
        corners = [local[v] for v in f.verts]
        mid = sum(corners, Vector()) / len(corners)
        ref = math.atan2(mid.x, mid.z)                   # 0 at the front, a quarter turn at +X
        for lp in f.loops:
            p = local[lp.vert]
            r = math.hypot(p.x, p.z)
            phi = math.atan2(p.x, p.z) if r > tiny else 0.0
            phi += 2 * math.pi * math.floor((ref + math.pi - phi) / (2 * math.pi))
            if kind == SPHERICAL:
                dv = math.atan2(p.y, r) / vsweep
            else:
                dv = p.y / height if abs(height) > 1e-12 else 0.0
            lp[uv].uv = image(phi / hsweep, dv)
    return len(faces)


def round_project(faces, uv, matrix, spherical=False, unit=1.0):
    """UV > Cylindrical (or Spherical) on ``faces`` with the start attributes for the world bounding box of their
    vertices. Returns (faces projected, params)."""
    faces = [f for f in faces if not f.hide]
    if not faces:
        return 0, None
    params = round_start([matrix @ v.co for f in faces for v in f.verts], spherical, unit)
    return project(SPHERICAL if spherical else CYLINDRICAL, faces, uv, matrix, params, unit), params


# --- polyPlanarProj / polyCylProj / polySphProj history nodes (Issue #748) ----------------------------------------
# Like Maya, a Planar / Cylindrical / Spherical projection leaves a node whose Channel Box INPUTS rows (Maya's rows in
# Maya's order) change the projection: typing a value projects the same faces again from the mesh before it. Like the
# kit's other nodes it is the last kit operation on the mesh (operators/extrude_record.py).

PROJ_LABELS = {
    "projection_center_x": i18n.mark("Projection Center X"), "projection_center_y": i18n.mark("Projection Center Y"),
    "projection_center_z": i18n.mark("Projection Center Z"),
    "rotate_x": i18n.mark("Rotate X"), "rotate_y": i18n.mark("Rotate Y"), "rotate_z": i18n.mark("Rotate Z"),
    "projection_width": i18n.mark("Projection Width"), "projection_height": i18n.mark("Projection Height"),
    "projection_horizontal_sweep": i18n.mark("Projection Horizontal Sweep"),
    "projection_vertical_sweep": i18n.mark("Projection Vertical Sweep"),
    "image_center_x": i18n.mark("Image Center X"), "image_center_y": i18n.mark("Image Center Y"),
    "image_scale_u": i18n.mark("Image Scale U"), "image_scale_v": i18n.mark("Image Scale V"),
    "rotation_angle": i18n.mark("Rotation Angle"),
}
PROJ_DEFAULTS = dict({f"projection_center_{a}": 0.0 for a in "xyz"}, **{f"rotate_{a}": 0.0 for a in "xyz"},
                     projection_width=1.0, projection_height=1.0, projection_horizontal_sweep=HORIZONTAL_SWEEP,
                     projection_vertical_sweep=VERTICAL_SWEEP, **_IMAGE_START)
_SHAPE_ROWS = {PLANAR: ("projection_width", "projection_height"),
               CYLINDRICAL: ("projection_horizontal_sweep", "projection_height"),
               SPHERICAL: ("projection_horizontal_sweep", "projection_vertical_sweep")}


def proj_rows(kind):
    """The node's Channel Box rows in Maya's order."""
    return (*_COMMON_FIELDS[:3], "image_center_x", "image_center_y", *_COMMON_FIELDS[3:], *_SHAPE_ROWS[kind],
            "image_scale_u", "image_scale_v", "rotation_angle")


def _proj_build(kind):
    def build(bm, params, unit, ob=None):
        faces = [f for f in bm.faces if f.select and not f.hide]
        if not faces:
            return []
        project(kind, faces, bm.loops.layers.uv.verify(), ob.matrix_world, params, unit)
        return list({v for f in faces for v in f.verts})
    return build


def _proj_preview(kind):
    def preview(ob, rec, params, unit):
        """A manipulator drag: only the projected faces' UVs change, so write them in place (edit mode)."""
        bm = bmesh.from_edit_mesh(ob.data)
        faces = [f for f in bm.faces if f.select and not f.hide]
        if not faces:
            return False
        project(kind, faces, bm.loops.layers.uv.verify(), ob.matrix_world, params, unit)
        bmesh.update_edit_mesh(ob.data, loop_triangles=False, destructive=False)
        return True
    return preview


def _proj_spec(kind, node, edit_op):
    from . import extrude
    rows = proj_rows(kind)
    # like Maya: only the projection manipulator shows (ui/projection_manipulator.py), no In-View Editor box
    return extrude.add_spec(extrude.Spec(
        kind + "PROJ", node, rows, {f: PROJ_LABELS[f] for f in rows}, {f: PROJ_DEFAULTS[f] for f in rows},
        {f: "NONE" for f in rows}, None, edit_op, _proj_build(kind), in_view=True, box=False,
        object_check=object_state_ok, object_note=note_object_state, pre_uv=True, with_object=True,
        preview=_proj_preview(kind)))


PROJ_SPECS = {PLANAR: _proj_spec(PLANAR, "polyPlanarProj", "uv_planar_edit"),
              CYLINDRICAL: _proj_spec(CYLINDRICAL, "polyCylProj", "uv_cylindrical_edit"),
              SPHERICAL: _proj_spec(SPHERICAL, "polySphProj", "uv_spherical_edit")}


def _proj_edit_operators():
    from .poly_nodes import edit_operator
    return (edit_operator(PROJ_SPECS[PLANAR], "UV > Planar"),
            edit_operator(PROJ_SPECS[CYLINDRICAL], "UV > Cylindrical"),
            edit_operator(PROJ_SPECS[SPHERICAL], "UV > Spherical"))


PROJ_EDIT_OPERATORS = _proj_edit_operators()


def record_projection(context, kind, params_of):
    """Project the selected faces (from object mode: every face of the selected meshes) with ``kind``'s node:
    ``params_of(ob, faces, unit)`` -> its start attributes. Returns how many meshes got one."""
    from . import extrude
    unit = units.maya_unit(context.scene)
    made = []
    object_mode = context.mode == 'OBJECT'
    with _ObjectFaces(context) as obs:
        for ob in obs:
            bm = bmesh.from_edit_mesh(ob.data)
            faces = [f for f in bm.faces if f.select and not f.hide]
            if faces and extrude.record_new(context, ob, bm, PROJ_SPECS[kind], params_of(ob, faces, unit),
                                            unit) is not None:
                made.append(ob)
    if object_mode:
        for ob in made:
            note_object_state(ob)
        active = context.view_layer.objects.active
        if active in made:      # like Maya, the node's manipulator shows right away (T in object mode)
            extrude.SHOWN.clear()
            extrude.SHOWN["ob"] = active.name
    return len(made)


class _RoundProjection:
    bl_options = {'REGISTER', 'UNDO'}
    spherical = False

    poll = classmethod(lambda cls, context: _mesh_poll(context))

    def execute(self, context):
        spherical = self.spherical
        done = record_projection(
            context, SPHERICAL if spherical else CYLINDRICAL,
            lambda ob, faces, unit: round_start([ob.matrix_world @ v.co for f in faces for v in f.verts],
                                                spherical, unit))
        if not done:
            self.report({'WARNING'}, "Select faces (or a mesh) to project.")
            return {'CANCELLED'}
        return {'FINISHED'}


class ALLSET_OT_uv_cylindrical(_RoundProjection, bpy.types.Operator):
    """Project UVs from a cylinder around the scene's up axis, centred on the selection (Maya UV > Cylindrical):
    the selected faces, or every face of the selected meshes in object mode"""
    bl_idname = "allset.uv_cylindrical"
    bl_label = "Cylindrical"


class ALLSET_OT_uv_spherical(_RoundProjection, bpy.types.Operator):
    """Project UVs from a sphere around the scene's up axis, centred on the selection (Maya UV > Spherical):
    the selected faces, or every face of the selected meshes in object mode"""
    bl_idname = "allset.uv_spherical"
    bl_label = "Spherical"
    spherical = True


class ALLSET_OT_uv_contour(bpy.types.Operator):
    """Lay the selected faces out along their quad grid and stretch them to fill 0-1 (Maya UV > Contour Stretch;
    Blender Follow Active Quads): every face of the selected meshes in object mode"""
    bl_idname = "allset.uv_contour"
    bl_label = "Contour Stretch"
    bl_options = {'REGISTER', 'UNDO'}

    poll = classmethod(lambda cls, context: _mesh_poll(context))

    def execute(self, context):
        done = 0
        with _ObjectFaces(context) as obs:
            for ob in obs:
                bm = bmesh.from_edit_mesh(ob.data)
                uv = bm.loops.layers.uv.verify()
                faces = [f for f in bm.faces if f.select and not f.hide]
                quads = [f for f in faces if len(f.verts) == 4]
                if not quads:
                    continue
                if bm.faces.active not in quads:
                    bm.faces.active = quads[0]
                bmesh.update_edit_mesh(ob.data)
                with context.temp_override(active_object=ob, object=ob, edit_object=ob,
                                           objects_in_mode=[ob], objects_in_mode_unique_data=[ob]):
                    try:
                        _with_faces(context, ob, faces, lambda: bpy.ops.uv.follow_active_quads(mode='LENGTH_AVERAGE'))
                    except RuntimeError:
                        continue
                bm = bmesh.from_edit_mesh(ob.data)
                uv = bm.loops.layers.uv.verify()
                fit_unit([lp for f in bm.faces if f.select and not f.hide for lp in f.loops], uv)
                bmesh.update_edit_mesh(ob.data)
                done += 1
        if not done:
            self.report({'WARNING'}, "Select quad faces (or a mesh) for Contour Stretch.")
            return {'CANCELLED'}
        return {'FINISHED'}
