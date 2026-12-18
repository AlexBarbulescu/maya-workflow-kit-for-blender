# SPDX-License-Identifier: GPL-3.0-or-later
"""Maya's projection manipulator of a polyPlanarProj / polyCylProj / polySphProj node (UV > Planar / Cylindrical /
Spherical, issue #748) as a 3D gizmo group (``ALLSET_GGT_projection``) and its drag operator
(``allset.projection_drag``).

Like Maya it shows right after the projection (and on T while the projected faces are selected) in one of two modes;
a click on its red cross switches between them:
- shape handles (first): the projection's outline - Planar rectangle, Cylindrical / Spherical sweep outline - with
  corner handles (both size values together), side handles (one size value each), Planar's centre handle (moves the
  projection in its plane) and the Cylindrical / Spherical turn rings (Rotate about the projection's own axes);
- transform handles: Move arrows and plane handles on the projection's own axes, a centre handle that moves in the
  view plane and a ring that turns the projection about the view axis.
The image values (Image Center / Scale, Rotation Angle) have no handle, like Maya's: Channel Box only.

Handles are drawn and picked on screen; ``layout`` lists them (pure geometry, tests run it headless).
Related: operators/uv_projection.py (the nodes), in_view_target.py (which node shows), extrude_manipulator.py.
"""

import math

import bpy
import gpu
from bpy.props import IntProperty
from bpy_extras import view3d_utils
from gpu_extras.batch import batch_for_shader
from mathutils import Matrix, Vector, geometry

from . import manipulator
from ..operators import extrude, move_component, units, uv_projection
from .in_view_target import _redraw, _scale, record, target

KINDS = {spec.kind: kind for kind, spec in uv_projection.PROJ_SPECS.items()}

GREY = (0.55, 0.55, 0.55)
CYAN = (0.0, 0.75, 0.98)            # corner handles
CENTRE = (100 / 255, 220 / 255, 1.0)  # centre handle, view ring
RED = (1.0, 0.0, 0.0)
GREEN = (0.0, 1.0, 0.0)
YELLOW = (1.0, 1.0, 0.0)
CUBE_PX = 5.0           # half size of a handle square (x UI scale)
CROSS_PX = 8.0          # half size of the mode switch's cross
TOGGLE_DROP_PX = 18.0   # Cylindrical / Spherical: the switch sits this far below the front point on screen
PICK_PX = 8.0           # a press this close to a handle (x UI scale) grabs it
CLICK_PX = 3.0
ARC_STEPS = 48
POOL = 12               # pickable handle gizmos


def proj_target(context, shown=True):
    """(object, record) of a shown projection node, else (None, None); ``shown=False``: the edited one (a drag)."""
    ob, rec = record(context) if shown else target(context)
    if rec is None or getattr(rec.spec, "kind", None) not in KINDS:
        return None, None
    return ob, rec


def mode(rec):
    """'SHAPE' or 'MOVE' (the red cross switches): a display state on the record, a new node starts on 'SHAPE'."""
    return getattr(rec, "proj_mode", 'SHAPE')


def frame(params, unit):
    """(world centre, [world unit X, Y, Z] of the projection's own axes) in Blender axes."""
    c = uv_projection.from_maya([params[f"projection_center_{a}"] for a in "xyz"], unit)
    r = uv_projection._rotation(params)
    return c, [uv_projection.from_maya(r.col[i]).normalized() for i in range(3)]


def _points(ob):
    """World positions of the vertices of the projected faces (object mode: the whole mesh)."""
    mw = ob.matrix_world
    if ob.mode == 'EDIT':
        import bmesh
        bm = bmesh.from_edit_mesh(ob.data)
        return [mw @ v.co for f in bm.faces if f.select and not f.hide for v in f.verts]
    return [mw @ v.co for v in ob.data.vertices]


