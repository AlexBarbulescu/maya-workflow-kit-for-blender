# SPDX-License-Identifier: GPL-3.0-or-later
"""Maya UV Editor heads-up displays: View > Heads-Up Display > Isolate Select / UV Position / UV Statistics.

Maya:
all three are on in a new UV Editor. Kit drawing: text #cfcfcf, ~10 px caps, 5 px from
the view's left / right edge, baseline 7 px above its bottom; a second line 20 px higher.

- UV Statistics, bottom right: "(a/b) UV shells, (c/d) overlapping UVs, (e/f) reversed UVs" — first number = among
  the selected components, second = over the objects (Maya counts objects selected as objects; Blender's edit-mode
  objects are always selected, so the kit always shows the totals). Shells are Maya's: faces sharing
  any UV, a corner is enough. Overlapping UVs = UVs lying exactly on
  a UV of another shell (stacked shells counted 8, a partly overlapping shell 0), reversed UVs = UVs of
  faces whose UV winding is clockwise.
  View > Heads-Up Display > UV Statistics □ (``UV Statistics HUD Options``) picks the parts: UV Shell count,
  Overlapping UV count, Reversed UV count (on) and Percentage of used UV space (off), with its U / V range (0-1).
  The percentage = the share of a 100 x 100 grid of points over the range (the range's lower edges included, the
  upper ones not) that lie in a shown UV face, edges included; stacked faces count once:
  "51% used UV space (U  0- 1, V  0- 1)" for the default cube.
- UV Position, bottom left: "U:  <u> V:  <v>" = centre of the selected UVs' bounding box (UVs 0.1 0.1 0.3 0.5 ->
  0.3), 3 decimals without trailing zeros; nothing when nothing is selected.
- Isolate Select: "Isolated Selection (Ctrl + 1)" centred one line above the bottom while the view is isolated.
"""

import time

import blf
import numpy as np
import bmesh
import bpy
from bpy.props import BoolProperty

from ..operators import uv_arrays, uv_shells
from .. import compat

TEXT_RGB = (0.81, 0.81, 0.81)        # #cfcfcf (HUD text)
FONT_PX = 10                         # HUD caps ~7 px high
MARGIN_PX = 5
BASELINE_PX = 7
LINE_PX = 20
ISOLATE_TEXT = "Isolated Selection (Ctrl + 1)"
REFRESH_S = 0.25                     # statistics are recomputed at most this often (or after a depsgraph update)
STACK_EPS = 1e-6                     # "overlapping" = the same position (kit cuts sit uv_islands.NUDGE apart)

_handle = []
_cache = {"at": 0.0, "key": None, "value": None, "last": None, "centre": None}


# --- pure helpers (tests/test_step206_uv.py) ---------------------------------------------------------------------

def fmt(x):
    """Maya HUD number: 3 decimals, trailing zeros dropped (0.2, 0.123, 0.165)."""
    s = "%.3f" % x
    s = s.rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def position_text(points):
    if not points:
        return ""
    us = [p[0] for p in points]
    vs = [p[1] for p in points]
    return "U:  %s V:  %s" % (fmt((min(us) + max(us)) / 2), fmt((min(vs) + max(vs)) / 2))


OPTIONS_KEY = "uv_statistics_hud"        # the option window's saved values (operators/option_windows_uv.py)
DEFAULT_PARTS = {"shells": True, "overlapping": True, "reversed": True, "used": False,
                 "min_u": 0.0, "max_u": 1.0, "min_v": 0.0, "max_v": 1.0}
GRID = 100                               # used UV space: GRID x GRID points over the range
EDGE_EPS = 1e-6                          # a point this close to a face edge (UV units) is on the edge


def parts():
    """The UV Statistics parts and the used-space range saved in its option window (defaults otherwise)."""
    from ..operators import option_windows
    out = dict(DEFAULT_PARTS)
    out.update({k: v for k, v in (option_windows.saved(OPTIONS_KEY) or {}).items() if k in out})
    return out


def _range_number(x):
    s = ("%.2f" % x).rstrip("0").rstrip(".")
    return "%2s" % ("0" if s in ("-0", "") else s)


def used_text(fraction, rng):
    u0, v0, u1, v1 = rng
    return "%d%% used UV space (U %s-%s, V %s-%s)" % (int(fraction * 100.0 + 1e-9), _range_number(u0),
                                                       _range_number(u1), _range_number(v0), _range_number(v1))


