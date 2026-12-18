# SPDX-License-Identifier: GPL-3.0-or-later
"""The UV Editor manipulator's drag (Move / Rotate / Scale handles, the free drag and the middle drag), run by the kit
so that X / V / J take effect whenever they are pressed or released during the drag, like the 3D View's Move drag
(operators/manip_move.py).

Blender's ``transform.translate`` / ``rotate`` / ``resize`` read UV snapping only when they start, take every key
while they run (X sets an axis constraint and draws its line) and keep a key's snapping after it is let go.
``allset.uv_manip_drag`` turns the drag into a value itself and applies it with the same transform in EXEC mode from
the saved UVs (no undo step), snapped the way Blender's UV snapping snaps it:

- X (grid): the manipulator goes onto the UV grid point nearest where the drag takes it, every 0.05 (the grid's 0.1
  lines and the halves between them) whatever the zoom, like Maya (#740); an arrow keeps the other axis;
- V (UV points): the snap source goes onto the unselected UV drawn nearest the mouse within Blender's snap
  distance (Closest: the selected UV nearest that point);
- J (step): a move counts in whole grid steps, a rotation in the 2D angle increment, a scale in tenths;
- Ctrl inverts the snapping while held and Shift slows the drag, as in Blender's transforms;
- Ctrl+Shift held at the press of a Move drag slides the UVs along their UV edges instead (Maya's edge transform
  constraint, ``uv_slide``): the drag goes on as a slide until it ends, whatever the keys do meanwhile.

The handle's axis keeps the move or scale on U or V; nothing but the manipulator is drawn. Rotate and Scale snap in
steps only (grid and point snapping turn no rotation, as in the 3D View); a press with a snap option only Blender's
transform has, or any other key during the drag, gives the drag to Blender's transform from where the UVs are. A
release registers one transform (one undo step, its redo panel and repeat as Blender's).

While D / Insert edit the pivot (operators/uv_pivot.py) the handles drag the pivot only (the 2D cursor): along U, V or
freely (so does a middle drag anywhere), one undo step. X (held before or pressed during the drag) puts it on the UV
grid point nearest the mouse (every 0.05); V puts it on the shown UV nearest the mouse when the centre handle or the
middle drag drags it (an axis handle doesn't snap to points); J and C don't move it, like Maya. A Move drag takes a
placed pivot along.
"""

import math

import bmesh
import bpy
from mathutils import Vector

from . import manip_move, manip_scale

KINDS = (('TRANSLATE', "Move", ""), ('ROTATE', "Rotate", ""), ('RESIZE', "Scale", ""))
HANDLES = (('U', "U", ""), ('V', "V", ""), ('UV', "Free", ""),
           ('AUTO', "Closest", "U or V, whichever the drag goes along first (Shift + middle drag)"))
OPS = {'TRANSLATE': "translate", 'ROTATE': "rotate", 'RESIZE': "resize"}
CONSTRAINT = {'U': (True, False, False), 'V': (False, True, False), 'UV': (False, False, False),
              'AUTO': (False, False, False)}
HOLD_KEYS = {"X": "uv_grid", "V": "uv_point", "J": "uv_step"}
SNAP_KINDS = {'GRID': "grid", 'VERTEX': "point", 'INCREMENT': "step"}
HOLD_KIND = {"uv_grid": "grid", "uv_point": "point", "uv_step": "step"}
SNAP_DISTANCE_PX = 30.0         # Blender's snap distance for UV points
GRID_STEPS = 8                  # the UV grid's levels (Blender's dynamic grid divides by 8)
GRID_PRECISION = 0.5            # Shift: half the grid step for grid and step snapping of a move
SCALE_STEP = 0.1                # step snapping of a scale factor (Shift: a tenth of it)
SCALE_PX = 113.5                # the drag that adds 1 to a scale factor (UI scale 1, default manipulator size)
PRECISION = 0.1                 # Shift: the drag at a tenth
AUTO_PX = 6                     # Shift + middle drag: the movement that picks U or V (x UI scale)
TICK = 0.05                     # how often the drag looks at the snapping while the mouse rests
PROBE = 1.0                     # the trial move that tells which UVs a transform moves and how far


# --- what snaps ---------------------------------------------------------------------------------------------------

def snap_kinds(ts, kind, ctrl=False):
    """The snapping a UV drag of ``kind`` does now: a set of "grid" / "point" / "step" (held X / V / J, the UV snap
    settings), inverted while Ctrl is held as in Blender's transforms."""
    affect = {'TRANSLATE': ts.use_snap_translate, 'ROTATE': ts.use_snap_rotate, 'RESIZE': ts.use_snap_scale}[kind]
    if not affect:
        return {"step"} if ctrl else set()
    if bool(ts.use_snap_uv) == bool(ctrl):
        return set()
    return {SNAP_KINDS[e] for e in ts.snap_uv_element if e in SNAP_KINDS}