def radius(ob, rec, params, unit):
    """World radius of the Cylindrical / Spherical outline: the farthest projected point from the axis (Cylindrical)
    or the centre (Spherical). Cached on the record while the centre and rotation stay."""
    key = (ob.mode, tuple(round(params[f], 6) for f in uv_projection._COMMON_FIELDS))
    cached = getattr(rec, "proj_radius", None)
    if cached is not None and cached[0] == key:
        return cached[1]
    c, (x, y, _z) = frame(params, unit)
    r = 0.0
    for p in _points(ob):
        d = p - c
        if KINDS[rec.spec.kind] == uv_projection.CYLINDRICAL:
            d = d - y * d.dot(y)
        r = max(r, d.length)
    r = r or unit
    rec.proj_radius = (key, r)
    return r


def _round_point(kind, c, axes, r, theta, other):
    """World point of a Cylindrical (``other`` = height along the axis) / Spherical (``other`` = latitude) outline
    at longitude ``theta`` (0 = the projection's front, +Z)."""
    x, y, z = axes
    if kind == uv_projection.CYLINDRICAL:
        return c + (x * math.sin(theta) + z * math.cos(theta)) * r + y * other
    return c + ((x * math.sin(theta) + z * math.cos(theta)) * math.cos(other) + y * math.sin(other)) * r


def shape_points(kind, params, unit, r=1.0):
    """{handle name: world point} of the shape handles and [world polylines] of the outline (pure)."""
    c, axes = frame(params, unit)
    x, y, z = axes
    pts, lines = {}, []
    if kind == uv_projection.PLANAR:
        w, h = params["projection_width"] * unit / 2, params["projection_height"] * unit / 2

        def at(sx, sy):
            return c + x * (sx * w) + y * (sy * h)
        lines.append([at(-1, -1), at(1, -1), at(1, 1), at(-1, 1), at(-1, -1)])
        pts.update({"C++": at(1, 1), "C-+": at(-1, 1), "C+-": at(1, -1), "W+": at(1, 0), "W-": at(-1, 0),
                    "H+": at(0, 1), "H-": at(0, -1), "M": c, "T": at(-1, -1)})
        return pts, lines
    hs = math.radians(params["projection_horizontal_sweep"]) / 2
    if kind == uv_projection.CYLINDRICAL:
        lo, hi = -params["projection_height"] * unit / 2, params["projection_height"] * unit / 2
    else:
        hi = math.radians(params["projection_vertical_sweep"]) / 2
        lo = -hi

    def at(theta, other):
        return _round_point(kind, c, axes, r, theta, other)
    thetas = [-hs + 2 * hs * i / ARC_STEPS for i in range(ARC_STEPS + 1)]
    for other in (lo, hi):
        lines.append([at(t, other) for t in thetas])
    for t in (-hs, hs):
        if kind == uv_projection.CYLINDRICAL:
            lines.append([at(t, lo), at(t, hi)])
        else:
            lines.append([at(t, lo + (hi - lo) * i / ARC_STEPS) for i in range(ARC_STEPS + 1)])
    pts.update({"C++": at(hs, hi), "C-+": at(-hs, hi), "C+-": at(hs, lo), "C--": at(-hs, lo),
                "S+": at(hs, 0.0), "S-": at(-hs, 0.0), "V+": at(0.0, hi), "V-": at(0.0, lo), "T": at(0.0, 0.0)})
    return pts, lines


def ring_points(c, axes, i, r, steps=ARC_STEPS * 2):
    """World circle of radius ``r`` round local axis ``i``, parameter α turning right-handed about it."""
    u, v = axes[(i + 1) % 3], axes[(i + 2) % 3]
    return [c + (u * math.cos(a) + v * math.sin(a)) * r
            for a in (2 * math.pi * k / steps for k in range(steps + 1))]


# handle name -> (role, data, colour) of the shape handles; the fields a size handle drives are in ``SIZE_FIELDS``
SHAPE_ROLES = {
    "C++": ('CORNER', None, CYAN), "C-+": ('CORNER', None, CYAN), "C+-": ('CORNER', None, CYAN),
    "C--": ('CORNER', None, CYAN),
    "W+": ('SIZE', "projection_width", RED), "W-": ('SIZE', "projection_width", RED),
    "H+": ('SIZE', "projection_height", GREEN), "H-": ('SIZE', "projection_height", GREEN),
    "S+": ('SIZE', "projection_horizontal_sweep", RED), "S-": ('SIZE', "projection_horizontal_sweep", RED),
    "V+": ('SIZE', None, GREEN), "V-": ('SIZE', None, GREEN),
    "M": ('MOVE_PLANE', (0, 1), CENTRE),
}
LIMITS = {"projection_horizontal_sweep": (0.0, 360.0), "projection_vertical_sweep": (0.0, 180.0),
          "projection_width": (0.0, None), "projection_height": (0.0, None)}


