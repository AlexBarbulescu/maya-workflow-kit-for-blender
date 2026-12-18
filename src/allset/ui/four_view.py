# SPDX-License-Identifier: GPL-3.0-or-later
"""Maya Four View = four real 3D View panels (Issue #148).

Blender's Quad View splits one 3D View region in four: one header, one shading / overlay set for all four panes. A
Maya model panel has its own camera, shading, Show settings and panel menu bar, so the kit's four view is four 3D
View *areas* (``screen.area_split`` three times), each with its own ``SpaceView3D``:

    top   | persp
    ------+------
    front | side

Blender's split rules (``hypershade_layout`` docstring): HORIZONTAL with
factor > 0.5 puts the new area on top, VERTICAL with factor < 0.5 on the left — so the panels' places are known
without reading rects (areas get their rects one tick after a split).

Space tap / Panels > Layouts > Single Perspective View leave the four view by joining the other three areas into the
panel under the mouse (or the persp panel) with ``screen.area_join`` (GUI only).
A panel of the four view is never split for anything else: a dock (Tool Settings, the Channel Box stack, the Outliner,
a docked editor, the shelf) goes beside the whole four view and a kit window's place is carved out of the whole view,
both with the four view folded into one panel for a moment (``in_one_panel``; a Space tap waits meanwhile).
A panel of the four view may be any editor (Graph Editor, render view, Outliner ...), like a Maya panel: the four view
is the 2 x 2 block of areas inside the rectangle recorded on the screen (``rect``, window px), whatever their editor
types, and each role keeps its editor type across four <-> one. Outside that block a Space tap maximizes the pane.
Each panel's settings (shading, overlays, object types shown, lens / clip, camera) are kept per *role* (top / persp /
front / side) as JSON in the Screen ID property ``allset_four_view`` — saved with the file, never area pointers
(#36) — and put back when the four view comes back, like Maya's panels keep theirs. Blender Quad View is not used.
"""

import json
import math

import bpy
from mathutils import Euler, Quaternion

PROP = "allset_four_view"
ROLES = ("top", "persp", "front", "side")
# (column, row from the top) of each role in Maya's Four View
SLOTS = {"top": (0, 0), "persp": (1, 0), "front": (0, 1), "side": (1, 1)}
# Blender view rotations of Maya's ortho cameras (Maya side looks from +X = Blender Right view)
AXIS = {"top": Quaternion(), "front": Euler((math.pi / 2, 0.0, 0.0)).to_quaternion(),
        "side": Euler((math.pi / 2, 0.0, math.pi / 2)).to_quaternion()}
# Shading of a new four view, like Maya: every panel Smooth Shade All (= Blender Solid)
DEFAULT_SHADING = {"top": 'SOLID', "persp": 'SOLID', "front": 'SOLID', "side": 'SOLID'}
SPLITS = (0.5001, 0.4999)            # HORIZONTAL (new on top), VERTICAL (new on the left)
# Blender's area_split makes the smaller part the new area: HORIZONTAL above 0.5 = new on top, VERTICAL below 0.5 =
# new on the left. The four view's own proportions (``state["split"]``: bottom row share, top row's left share,
# bottom row's left share) are kept across four <-> one, like Maya's panel layout keeps its pane sizes.

# --- Maya's pane arrangements (Panels > Layouts) ---
# A Maya panel layout has four panes, numbered clockwise from the top left; an arrangement shows the first ones.
# The record keeps which role sits in each pane (``order``) and the arrangement (``config``); a role keeps its
# settings wherever it sits. TREES: how each arrangement splits (pane number, or (direction, first, second): "H" =
# first on top, "V" = first on the left). EDGES: the sides of the whole arrangement each pane touches.
CONFIGS = ("vertical2", "horizontal2", "top3", "left3", "bottom3", "right3", "quad")
TREES = {"vertical2": ("V", 0, 1), "horizontal2": ("H", 0, 1),
         "top3": ("H", ("V", 0, 1), 2), "left3": ("V", ("H", 0, 2), 1),
         "bottom3": ("H", 0, ("V", 2, 1)), "right3": ("V", 0, ("H", 1, 2)),
         "quad": ("H", ("V", 0, 1), ("V", 3, 2))}
EDGES = {"vertical2": ("LTB", "RTB"), "horizontal2": ("LRT", "LRB"),
         "top3": ("LT", "RT", "LRB"), "left3": ("LT", "TRB", "LB"),
         "bottom3": ("LRT", "RB", "LB"), "right3": ("LTB", "TR", "RB"),
         "quad": ("LT", "RT", "RB", "LB")}
COUNT = {c: len(e) for c, e in EDGES.items()}
FOUR_ORDER = ("top", "persp", "side", "front")     # Four View: top | persp over front | side
START_ORDER = ("persp", "side", "front", "top")    # the panes of a new scene (its arrangements start with persp)
HISTORY = 5                                        # Previous / Next Arrangement remember the last five

_SPACE_PROPS = ("lens", "clip_start", "clip_end", "use_local_camera", "lock_camera")
_SKIP = {"rna_type"}


# --- the record on the screen --------------------------------------------------------------------------------------

def state(screen):
    try:
        return json.loads(screen.get(PROP) or "{}")
    except (TypeError, ValueError):
        return {}


def _save_state(screen, st):
    screen[PROP] = json.dumps(st)


def set_kept(screen, group, attr, value):
    """Set ``group``.``attr`` ("shading" / "overlay") in every panel the screen keeps for later (the four view's
    panels not shown now), so they show it when they come back."""
    st = state(screen)
    changed = False
    for rec in (st.get("panes") or {}).values():
        if isinstance(rec, dict) and isinstance(rec.get(group), dict):
            rec[group][attr] = value
            changed = True
    if changed:
        _save_state(screen, st)


def config(st):
    """The arrangement recorded in ``st`` (a record of an older kit: the four view)."""
    c = st.get("config")
    return c if c in TREES else "quad"


def order(st, fresh=FOUR_ORDER):
    """The roles in panes 1..4 recorded in ``st`` (``fresh`` when there is none)."""
    o = st.get("order")
    if isinstance(o, list) and len(o) == 4 and set(o) == set(ROLES):
        return list(o)
    return list(fresh)


def is_four(screen):
    """The screen shows a layout of several panels (any arrangement)."""
    return screen is not None and bool(block(screen))


def panes(screen):
    """The 3D View panels of ``screen`` (the Tool Box column is not a panel)."""
    from .toolbox import is_toolbox
    return [a for a in screen.areas if a.type == 'VIEW_3D' and not is_toolbox(a.spaces.active)]


def _areas(screen):
    """Every area that can be a panel: any editor but the Tool Box column."""
    from .toolbox import is_toolbox
    return [a for a in screen.areas if not (a.type == 'VIEW_3D' and is_toolbox(a.spaces.active))]


# --- the block by places (pure: anything with x / y / width / height) ---------------------------------------------

GAP = 6                              # px between neighbouring areas at UI scale 1 (border + pixel size), with room


def border_gap():
    """Px allowed between neighbouring areas: the area border grows with the UI scale (and the screen's DPI), e.g.
    3 px at scale 1 but 9 px at scale 2 — with a fixed tolerance a high-DPI four view was not found and every Space
    tap split it again (#302)."""
    try:
        scale = bpy.context.preferences.system.ui_scale
    except AttributeError:
        scale = 1.0
    return max(GAP, math.ceil(GAP * scale))