def kit_snaps(ts, kind, kinds):
    """The kit drag snaps this way itself (else Blender's transform does the drag)."""
    if kind != 'TRANSLATE':
        return not (kinds - {"step"})
    # X puts the manipulator on the grid whatever the Snap Base (#740); V with Active is Blender's own
    return "point" not in kinds or ts.snap_target != 'ACTIVE'


def hold_items(context):
    """[(event type, {modifier: wanted}, hold name)] of the UV Editor's snap holds: X / V / J or the keys the Hotkey
    Editor gave them."""
    out = []
    kc = context.window_manager.keyconfigs.user
    km = kc.keymaps.get("UV Editor") if kc is not None else None
    for it in km.keymap_items if km is not None else ():
        name = getattr(it.properties, "name", "") if it.idname == "allset.hold" else ""
        if it.active and name in HOLD_KIND and it.value == 'PRESS':
            out.append((it.type, {m: getattr(it, m) for m in manip_move.MODIFIERS}, name))
    if not out:
        out = [(key, {m: -1 if m == "shift" else 0 for m in manip_move.MODIFIERS}, name)
               for key, name in HOLD_KEYS.items()]
    return out


# --- the UV Editor's numbers --------------------------------------------------------------------------------------

def uv_aspect(space):
    """Blender's UV aspect of the shown image: UVs are transformed as (u, v) times this (1 on the shorter side)."""
    image = getattr(space, "image", None)
    w = h = 256.0
    ax = ay = 1.0
    if image is not None:
        size = tuple(image.size)
        if size[0] and size[1]:
            w, h = float(size[0]), float(size[1])
        da = tuple(getattr(image, "display_aspect", (1.0, 1.0)))
        if da[0] and da[1]:
            ax, ay = da
    ax, ay = ax * w, ay * h
    return (ax / ay, 1.0) if ax >= ay else (1.0, ay / ax)


def image_size(space):
    image = getattr(space, "image", None)
    if image is not None and image.size[0] and image.size[1]:
        return float(image.size[0]), float(image.size[1])
    return 256.0, 256.0


def grid_levels(space):
    """The UV grid's steps per level along U and V (Blender's dynamic / fixed / pixel grid)."""
    ed = space.uv_editor
    source = getattr(ed, "grid_shape_source", 'DYNAMIC')
    if source == 'FIXED':
        nx, ny = tuple(ed.custom_grid_subdivisions)
        return [1.0 / max(nx, 1)] * GRID_STEPS, [1.0 / max(ny, 1)] * GRID_STEPS
    if source == 'PIXEL':
        w, h = image_size(space)
        return [1.0 / w] * GRID_STEPS, [1.0 / h] * GRID_STEPS
    steps = [float(GRID_STEPS) ** (i - GRID_STEPS) for i in range(GRID_STEPS)]
    return steps, list(steps)


def level_step(steps, zoom_factor):
    """The grid step snapping uses at this zoom: the finest level whose lines are clearly drawn."""
    for s in steps:
        if s - 0.75 * (s - s / GRID_STEPS) > zoom_factor:
            return s
    return steps[0]


def uv_per_pixel(region):
    v2d = region.view2d
    x0, y0 = v2d.region_to_view(0.0, 0.0)
    x1, y1 = v2d.region_to_view(1.0, 1.0)
    return abs(x1 - x0), abs(y1 - y0)


def grid_step(space, region):
    """(U, V) grid step of the UV Editor's grid snapping at its zoom, in UVs."""
    ux, uy = uv_per_pixel(region)
    zoom = (ux + uy) / 2.0 * 256.0 / GRID_STEPS ** 2
    sx, sy = grid_levels(space)
    return level_step(sx, zoom), level_step(sy, zoom)


def round_to(value, step):
    return step * round(value / step) if step else value


def grid_move(centre, vec, step, handle):
    """X while moving UVs, like Maya: the move that puts the manipulator (``centre``, moved by the drag ``vec``) on the
    UV grid point nearest it, every ``step`` (the grid's 0.1 lines and the halves between them, whatever the zoom);
    an arrow keeps the other axis."""
    to = centre + vec
    d = Vector((round_to(to.x, step.x), round_to(to.y, step.y))) - centre
    if handle == 'U':
        return Vector((d.x, 0.0))
    if handle == 'V':
        return Vector((0.0, d.y))
    return d


# --- the UVs a drag moves ------------------------------------------------------------------------------------------

def edit_meshes(context):
    out = []
    for ob in getattr(context, "objects_in_mode_unique_data", None) or ():
        if ob.type != 'MESH' or ob.mode != 'EDIT':
            continue
        bm = bmesh.from_edit_mesh(ob.data)
        uv = bm.loops.layers.uv.active
        if uv is not None:
            out.append((ob, bm, uv))
    return out