def _v_field(kind):
    return "projection_height" if kind == uv_projection.CYLINDRICAL else "projection_vertical_sweep"


def _to2d(region, rv3d, p):
    q = view3d_utils.location_3d_to_region_2d(region, rv3d, p)
    return None if q is None else (q.x, q.y)


def _px_world(region, rv3d, c):
    """World length of one screen px at ``c``."""
    c2 = view3d_utils.location_3d_to_region_2d(region, rv3d, c)
    if c2 is None:
        return None
    return (view3d_utils.region_2d_to_location_3d(region, rv3d, c2 + Vector((1.0, 0.0)), c) - c).length


def layout(context, ob, rec):
    """[{name, role, data, colour, kind, pts (region px), world}] of the shown manipulator: pickable handles first
    (in pick order: the mode switch first), then the outline (role None)."""
    region, rv3d = context.region, context.region_data
    if region is None or rv3d is None:
        return []
    kind = KINDS[rec.spec.kind]
    unit = units.maya_unit(context.scene)
    params = rec.params
    c, axes = frame(params, unit)
    c2 = _to2d(region, rv3d, c)
    px = _px_world(region, rv3d, c)
    if c2 is None or px is None:
        return []
    s = _scale() or 1.0
    out, outline = [], []
    r = radius(ob, rec, params, unit) if kind != uv_projection.PLANAR else 1.0
    pts, lines = shape_points(kind, params, unit, r)
    t2 = _to2d(region, rv3d, pts["T"])
    if t2 is not None:
        if kind != uv_projection.PLANAR:
            t2 = (t2[0], t2[1] - TOGGLE_DROP_PX * s)
        out.append({"name": "T", "role": 'TOGGLE', "data": None, "kind": 'CROSS', "pts": [t2],
                    "colour": RED if mode(rec) == 'SHAPE' else manipulator.ACTIVE, "world": pts["T"]})
    if mode(rec) == 'SHAPE':
        for name, p in pts.items():
            if name == "T":
                continue
            role, data, colour = SHAPE_ROLES[name]
            if role == 'SIZE' and data is None:
                data = _v_field(kind)
            q = _to2d(region, rv3d, p)
            if q is not None:
                out.append({"name": name, "role": role, "data": data, "kind": 'CUBE', "pts": [q], "colour": colour,
                            "world": p})
        if kind != uv_projection.PLANAR:
            # rings: Rotate about the projection's own Y (red, round its equator) - and X on a Spherical (green)
            for i, colour in ((1, RED), (0, GREEN)) if kind == uv_projection.SPHERICAL else ((1, RED),):
                ring = [_to2d(region, rv3d, p) for p in ring_points(c, axes, i, r)]
                if all(q is not None for q in ring):
                    out.append({"name": "R" + "XYZ"[i], "role": 'RING', "data": i, "kind": 'LINE', "pts": ring,
                                "colour": colour, "radius": r})
        for line in lines:
            q = [_to2d(region, rv3d, p) for p in line]
            if all(p is not None for p in q):
                outline.append({"name": "", "role": None, "data": None, "kind": 'LINE', "pts": q, "colour": GREY})
        return out + outline
    # transform handles: arrows, plane handles, centre, view ring (sizes of the kit's other manipulators)
    from .extrude_manipulator import CENTER_HALF, CONE_TIP, PLANE_AT, PLANE_HALF, VIEW_RING_R, unit_px
    u = unit_px(context)
    colours = manipulator.axis_colours()
    for i, a in enumerate("XYZ"):
        tip = _to2d(region, rv3d, c + axes[i] * (CONE_TIP * u * px))
        if tip is not None:
            out.append({"name": "A" + a, "role": 'MOVE_AXIS', "data": i, "kind": 'ARROW', "pts": [c2, tip],
                        "colour": colours[a]})
    for i, j, n in ((0, 1, 'Z'), (1, 2, 'X'), (0, 2, 'Y')):
        q = _to2d(region, rv3d, c + (axes[i] + axes[j]) * (PLANE_AT * u * px))
        if q is not None:
            out.append({"name": "P" + n, "role": 'MOVE_PLANE', "data": (i, j), "kind": 'SQUARE', "pts": [q],
                        "colour": colours[n], "half": PLANE_HALF * u})
    out.append({"name": "MV", "role": 'MOVE_VIEW', "data": None, "kind": 'OUTLINE', "pts": [c2], "colour": CENTRE,
                "half": CENTER_HALF * u})
    rr = VIEW_RING_R * u
    out.append({"name": "VR", "role": 'VIEW_RING', "data": None, "kind": 'LINE', "colour": CENTRE,
                "pts": [(c2[0] + rr * math.cos(a), c2[1] + rr * math.sin(a))
                        for a in (2 * math.pi * k / 64 for k in range(65))]})
    for line in lines:
        q = [_to2d(region, rv3d, p) for p in line]
        if all(p is not None for p in q):
            outline.append({"name": "", "role": None, "data": None, "kind": 'LINE', "pts": q, "colour": GREY})
    return out + outline