def statistics_text(sel_shells, shells, sel_overlap, overlap, sel_reversed, reversed_, show=None, used=None):
    """The UV Statistics line: the parts ``show`` turns on (all three counts when None), then ``used`` (the used
    UV space text) when given."""
    show = show or DEFAULT_PARTS
    out = []
    if show.get("shells", True):
        out.append("(%d/%d) UV shells" % (sel_shells, shells))
    if show.get("overlapping", True):
        out.append("(%d/%d) overlapping UVs" % (sel_overlap, overlap))
    if show.get("reversed", True):
        out.append("(%d/%d) reversed UVs" % (sel_reversed, reversed_))
    if used:
        out.append(used)
    return ", ".join(out)


def coverage(tris, rng=(0.0, 0.0, 1.0, 1.0), grid=GRID, chunk=2_000_000):
    """Share of the ``grid`` x ``grid`` points u0 + i (u1 - u0) / grid, v0 + j (v1 - v0) / grid (i, j = 0 .. grid - 1)
    inside at least one triangle of ``tris`` (T x 3 x 2 UVs), edges included."""
    u0, v0, u1, v1 = (float(x) for x in rng)
    du, dv = (u1 - u0) / grid, (v1 - v0) / grid
    tris = np.asarray(tris, np.float64).reshape(-1, 3, 2)
    if du <= 0.0 or dv <= 0.0 or not len(tris):
        return 0.0
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    area = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    keep = np.abs(area) > 1e-14
    tris, area = tris[keep], area[keep]
    lo, hi = tris.min(axis=1), tris.max(axis=1)
    i0 = np.ceil((lo[:, 0] - EDGE_EPS - u0) / du)
    i1 = np.floor((hi[:, 0] + EDGE_EPS - u0) / du)
    j0 = np.ceil((lo[:, 1] - EDGE_EPS - v0) / dv)
    j1 = np.floor((hi[:, 1] + EDGE_EPS - v0) / dv)
    keep = (i1 >= 0) & (i0 <= grid - 1) & (j1 >= 0) & (j0 <= grid - 1)
    i0, i1 = np.clip(i0[keep], 0, grid - 1).astype(np.int64), np.clip(i1[keep], 0, grid - 1).astype(np.int64)
    j0, j1 = np.clip(j0[keep], 0, grid - 1).astype(np.int64), np.clip(j1[keep], 0, grid - 1).astype(np.int64)
    tris, sign = tris[keep], np.sign(area[keep])
    keep = (i1 >= i0) & (j1 >= j0)
    tris, sign, i0, i1, j0, j1 = tris[keep], sign[keep], i0[keep], i1[keep], j0[keep], j1[keep]
    covered = np.zeros((grid, grid), bool)
    w = j1 - j0 + 1
    counts = (i1 - i0 + 1) * w
    start = 0
    while start < len(tris):
        stop = start + max(1, int(np.searchsorted(np.cumsum(counts[start:]), chunk, side="right")))
        n = counts[start:stop]
        t = np.repeat(np.arange(start, stop), n)
        offs = np.arange(int(n.sum())) - np.repeat(np.cumsum(n) - n, n)
        ii = i0[t] + offs // w[t]
        jj = j0[t] + offs % w[t]
        p = np.stack((u0 + ii * du, v0 + jj * dv), axis=1)
        inside = np.ones(len(t), bool)
        for k in range(3):
            e0, e1 = tris[t, k], tris[t, (k + 1) % 3]
            edge = e1 - e0
            cross = edge[:, 0] * (p[:, 1] - e0[:, 1]) - edge[:, 1] * (p[:, 0] - e0[:, 0])
            inside &= sign[t] * cross >= -EDGE_EPS * np.hypot(edge[:, 0], edge[:, 1])
        covered[ii[inside], jj[inside]] = True
        start = stop
    return float(covered.mean())


def face_triangles(a, faces):
    """Fan triangles (T x 3 x 2 UVs) of the faces ``faces`` (indices) of arrays ``a`` (operators/uv_arrays.py)."""
    if not len(faces):
        return np.zeros((0, 3, 2))
    starts, totals = a.loop_start[faces], a.loop_total[faces]
    n = np.maximum(totals - 2, 0)
    f = np.repeat(np.arange(len(faces)), n)
    k = np.arange(int(n.sum())) - np.repeat(np.cumsum(n) - n, n)
    first = starts[f]
    idx = np.stack((first, first + k + 1, first + k + 2), axis=1)
    return np.asarray(a.uv, np.float64).reshape(-1, 2)[idx]