def mesh_loops(meshes):
    """Every loop of each mesh, in face order (kept for the drag: it changes no topology)."""
    return [[l for f in bm.faces for l in f.loops] for _ob, bm, _uv in meshes]


def read_uvs(meshes, loops):
    return [[tuple(l[uv].uv) for l in ls] for (_ob, _bm, uv), ls in zip(meshes, loops)]


def write_uvs(meshes, loops, saved, only):
    for (ob, _bm, uv), ls, values, idx in zip(meshes, loops, saved, only):
        if not idx:
            continue
        for i in idx:
            ls[i][uv].uv = values[i]
        bmesh.update_edit_mesh(ob.data, loop_triangles=False, destructive=False)


def uv_slide(points, d):
    """Maya's edge constraint for a UV Move: ``points`` = [(position, [neighbour positions])] of the moved UV points
    (each one's UV edges) in point order, ``d`` the move. Every point takes the edge ``e`` with the largest ``d · e``
    (unit ``e``; any of its edges, a selected neighbour's too; the first one when they score the same). The first
    point whose best ``d · e`` is positive gives the fraction ``f`` = that over its edge's length, at most 1; every
    point with a positive best goes ``f`` of its own edge, the others stay. Returns the new positions."""
    best, f = [], None
    for p, nbs in points:
        b = None
        for q in nbs:
            e = q - p
            length = e.length
            if length < 1e-12:
                continue
            s = d.dot(e) / length
            if b is None or s > b[0]:
                b = (s, q, length)
        best.append(b)
        if f is None and b is not None and b[0] > 1e-12:
            f = min(b[0] / b[2], 1.0)
    return [p + f * (b[1] - p) if f and b is not None and b[0] > 1e-12 else p.copy()
            for (p, _nbs), b in zip(points, best)]


def slide_points(meshes, loops, saved, picked, aspect):
    """The moved UV points for ``uv_slide`` (transform space), in point order (mesh, vertex number, corner), and per
    point (mesh, its corners). A point = the moved corners of one vertex at one UV; its neighbours = the UVs at the
    other ends of its UV edges (the next and previous corners of its faces)."""
    points, owners = [], []
    for k, ((_ob, bm, _uv), ls, uvs, moved) in enumerate(zip(meshes, loops, saved, picked)):
        start, size, i = [0] * len(ls), [0] * len(ls), 0
        for fc in bm.faces:
            n = len(fc.loops)
            for c in range(n):
                start[i + c], size[i + c] = i, n
            i += n

        def key(j):
            return (ls[j].vert.index, round(uvs[j][0], 6), round(uvs[j][1], 6))
        groups = {}
        for j in moved:
            groups.setdefault(key(j), []).append(j)
        for gk in sorted(groups, key=lambda g: (g[0], min(groups[g]))):
            nbs = {}
            for j in groups[gk]:
                s0, n = start[j], size[j]
                for o in (s0 + (j - s0 + 1) % n, s0 + (j - s0 - 1) % n):
                    ok = key(o)
                    if ok != gk:
                        nbs.setdefault(ok, Vector((uvs[o][0] * aspect.x, uvs[o][1] * aspect.y)))
            j = groups[gk][0]
            points.append((Vector((uvs[j][0] * aspect.x, uvs[j][1] * aspect.y)), list(nbs.values())))
            owners.append((k, groups[gk]))
    return points, owners


class _Exact:
    """UV Editor options that would change a trial move (Constrain to Image Bounds, pixel rounding): off for it."""

    def __init__(self, space):
        self.ed = space.uv_editor
        self.old = {}

    def __enter__(self):
        for name, off in (("lock_bounds", False), ("pixel_round_mode", 'DISABLED')):
            value = getattr(self.ed, name, off)
            if value != off:
                self.old[name] = value
                setattr(self.ed, name, off)
        return self

    def __exit__(self, *_exc):
        for name, value in self.old.items():
            setattr(self.ed, name, value)
        return False


# --- the drag ------------------------------------------------------------------------------------------------------