def _dist(entry, m):
    """Screen distance from ``m`` to the handle (0 inside a square)."""
    pts = entry["pts"]
    if entry["kind"] in ('LINE', 'ARROW'):
        best = None
        for a, b in zip(pts, pts[1:]):
            a, b = Vector(a), Vector(b)
            ab = b - a
            t = 0.0 if ab.length_squared < 1e-12 else max(0.0, min(1.0, (m - a).dot(ab) / ab.length_squared))
            d = (a + ab * t - m).length
            best = d if best is None else min(best, d)
        return best if best is not None else 1e9
    d = (Vector(pts[0]) - m).length
    half = entry.get("half")
    return max(0.0, d - half) if half else d


def pick(entries, mouse, reach):
    """Index of the handle ``mouse`` grabs (the nearest within ``reach``; the switch and point handles win over the
    rings and arrows they sit on), or -1."""
    m = Vector(mouse)
    best = (-1, None)
    for i, e in enumerate(entries):
        if e["role"] is None:
            continue
        d = _dist(e, m)
        if d > reach:
            continue
        rank = (0 if e["kind"] in ('CROSS', 'CUBE', 'SQUARE') else 1, d)
        if best[1] is None or rank < best[1]:
            best = (i, rank)
    return best[0]


def handles_hit(context, region, rv3d, mouse, reach):
    """True when ``mouse`` is on a shown projection handle (the pre-selection gizmo declines there)."""
    ob, rec = proj_target(context)
    if rec is None:
        return False
    return pick(layout(context, ob, rec), mouse, reach) >= 0


_LAYOUT = {}        # region pointer -> the layout drawn last (plain data)


def _ortho(region):
    w, h = region.width, region.height
    return Matrix(((2 / w, 0, 0, -1), (0, 2 / h, 0, -1), (0, 0, -1, 0), (0, 0, 0, 1)))