def rect(a):
    """(x0, y0, x1, y1) of an area, window px, y up."""
    return (a.x, a.y, a.x + a.width, a.y + a.height)


def union(rects):
    rects = list(rects)
    return (min(r[0] for r in rects), min(r[1] for r in rects), max(r[2] for r in rects), max(r[3] for r in rects))


def overlap(r, q):
    """Area of the intersection of two rects."""
    w = min(r[2], q[2]) - max(r[0], q[0])
    h = min(r[3], q[3]) - max(r[1], q[1])
    return w * h if w > 0 and h > 0 else 0


def _size(r):
    return max(0, r[2] - r[0]) * max(0, r[3] - r[1])


def grids(areas, gap=None):
    """Every 2 x 2 group of ``areas`` that fills a rectangle: [{role: area}] (top / persp over front / side; the
    middle edges of the two rows may differ). ``gap``: px allowed between neighbours (default: by the UI scale)."""
    tol = border_gap() if gap is None else gap

    def near(a, b):
        return abs(a - b) <= tol
    out = []
    for tl in areas:
        t = rect(tl)
        for tr in areas:
            r = rect(tr)
            if tr is tl or not (near(r[0], t[2]) and near(r[3], t[3])):
                continue
            for bl in areas:
                b = rect(bl)
                if bl is tl or bl is tr or not (near(b[0], t[0]) and near(b[3], t[1])):
                    continue
                for br in areas:
                    q = rect(br)
                    if br is tl or br is tr or br is bl:
                        continue
                    if near(q[0], b[2]) and near(q[2], r[2]) and near(q[1], b[1]) and near(q[3], r[1]):
                        out.append({"top": tl, "persp": tr, "front": bl, "side": br})
    return out


def _touches(r, u, tol):
    """The sides of ``u`` the rect ``r`` lies on: a set of L / R / T / B (y up)."""
    return {s for s, hit in (("L", abs(r[0] - u[0]) <= tol), ("R", abs(r[2] - u[2]) <= tol),
                             ("T", abs(r[3] - u[3]) <= tol), ("B", abs(r[1] - u[1]) <= tol)) if hit}


def shapes(areas, cfg, gap=None):
    """Every group of ``areas`` laid out as the arrangement ``cfg``: [{pane number (0 = pane 1): area}]. The areas of
    a group fill their rectangle (but for the borders between them) and each touches the sides its pane touches."""
    import itertools
    tol = border_gap() if gap is None else gap
    want = [set(e) for e in EDGES[cfg]]
    out = []
    for combo in itertools.combinations(areas, COUNT[cfg]):
        rs = [rect(a) for a in combo]
        u = union(rs)
        if any(overlap(rs[i], rs[j]) for i in range(len(rs)) for j in range(i + 1, len(rs))):
            continue
        if sum(_size(r) for r in rs) < _size(u) - 2 * tol * ((u[2] - u[0]) + (u[3] - u[1])):
            continue
        slots = {}
        for a, r in zip(combo, rs):
            got = _touches(r, u, tol)
            i = next((i for i, w in enumerate(want) if w == got), None)
            if i is None or i in slots:
                break
            slots[i] = a
        else:
            out.append(slots)
    return out


def best(candidates, recorded):
    """The candidate (a {role: area} grid, or one area) covering most of the ``recorded`` rect; None when none covers
    at least half of it (and, for one area, when less than half of the area lies inside it)."""
    if not recorded:
        return None
    want = _size(recorded)
    found, most = None, 0
    for c in candidates:
        r = union(rect(a) for a in c.values()) if isinstance(c, dict) else rect(c)
        o = overlap(r, recorded)
        if o * 2 < want or (not isinstance(c, dict) and o * 2 < _size(r)):
            continue
        if o > most:
            found, most = c, o
    return found


def block(screen):
    """{role: area} of the four view on ``screen`` (any editor types), {} when it shows no four view."""
    if screen is None:
        return {}
    st = state(screen)
    if not st.get("on"):
        return {}
    return _by_role(st, _slots_on(screen, st))


def _slots_on(screen, st):
    """{pane number: area} of the arrangement recorded on ``screen`` ({} when it is not there)."""
    cfg = config(st)
    if cfg == "quad":
        if st.get("rect"):
            g = best(grids(_areas(screen)), st["rect"]) or {}
        else:
            g = roles(screen, panes(screen))         # a record without a rect: four 3D View panels
        return {0: g["top"], 1: g["persp"], 2: g["side"], 3: g["front"]} if g else {}
    rec = st.get("rect")
    if not rec:
        return {}
    near = [a for a in _areas(screen) if overlap(rect(a), rec) * 2 > _size(rect(a))]
    return best(shapes(near, cfg), rec) or {}


def _by_role(st, slots):
    """{role: area} of ``slots`` ({pane number: area}) by the recorded order."""
    o = order(st)
    return {o[i]: a for i, a in slots.items()}


def single(screen):
    """The one panel the four view was folded into (by the recorded rect), else None."""
    st = state(screen) if screen is not None else {}
    if st.get("on") or not st.get("rect"):
        return None
    return best(_areas(screen), st["rect"])


def roles(screen, areas=None):
    """{role: area} of a four view: the block on ``screen``, or ``areas`` by their places (GUI: rects)."""
    if areas is None:
        return block(screen)
    if len(areas) != 4:
        return {}
    cx = sum(a.x + a.width / 2 for a in areas) / 4
    cy = sum(a.y + a.height / 2 for a in areas) / 4
    out = {}
    for a in areas:
        col = 0 if a.x + a.width / 2 < cx else 1
        row = 0 if a.y + a.height / 2 > cy else 1           # Blender y goes up
        role = next(r for r, s in SLOTS.items() if s == (col, row))
        out.setdefault(role, a)
    return out if len(out) == 4 else {}


# --- panel settings -------------------------------------------------------------------------------------------------

def _props(struct):
    out = {}
    for p in struct.bl_rna.properties:
        if p.is_readonly or p.identifier in _SKIP or p.type in ('POINTER', 'COLLECTION'):
            continue
        v = getattr(struct, p.identifier)
        if p.type == 'ENUM' and p.is_enum_flag:
            v = sorted(v)
        elif not isinstance(v, (str, int, float, bool)):
            try:
                v = [float(x) for x in v]
            except TypeError:
                continue
        out[p.identifier] = v
    return out


def _apply_props(struct, values, first=("type",)):
    flags = {p.identifier for p in struct.bl_rna.properties if p.type == 'ENUM' and p.is_enum_flag}
    for key in (*[k for k in first if k in values], *[k for k in values if k not in first]):
        try:
            setattr(struct, key, set(values[key]) if key in flags else values[key])
        except (AttributeError, TypeError, ValueError):
            pass                     # a value this Blender / scene can't take (a studio light that went away ...)