def _signed_area(face, uv):
    ls = face.loops
    a = 0.0
    for i in range(len(ls)):
        p, q = ls[i][uv].uv, ls[(i + 1) % len(ls)][uv].uv
        a += p.x * q.y - q.x * p.y
    return a * 0.5


def maya_shells(faces, pts):
    """{face: shell id} the way Maya counts shells (polyEvaluate -uvShell):
    faces sharing any UV are one shell, a shared corner is enough (Blender's islands need a shared edge)."""
    parent = {f: f for f in faces}

    def find(x):
        while parent[x] is not x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for p in pts:
        for l in p[1:]:
            a, b = find(p[0].face), find(l.face)
            if a is not b:
                parent[b] = a
    roots = {}
    return {f: roots.setdefault(find(f), len(roots)) for f in faces}


def mesh_statistics(bm, uv, synced):
    """(shells, selected shells, overlapping UVs, selected, reversed UVs, selected, selected UV coordinates)."""
    faces = [f for f in bm.faces if not f.hide and (synced or f.select)]
    if not faces:
        return 0, 0, 0, 0, 0, 0, []
    uv_shells._index_loops(bm)
    pts = uv_shells.uv_points(bm, uv, [l for f in faces for l in f.loops])
    owner = maya_shells(faces, pts)

    on_loops = compat.uv_selection_on_loops(bm, synced)
    face_mode = bm.select_mode == {'FACE'}

    def picked(l):
        if on_loops:
            return compat.uv_vert_selected(l, uv)
        return l.face.select if face_mode else l.vert.select

    sel = [any(picked(l) for l in p) for p in pts]
    shells_sel = {owner[l.face] for p, s in zip(pts, sel) if s for l in p}
    # overlapping: a UV at the same spot as a UV of another shell
    cells = {}
    for i, p in enumerate(pts):
        c = p[0][uv].uv
        cells.setdefault((round(c.x / STACK_EPS), round(c.y / STACK_EPS)), []).append(i)
    over = set()
    for ids in cells.values():
        if len({owner[pts[i][0].face] for i in ids}) > 1:
            over.update(ids)
    rev_faces = {f for f in faces if _signed_area(f, uv) < 0.0}
    rev = {i for i, p in enumerate(pts) if any(l.face in rev_faces for l in p)}
    coords = [tuple(p[0][uv].uv) for p, s in zip(pts, sel) if s]
    return (len(set(owner.values())), len(shells_sel), len(over), sum(1 for i in over if sel[i]), len(rev),
            sum(1 for i in rev if sel[i]), coords)


def _edit_meshes(context):
    obs = getattr(context, "objects_in_mode_unique_data", None) or ()
    return [o for o in obs if o.type == 'MESH']


def collect(context):
    """Statistics over every mesh in edit mode, cached for REFRESH_S (numpy, operators/uv_arrays.py)."""
    synced = context.scene.tool_settings.use_uv_select_sync
    key = (synced, tuple(o.as_pointer() for o in _edit_meshes(context)))
    now = time.monotonic()
    space = context.space_data
    # a UV Editor with gizmos shown says when the UV selection may have changed (uv_manipulator's selection watch,
    # #579): the numbers are worked out again only then or after a depsgraph update; elsewhere every REFRESH_S
    watched = space is not None and space.type == 'IMAGE_EDITOR' and space.show_gizmo
    epoch = uv_arrays.selection_epoch() if watched else None
    if _cache["key"] == key and _cache["value"] is not None:
        if watched and _cache.get("epoch") == epoch:
            return _cache["value"]
        if not watched and now - _cache["at"] < REFRESH_S:
            return _cache["value"]
    if uv_arrays.editing_now(context.window_manager):
        # a UV drag runs: keep the last numbers, never read the mesh now (crash fix, operators/uv_arrays.py)
        return _cache["last"] if _cache["key"] == key and _cache["last"] is not None else ("", "")
    # the arrays are shared with the border drawing (uv_display) until a depsgraph update; without the selection
    # watch the REFRESH_S re-read reads afresh (a selection change does not always send a depsgraph update)
    shared = watched or _cache["value"] is None
    tot = [0] * 6
    coords = []
    show = parts()
    tris = []
    depsgraph = context.view_layer.depsgraph
    for ob in _edit_meshes(context):
        bm = bmesh.from_edit_mesh(ob.data)
        uv = bm.loops.layers.uv.active
        if uv is None:
            continue
        a = uv_arrays.read(ob, bm, uv, depsgraph, cached=shared)
        got = uv_arrays.statistics(a, bm, uv, synced, STACK_EPS,
                                   epoch=epoch)
        for i in range(6):
            tot[i] += got[i]
        coords += got[6]
        if show["used"]:
            tris.append(face_triangles(a, np.nonzero(uv_arrays.shown_faces(a, synced))[0]))
    used = None
    if show["used"]:
        rng = (show["min_u"], show["min_v"], show["max_u"], show["max_v"])
        used = used_text(coverage(np.concatenate(tris) if tris else (), rng), rng)
    value = (statistics_text(tot[1], tot[0], tot[3], tot[2], tot[5], tot[4], show, used), position_text(coords))
    _cache.update(at=now, key=key, value=value, last=value, centre=_centre(coords), epoch=epoch)
    return value