def _draw_entry(e, colour, s, region):
    pts = e["pts"]
    gpu.state.blend_set('ALPHA')
    if e["kind"] in ('LINE', 'ARROW', 'CROSS', 'OUTLINE'):
        sh = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
        sh.uniform_float("viewportSize", (region.width, region.height))
        sh.uniform_float("lineWidth", 1.5 * s)
        sh.uniform_float("color", (*colour, 1.0))
        if e["kind"] == 'CROSS':
            x, y = pts[0]
            k = CROSS_PX * s
            segs = [(x - k, y - k), (x + k, y + k), (x - k, y + k), (x + k, y - k)]
            batch_for_shader(sh, 'LINES', {"pos": [(*p, 0) for p in segs]}).draw(sh)
        elif e["kind"] == 'OUTLINE':
            x, y = pts[0]
            k = e["half"]
            sq = [(x - k, y - k), (x + k, y - k), (x + k, y + k), (x - k, y + k), (x - k, y - k)]
            batch_for_shader(sh, 'LINE_STRIP', {"pos": [(*p, 0) for p in sq]}).draw(sh)
        else:
            batch_for_shader(sh, 'LINE_STRIP', {"pos": [(*p, 0) for p in pts]}).draw(sh)
    if e["kind"] in ('CUBE', 'SQUARE', 'ARROW'):
        sh = gpu.shader.from_builtin('UNIFORM_COLOR')
        sh.uniform_float("color", (*colour, 0.6 if e["kind"] == 'SQUARE' else 1.0))
        if e["kind"] == 'ARROW':
            a, b = Vector(pts[0]), Vector(pts[1])
            d = (b - a).normalized() if (b - a).length > 1e-6 else Vector((0.0, 1.0))
            n = Vector((-d.y, d.x))
            k = 6.0 * s
            tri = [b + d * k, b - d * k + n * k * 0.6, b - d * k - n * k * 0.6]
            batch_for_shader(sh, 'TRIS', {"pos": [(p.x, p.y, 0) for p in tri]}).draw(sh)
        else:
            x, y = pts[0]
            k = e.get("half") or CUBE_PX * s
            quad = [(x - k, y - k, 0), (x + k, y - k, 0), (x + k, y + k, 0), (x - k, y - k, 0), (x + k, y + k, 0),
                    (x - k, y + k, 0)]
            batch_for_shader(sh, 'TRIS', {"pos": quad}).draw(sh)
    gpu.state.blend_set('NONE')


class ALLSET_GT_projection_handle(bpy.types.Gizmo):
    """One handle or the outline of the Maya UV projection manipulator."""
    bl_idname = "ALLSET_GT_projection_handle"
    __slots__ = ("slot",)

    def _entries(self, context):
        return _LAYOUT.get(context.region.as_pointer(), [])

    def draw(self, context):
        entries = self._entries(context)
        slot = getattr(self, "slot", -1)
        if slot >= 0:
            todo = [entries[slot]] if slot < len(entries) and entries[slot]["role"] is not None else []
        else:
            todo = [e for e in entries if e["role"] is None]
        if not todo:
            return
        s = _scale() or 1.0
        region = context.region
        with gpu.matrix.push_pop(), gpu.matrix.push_pop_projection():
            gpu.matrix.load_identity()
            gpu.matrix.load_projection_matrix(_ortho(region))
            for e in todo:
                colour = YELLOW if self.is_highlight and slot >= 0 else e["colour"]
                _draw_entry(e, colour, s, region)

    def test_select(self, context, location):
        slot = getattr(self, "slot", -1)
        if slot < 0:
            return -1
        entries = self._entries(context)
        return 0 if pick(entries, location, PICK_PX * (_scale() or 1.0)) == slot else -1


class ALLSET_GGT_projection(bpy.types.GizmoGroup):
    bl_idname = "ALLSET_GGT_projection"
    bl_label = "Maya Projection Manipulator"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'WINDOW'
    bl_options = {'3D', 'PERSISTENT'}

    @classmethod
    def poll(cls, context):
        space = context.space_data
        return space is not None and space.type == 'VIEW_3D' and space.show_gizmo and \
            proj_target(context)[1] is not None

    def setup(self, context):
        self.slots = []
        outline = self.gizmos.new(ALLSET_GT_projection_handle.bl_idname)
        outline.slot = -1
        outline.hide_select = True
        self.outline = outline
        for i in range(POOL):
            gz = self.gizmos.new(ALLSET_GT_projection_handle.bl_idname)
            gz.slot = i
            gz.target_set_operator(ALLSET_OT_projection_drag.bl_idname).slot = i
            gz.use_draw_modal = True
            if hasattr(gz, "use_tooltip"):
                gz.use_tooltip = False
            self.slots.append(gz)

    def draw_prepare(self, context):
        ob, rec = proj_target(context)
        entries = layout(context, ob, rec) if rec is not None else []
        _LAYOUT[context.region.as_pointer()] = entries
        for i, gz in enumerate(self.slots):
            gz.hide = i >= len(entries) or entries[i]["role"] is None