def capture(space):
    """One panel's settings: shading, overlays, object types shown, lens / clip and the camera (the view, and the
    camera object it looks through with its camera zoom / offset)."""
    rv3d = space.region_3d
    view = {}
    if rv3d is not None:
        view = {"perspective": rv3d.view_perspective, "rotation": list(rv3d.view_rotation),
                "location": list(rv3d.view_location), "distance": rv3d.view_distance,
                "side": bool(rv3d.is_orthographic_side_view),
                "camera": space.camera.name if space.camera is not None else "",
                "camera_zoom": rv3d.view_camera_zoom, "camera_offset": list(rv3d.view_camera_offset)}
    shown = {p.identifier: getattr(space, p.identifier) for p in space.bl_rna.properties
             if p.identifier.startswith("show_object_viewport_")}
    return {"shading": _props(space.shading), "overlay": _props(space.overlay),
            "space": {k: getattr(space, k) for k in _SPACE_PROPS}, "shown": shown, "view": view}


def capture_area(area, view_layer=None):
    """One panel's record: its editor type, plus the 3D View settings when it is a 3D View (with the objects its
    Isolate Select shows)."""
    out = {"ui_type": area.ui_type}
    if area.type == 'VIEW_3D':
        out.update(capture(area.spaces.active))
        out["isolate"] = isolated(area.spaces.active, view_layer or bpy.context.view_layer)
    return out


# --- Isolate Select per panel ---------------------------------------------------------------------------------------
# Isolate Select (Ctrl+1) belongs to a Maya panel and stays with it when the layout changes. In Blender it is the 3D
# View's local view, which a split copy of the view doesn't get and which ends with its area, so the four view
# records each panel's isolated objects and makes the local view again in the area that shows that panel.

def isolated(space, view_layer):
    """Names of the objects Isolate Select shows in 3D View ``space``; None when the view isolates nothing."""
    if space is None or space.local_view is None or view_layer is None:
        return None
    out = []
    for ob in view_layer.objects:
        try:
            if ob is not None and ob.local_view_get(space):
                out.append(ob.name)
        except RuntimeError:
            pass
    return out


def _localview(context, window, area):
    region = _window_region(area)
    if region is None:
        return False
    with context.temp_override(window=window, screen=window.screen, area=area, region=region,
                               space_data=area.spaces.active):
        try:
            return bpy.ops.view3d.localview(frame_selected=False) == {'FINISHED'}
        except RuntimeError:
            return False


def set_isolation(context, window, area, names):
    """``area``'s Isolate Select shows exactly the objects ``names`` (None or none left: no Isolate Select). The
    selection, the active object and the camera stay as they are."""
    if window is None or area is None or area.type != 'VIEW_3D':
        return
    space = area.spaces.active
    view_layer = window.view_layer
    obs = [ob for ob in view_layer.objects if ob is not None]
    want = set(names or ())
    if not any(ob.name in want for ob in obs):
        if space.local_view is not None:
            _localview(context, window, area)          # leaves it (the view stays where it is)
        return
    if space.local_view is None:
        editing = any(ob.mode == 'EDIT' for ob in obs)
        selection = [(ob, ob.select_get(view_layer=view_layer)) for ob in obs]
        active = view_layer.objects.active
        if not editing:              # Blender's local view takes the selected objects (in Edit Mode the edited ones)
            for ob in obs:
                try:
                    ob.select_set(ob.name in want, view_layer=view_layer)
                except RuntimeError:
                    pass
        ok = _localview(context, window, area)
        for ob, was in selection:
            try:
                ob.select_set(was, view_layer=view_layer)
            except RuntimeError:
                pass
        if view_layer.objects.active != active:
            view_layer.objects.active = active
        if not ok or space.local_view is None:
            return
    for ob in obs:
        try:
            if ob.local_view_get(space) != (ob.name in want):
                ob.local_view_set(space, ob.name in want)
        except RuntimeError:
            pass
    area.tag_redraw()


def _saved_camera(space, view, scene):
    """The camera a recorded panel looks through: its own camera (by name, set on the panel again), else the scene's
    active camera; None when that camera is gone."""
    if not space.use_local_camera:
        return scene.camera if scene is not None else None
    ob = scene.objects.get(view.get("camera") or "") if scene is not None else None
    if ob is not None:
        space.camera = ob            # only while the view has its own camera: else this sets the scene camera
    return ob


def apply(space, data, scene=None):
    """Put a recorded panel back. A panel that looked through a camera looks through it again, with its camera zoom
    / offset, like a Maya panel keeps its camera; when that camera is gone it shows the perspective view."""
    _apply_props(space.shading, data.get("shading", {}))
    _apply_props(space.overlay, data.get("overlay", {}), first=())
    _apply_props(space, {**data.get("space", {}), **data.get("shown", {})}, first=())
    view, rv3d = data.get("view"), space.region_3d
    if view and rv3d is not None:
        cam = _saved_camera(space, view, scene or bpy.context.scene)
        rv3d.view_perspective = view["perspective"] if view["perspective"] != 'CAMERA' else 'PERSP'
        rv3d.view_rotation = Quaternion(view["rotation"])
        rv3d.view_location = view["location"]
        rv3d.view_distance = view["distance"]
        if view["perspective"] == 'ORTHO':
            rv3d.is_orthographic_side_view = view["side"]
        elif view["perspective"] == 'CAMERA' and cam is not None:
            rv3d.view_perspective = 'CAMERA'
            rv3d.view_camera_zoom = view.get("camera_zoom", rv3d.view_camera_zoom)
            rv3d.view_camera_offset = view.get("camera_offset", tuple(rv3d.view_camera_offset))
            if cam.type == 'CAMERA':
                from ..operators import camera_overscan
                camera_overscan.sync_guides(space, cam)     # the camera's gates may have changed since


def default(space, role, scene):
    """A panel showing Maya's startup camera for ``role`` (persp = Maya's new-scene persp)."""
    from ..operators import units, view
    space.shading.type = DEFAULT_SHADING[role]
    # Blender's area split copies the whole view: a panel split off a view that looks through camera1 would look
    # through camera1 again for View > Cameras > Active Camera. A new panel starts with the scene's camera.
    space.use_local_camera = False
    space.lock_camera = False
    from .. import preferences
    if preferences.get().material_preview_hdri:
        # Blender's Material Preview look (Maya's view has neither): the HDRI as the background, look-dev spheres
        space.shading.use_scene_world = False
        space.shading.studiolight_background_alpha = 1.0
        space.overlay.show_look_dev = True
    rv3d = space.region_3d
    if rv3d is None:
        return
    if role == "persp":
        rv3d.view_perspective = 'PERSP'
        view.home_view(rv3d, units.maya_unit(scene))
        return
    rv3d.view_perspective = 'ORTHO'
    rv3d.view_rotation = AXIS[role]
    rv3d.view_location = (0.0, 0.0, 0.0)
    rv3d.view_distance = view.maya_ortho_distance(space, scene)
    rv3d.is_orthographic_side_view = True


# --- four <-> one ---------------------------------------------------------------------------------------------------

def _window_region(area):
    return next((r for r in area.regions if r.type == 'WINDOW'), None)


def _split(context, window, area, direction, factor):
    screen = window.screen
    before = {a.as_pointer() for a in screen.areas}
    with context.temp_override(window=window, screen=screen, area=area, region=_window_region(area)):
        try:
            if bpy.ops.screen.area_split(direction=direction, factor=factor) != {'FINISHED'}:
                return None
        except RuntimeError:         # poll failed (a maximized pane, an area too small to split)
            return None
    return next((a for a in screen.areas if a.as_pointer() not in before), None)