def _centre(points):
    if not points:
        return None
    us = [p[0] for p in points]
    vs = [p[1] for p in points]
    return (min(us) + max(us)) / 2, (min(vs) + max(vs)) / 2


def selection_centre(context):
    """(U, V) centre of the selected UVs' bounding box, like the UV Position display (cached), or None."""
    if context.mode != 'EDIT_MESH':
        return None
    collect(context)
    return _cache.get("centre")


# --- drawing -----------------------------------------------------------------------------------------------------

def _draw():
    context = bpy.context
    wm = context.window_manager
    if not (wm.allset_uv_hud_statistics or wm.allset_uv_hud_position or wm.allset_uv_hud_isolate):
        return
    space = context.space_data
    region = context.region
    try:
        if space is None or space.mode != 'UV' or context.mode != 'EDIT_MESH':
            return
        scale = context.preferences.system.ui_scale or 1.0
        font = 0
        blf.size(font, FONT_PX * scale * 1.15)
        blf.color(font, *TEXT_RGB, 1.0)
        base = BASELINE_PX * scale
        margin = MARGIN_PX * scale
        stats, pos = ("", "")
        if wm.allset_uv_hud_statistics or wm.allset_uv_hud_position:
            stats, pos = collect(context)
        if wm.allset_uv_hud_statistics and stats:
            w = blf.dimensions(font, stats)[0]
            blf.position(font, region.width - margin - w, base, 0)
            blf.draw(font, stats)
        if wm.allset_uv_hud_position and pos:
            blf.position(font, margin, base, 0)
            blf.draw(font, pos)
        if wm.allset_uv_hud_isolate and getattr(wm, "allset_uv_isolate", False):
            w = blf.dimensions(font, ISOLATE_TEXT)[0]
            blf.position(font, (region.width - w) / 2, base + LINE_PX * scale, 0)
            blf.draw(font, ISOLATE_TEXT)
    except (ReferenceError, AttributeError, ValueError):
        _cache["value"] = None


@bpy.app.handlers.persistent
def _invalidate(_scene=None, _depsgraph=None):
    _cache["value"] = None
    uv_arrays.invalidate()


def _redraw(_self, context):
    for win in context.window_manager.windows:
        for area in win.screen.areas:
            if area.type == 'IMAGE_EDITOR':
                area.tag_redraw()


PROPS = (
    ("allset_uv_hud_isolate", "Isolate Select", "Maya UV Editor HUD: 'Isolated Selection' while the view is isolated"),
    ("allset_uv_hud_position", "UV Position", "Maya UV Editor HUD: centre of the selected UVs (bottom left)"),
    ("allset_uv_hud_statistics", "UV Statistics",
     "Maya UV Editor HUD: UV shells, overlapping UVs and reversed UVs, selected / total, and the used UV space "
     "when its option box turns it on (bottom right)"),
)


def register():
    wm = bpy.types.WindowManager
    for name, label, tip in PROPS:
        setattr(wm, name, BoolProperty(name=label, description=tip, default=True, update=_redraw))
    _handle.append(bpy.types.SpaceImageEditor.draw_handler_add(_draw, (), 'WINDOW', 'POST_PIXEL'))
    bpy.app.handlers.depsgraph_update_post.append(_invalidate)


def unregister():
    if _invalidate in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(_invalidate)
    while _handle:
        bpy.types.SpaceImageEditor.draw_handler_remove(_handle.pop(), 'WINDOW')
    wm = bpy.types.WindowManager
    for name, _l, _t in PROPS:
        if hasattr(wm, name):
            delattr(wm, name)
    _cache.update(at=0.0, key=None, value=None, last=None, centre=None)