class ALLSET_OT_uv_manip_drag(bpy.types.Operator):
    """Drag the UV Editor manipulator: X / V / J pressed or released during the drag snap it, like Maya"""
    bl_idname = "allset.uv_manip_drag"
    bl_label = "UV Manipulator Drag"
    bl_options = {'INTERNAL'}

    kind: bpy.props.EnumProperty(items=KINDS, default='TRANSLATE', options={'SKIP_SAVE'})
    handle: bpy.props.EnumProperty(items=HANDLES, default='UV', options={'SKIP_SAVE'})
    button: bpy.props.EnumProperty(items=(('LEFTMOUSE', "Left", ""), ('MIDDLEMOUSE', "Middle", "")),
                                   default='LEFTMOUSE', options={'SKIP_SAVE'})
    release_confirm: bpy.props.BoolProperty(default=True, options={'SKIP_SAVE'})
    pivot: bpy.props.BoolProperty(default=False, options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return context.area is not None and context.area.type == 'IMAGE_EDITOR'

    # --- Blender's transform -----------------------------------------------------------------------------------

    def _kwargs(self):
        kw = {}
        if self.kind != 'ROTATE' and self.handle in ('U', 'V'):
            kw.update(constraint_axis=CONSTRAINT[self.handle], orient_type='GLOBAL')
        return kw

    def _blender(self, context):
        """Blender's interactive transform with this handle's settings (from the current mouse and UVs)."""
        kw = self._kwargs()
        kw["release_confirm"] = self.release_confirm
        try:
            return getattr(bpy.ops.transform, OPS[self.kind])('INVOKE_DEFAULT', **kw)
        except (RuntimeError, TypeError):
            return {'CANCELLED'}

    def _exec(self, context, value, final=False):
        ts = context.scene.tool_settings
        kw = self._kwargs()
        kw.update(value=value, snap=False, use_proportional_edit=ts.use_proportional_edit,
                  proportional_edit_falloff=ts.proportional_edit_falloff, proportional_size=ts.proportional_size,
                  use_proportional_connected=ts.use_proportional_connected)
        if self.kind == 'ROTATE':
            kw["orient_axis"] = 'Z'
        op = getattr(bpy.ops.transform, OPS[self.kind])
        if final:
            res = op('EXEC_DEFAULT', True, **kw)
            ops = context.window_manager.operators
            if self.kind != 'ROTATE' and 'FINISHED' in res and len(ops) and ops[-1].bl_idname.startswith("TRANSFORM"):
                # an EXEC transform registers all three axes whatever it was given: the handle's axis for repeat
                ops[-1].properties.constraint_axis = kw.get("constraint_axis", (False, False, False))
            return res
        with manip_scale._Quiet(ts):
            return op('EXEC_DEFAULT', **kw)

    # --- start ---------------------------------------------------------------------------------------------------

    def _pivot_invoke(self, context, event):
        """D / Insert: the handle drags the UV pivot (the 2D cursor) only."""
        space, region = context.space_data, context.region
        if space is None or space.type != 'IMAGE_EDITOR' or region is None or region.type != 'WINDOW':
            return {'CANCELLED'}
        from .uv_transform import cursor_uv
        self._pivot_drag = True
        self._p_before = cursor_uv(space)
        px, py = event.mouse_x, event.mouse_y
        if event.value == 'CLICK_DRAG':         # a handle drag starts past the drag threshold: count from the press
            px = getattr(event, "mouse_prev_press_x", px)
            py = getattr(event, "mouse_prev_press_y", py)
        self._p_press = region.view2d.region_to_view(px - region.x, py - region.y)
        self._holds = hold_items(context)
        self._p_points = None
        self._ctrl = bool(event.ctrl)
        self._p_mouse = (event.mouse_x, event.mouse_y)
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def _pivot_points(self, context):
        """Every UV the UV Editor shows (selected ones too), for point snapping of the pivot."""
        if getattr(self, "_p_points", None) is None:
            sync = context.scene.tool_settings.use_uv_select_sync
            self._p_points = [tuple(l[uv].uv) for _ob, bm, uv in edit_meshes(context) for f in bm.faces
                              if not f.hide and (sync or f.select) for l in f.loops]
        return self._p_points

    def _pivot_point(self, context, x, y):
        """The shown UV nearest the mouse on screen within the snap distance, or None."""
        region = context.region
        mx, my = x - region.x, y - region.y
        best, dist = None, SNAP_DISTANCE_PX ** 2
        for u, v in self._pivot_points(context):
            px, py = region.view2d.view_to_region(u, v, clip=False)
            d = (px - mx) ** 2 + (py - my) ** 2
            if d < dist:
                best, dist = (u, v), d
        return best

    def _pivot_at(self, context, x, y):
        """Where the pivot drag puts the pivot (UVs): the drag along the handle; with grid snapping (X) the UV grid
        point nearest the mouse on the handle's axis (every 0.05: the grid's 0.1 lines and the halves between them,
        like Maya, whatever the zoom); with point snapping (V) the centre handle puts it on the UV
        nearest the mouse (selected or not), like Maya (an axis handle and step snapping don't snap it)."""
        space, region = context.space_data, context.region
        u, v = region.view2d.region_to_view(x - region.x, y - region.y)
        kinds = snap_kinds(context.scene.tool_settings, 'TRANSLATE', self._ctrl)
        if "point" in kinds and self.handle == 'UV':
            hit = self._pivot_point(context, x, y)
            if hit is not None:
                return hit
        if "grid" in kinds:
            from ..ui.uv_grid import snap_step
            gu, gv = round_to(u, snap_step()), round_to(v, snap_step())
            if self.handle == 'U':
                return gu, self._p_before[1]
            if self.handle == 'V':
                return self._p_before[0], gv
            return gu, gv
        d = self._constrain(Vector((u - self._p_press[0], v - self._p_press[1])))
        return self._p_before[0] + d.x, self._p_before[1] + d.y

    def _pivot_update(self, context):
        from .uv_transform import set_cursor_uv
        set_cursor_uv(context.space_data, *self._pivot_at(context, *self._p_mouse))
        context.area.tag_redraw()

    def _pivot_modal(self, context, event):
        from .uv_transform import set_cursor_uv
        space, region = context.space_data, context.region
        if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
            self._p_mouse = (event.mouse_x, event.mouse_y)
            self._pivot_update(context)
            return {'RUNNING_MODAL'}
        if event.type == self.button and event.value == 'RELEASE':
            from . import uv_pivot
            from .uv_transform import cursor_uv
            now = cursor_uv(space)
            if abs(now[0] - self._p_before[0]) + abs(now[1] - self._p_before[1]) < 1e-12:
                return {'CANCELLED'}
            uv_pivot.pivot_step(context, self._p_before)
            return {'FINISHED'}
        if event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
            set_cursor_uv(space, *self._p_before)
            context.area.tag_redraw()
            return {'CANCELLED'}
        if event.type in manip_move.CTRL_KEYS and event.value in {'PRESS', 'RELEASE'}:
            self._ctrl = event.value == 'PRESS'
            self._pivot_update(context)
            return {'RUNNING_MODAL'}
        if event.value == 'RELEASE':
            name = manip_move.hold_for(self._holds, event, release=True)
            if name is not None:             # a snap key let go during the drag: it stops snapping at once
                from . import hold
                hold.end(context.scene.tool_settings, name)
                self._pivot_update(context)
            return {'PASS_THROUGH'}          # D let go during the drag still ends its hold
        if event.value == 'PRESS' and not event.is_repeat:
            name = manip_move.hold_for(self._holds, event)
            if name is not None:             # X pressed during the drag snaps the pivot to the grid at once
                try:
                    bpy.ops.allset.hold('INVOKE_DEFAULT', name=name)
                except RuntimeError:
                    pass
                self._pivot_update(context)
        return {'RUNNING_MODAL'}

    def invoke(self, context, event):
        if not self.pivot and self.button == 'MIDDLEMOUSE':
            from . import uv_pivot
            if uv_pivot.EDIT.editing(context):
                # #740: while D / Insert edit the pivot, a middle drag anywhere drags the pivot freely, like Maya
                self.pivot, self.handle = True, 'UV'
        if self.pivot:
            return self._pivot_invoke(context, event)
        ts = context.scene.tool_settings
        space, region = context.space_data, context.region
        # Ctrl+Shift at the press of a Move drag: the UVs slide along their edges (Maya's edge constraint)
        self._slide = self.kind == 'TRANSLATE' and bool(event.ctrl and event.shift)
        self._ctrl = bool(event.ctrl) and not self._slide
        kinds = snap_kinds(ts, self.kind, self._ctrl)
        if (context.mode != 'EDIT_MESH' or space is None or space.type != 'IMAGE_EDITOR' or space.mode != 'UV'
                or region is None or region.type != 'WINDOW' or space.uv_editor.use_live_unwrap
                or not kit_snaps(ts, self.kind, kinds)):
            return self._blender(context)
        self._meshes = edit_meshes(context)
        self._aspect = Vector(uv_aspect(space))
        if not self._meshes or not self._probe(context):
            return self._blender(context)
        if self._slide:
            self._slide_pts, self._slide_owners = slide_points(self._meshes, self._loops, self._saved, self._picked,
                                                               self._aspect)
        self._region_xy = (region.x, region.y)
        self._center = self._pivot(space)
        self._center2d = self._to_window(region, self._center)
        self._press = (event.mouse_x, event.mouse_y)
        if self.kind == 'RESIZE' and event.value == 'CLICK_DRAG':
            # a handle drag starts past the drag threshold: the scale counts from the press, as in Maya
            self._press = (getattr(event, "mouse_prev_press_x", event.mouse_x),
                           getattr(event, "mouse_prev_press_y", event.mouse_y))
        prefs = context.preferences
        from ..ui import manipulator
        self._scale_px = (SCALE_PX * prefs.view.ui_scale * prefs.view.gizmo_size / manip_scale.GIZMO_SIZE_DEFAULT
                          * manipulator.SIZE[0])
        self._precise = False
        self._anchor = self._base = self._press
        self._prev = self._press
        self._turn = 0.0
        self._value = None
        self._kinds = None
        self._points = None
        self._holds = hold_items(context)
        # a snap hold that ends above this drag (its key released) takes the release: the timer shows it at once
        self._timer = context.window_manager.event_timer_add(TICK, window=context.window)
        context.window_manager.modal_handler_add(self)
        self._update(context, event)
        return {'RUNNING_MODAL'}

    def _probe(self, context):
        """Which UVs a move takes and how far (proportional editing): a trial move, then the UVs put back."""
        self._loops = mesh_loops(self._meshes)
        self._saved = read_uvs(self._meshes, self._loops)
        with _Exact(context.space_data):
            try:
                with manip_scale._Quiet(context.scene.tool_settings):
                    ts = context.scene.tool_settings
                    bpy.ops.transform.translate('EXEC_DEFAULT', value=(PROBE, 0.0, 0.0), snap=False,
                                                orient_type='GLOBAL',
                                                use_proportional_edit=ts.use_proportional_edit,
                                                proportional_edit_falloff=ts.proportional_edit_falloff,
                                                proportional_size=ts.proportional_size,
                                                use_proportional_connected=ts.use_proportional_connected)
            except RuntimeError:
                return False
        moved = read_uvs(self._meshes, self._loops)
        ax = self._aspect.x
        self._moved, self._picked = [], []
        for before, after in zip(self._saved, moved):
            m, p = [], []
            for i, (a, b) in enumerate(zip(before, after)):
                w = (b[0] - a[0]) * ax / PROBE
                if abs(w) > 1e-7 or abs(b[1] - a[1]) > 1e-7:
                    m.append(i)
                    if abs(w - 1.0) < 1e-4:
                        p.append(i)
            self._moved.append(m)
            self._picked.append(p)
        write_uvs(self._meshes, self._loops, self._saved, self._moved)
        return any(self._picked)

    def _picked_points(self):
        """Transform-space points of the moved UVs, per mesh."""
        a = self._aspect
        return [[Vector((saved[i][0] * a.x, saved[i][1] * a.y)) for i in picked]
                for saved, picked in zip(self._saved, self._picked)]

    def _median(self):
        """Blender's median of the moved UVs: each mesh's mean, then their mean."""
        means = [sum(pts, Vector((0.0, 0.0))) / len(pts) for pts in self._picked_points() if pts]
        return sum(means, Vector((0.0, 0.0))) / len(means)

    def _pivot(self, space):
        """The transform centre (transform space) for the UV Editor's pivot point."""
        pts = [p for ps in self._picked_points() for p in ps]
        if space.pivot_point == 'CURSOR':
            from .uv_transform import cursor_uv
            c = cursor_uv(space)            # the 2D cursor in UVs (Blender gives it in image pixels)
            return Vector((c[0] * self._aspect.x, c[1] * self._aspect.y))
        if space.pivot_point == 'BOUNDING_BOX_CENTER':
            lo = Vector((min(p.x for p in pts), min(p.y for p in pts)))
            hi = Vector((max(p.x for p in pts), max(p.y for p in pts)))
            return (lo + hi) / 2.0
        n = 0
        total = Vector((0.0, 0.0))
        for ps in self._picked_points():
            for p in ps:
                total += p
                n += 1
        return total / n

    # --- screen <-> transform space ------------------------------------------------------------------------------

    def _to_window(self, region, point):
        x, y = region.view2d.view_to_region(point.x / self._aspect.x, point.y / self._aspect.y, clip=False)
        return (x + region.x, y + region.y)

    def _to_space(self, region, x, y):
        u, v = region.view2d.region_to_view(x - region.x, y - region.y)
        return Vector((u * self._aspect.x, v * self._aspect.y))

    def _virtual(self, x, y):
        f = PRECISION if self._precise else 1.0
        return (self._base[0] + (x - self._anchor[0]) * f, self._base[1] + (y - self._anchor[1]) * f)

    def _constrain(self, vec):
        if self.handle == 'U':
            return Vector((vec.x, 0.0))
        if self.handle == 'V':
            return Vector((0.0, vec.y))
        return vec

    # --- the value of the drag -----------------------------------------------------------------------------------

    def _snap_source(self, context, target):
        ts = context.scene.tool_settings
        if ts.snap_target == 'CENTER':
            return self._center
        if ts.snap_target == 'CLOSEST' and target is not None:
            best = None
            for ps in self._picked_points():
                for p in ps:
                    if best is None or (p - target).length < (best - target).length:
                        best = p
            return best
        return self._median()

    def _uv_target(self, context, x, y):
        """V: the unselected shown UV nearest the mouse on screen, within the snap distance (transform space)."""
        region = context.region
        if self._points is None:
            sync = context.scene.tool_settings.use_uv_select_sync
            pts = []
            for k, ls in enumerate(self._loops):
                picked = set(self._picked[k])
                for i, l in enumerate(ls):
                    f = l.face
                    if i not in picked and not f.hide and (sync or f.select):
                        pts.append(self._saved[k][i])
            self._points = pts
        mx, my = x - region.x, y - region.y
        best, dist = None, SNAP_DISTANCE_PX ** 2
        v2d = region.view2d
        for u, v in self._points:
            px, py = v2d.view_to_region(u, v, clip=False)
            d = (px - mx) ** 2 + (py - my) ** 2
            if d < dist:
                best, dist = (u, v), d
        if best is None:
            return None
        return Vector((best[0] * self._aspect.x, best[1] * self._aspect.y))

    def _move_value(self, context, x, y, kinds):
        region, space = context.region, context.space_data
        if "point" in kinds:
            target = self._uv_target(context, x, y)
            if target is not None:
                return self._constrain(target - self._snap_source(context, target))
        vec = self._constrain(self._to_space(region, *self._virtual(x, y)) - self._to_space(region, *self._press))
        if "grid" in kinds:
            from ..ui.uv_grid import snap_step
            s = snap_step() * (GRID_PRECISION if self._precise else 1.0)
            return grid_move(self._center, vec, Vector((s * self._aspect.x, s * self._aspect.y)), self.handle)
        if "step" in kinds:
            step = Vector(grid_step(space, region))
            step = Vector((step.x * self._aspect.x, step.y * self._aspect.y))
            if self._precise:
                step *= GRID_PRECISION
            vec = Vector((round_to(vec.x, step.x), round_to(vec.y, step.y)))
        return vec

    def _rotate_value(self, context, kinds):
        angle = self._turn          # the mouse turning counter-clockwise turns the UVs counter-clockwise
        if "step" in kinds:
            ts = context.scene.tool_settings
            step = ts.snap_angle_increment_2d_precision if self._precise else ts.snap_angle_increment_2d
            angle = round_to(angle, step)
        return angle

    def _scale_value(self, x, y, kinds):
        """The scale factor, like Maya's (and the 3D View's) Scale drag: 1 plus the drag over a fixed screen length,
        the drag being the horizontal mouse movement since the press (along V for the V box), wherever the handle
        was grabbed; left of the press it shrinks, through 0 to negative."""
        vx, vy = self._virtual(x, y)
        d = (vy - self._press[1]) if self.handle == 'V' else (vx - self._press[0])
        f = 1.0 + d / self._scale_px
        if "step" in kinds:
            f = round_to(f, SCALE_STEP * (PRECISION if self._precise else 1.0))
        if self.handle == 'U':
            return (f, 1.0, 1.0)
        if self.handle == 'V':
            return (1.0, f, 1.0)
        return (f, f, 1.0)

    def _value_now(self, context, x, y):
        kinds = snap_kinds(context.scene.tool_settings, self.kind, self._ctrl)
        self._kinds = kinds
        if self.kind == 'TRANSLATE':
            v = self._move_value(context, x, y, kinds)
            return (v.x, v.y, 0.0)
        if self.kind == 'ROTATE':
            return self._rotate_value(context, kinds)
        return self._scale_value(x, y, kinds)

    def _pick_axis(self, context, event):
        """Shift + middle drag: U or V, whichever the drag goes along, once it has gone far enough (Maya)."""
        dx, dy = event.mouse_x - self._press[0], event.mouse_y - self._press[1]
        if math.hypot(dx, dy) >= AUTO_PX * (context.preferences.system.ui_scale or 1.0):
            self.handle = 'U' if abs(dx) >= abs(dy) else 'V'

    def _update(self, context, event, force=False):
        if self.handle == 'AUTO':
            self._pick_axis(context, event)
            if self.handle == 'AUTO':
                return
        value = self._value_now(context, event.mouse_x, event.mouse_y)
        if not force and value == self._value:
            return
        self._value = value
        write_uvs(self._meshes, self._loops, self._saved, self._moved)
        try:
            if self._slide:
                self._apply_slide(value)
            else:
                self._exec(context, value)
        except RuntimeError as ex:
            print("allset: UV drag preview failed", ex)
        area = context.area
        if area is not None:
            if self.kind == 'TRANSLATE':
                text = f"D: {value[0] / self._aspect.x:.4f}  {value[1] / self._aspect.y:.4f}"
            elif self.kind == 'ROTATE':
                text = f"Rotation: {math.degrees(value):.2f}"
            else:
                text = f"Scale: {value[0]:.4f}  {value[1]:.4f}"
            area.header_text_set(text)
            area.tag_redraw()

    def _apply_slide(self, value):
        new = uv_slide(self._slide_pts, Vector((value[0], value[1])))
        a = self._aspect
        touched = set()
        for (k, corners), p in zip(self._slide_owners, new):
            uv = self._meshes[k][2]
            for j in corners:
                self._loops[k][j][uv].uv = (p.x / a.x, p.y / a.y)
            touched.add(k)
        for k in touched:
            bmesh.update_edit_mesh(self._meshes[k][0].data, loop_triangles=False, destructive=False)

    def _end(self, context):
        if getattr(self, "_timer", None) is not None:
            context.window_manager.event_timer_remove(self._timer)
            self._timer = None
        if context.area is not None:
            context.area.header_text_set(None)
            context.area.tag_redraw()

    def _is_zero(self):
        v = self._value
        if v is None:
            return True
        if self.kind == 'TRANSLATE':
            return abs(v[0]) + abs(v[1]) < 1e-12
        if self.kind == 'ROTATE':
            return abs(v) < 1e-12
        return abs(v[0] - 1.0) + abs(v[1] - 1.0) < 1e-12

    def _hand_over(self, context):
        """Blender's transform carries the drag on from here."""
        self._end(context)
        self._blender(context)
        return {'FINISHED'}

    # --- events --------------------------------------------------------------------------------------------------

    def modal(self, context, event):
        if getattr(self, "_pivot_drag", False):
            return self._pivot_modal(context, event)
        ts = context.scene.tool_settings
        if event.type in manip_move.MOVES or event.type.startswith('TIMER'):
            if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
                if self.kind == 'ROTATE':
                    from .manip_rotate import sweep
                    cur = (event.mouse_x, event.mouse_y)
                    d = sweep(self._prev, cur, self._center2d)
                    if d is not None:
                        self._turn += d * (PRECISION if self._precise else 1.0)
                        self._prev = cur
                self._update(context, event)
            elif snap_kinds(ts, self.kind, self._ctrl) != self._kinds:
                # a snap hold ended under this drag (its key released): the drag stops snapping that way at once
                self._update(context, event, force=True)
            return {'RUNNING_MODAL'}
        if event.type == self.button and event.value == 'RELEASE':
            # the snapping as it is now (a hold may have ended above this drag since the last move)
            if self.handle != 'AUTO':
                self._value = self._value_now(context, event.mouse_x, event.mouse_y)
            write_uvs(self._meshes, self._loops, self._saved, self._moved)
            self._end(context)
            if self._is_zero():
                return {'CANCELLED'}
            try:
                if self._slide:
                    self._apply_slide(self._value)
                    bpy.ops.ed.undo_push(message="Move")
                    return {'FINISHED'}
                self._exec(context, self._value, final=True)
            except RuntimeError as ex:
                print("allset: UV drag failed", ex)
                return {'CANCELLED'}
            if self.kind == 'TRANSLATE':
                from . import uv_pivot          # a placed pivot goes along with the UVs (Maya)
                uv_pivot.follow(context, self._value[0] / self._aspect.x, self._value[1] / self._aspect.y)
            return {'FINISHED'}
        if event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
            write_uvs(self._meshes, self._loops, self._saved, self._moved)
            self._end(context)
            return {'CANCELLED'}
        if self._slide and event.type in manip_move.CTRL_KEYS | manip_move.SHIFT_KEYS:
            return {'RUNNING_MODAL'}            # a slide stays a slide (it began with Ctrl+Shift held)
        if event.type in manip_move.CTRL_KEYS and event.value in {'PRESS', 'RELEASE'}:
            # Ctrl inverts the snapping while it is held, as in Blender's transforms
            self._ctrl = event.value == 'PRESS'
            if not kit_snaps(ts, self.kind, snap_kinds(ts, self.kind, self._ctrl)):
                return self._hand_over(context)
            self._update(context, event, force=True)
            return {'RUNNING_MODAL'}
        if event.type in manip_move.SHIFT_KEYS and event.value in {'PRESS', 'RELEASE'}:
            precise = event.value == 'PRESS'
            if precise != self._precise:
                self._base = self._virtual(event.mouse_x, event.mouse_y)
                self._anchor = (event.mouse_x, event.mouse_y)
                self._precise = precise
                self._update(context, event, force=True)
            return {'RUNNING_MODAL'}
        if event.type in manip_move.ALT_KEYS:
            return {'RUNNING_MODAL'}            # Alt does nothing to a manipulator drag
        if event.value == 'RELEASE':
            name = manip_move.hold_for(self._holds, event, release=True)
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
        name = manip_move.hold_for(self._holds, event)
        if name is not None:
            if self.kind != 'TRANSLATE' and name != "uv_step":
                return {'RUNNING_MODAL'}     # grid / point snapping turn no rotation or scale
            # X / V / J: this drag snaps that way from now on, until the key is released
            try:
                bpy.ops.allset.hold('INVOKE_DEFAULT', name=name)
            except RuntimeError:
                pass
            if not kit_snaps(ts, self.kind, snap_kinds(ts, self.kind, self._ctrl)):
                return self._hand_over(context)
            self._update(context, event, force=True)
            return {'RUNNING_MODAL'}
        # any other key or button: Blender's transform carries the drag on from here
        self._end(context)
        self._blender(context)
        return {'FINISHED', 'PASS_THROUGH'}


classes = (ALLSET_OT_uv_manip_drag,)