def _place(context, role, area, saved, window=None):
    """``area`` shows the panel of ``role``: its editor type, and for a 3D View its settings (else Maya's camera)."""
    data = saved.get(role) or {}
    want = data.get("ui_type", 'VIEW_3D')
    if area.ui_type != want:
        try:
            area.ui_type = want
        except (TypeError, ValueError):
            area.ui_type = 'VIEW_3D'
        if area.type == 'OUTLINER':
            from . import maya_outliner
            maya_outliner.setup(area.spaces.active)
    if area.type == 'VIEW_3D':
        space = area.spaces.active
        if space.region_3d is None:
            if window is not None:
                _place_later(window.as_pointer(), area.as_pointer(), role)   # a new 3D View: region data next tick
        elif "shading" in data:
            apply(space, data, context.scene)
        else:
            default(space, role, context.scene)
        from . import startup_camera_views
        startup_camera_views.show(context.scene, area)      # a persp / top / front / side pane is that camera
        set_isolation(context, window or context.window, area, data.get("isolate"))
    area.tag_redraw()


def _place_later(win_ptr, area_ptr, role):
    from .. import live_refs

    def tick():
        window, area = live_refs.find_area(area_ptr, win_ptr)
        if window is not None and area is not None and area.type == 'VIEW_3D' \
                and area.spaces.active.region_3d is not None:
            _place(bpy.context, role, area, state(window.screen).get("panes", {}), window)
        return None
    bpy.app.timers.register(tick, first_interval=0.0)


def _factor(f, default):
    """A split factor kept off the middle (Blender's side rule needs it) and off the edges."""
    try:
        f = min(0.85, max(0.15, float(f)))
    except (TypeError, ValueError):
        return default
    if abs(f - 0.5) < 1e-4:
        f = default
    return f


def _leaves(node):
    return [node] if isinstance(node, int) else _leaves(node[1]) + _leaves(node[2])


def _inner(node):
    """The splits of an arrangement tree, parent before children (first child first)."""
    return [] if isinstance(node, int) else [node] + _inner(node[1]) + _inner(node[2])