class ALLSET_OT_projection_drag(bpy.types.Operator):
    """Drag a handle of the UV projection manipulator (Maya polyPlanarProj / polyCylProj / polySphProj)"""
    bl_idname = "allset.projection_drag"
    bl_label = "Projection Manipulator"
    bl_options = {'INTERNAL'}

    slot: IntProperty(default=0, options={'SKIP_SAVE', 'HIDDEN'})

    @classmethod
    def poll(cls, context):
        return context.region_data is not None and proj_target(context, shown=False)[1] is not None

    def _ray(self, context, m):
        region, rv3d = context.region, context.region_data
        return (view3d_utils.region_2d_to_origin_3d(region, rv3d, m),
                view3d_utils.region_2d_to_vector_3d(region, rv3d, m))

    def _on_plane(self, context, m, normal):
        o, d = self._ray(context, m)
        return geometry.intersect_line_plane(o, o + d, self._c, normal)

    def _along(self, context, m, axis):
        o, d = self._ray(context, m)
        hit = geometry.intersect_line_line(self._c, self._c + axis, o, o + d)
        return None if hit is None else (hit[0] - self._c).dot(axis)

    def _screen(self, context, p):
        q = view3d_utils.location_3d_to_region_2d(context.region, context.region_data, p)
        return None if q is None else Vector(q)

    def _size_tangent(self, context, params):
        """Screen px per unit of the dragged size value at ``params``, at the dragged handle."""
        field = self._entry["data"]
        step = 1e-3 * max(1.0, abs(params[field]))
        r = self._r

        def at(value):
            p = dict(params, **{field: value})
            return self._screen(context, shape_points(self._kind, p, self._unit, r)[0][self._entry["name"]])
        a, b = at(params[field]), at(params[field] + step)
        return None if a is None or b is None else (b - a) / step

    def invoke(self, context, event):
        ob, rec = proj_target(context, shown=False)
        entries = layout(context, ob, rec)
        if self.slot >= len(entries) or entries[self.slot]["role"] is None:
            return {'CANCELLED'}
        self._ob, self._rec, self._entry = ob, rec, entries[self.slot]
        self._role = self._entry["role"]
        self._kind = KINDS[rec.spec.kind]
        self._unit = units.maya_unit(context.scene)
        self._start = dict(rec.params)
        self._c, self._axes = frame(self._start, self._unit)
        self._r = radius(ob, rec, self._start, self._unit) if self._kind != uv_projection.PLANAR else 1.0
        self._m0 = Vector((event.mouse_region_x, event.mouse_region_y))
        self._last_m = self._m0.copy()
        self._moved = False
        self._values = {}
        rv3d = context.region_data
        self._view = (rv3d.view_rotation @ Vector((0.0, 0.0, 1.0))).normalized()
        self._c2 = self._screen(context, self._c) or self._m0.copy()
        if self._role == 'MOVE_PLANE':
            i, j = self._entry["data"]
            self._normal = self._axes[i].cross(self._axes[j])
            self._h0 = self._on_plane(context, self._m0, self._normal)
        elif self._role == 'MOVE_VIEW':
            self._normal = self._view
            self._h0 = self._on_plane(context, self._m0, self._normal)
        elif self._role == 'MOVE_AXIS':
            self._t0 = self._along(context, self._m0, self._axes[self._entry["data"]])
        elif self._role == 'RING':
            self._tan = self._ring_tangent(context)
        elif self._role == 'VIEW_RING':
            self._prev, self._swept = self._m0 - self._c2, 0.0
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def _ring_tangent(self, context):
        i = self._entry["data"]
        u, v = self._axes[(i + 1) % 3], self._axes[(i + 2) % 3]
        best = None
        for k in range(96):
            a = 2 * math.pi * k / 96
            p = self._screen(context, self._c + (u * math.cos(a) + v * math.sin(a)) * self._r)
            if p is not None and (best is None or (p - self._m0).length < best[0]):
                best = ((p - self._m0).length, a, p)
        if best is None:
            return Vector((0.0, 0.0))
        a = best[1] + 1e-3
        p1 = self._screen(context, self._c + (u * math.cos(a) + v * math.sin(a)) * self._r)
        return Vector((0.0, 0.0)) if p1 is None else (p1 - best[2]) / 1e-3

    def _centre(self, delta):
        d = uv_projection.to_maya(delta, self._unit)
        return {f"projection_center_{a}": round(self._start[f"projection_center_{a}"] + d[k], 5)
                for k, a in enumerate("xyz")}

    def _turn(self, axis_blender, angle):
        rot = [f"rotate_{a}" for a in "xyz"]
        axis = uv_projection.to_maya(axis_blender)
        return dict(zip(rot, move_component.turned([self._start[f] for f in rot], axis, angle)))

    def values(self, context, m):
        """{field: value} for the mouse at ``m`` (region px)."""
        role, start = self._role, self._start
        if role == 'CORNER':
            d0 = (self._m0 - self._c2).length
            f = (m - self._c2).length / d0 if d0 > 1e-6 else 1.0
            fields = uv_projection._SHAPE_ROWS[self._kind]
            return {fd: _clamp(fd, round(start[fd] * f, 5)) for fd in fields}
        if role == 'SIZE':
            field = self._entry["data"]
            current = dict(start, **self._values)
            tan = self._size_tangent(context, current)
            value = current[field]
            if tan is not None and tan.length_squared > 1e-12:
                value += (m - self._last_m).dot(tan) / tan.length_squared
            return {field: _clamp(field, round(value, 5))}
        if role in ('MOVE_PLANE', 'MOVE_VIEW'):
            h = self._on_plane(context, m, self._normal)
            if h is None or self._h0 is None:
                return dict(self._values)
            return self._centre(h - self._h0)
        if role == 'MOVE_AXIS':
            axis = self._axes[self._entry["data"]]
            t = self._along(context, m, axis)
            if t is None or self._t0 is None:
                return dict(self._values)
            return self._centre(axis * (t - self._t0))
        if role == 'RING':
            n2 = self._tan.length_squared
            angle = 0.0 if n2 < 1e-9 else (m - self._m0).dot(self._tan) / n2
            return self._turn(self._axes[self._entry["data"]], angle)
        if role == 'VIEW_RING':
            v = m - self._c2
            if v.length > 1e-6 and self._prev.length > 1e-6:
                self._swept += math.atan2(self._prev.cross(v), self._prev.dot(v))
                self._prev = v
            return self._turn(self._view, self._swept)
        return {}

    def _update(self, context, m):
        self._values = self.values(context, m)
        self._last_m = m
        try:
            extrude.preview(self._ob, self._rec, dict(self._rec.params, **self._values), self._unit)
        except ValueError:
            return
        _redraw(context)

    def _restore(self, context):
        extrude.preview(self._ob, self._rec, dict(self._start), self._unit)
        self._rec.live = False
        _redraw(context)

    def modal(self, context, event):
        m = Vector((event.mouse_region_x, event.mouse_region_y))
        if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
            self._moved = self._moved or (m - self._m0).length > CLICK_PX * (_scale() or 1.0)
            if self._role != 'TOGGLE' and self._moved:
                self._update(context, m)
            return {'RUNNING_MODAL'}
        if event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
            if self._values:
                self._restore(context)
            return {'CANCELLED'}
        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            if self._role == 'TOGGLE':
                if not self._moved:     # a click switches the handles (a display state: no undo step)
                    self._rec.proj_mode = 'MOVE' if mode(self._rec) == 'SHAPE' else 'SHAPE'
                _redraw(context)
                return {'FINISHED'}
            if not self._moved or not self._values:
                if self._values:
                    self._restore(context)
                return {'FINISHED'}
            if 'FINISHED' not in extrude.set_params(context, **self._values):
                self._restore(context)
            _redraw(context)
            return {'FINISHED'}
        return {'RUNNING_MODAL'}


def _clamp(field, value):
    lo, hi = LIMITS.get(field, (None, None))
    if lo is not None:
        value = max(lo, value)
    if hi is not None:
        value = min(hi, value)
    return value


classes = (ALLSET_GT_projection_handle, ALLSET_GGT_projection, ALLSET_OT_projection_drag)