def _share(lo, cut, after, hi):
    """Where the border between two panels lies, as ``screen.area_split`` takes its factor: ``lo`` .. ``cut`` the
    first panel (px, end excluded), ``after`` .. ``hi`` the second one.

    An area's rect lies ``pad`` px inside its edges on every side, the window's edges too (half the gap between two
    neighbours). Blender puts a split ``round(factor * size)`` px from the split area's first edge; the share is
    taken against a size half a pixel short of that, so it rounds back to the same border."""
    pad = max(0, (after - cut + 1) // 2)
    v0, v1, line = lo - pad, hi - 1 + pad, cut - 1 + pad
    return round((line - v0) / max(v1 - v0 + 0.5, 1.0), 4)


def proportions(placed, cfg="quad", order_=FOUR_ORDER):
    """The split factors of an arrangement {role: area}, one per split of its tree (parent first): where each border
    lies across the panel it splits, in the terms ``screen.area_split`` takes its factor in (``enter``), so an
    arrangement made again from them has the same borders (shares of the panels' own sizes left out the pixels of
    the borders and moved a border by a pixel on every Space round trip). For the four view: [bottom row share, top
    row's left share, bottom row's left share]."""
    slot = {i: placed[r] for i, r in enumerate(order_) if r in placed}
    out = []
    for d, first, second in _inner(TREES[cfg]):
        a = union(rect(slot[i]) for i in _leaves(first))
        b = union(rect(slot[i]) for i in _leaves(second))
        if d == "H":                              # first = top: the share runs from the bottom
            out.append(_share(b[1], b[3], a[1], a[3]))
        else:
            out.append(_share(a[0], a[2], b[0], b[2]))
    return out


def factors(st):
    """The split factors of the arrangement recorded in ``st`` (``proportions``), kept off the middle and the edges;
    even ones when none are recorded. An even split puts the new area on the side that needs no more splitting, so
    the panel that is split again is the one that already has its size."""
    splits = _inner(TREES[config(st)])
    got = st.get("split") or []
    out = []
    for n, (d, first, second) in enumerate(splits):
        # Blender: HORIZONTAL above 0.5 = new area on top, VERTICAL below 0.5 = new area on the left
        if isinstance(first, int) == isinstance(second, int):
            even = SPLITS[0] if d == "H" else SPLITS[1]
        elif d == "H":
            even = SPLITS[0] if isinstance(first, int) else SPLITS[1]
        else:
            even = SPLITS[1] if isinstance(first, int) else SPLITS[0]
        out.append(_factor(got[n], even) if n < len(got) and got[n] is not None else even)
    return out


def _split_node(context, window, area, node, fs, splits):
    """Split ``area`` into the panes of ``node``: {pane number: area} placed now, and [(area, node)] still to split
    (an area made by this call has no size until the screen is next laid out). None when Blender refused."""
    if isinstance(node, int):
        return {node: area}, []
    d, first, second = node
    f = fs[splits.index(node)]
    new = _split(context, window, area, 'HORIZONTAL' if d == "H" else 'VERTICAL', f)
    if new is None:
        return None
    if d == "H":
        a, b = (new, area) if f > 0.5 else (area, new)
    else:
        a, b = (new, area) if f < 0.5 else (area, new)
    placed, later = {}, []
    for part, sub in ((a, first), (b, second)):
        if isinstance(sub, int):
            placed[sub] = part
        elif part.width > 1 and part.height > 1:
            got = _split_node(context, window, part, sub, fs, splits)
            if got is None:
                return None
            placed.update(got[0])
            later += got[1]
        else:
            placed[_kept_leaf(sub, fs, splits)] = part      # one panel so far: the pane it keeps when split
            later.append((part, sub))
    return placed, later


def _kept_leaf(node, fs, splits):
    """The pane an area split into ``node`` stays (``screen.area_split`` keeps the area on the far side of the new
    one)."""
    while not isinstance(node, int):
        d, first, second = node
        f = fs[splits.index(node)]
        node = second if (f > 0.5 if d == "H" else f < 0.5) else first
    return node


def enter(context, area, window=None, whole=None):
    """``area`` (one panel, any editor) becomes the recorded arrangement (the four view unless another one is
    recorded), in the proportions it had (``factors``). Returns the roles placed now ({} when it can't split: always
    in background mode, where a split-off area stays 0 x 0).
    ``whole``: the panel's rect when its own is not laid out yet (a panel joined in this call keeps its old rect until
    the screen is next laid out; splitting goes by the screen's corners, not by that rect).

    Every split is made in this call where the panel has its size, so the screen never shows a half-made layout; a
    part without a size yet is split from a timer one tick later (``_split_later``; pointers only, #36)."""
    window = window or context.window
    screen = window.screen
    if bpy.app.background:
        return {}
    st = state(screen)
    saved = st.get("panes", {})
    single = st.get("single", "persp")
    saved[single] = {**saved.get(single, {}), **capture_area(area, window.view_layer)}
    for role, ui_type in (st.pop("types", None) or {}).items():     # a saved layout's panels
        saved.setdefault(role, {})["ui_type"] = ui_type
    whole = list(whole or rect(area))
    cfg, o = config(st), order(st)
    tree = TREES[cfg]
    got = _split_node(context, window, area, tree, factors(st), _inner(tree))
    if got is None:
        return {}
    slots, later = got
    st.update(on=True, panes=saved, rect=whole, config=cfg, order=o)
    _save_state(screen, st)
    placed = {o[i]: a for i, a in slots.items()}
    for role, a in placed.items():
        _place(context, role, a, saved, window)
    for part, sub in later:
        _split_later(window.as_pointer(), part.as_pointer(), sub, cfg)
    return placed


def _split_later(win_ptr, part_ptr, node, cfg, tries=20):
    from .. import live_refs
    _pending[win_ptr] = _pending.get(win_ptr, 0) + 1

    def tick():
        nonlocal tries
        window, part = live_refs.find_area(part_ptr, win_ptr)
        if window is not None and part is not None and (part.width < 2 or part.height < 2):
            tries -= 1
            if tries > 0:
                return 0.05
        try:
            if window is not None and part is not None and part.width > 1 and part.height > 1:
                st = state(window.screen)
                tree = TREES[cfg]
                got = _split_node(bpy.context, window, part, node, factors(st), _inner(tree))
                if got is not None:
                    o, saved = order(st), st.get("panes", {})
                    for i, a in got[0].items():
                        _place(bpy.context, o[i], a, saved, window)
                    for p, sub in got[1]:
                        _split_later(win_ptr, p.as_pointer(), sub, cfg)
        finally:
            _done_later(win_ptr)
        return None
    bpy.app.timers.register(tick, first_interval=0.0)


# --- a layout still being made, and a viewport split into more panels than its layout (#732) ----------------------

_pending = {}            # window pointer -> layout changes left for a later tick


def _done_later(win_ptr):
    n = _pending.get(win_ptr, 0) - 1
    if n > 0:
        _pending[win_ptr] = n
    else:
        _pending.pop(win_ptr, None)


def settling(window):
    """True while the layout of ``window`` is still being made: a split left for a later tick, or an area Blender has
    not laid out yet. A layout pressed again meanwhile would find no layout and split a panel again (#732)."""
    if window is None:
        return False
    if _pending.get(window.as_pointer()):
        return True
    if bpy.app.background:
        return False
    return any(a.width < 2 or a.height < 2 for a in window.screen.areas)


def broken(screen):
    """The screen records a layout as shown but its panels are not found: the viewport is split into some other set
    of 3D View panels (a layout pressed again before it was whole, in an older kit)."""
    return screen is not None and bool(state(screen).get("on")) and not block(screen) and len(panes(screen)) > 1


def _joinable(rects, tol, keep_ptr):
    """Two panels (pointers) whose rects share a whole edge: (the one that stays, the one it takes over) — the kept
    panel stays when it is one of them. None when no two do."""
    def near(a, b):
        return abs(a - b) <= tol
    ptrs = sorted(rects, key=lambda p: p != keep_ptr)
    for p in ptrs:
        r = rects[p]
        for q in ptrs:
            if q == p:
                continue
            s = rects[q]
            side = near(r[0], s[0]) and near(r[2], s[2]) and (near(r[1], s[3]) or near(r[3], s[1]))
            row = near(r[1], s[1]) and near(r[3], s[3]) and (near(r[0], s[2]) or near(r[2], s[0]))
            if side or row:
                return p, q
    return None


def merge_panes(context, window, keep=None):
    """Join the 3D View panels of ``window`` that make one rectangle into one panel (Maya's Single Pane leaves one
    panel, however many the viewport shows): two panels sharing a whole edge are joined until none are left. ``keep``
    (a panel) stays, else the largest one. (the panel left, its rect once laid out), or (None, None) when nothing
    was joined (or without a UI)."""
    if bpy.app.background:           # screen.area_join crashes without a UI
        return None, None
    areas = panes(window.screen)
    if len(areas) < 2:
        return None, None
    if keep is None or keep.as_pointer() not in {a.as_pointer() for a in areas}:
        keep = max(areas, key=lambda a: a.width * a.height)
    rects = {a.as_pointer(): rect(a) for a in areas}
    # a point inside each panel that stays inside it however many it takes over (a joined area's rect is laid out
    # on the next tick)
    probe = {p: ((r[0] + r[2]) // 2, (r[1] + r[3]) // 2) for p, r in rects.items()}
    keep_ptr, tol = keep.as_pointer(), border_gap()
    joined = False
    for a in areas:
        if a.as_pointer() != keep_ptr:
            set_isolation(context, window, a, None)
    while len(rects) > 1:
        pair = _joinable(rects, tol, keep_ptr)
        if pair is None:
            break
        p, q = pair
        if not _join(context, window, probe[p], probe[q]):
            break
        rects[p] = union((rects[p], rects.pop(q)))
        joined = True
    if not joined:
        return None, None
    kept = next((a for a in window.screen.areas if a.as_pointer() == keep_ptr), None)
    if kept is not None:
        kept.tag_redraw()
    return kept, rects[keep_ptr]


def _repair(context, window, area=None):
    """A ``broken`` viewport back to one panel (``area`` stays when it is a panel), its layout record off. The panel,
    or None."""
    screen = window.screen
    kept, whole = merge_panes(context, window, area)
    if kept is not None:
        st = state(screen)
        st.update(on=False, rect=list(whole))
        _save_state(screen, st)
    return kept


def _again_later(window, area, action):
    """Run ``action(context, window, area)`` on the next tick (a panel just joined is laid out by then)."""
    from .. import live_refs
    win_ptr, area_ptr = window.as_pointer(), area.as_pointer()
    _pending[win_ptr] = _pending.get(win_ptr, 0) + 1

    def tick():
        _done_later(win_ptr)                 # the action itself may make the layout
        try:
            win, a = live_refs.find_area(area_ptr, win_ptr)
            if win is not None and a is not None:
                with bpy.context.temp_override(window=win):
                    action(bpy.context, win, a)
        except (ReferenceError, RuntimeError):
            pass
        return None
    bpy.app.timers.register(tick, first_interval=0.0)


def remember(screen):
    """Keep the panels' settings on the screen (Maya's panels keep theirs across layouts)."""
    placed = roles(screen)
    if not placed:
        return {}
    st = state(screen)
    saved = st.get("panes", {})
    for role, a in placed.items():
        saved[role] = {**saved.get(role, {}), **capture_area(a)}     # a Graph Editor keeps its old 3D settings
        if a.type != 'VIEW_3D':
            saved[role].pop("isolate", None)
    st["panes"] = saved
    st["rect"] = list(union(rect(a) for a in placed.values()))
    st["split"] = proportions(placed, config(st), order(st))
    _save_state(screen, st)
    return placed


def leave(context, keep=None, window=None, role=None):
    """Back to one panel: ``keep`` (an area of the layout) or the panel of ``role`` (else pane 1's) stays. GUI
    only."""
    window = window or context.window
    screen = window.screen
    placed = remember(screen)
    st = state(screen)
    if not placed:
        st["on"] = False
        _save_state(screen, st)
        return None
    if keep is None or keep.as_pointer() not in {a.as_pointer() for a in placed.values()}:
        keep = placed.get(role or "persp") or placed[next(r for r in order(st) if r in placed)]
    keep_role = next(r for r, a in placed.items() if a == keep)
    if bpy.app.background:           # screen.area_join crashes without a UI
        return None
    keep_ptr = keep.as_pointer()
    for a in placed.values():        # the panels that go away leave Isolate Select (kept in their record)
        if a != keep:
            set_isolation(context, window, a, None)
    _join_into(context, window, placed, keep_role, config(st), order(st))
    kept = next((a for a in screen.areas if a.as_pointer() == keep_ptr), None)
    st.update(on=False, single=keep_role)
    _save_state(screen, st)
    if kept is not None:
        kept.tag_redraw()
    return kept


def _centre(*areas):
    x0 = min(a.x for a in areas)
    y0 = min(a.y for a in areas)
    x1 = max(a.x + a.width for a in areas)
    y1 = max(a.y + a.height for a in areas)
    return (x0 + x1) // 2, (y0 + y1) // 2


def _join(context, window, source_xy, target_xy):
    """``screen.area_join``: the area at ``source_xy`` takes over the one at ``target_xy`` (window px; same props in
    4.5 / 5.0 / 5.2)."""
    with context.temp_override(window=window, screen=window.screen):
        try:
            return bpy.ops.screen.area_join(source_xy=source_xy, target_xy=target_xy) == {'FINISHED'}
        except RuntimeError:
            return False


def _join_into(context, window, placed, keep_role, cfg="quad", order_=FOUR_ORDER):
    """The panels back into the kept one, joined only with each other (``screen.area_close`` gave a closing
    panel to whichever neighbour shared its edge — the Outliner / Properties column took half the viewport), along
    the arrangement's splits from the inside out: the other side of a split is made one panel first, then the kept
    side, then the kept panel takes the other side."""
    slot = {i: placed[r] for i, r in enumerate(order_) if r in placed}
    keep = order_.index(keep_role)

    def centre(node):
        return _centre(*(slot[i] for i in _leaves(node)))

    def collapse(node, into):
        if isinstance(node, int):
            return
        _d, first, second = node
        mine, other = (first, second) if into in _leaves(first) else (second, first)
        collapse(other, _leaves(other)[0])
        collapse(mine, into)
        _join(context, window, _centre(slot[into]), centre(other))
    collapse(TREES[cfg], keep)


def tap(context, area=None, window=None):
    """Maya Space tap over ``area``: in the four view the panel under the mouse (any editor) stays alone; the panel
    the four view was folded into (or any 3D View panel) becomes the four view again. Returns 'single' / 'four' when
    done, 'failed' when Blender refused the split / join (or the four view is folded for a moment, ``busy``), 'busy'
    while the layout is still being made (``settling``), None when ``area`` is no panel of the layout (the caller
    maximizes it)."""
    window = window or context.window
    area = area or context.area
    from .toolbox import is_toolbox
    if window is None or area is None or (area.type == 'VIEW_3D' and is_toolbox(area.spaces.active)):
        return None
    if busy(window):
        return "failed"
    if settling(window):
        return "busy"                # tapped again while the layout is still being made: it stays as it comes
    screen = window.screen
    _seed(screen)
    if broken(screen) and area.as_pointer() in {a.as_pointer() for a in panes(screen)}:
        if _repair(context, window, area) is not None:      # a viewport of stray panels: the one under the mouse
            return "single"
    four = block(screen)
    if four:
        if area.as_pointer() not in {a.as_pointer() for a in four.values()}:
            return None
        if bpy.app.background:
            return "failed"          # screen.area_join needs the Blender window
        st0 = state(screen)
        cfg0, o0 = config(st0), order(st0)
        role = next(r for r, a in four.items() if a.as_pointer() == area.as_pointer())
        if leave(context, keep=area, window=window) is None:
            return "failed"
        _push_pop(screen, cfg0, o0, role)
        return "single"
    one = single(screen)
    if area.type != 'VIEW_3D' and (one is None or one.as_pointer() != area.as_pointer()):
        return None
    if not enter(context, area, window):
        return "failed"
    _push(screen)
    return "four"


def toggle(context, area=None, window=None):
    """Maya Space tap: four view -> the panel under the mouse alone; one panel -> the four view again."""
    window = window or context.window
    area = area or context.area
    got = tap(context, area, window)
    if got == "four":
        return block(window.screen)
    if got == "single":
        return area
    return None


def set_layout(context, window, four, area=None):
    """Panels > Layouts / Tool Box quick layouts: Four View (``four``) or Single Perspective View. A four view is
    never split again and one panel never joined again. Returns the four view's roles / the single panel, None when
    nothing could be done."""
    from .toolbox import is_toolbox
    screen = window.screen
    if area is not None and area.type == 'VIEW_3D' and is_toolbox(area.spaces.active):
        area = None
    if settling(window):                  # pressed again before the layout is whole: it stays as it comes (#732)
        return block(screen) or None
    if four:
        _seed(screen)
        if broken(screen):                # stray panels: one panel first, the four view from it on the next tick
            kept = _repair(context, window, area)
            if kept is None:
                return None
            _again_later(window, kept, lambda ctx, win, a: set_layout(ctx, win, True, a))
            return {"persp": kept}
        placed = block(screen)
        if placed and config(state(screen)) == "quad":
            return placed
        if placed:                        # another arrangement: Maya's Four View in its place
            return set_arrangement(context, window, "quad", area, FOUR_ORDER)
        target = single(screen) or area
        if target is None:
            return None
        st = state(screen)
        if config(st) != "quad" or order(st) != list(FOUR_ORDER):
            st.update(config="quad", order=list(FOUR_ORDER), split=None)
            _save_state(screen, st)
        placed = enter(context, target, window) or None
        if placed:
            _push(screen)
        return placed
    if is_four(screen):
        kept = leave(context, window=window, role="persp")
    else:
        kept = _one_panel(context, window, single(screen) or area)
    if kept is not None and kept.type != 'VIEW_3D':
        kept.ui_type = 'VIEW_3D'          # Maya Single Perspective View = the persp camera's panel
    return kept


def _one_panel(context, window, kept):
    """Single Pane with no layout shown: ``kept`` — and any 3D View panels beside it joined into one first (Maya's
    Single Pane always leaves one panel)."""
    if kept is not None and kept.as_pointer() not in {a.as_pointer() for a in panes(window.screen)}:
        return kept                       # another editor left alone: the 3D Views elsewhere are not its panels
    joined, whole = merge_panes(context, window, kept)
    if joined is None:
        return kept
    st = state(window.screen)
    st.update(on=False, rect=list(whole))
    _save_state(window.screen, st)
    return joined


# --- docks and kit windows beside the whole four view ----------------------------------------------------------

_folded = set()          # window pointers whose four view is folded into one panel for a moment


def busy(window):
    return window is not None and window.as_pointer() in _folded


def fold(context, window, keep=None):
    """Fold the four view of ``window`` into one panel for a moment (``keep``: the panel that stays, else persp). The
    panel, or None. ``unfold`` brings the four view back."""
    kept = leave(context, keep=keep, window=window, role=None if keep is not None else "persp")
    if kept is not None:
        _folded.add(window.as_pointer())
    return kept


def unfold(context, window, panel, whole=None):
    """The four view again in ``panel`` (``fold``); its panels get their settings back. ``whole``: the panel's rect
    when it was just joined (``enter``). ``busy`` until the four view is whole."""
    ptr = window.as_pointer()
    if panel is None or is_four(window.screen) or not enter(context, panel, window, whole):
        _folded.discard(ptr)
        return
    release_when_whole(window)


def whole_on(screen):
    """The screen shows every panel of the recorded arrangement."""
    return len(block(screen)) == COUNT[config(state(screen))]


def release_when_whole(window, tries=25):
    """``busy`` ends once the screen shows four whole panels again (areas changed in a call get their rects when the
    screen is next laid out, between ticks)."""
    from .. import live_refs
    ptr = window.as_pointer()
    left = [tries]

    def whole():
        win = live_refs.window(ptr)
        left[0] -= 1
        if win is None or whole_on(win.screen) or left[0] <= 0:
            _folded.discard(ptr)
            return None
        return 0.02
    bpy.app.timers.register(whole, first_interval=0.0)


def in_one_panel(context, window, action, keep=None, after=None):
    """Run ``action(context, window, panel)`` with the four view folded into one panel, then open the four view again
    in that panel, with its proportions. Used for a dock beside the whole four view, never inside one of its panels.
    The folded panel gets its size on the next tick (the action sizes the dock from it), and the action and the new
    four view run in that tick; the four view's last row is split one tick later (``enter``): two ticks folded.
    False when the four view could not be folded."""
    from .. import live_refs
    kept = fold(context, window, keep)
    if kept is None:
        return False
    win_ptr, kept_ptr = live_refs.pointer(window), kept.as_pointer()

    def again():
        win, panel = live_refs.find_area(kept_ptr, win_ptr or None)
        win = win or live_refs.window(win_ptr)
        try:
            if win is not None:
                with bpy.context.temp_override(window=win):
                    unfold(bpy.context, win, panel)
                if after is not None:
                    after(win.screen)
            else:
                _folded.discard(win_ptr)
        except (ReferenceError, RuntimeError):
            _folded.discard(win_ptr)
        return None

    def act():
        win, panel = live_refs.find_area(kept_ptr, win_ptr or None)
        if panel is None:
            _folded.discard(win_ptr)
            return None
        try:
            with bpy.context.temp_override(window=win):
                action(bpy.context, win, panel)
        except (ReferenceError, RuntimeError):
            pass
        return again()                 # the panel the action split keeps its place: the four view now
    bpy.app.timers.register(act, first_interval=0.0)
    return True


def beside(screen, area):
    """True when ``area`` (not a panel) shares most of one side of the four view on ``screen``: a dock column or row
    beside the whole view."""
    four = block(screen) if screen is not None else {}
    if not four or area is None or area.as_pointer() in {a.as_pointer() for a in four.values()}:
        return False
    r, q, gap = union(rect(a) for a in four.values()), rect(area), border_gap()

    def shared(lo0, hi0, lo1, hi1):
        return min(hi0, hi1) - max(lo0, lo1)
    if abs(q[2] - r[0]) <= gap or abs(q[0] - r[2]) <= gap:            # left / right of the view
        return shared(q[1], q[3], r[1], r[3]) > 0.6 * (r[3] - r[1])
    if abs(q[3] - r[1]) <= gap or abs(q[1] - r[3]) <= gap:            # below / above it
        return shared(q[0], q[2], r[0], r[2]) > 0.6 * (r[2] - r[0])
    return False


def pane_of(screen, area):
    """True when ``area`` is one of the panels of the four view on ``screen``."""
    return area is not None and area.as_pointer() in {a.as_pointer() for a in block(screen).values()}


def collapse_all(context):
    """Every four view back to its persp panel (switching to Blender / disabling: the user's screen as it was)."""
    if bpy.app.background:
        return 0
    n = 0
    for window in context.window_manager.windows:
        if is_four(window.screen):
            if leave(context, window=window, role="persp") is not None:
                n += 1
    return n


# --- Panels > Layouts: Maya's arrangements and their history ------------------------------------------------------

def _entry(st):
    """The arrangement shown, as a history entry: [arrangement or "single", pane order, the single panel's role]."""
    return [config(st) if st.get("on") else "single", order(st), st.get("single", "persp")]


def _push(screen, st=None):
    """Remember the arrangement now shown (Previous / Next Arrangement): a new one after the one shown drops those
    that came after it, and only the last ``HISTORY`` stay."""
    st = st or state(screen)
    hist, i = _history(st)
    hist = hist[:i + 1] + [_entry(st)]
    st["hist"] = hist[-HISTORY:]
    st["hist_i"] = len(st["hist"]) - 1
    _save_state(screen, st)


def _history(st):
    """The history and the place in it (a screen with none: the panel shown, then the four view, like a new Maya
    scene)."""
    hist = st.get("hist")
    if isinstance(hist, list) and hist:
        return hist, min(max(int(st.get("hist_i", 0)), 0), len(hist) - 1)
    now = _entry(st)
    if now[0] == "single":
        return [now, ["quad", list(FOUR_ORDER), now[2]]], 0
    return [now], 0


def _seed(screen):
    """Keep the history as it is before the layout changes (a screen without one: ``_history``)."""
    st = state(screen)
    if not (isinstance(st.get("hist"), list) and st["hist"]):
        st["hist"], st["hist_i"] = _history(st)
        _save_state(screen, st)


def _swap_first(o, role):
    """Pane order with ``role`` in pane 1: it changes places with the role there."""
    o = list(o)
    if role in o:
        i = o.index(role)
        o[0], o[i] = o[i], o[0]
    return o


def _focused(screen, area):
    """The panel of the layout the command came from (Maya: the panel with focus), else None."""
    placed = block(screen)
    if area is not None and area.as_pointer() in {a.as_pointer() for a in placed.values()}:
        return area
    return None


def set_arrangement(context, window, cfg, area=None, order_=None, push=True):
    """Panels > Layouts: show the arrangement ``cfg`` ("single" or one of ``CONFIGS``). Single Pane keeps the panel
    the menu came from (Space brings the arrangement back); another arrangement keeps the panes in their order (from
    one panel: that panel moves to pane 1) with even sizes. ``order_``: the pane order to use instead (history).
    Returns the roles placed / the kept panel, None when nothing could be done (or True when the layout changes on
    the next tick, from another arrangement)."""
    from .toolbox import is_toolbox
    screen = window.screen
    if area is not None and area.type == 'VIEW_3D' and is_toolbox(area.spaces.active):
        area = None
    if settling(window):
        return None
    _seed(screen)
    if cfg != "single" and broken(screen):
        kept = _repair(context, window, area)
        if kept is None:
            return None
        _again_later(window, kept, lambda ctx, win, a: set_arrangement(ctx, win, cfg, a, order_, push))
        return True
    st = state(screen)
    shown = block(screen)
    if cfg == "single":
        if not shown:
            return _one_panel(context, window, single(screen) or area)
        if bpy.app.background:
            return None
        kept = leave(context, keep=_focused(screen, area), window=window)
        if kept is not None and push:
            _push(screen)
        return kept
    if cfg not in TREES:
        return None
    if shown:
        if config(st) == cfg and (order_ is None or list(order_) == order(st)):
            return shown
        if bpy.app.background:
            return None

        def again(_ctx, win, _panel):
            s = state(win.screen)
            s.update(config=cfg, order=list(order_ or order(s)), split=None)
            _save_state(win.screen, s)
        done = in_one_panel(context, window, again, keep=_focused(screen, area), after=_push if push else None)
        return True if done else None
    target = single(screen) or area
    if target is None:
        return None
    fresh = FOUR_ORDER if st.get("panes") else START_ORDER
    o = list(order_) if order_ is not None else _swap_first(order(st, fresh), st.get("single", "persp"))
    st.update(config=cfg, order=o, split=None)
    _save_state(screen, st)
    placed = enter(context, target, window) or None
    if placed and push:
        _push(screen)
    return placed


def step_history(context, window, step, area=None):
    """Previous (``step`` -1) / Next (+1) Arrangement: the arrangement before / after the one shown, round from
    either end. None when there is nothing to go to."""
    screen = window.screen
    st = state(screen)
    hist, i = _history(st)
    if len(hist) < 2:
        return None
    i = (i + step) % len(hist)
    cfg, o, role = hist[i]
    st.update(hist=hist, hist_i=i)
    _save_state(screen, st)
    if cfg == "single":
        shown = block(screen)
        if not shown:
            return single(screen) or area
        return set_arrangement(context, window, "single", shown.get(role), push=False)
    return set_arrangement(context, window, cfg, area, order_=o, push=False)


# --- Panels > Saved Layouts: Maya's named layouts made of panels the kit shows in a pane ----------------------
# name -> (arrangement, [(role, editor) for panes 1..], split factors or None = even). The Hypergraph, the Hypershade
# and the Render View are kit / Blender windows, not panes: those layouts show the panes the kit can (WINDOWS) and open
# the windows beside them, so one click still gives the editors next to the persp view. Blender has no Relationship
# Editor: its pane is an Outliner (sets and layers are collections there). Stereo has no pane at all (greyed).
SAVED = {
    "Four View": ("quad", [("top", 'VIEW_3D'), ("persp", 'VIEW_3D'), ("side", 'VIEW_3D'), ("front", 'VIEW_3D')],
                  None),
    "Front/Persp": ("vertical2", [("front", 'VIEW_3D'), ("persp", 'VIEW_3D')], None),
    "Persp/Graph/Outliner": ("bottom3", [("persp", 'VIEW_3D'), ("top", 'FCURVES'), ("side", 'OUTLINER')],
                             [0.45, 0.221]),
    "Persp/Trax": ("horizontal2", [("persp", 'VIEW_3D'), ("top", 'NLA_EDITOR')], [0.36]),
    "Persp/Camera Sequencer": ("horizontal2", [("persp", 'VIEW_3D'), ("top", 'SEQUENCE_EDITOR')], [0.36]),
    "Persp/Trax/Outliner": ("bottom3", [("persp", 'VIEW_3D'), ("top", 'NLA_EDITOR'), ("side", 'OUTLINER')],
                            [0.45, 0.221]),
    "Persp/Graph": ("horizontal2", [("persp", 'VIEW_3D'), ("top", 'FCURVES')], [0.539]),
    "Persp/UV Editor": ("vertical2", [("persp", 'VIEW_3D'), ("top", 'UV')], None),
    "Script Editor/Persp": ("vertical2", [("top", 'TEXT_EDITOR'), ("persp", 'VIEW_3D')], None),
    "Persp/Graph/Hypergraph": ("horizontal2", [("persp", 'VIEW_3D'), ("top", 'FCURVES')], [0.5]),
    "Hypershade/Outliner/Persp": ("vertical2", [("side", 'OUTLINER'), ("persp", 'VIEW_3D')], None),
    "Persp/Relationship Editor": ("horizontal2", [("persp", 'VIEW_3D'), ("top", 'OUTLINER')], [0.39]),
}
# name -> the windows a saved layout opens beside its panes (a name not in SAVED: the single persp view)
WINDOWS = {
    "Persp/Hypergraph": ("allset.hypergraph",),
    "Persp/Graph/Hypergraph": ("allset.hypergraph",),
    "Hypershade/Render/Persp": ("allset.hypershade", "render.view_show"),
    "Hypershade/Outliner/Persp": ("allset.hypershade",),
    "Hypershade/Persp": ("allset.hypershade",),
    "Hypershade/Render/Persp Vertical": ("allset.hypershade", "render.view_show"),
}


def saved_plan(name):
    """(arrangement, pane order, {role: editor}, split) of the saved layout ``name``; None for one the kit has not."""
    got = SAVED.get(name)
    if got is None:
        from .user_layouts import layouts      # the layouts you saved (Save Current Layout...)
        got = layouts().get(name)
    if got is None:
        return None
    cfg, panes_, split = got
    shown = [r for r, _t in panes_]
    o = shown + [r for r in FOUR_ORDER if r not in shown]
    return cfg, o, dict(panes_), split


def set_saved(context, window, name, area=None):
    """Panels > Saved Layouts ``name``: its arrangement, each pane showing its panel (any panel of another type comes
    back as that editor), in the layout's sizes. Single Perspective View: ``set_layout``. Returns like
    ``set_arrangement``."""
    if name == "Single Perspective View":
        return set_layout(context, window, False, area)
    plan = saved_plan(name)
    if plan is None:
        return None
    cfg, o, types, split = plan
    from .toolbox import is_toolbox
    screen = window.screen
    if area is not None and area.type == 'VIEW_3D' and is_toolbox(area.spaces.active):
        area = None
    if settling(window):
        return None
    _seed(screen)
    if broken(screen):
        kept = _repair(context, window, area)
        if kept is None:
            return None
        _again_later(window, kept, lambda ctx, win, a: set_saved(ctx, win, name, a))
        return True
    if block(screen):
        if bpy.app.background:
            return None

        def again(_ctx, win, _panel):
            s = state(win.screen)
            s.update(config=cfg, order=o, split=split, types=types)
            _save_state(win.screen, s)
        done = in_one_panel(context, window, again, keep=_focused(screen, area), after=_push)
        return True if done else None
    target = single(screen) or area
    if target is None:
        return None
    st = state(screen)
    st.update(config=cfg, order=o, split=split, types=types)
    _save_state(screen, st)
    placed = enter(context, target, window) or None
    if placed:
        _push(screen)
    return placed


def _push_pop(screen, cfg, o, role):
    """Space over a panel of an arrangement: the history also keeps the arrangement with that panel moved to pane 1
    (where it goes while shown alone), just before the arrangement itself, like Maya's: Previous shows the
    arrangement, then that one."""
    st = state(screen)
    hist, i = _history(st)
    moved = _swap_first(o, role)
    if moved != list(o) and hist and hist[i][0] == cfg:
        hist = hist[:i] + [[cfg, moved, role]] + hist[i:]
        drop = max(0, len(hist) - HISTORY)
        st["hist"], st["hist_i"] = hist[drop:], i + 1 - drop
        _save_state(screen, st)
    _push(screen)
