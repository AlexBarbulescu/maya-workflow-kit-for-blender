# SPDX-License-Identifier: GPL-3.0-or-later
"""Maya face marquee (#661): "Select faces with" Whole face / Center, in the 3D View and the UV Editor.

Maya picks faces with a marquee by one of two rules (Preferences > Selection > Polygon Selection): Whole face (the
start value) takes every face the rectangle touches, Center only the faces whose centre lies inside it; in Center
mode the face centres show as dots in face selection. Maya's UV Editor always takes whole faces; the kit has the same
choice there as its own preference, starting at Whole face.

Blender's own box picks faces by their centre dots whenever the view's X-ray flag is on, which the kit's "marquee
selects hidden components" sets for the drag (operators/marquee.py). So in face selection mode (the Select Box /
Tweak tools, not the Lasso) the kit draws the rectangle itself and applies Maya's rule on release
(``ALLSET_OT_face_box``): plain replaces, Shift toggles, Ctrl removes, Ctrl+Shift adds; one undo step. A face behind
the surface counts only while the marquee selects through (the preference, or X-ray); with Whole face and no
selecting through Blender's own drag already takes every face that shows inside the rectangle, so the kit leaves that
drag to it. The Lasso follows the same rule with its own outline (``ALLSET_OT_component_lasso``, also the lasso on edges): Whole face takes
every face the outline touches or encloses, Center the faces whose centre lies inside it.
"""

import bmesh
import bpy
import gpu
import numpy as np
from bpy.props import BoolProperty, EnumProperty, IntProperty
from gpu_extras.batch import batch_for_shader
from mathutils import Vector

from .. import compat

DOT = (0.27, 0.78, 0.92, 1.0)          # face centre dots (Center mode)
DOT_PX = 4.0


# --- preferences -----------------------------------------------------------------------------------------------------

def _pref(name, default='WHOLE'):
    from .. import preferences
    try:
        return getattr(preferences.get(), name)
    except (KeyError, AttributeError):
        return default


def whole_3d():
    return _pref("select_faces_with") == 'WHOLE'


def whole_uv():
    return _pref("uv_select_faces_with") == 'WHOLE'


# --- pure helpers (tests/test_issue661_face_marquee.py) --------------------------------------------------------------

def segments_touch(a, b, rect):
    """Which screen segments a[i]-b[i] touch ``rect`` (x0, y0, x1, y1)."""
    from .edge_marquee import touching
    return touching(a, b, rect)[0]


def point_in_polygons(p, a, b, owner, n):
    """For each of ``n`` polygons (sides a[i]-b[i], ``owner`` = polygon index per side): does point ``p`` lie inside
    (crossing number)?"""
    a, b = np.asarray(a, np.float64).reshape(-1, 2), np.asarray(b, np.float64).reshape(-1, 2)
    x, y = p
    up = (a[:, 1] <= y) != (b[:, 1] <= y)
    dy = np.where(up, b[:, 1] - a[:, 1], 1.0)
    cross_x = a[:, 0] + (y - a[:, 1]) * (b[:, 0] - a[:, 0]) / dy
    hit = up & (x < cross_x)
    count = np.zeros(n, np.int64)
    np.add.at(count, owner[hit], 1)
    return (count % 2) == 1


def polygon_hits(xy, corner_vert, corner_next_vert, corner_face, n, rect, whole, ok_vert=None):
    """Which of ``n`` polygons the marquee ``rect`` picks: ``whole`` = any of its sides touches the rectangle or the
    rectangle lies inside it; else its centre (mean corner) lies inside. ``xy`` = screen points (P x 2), the
    polygons' corners as point indices ``corner_vert`` with the next corner's ``corner_next_vert``; ``ok_vert`` = the
    points that may count (in front of the view)."""
    xy = np.asarray(xy, np.float64).reshape(-1, 2)
    a, b = xy[corner_vert], xy[corner_next_vert]
    good = np.ones(n, bool)
    if ok_vert is not None:
        bad = ~ok_vert[corner_vert]
        np.logical_and.at(good, corner_face, ~bad)
    x0, y0, x1, y1 = rect
    if not whole:
        count = np.bincount(corner_face, minlength=n).astype(np.float64)
        cx = np.bincount(corner_face, weights=a[:, 0], minlength=n) / np.maximum(count, 1)
        cy = np.bincount(corner_face, weights=a[:, 1], minlength=n) / np.maximum(count, 1)
        return good & (count > 0) & (cx >= x0) & (cx <= x1) & (cy >= y0) & (cy <= y1)
    side = segments_touch(a, b, rect)
    hit = np.zeros(n, bool)
    np.logical_or.at(hit, corner_face, side)
    inside = point_in_polygons(((x0 + x1) / 2.0, (y0 + y1) / 2.0), a, b, corner_face, n)
    return good & (hit | inside)


_CHUNK = 2048


def in_lasso(points, poly):
    """Which screen ``points`` (P x 2) lie inside the closed outline ``poly`` (L x 2), by crossing number."""
    pts = np.asarray(points, np.float64).reshape(-1, 2)
    poly = np.asarray(poly, np.float64).reshape(-1, 2)
    out = np.zeros(len(pts), bool)
    if len(poly) < 3 or not len(pts):
        return out
    lo, hi = poly.min(0), poly.max(0)
    cand = np.flatnonzero((pts[:, 0] >= lo[0]) & (pts[:, 0] <= hi[0]) & (pts[:, 1] >= lo[1]) & (pts[:, 1] <= hi[1]))
    a, b = poly, np.roll(poly, -1, 0)
    # horizontal bands: a point only meets the outline's sides that reach its band
    bands = int(min(64, max(1, len(cand) // 256)))
    edges_y = np.linspace(lo[1], hi[1], bands + 1)
    band = np.clip(np.searchsorted(edges_y, pts[cand, 1], side='right') - 1, 0, bands - 1)
    smin, smax = np.minimum(a[:, 1], b[:, 1]), np.maximum(a[:, 1], b[:, 1])
    for k in range(bands):
        in_band = cand[band == k]
        if not len(in_band):
            continue
        sides = np.flatnonzero((smax >= edges_y[k]) & (smin <= edges_y[k + 1]))
        sa, sb = a[sides], b[sides]
        for s in range(0, len(in_band), _CHUNK):
            idx = in_band[s:s + _CHUNK]
            x, y = pts[idx, 0:1], pts[idx, 1:2]
            up = (sa[None, :, 1] <= y) != (sb[None, :, 1] <= y)
            dy = np.where(up, sb[None, :, 1] - sa[None, :, 1], 1.0)
            cross_x = sa[None, :, 0] + (y - sa[None, :, 1]) * (sb[None, :, 0] - sa[None, :, 0]) / dy
            out[idx] = (np.count_nonzero(up & (x < cross_x), axis=1) % 2) == 1
    return out


_GRID_CELLS = 1 << 22


def _near_outline(a, b, poly, cand):
    """The candidates ``cand`` among segments a-b that lie in a grid cell the outline ``poly`` passes through (or next
    to one): only those can cross it. The cell is at least as long as the longest candidate, so a segment's ends
    name every cell it can reach."""
    if len(cand) < 64:
        return cand
    lo, hi = poly.min(0), poly.max(0)
    h = max(float(np.max(np.abs(b[cand] - a[cand]))), 1.0)
    span = hi - lo
    h = max(h, float(np.sqrt(max(span[0], 1.0) * max(span[1], 1.0) / _GRID_CELLS)))
    nx, ny = int(span[0] / h) + 3, int(span[1] / h) + 3
    base = lo - h
    marked = np.zeros((nx, ny), bool)
    c, d = poly, np.roll(poly, -1, 0)
    steps = np.maximum(np.ceil(np.hypot(*(d - c).T) / (0.25 * h)).astype(np.int64), 1)
    seg = np.repeat(np.arange(len(c)), steps)
    t = (np.arange(len(seg)) - np.repeat(np.cumsum(steps) - steps, steps)) / np.repeat(steps, steps)
    pts = c[seg] + (d[seg] - c[seg]) * t[:, None]
    ij = np.clip(((pts - base) / h).astype(np.int64), 0, [nx - 1, ny - 1])
    marked[ij[:, 0], ij[:, 1]] = True
    grown = marked.copy()                     # one cell round every cell the outline passes
    grown[1:] |= marked[:-1]
    grown[:-1] |= marked[1:]
    grown[:, 1:] |= grown[:, :-1].copy()
    grown[:, :-1] |= grown[:, 1:].copy()

    def cell(p):
        return np.clip(((p - base) / h).astype(np.int64), 0, [nx - 1, ny - 1])
    ia, ib = cell(a[cand]), cell(b[cand])
    return cand[grown[ia[:, 0], ia[:, 1]] | grown[ib[:, 0], ib[:, 1]]]


def sides_cross(a, b, poly, skip=None):
    """Which screen segments a[i]-b[i] cross a side of the closed outline ``poly`` (``skip``: segments not to test)."""
    a, b = np.asarray(a, np.float64).reshape(-1, 2), np.asarray(b, np.float64).reshape(-1, 2)
    poly = np.asarray(poly, np.float64).reshape(-1, 2)
    out = np.zeros(len(a), bool)
    if len(poly) < 2 or not len(a):
        return out
    lo, hi = poly.min(0), poly.max(0)
    smin, smax = np.minimum(a, b), np.maximum(a, b)
    keep = (smax[:, 0] >= lo[0]) & (smin[:, 0] <= hi[0]) & (smax[:, 1] >= lo[1]) & (smin[:, 1] <= hi[1])
    if skip is not None:
        keep &= ~skip
    cand = _near_outline(a, b, poly, np.flatnonzero(keep))
    c, d = poly[None], np.roll(poly, -1, 0)[None]

    def cross(u, v):
        return u[..., 0] * v[..., 1] - u[..., 1] * v[..., 0]

    for s in range(0, len(cand), _CHUNK // 4):
        idx = cand[s:s + _CHUNK // 4]
        p, q = a[idx][:, None], b[idx][:, None]
        d1, d2 = cross(q - p, c - p), cross(q - p, d - p)
        d3, d4 = cross(d - c, p - c), cross(d - c, q - c)
        hit = (d1 * d2 <= 0.0) & (d3 * d4 <= 0.0) & ~((d1 == 0.0) & (d2 == 0.0))
        out[idx] = hit.any(1)
    return out


def lasso_hits(xy, corner_vert, corner_next_vert, corner_face, n, poly, whole, ok_vert=None):
    """``polygon_hits`` for a lasso outline ``poly`` (L x 2 screen points): ``whole`` = the polygon touches the
    outline or lies inside it, or the outline lies inside the polygon; else its centre lies inside the outline."""
    xy = np.asarray(xy, np.float64).reshape(-1, 2)
    poly = np.asarray(poly, np.float64).reshape(-1, 2)
    a, b = xy[corner_vert], xy[corner_next_vert]
    good = np.ones(n, bool)
    if ok_vert is not None:
        np.logical_and.at(good, corner_face, ok_vert[corner_vert])
    if len(poly) < 3:
        return np.zeros(n, bool)
    count = np.bincount(corner_face, minlength=n).astype(np.float64)
    if not whole:
        cx = np.bincount(corner_face, weights=a[:, 0], minlength=n) / np.maximum(count, 1)
        cy = np.bincount(corner_face, weights=a[:, 1], minlength=n) / np.maximum(count, 1)
        return good & (count > 0) & in_lasso(np.stack([cx, cy], 1), poly)
    hit = np.zeros(n, bool)
    np.logical_or.at(hit, corner_face, in_lasso(xy, poly)[corner_vert])
    # a face with a corner inside is picked already: only the sides of the others can still cross the outline
    np.logical_or.at(hit, corner_face, sides_cross(a, b, poly, skip=hit[corner_face]))
    inside = point_in_polygons(tuple(poly[0]), a, b, corner_face, n)
    return good & (count > 0) & (hit | inside)


def area_hits(xy, corner_vert, corner_next_vert, corner_face, n, area, whole, ok_vert=None):
    """``polygon_hits`` for a marquee rectangle (a tuple), ``lasso_hits`` for a lasso outline (an array)."""
    hits = lasso_hits if isinstance(area, np.ndarray) else polygon_hits
    return hits(xy, corner_vert, corner_next_vert, corner_face, n, area, whole, ok_vert)


# --- 3D View ---------------------------------------------------------------------------------------------------------

def _tool(context, space):
    try:
        if space == 'VIEW_3D':
            return context.workspace.tools.from_space_view3d_mode(context.mode, create=False)
        return context.workspace.tools.from_space_image_mode('UV', create=False)
    except (AttributeError, RuntimeError):
        return None


def _not_lasso(context, space):
    tool = _tool(context, space)
    return tool is None or tool.idname not in ("builtin.select_lasso", "builtin.select_circle")


def box_takes(context):
    """The kit draws this 3D View drag's face marquee itself: face selection only, not the Lasso, no UV Shell mask,
    and Center mode or a marquee that selects through."""
    from .edge_marquee import _through, _view
    if _view(context) is None or tuple(context.tool_settings.mesh_select_mode) != (False, False, True):
        return False
    from . import uv_shell_select
    if uv_shell_select.active(context) or not _not_lasso(context, 'VIEW_3D'):
        return False
    return not whole_3d() or _through(context)


def lasso_takes(context):
    """The kit draws this 3D View lasso on faces itself: face selection only, no UV Shell mask, and Center mode or a
    lasso that selects through (Whole face without it is Blender's own lasso: it takes the faces that show)."""
    from .edge_marquee import _through, _view
    if _view(context) is None or tuple(context.tool_settings.mesh_select_mode) != (False, False, True):
        return False
    from . import uv_shell_select
    if uv_shell_select.active(context):
        return False
    return not whole_3d() or _through(context)


def blender_whole(context):
    """Whole face without selecting through: Blender's own drag (no X-ray) already takes the faces that show."""
    from .edge_marquee import _through, _view
    if _view(context) is None or tuple(context.tool_settings.mesh_select_mode) != (False, False, True):
        return False
    return whole_3d() and not _through(context)


def _mesh_corners(bm):
    """(corner vertex, next corner vertex, corner face) arrays of ``bm``'s faces."""
    cv, cn, cf = [], [], []
    for f in bm.faces:
        vs = [v.index for v in f.verts]
        cv += vs
        cn += vs[1:] + vs[:1]
        cf += [f.index] * len(vs)
    return np.array(cv, np.int64), np.array(cn, np.int64), np.array(cf, np.int64)


def _centre_seen(cs, region, rv3d, ob_cache, face, centre):
    """The face centre (world) is not behind another visible face."""
    from bpy_extras import view3d_utils
    p2 = view3d_utils.location_3d_to_region_2d(region, rv3d, Vector(centre))
    if p2 is None:
        return False
    o = view3d_utils.region_2d_to_origin_3d(region, rv3d, p2)
    d = Vector(centre) - o
    dist = d.length
    if dist < 1e-12:
        return True
    d /= dist
    for _ob, c in cs:
        h = c.ray(o, d)
        if h is not None and h[0] < dist * (1.0 - 1e-4) - 1e-6:
            if c is ob_cache and h[1] == face:
                continue
            return False
    return True


def apply_rect(context, rect, mode):
    """Apply the face marquee ``rect`` (region px; a lasso: its outline as an array) to the meshes in edit mode.
    Returns True when a selection changed."""
    from .edge_marquee import _through, _view
    from .preselect import caches, project
    view = _view(context)
    if view is None:
        return False
    region, rv3d = view
    persp = rv3d.perspective_matrix
    through = _through(context)
    whole = whole_3d()
    cs = caches(context)
    found = []
    for ob, c in cs:
        bm = c.bm
        if not bm.is_valid or not len(bm.faces):
            continue
        xy, front = project(c.co, persp, region.width, region.height)
        cv, cn, cf = _mesh_corners(bm)
        n = len(bm.faces)
        hits = area_hits(xy, cv, cn, cf, n, rect, whole, front)
        hits &= np.fromiter((not f.hide for f in bm.faces), bool, n)
        if not through:
            count = np.bincount(cf, minlength=n).astype(np.float64)
            centre = np.stack([np.bincount(cf, weights=c.co[cv][:, k], minlength=n) for k in range(3)], 1)
            centre /= np.maximum(count, 1)[:, None]
            for i in np.flatnonzero(hits):
                hits[i] = _centre_seen(cs, region, rv3d, c, int(i), centre[i])
        found.append((ob, bm, hits))
    from . import symmetry_select
    if symmetry_select.applies(context):
        picked = {ob.name: {int(k) for k in np.flatnonzero(hits)} for ob, _bm, hits in found}
        for name, idx in symmetry_select.partners(context, 'FACE', picked).items():
            for ob, bm, hits in found:
                if ob.name == name:
                    bm.faces.ensure_lookup_table()
                    for k in idx:
                        if not bm.faces[k].hide:
                            hits[k] = True
    from .edge_marquee import combine
    changed = False
    for ob, bm, hits in found:
        old = [f.select for f in bm.faces]
        new = [s if f.hide else combine(s, bool(hits[k]), mode) for k, (f, s) in enumerate(zip(bm.faces, old))]
        if new == old:
            continue
        for f, s in zip(bm.faces, new):            # deselect first: a selected face then keeps its edges
            if f.select and not s:
                f.select_set(False)
        for f, s in zip(bm.faces, new):
            if s:
                f.select_set(True)
        bm.select_flush_mode()
        compat.uv_sync_from_mesh(bm)
        bmesh.update_edit_mesh(ob.data, loop_triangles=False, destructive=False)
        changed = True
    return changed


# --- UV Editor -------------------------------------------------------------------------------------------------------

def _uv_face_mode(context):
    ts = context.scene.tool_settings
    if ts.use_uv_select_sync:
        return tuple(ts.mesh_select_mode) == (False, False, True)
    return ts.uv_select_mode == 'FACE' and not compat.uv_island_mode(ts)


def uv_box_takes(context):
    """The kit draws this UV Editor drag's face marquee itself: UV faces picked, not the Lasso, no UV Shell mask."""
    space, region = context.space_data, context.region
    if (context.mode != 'EDIT_MESH' or space is None or space.type != 'IMAGE_EDITOR'
            or getattr(space, "mode", 'UV') != 'UV' or region is None or region.type != 'WINDOW'):
        return False
    from . import uv_shell_select
    if uv_shell_select.flag(context) or not _uv_face_mode(context) or not _not_lasso(context, 'IMAGE_EDITOR'):
        return False
    return True


def uv_lasso_takes(context):
    """The kit draws this UV Editor lasso on faces itself: UV faces picked, no UV Shell mask."""
    space, region = context.space_data, context.region
    if (context.mode != 'EDIT_MESH' or space is None or space.type != 'IMAGE_EDITOR'
            or getattr(space, "mode", 'UV') != 'UV' or region is None or region.type != 'WINDOW'):
        return False
    from . import uv_shell_select
    return not uv_shell_select.flag(context) and _uv_face_mode(context)


def _uv_affine(region):
    """UV -> region px as (scale x, scale y, offset x, offset y)."""
    v2d = region.view2d
    x0, y0 = v2d.view_to_region(0.0, 0.0, clip=False)
    x1, y1 = v2d.view_to_region(1.0, 1.0, clip=False)
    return x1 - x0, y1 - y0, x0, y0


def _uv_meshes(context):
    from .uv_shell_select import edit_meshes
    for ob in edit_meshes(context):
        bm = bmesh.from_edit_mesh(ob.data)
        uv = bm.loops.layers.uv.active
        if uv is not None:
            yield ob, bm, uv


def _uv_arrays(context, ob, bm, uv):
    from . import uv_arrays
    return uv_arrays.read(ob, bm, uv, context.view_layer.depsgraph)


def _uv_polygons(a, shown):
    """(corner loop, next corner loop, corner face) of the ``shown`` faces."""
    from .uv_arrays import _face_loops
    loops = _face_loops(a, np.flatnonzero(shown))
    return loops, a.corner_next[loops], a.corner_face[loops]


def uv_apply_rect(context, rect, mode):
    """Apply the UV face marquee ``rect`` (region px; a lasso: its outline as an array) to the meshes in edit mode.
    True when a selection changed."""
    from .edge_marquee import combine
    region = context.region
    sx, sy, ox, oy = _uv_affine(region)
    ts = context.scene.tool_settings
    synced = ts.use_uv_select_sync
    whole = whole_uv()
    changed = False
    for ob, bm, uv in list(_uv_meshes(context)):
        a = _uv_arrays(context, ob, bm, uv)
        shown = ~a.face_hide & (True if synced else a.face_sel)
        if not shown.any():
            continue
        loops, nxt, faces = _uv_polygons(a, shown)
        xy = np.empty((len(a.uv), 2))
        xy[:, 0] = a.uv[:, 0] * sx + ox
        xy[:, 1] = a.uv[:, 1] * sy + oy
        hits = area_hits(xy, loops, nxt, faces, len(a.loop_start), rect, whole) & shown
        bm.faces.ensure_lookup_table()
        if synced:
            old = [f.select for f in bm.faces]
            new = [s if (f.hide or not shown[k]) else combine(s, bool(hits[k]), mode)
                   for k, (f, s) in enumerate(zip(bm.faces, old))]
            if new == old:
                continue
            for f, s in zip(bm.faces, new):
                if f.select and not s:
                    f.select_set(False)
            for f, s in zip(bm.faces, new):
                if s:
                    f.select_set(True)
            bm.select_flush_mode()
            compat.uv_sync_from_mesh(bm)
        else:
            fs = bm.faces
            old = {i: all(compat.uv_edge_selected(l, uv) for l in fs[i].loops) for i in np.flatnonzero(shown).tolist()}
            new = {i: combine(s, bool(hits[i]), mode) for i, s in old.items()}
            if new == old:
                continue
            for i, s in new.items():               # deselect first: a picked face then keeps its shared UVs
                if not s:
                    compat.set_uv_face_selected(fs[i], uv, False)
            for i, s in new.items():
                if s:
                    compat.set_uv_face_selected(fs[i], uv, True)
        bmesh.update_edit_mesh(ob.data, loop_triangles=False, destructive=False)
        changed = True
    if changed:
        from . import uv_arrays
        uv_arrays.selection_changed()
    return changed


# --- UV Editor edges (#683) ------------------------------------------------------------------------------------------
# Maya's UV Editor marquee / lasso on edges picks every edge it touches (one end inside, or a crossing), and an edge
# is one edge of the mesh: its UVs on the other side of a seam show selected too. The kit's UV edge selection runs
# with UV Sync Selection on, so the touched UV sides become selected mesh edges and the UV selection is refreshed from
# the mesh (every UV side of a picked edge). Blender's own box takes only the edges wholly inside it.

def _uv_edge_mode(context):
    ts = context.scene.tool_settings
    return ts.use_uv_select_sync and tuple(ts.mesh_select_mode) == (False, True, False)


def uv_edge_takes(context):
    """The kit draws this UV Editor drag (box or lasso) on edges itself: UV Sync Selection edges, no UV Shell
    mask."""
    space, region = context.space_data, context.region
    if (context.mode != 'EDIT_MESH' or space is None or space.type != 'IMAGE_EDITOR'
            or getattr(space, "mode", 'UV') != 'UV' or region is None or region.type != 'WINDOW'):
        return False
    from . import uv_shell_select
    return not uv_shell_select.flag(context) and _uv_edge_mode(context)


def uv_edge_apply_rect(context, rect, mode):
    """Apply a UV Editor marquee ``rect`` (region px; a lasso: its outline as an array) to the mesh edges whose UV
    sides it touches. True when a selection changed."""
    from .edge_marquee import combine, lasso_touching, touching
    lasso = isinstance(rect, np.ndarray)
    region = context.region
    sx, sy, ox, oy = _uv_affine(region)
    changed = False
    for ob, bm, uv in list(_uv_meshes(context)):
        a = _uv_arrays(context, ob, bm, uv)
        bm.edges.ensure_lookup_table()
        if len(a.loop_start) != len(bm.faces):
            continue
        shown = ~a.face_hide
        if not shown.any():
            continue
        loops = np.flatnonzero(shown[a.corner_face])
        xy = np.empty((len(a.uv), 2))
        xy[:, 0] = a.uv[:, 0] * sx + ox
        xy[:, 1] = a.uv[:, 1] * sy + oy
        p, q = xy[loops], xy[a.corner_next[loops]]
        ok = lasso_touching(p, q, rect) if lasso else touching(p, q, rect)[0]
        hit = set(a.corner_edge[loops[ok]].tolist())
        edges = [bm.edges[i] for i in sorted(set(a.corner_edge[loops].tolist())) if i < len(bm.edges)]
        old = [e.select for e in edges]
        new = [combine(s, e.index in hit, mode) for e, s in zip(edges, old)]
        if new == old:
            continue
        for e, s in zip(edges, new):
            if e.select and not s:
                e.select_set(False)
        for e, s in zip(edges, new):
            if s:
                e.select_set(True)
        bm.select_flush_mode()
        compat.uv_sync_from_mesh(bm)
        bmesh.update_edit_mesh(ob.data, loop_triangles=False, destructive=False)
        changed = True
    if changed:
        from . import uv_arrays
        uv_arrays.selection_changed()
    return changed


# --- the marquee -----------------------------------------------------------------------------------------------------

def start_box(context, event, editor):
    """Start ``allset.face_box`` from the drag that ``event`` (a LMB CLICK_DRAG) began."""
    x = getattr(event, "mouse_prev_press_x", event.mouse_x) - context.region.x
    y = getattr(event, "mouse_prev_press_y", event.mouse_y) - context.region.y
    bpy.ops.allset.face_box('INVOKE_DEFAULT', x=x, y=y, shift=event.shift, ctrl=event.ctrl, editor=editor)


class ALLSET_OT_face_box(bpy.types.Operator):
    """Marquee on faces: Maya's Whole face / Center rule (Shift toggles, Ctrl removes, Ctrl+Shift adds)"""
    bl_idname = "allset.face_box"
    bl_label = "Box Select"
    bl_options = {'INTERNAL'}

    x: IntProperty(options={'HIDDEN', 'SKIP_SAVE'})
    y: IntProperty(options={'HIDDEN', 'SKIP_SAVE'})
    shift: BoolProperty(options={'HIDDEN', 'SKIP_SAVE'})
    ctrl: BoolProperty(options={'HIDDEN', 'SKIP_SAVE'})
    editor: EnumProperty(items=(('VIEW_3D', "3D View", ""), ('UV', "UV Editor", ""), ('UV_EDGES', "UV Edges", "")),
                         options={'HIDDEN', 'SKIP_SAVE'})

    def invoke(self, context, event):
        if context.region is None or context.region.type != 'WINDOW':
            return {'CANCELLED'}
        self._start = (self.x, self.y)
        self._end = (event.mouse_region_x, event.mouse_region_y)
        self._region = context.region
        self._handle = context.space_data.draw_handler_add(self._draw, (), 'WINDOW', 'POST_PIXEL')
        context.window_manager.modal_handler_add(self)
        self._region.tag_redraw()
        return {'RUNNING_MODAL'}

    def _draw(self):
        if bpy.context.region != self._region:
            return
        (x0, y0), (x1, y1) = self._start, self._end
        shader = gpu.shader.from_builtin('UNIFORM_COLOR')
        loop = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        gpu.state.blend_set('ALPHA')
        for width, color in ((3.0, (0.0, 0.0, 0.0, 0.6)), (1.0, (1.0, 1.0, 1.0, 0.9))):
            gpu.state.line_width_set(width)
            shader.uniform_float("color", color)
            compat.closed_line_batch(shader, loop).draw(shader)
        gpu.state.line_width_set(1.0)
        gpu.state.blend_set('NONE')

    def _stop(self, context):
        context.space_data.draw_handler_remove(self._handle, 'WINDOW')
        self._region.tag_redraw()

    def modal(self, context, event):
        if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
            self._end = (event.mouse_region_x, event.mouse_region_y)
            self._region.tag_redraw()
            return {'RUNNING_MODAL'}
        if event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
            self._stop(context)
            return {'CANCELLED'}
        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            from .edge_marquee import click_mode
            self._end = (event.mouse_region_x, event.mouse_region_y)
            self._stop(context)
            (x0, y0), (x1, y1) = self._start, self._end
            rect = (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
            apply = {'UV': uv_apply_rect, 'UV_EDGES': uv_edge_apply_rect}.get(self.editor, apply_rect)
            with context.temp_override(region=self._region):
                if apply(context, rect, click_mode(self.shift, self.ctrl)):
                    bpy.ops.ed.undo_push(message="Box Select")
            for area in context.screen.areas if context.screen else ():
                area.tag_redraw()
            return {'FINISHED'}
        return {'RUNNING_MODAL'}


def start_lasso(context, event, editor):
    """Start ``allset.component_lasso`` from the drag that ``event`` (a LMB CLICK_DRAG) began: ``editor`` 'VIEW_3D' /
    'UV' (faces) or 'EDGES' (3D View edges)."""
    x = getattr(event, "mouse_prev_press_x", event.mouse_x) - context.region.x
    y = getattr(event, "mouse_prev_press_y", event.mouse_y) - context.region.y
    bpy.ops.allset.component_lasso('INVOKE_DEFAULT', x=x, y=y, shift=event.shift, ctrl=event.ctrl, editor=editor)


class ALLSET_OT_component_lasso(bpy.types.Operator):
    """Lasso on faces (Maya's Whole face / Center rule) or edges (every edge it touches)"""
    bl_idname = "allset.component_lasso"
    bl_label = "Lasso Select"
    bl_options = {'INTERNAL'}

    x: IntProperty(options={'HIDDEN', 'SKIP_SAVE'})
    y: IntProperty(options={'HIDDEN', 'SKIP_SAVE'})
    shift: BoolProperty(options={'HIDDEN', 'SKIP_SAVE'})
    ctrl: BoolProperty(options={'HIDDEN', 'SKIP_SAVE'})
    editor: EnumProperty(items=(('VIEW_3D', "3D View", ""), ('UV', "UV Editor", ""), ('EDGES', "Edges", ""),
                                ('UV_EDGES', "UV Edges", "")),
                         options={'HIDDEN', 'SKIP_SAVE'})

    MIN_STEP = 2.0              # px between two outline points

    def invoke(self, context, event):
        if context.region is None or context.region.type != 'WINDOW':
            return {'CANCELLED'}
        self._path = [(self.x, self.y)]
        self._add(event)
        self._region = context.region
        self._handle = context.space_data.draw_handler_add(self._draw, (), 'WINDOW', 'POST_PIXEL')
        context.window_manager.modal_handler_add(self)
        self._region.tag_redraw()
        return {'RUNNING_MODAL'}

    def _add(self, event):
        p = (event.mouse_region_x, event.mouse_region_y)
        q = self._path[-1]
        if abs(p[0] - q[0]) + abs(p[1] - q[1]) >= self.MIN_STEP:
            self._path.append(p)

    def _draw(self):
        if bpy.context.region != self._region or len(self._path) < 2:
            return
        shader = gpu.shader.from_builtin('UNIFORM_COLOR')
        gpu.state.blend_set('ALPHA')
        for width, color in ((3.0, (0.0, 0.0, 0.0, 0.6)), (1.0, (1.0, 1.0, 1.0, 0.9))):
            gpu.state.line_width_set(width)
            shader.uniform_float("color", color)
            compat.closed_line_batch(shader, self._path).draw(shader)
        gpu.state.line_width_set(1.0)
        gpu.state.blend_set('NONE')

    def _stop(self, context):
        context.space_data.draw_handler_remove(self._handle, 'WINDOW')
        self._region.tag_redraw()

    def modal(self, context, event):
        if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
            self._add(event)
            self._region.tag_redraw()
            return {'RUNNING_MODAL'}
        if event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
            self._stop(context)
            return {'CANCELLED'}
        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            from .edge_marquee import click_mode
            self._add(event)
            self._stop(context)
            if len(self._path) < 3:
                return {'CANCELLED'}
            from . import edge_marquee
            apply = {'UV': uv_apply_rect, 'EDGES': edge_marquee.apply_rect,
                     'UV_EDGES': uv_edge_apply_rect}.get(self.editor, apply_rect)
            with context.temp_override(region=self._region):
                if apply(context, np.array(self._path, np.float64), click_mode(self.shift, self.ctrl)):
                    bpy.ops.ed.undo_push(message="Lasso Select")
            for area in context.screen.areas if context.screen else ():
                area.tag_redraw()
            return {'FINISHED'}
        return {'RUNNING_MODAL'}


# --- centre dots (Center mode) ---------------------------------------------------------------------------------------

_handles = []


def _face_centres(c):
    """World face centres of an unhidden face of the preselect cache ``c``; the corner arrays are kept on the cache
    (a new cache comes with every topology change), the centres follow ``c.co`` (moved in place during a drag)."""
    corners = getattr(c, "_allset_face_corners", None)
    if corners is None:
        bm = c.bm
        if bm is None or not bm.is_valid or not len(bm.faces):
            return None
        cv, _cn, cf = _mesh_corners(bm)
        n = len(bm.faces)
        keep = np.fromiter((not f.hide for f in bm.faces), bool, n)
        corners = c._allset_face_corners = (cv, cf, n, keep)
    cv, cf, n, keep = corners
    if not len(cv) or cv.max() >= len(c.co):
        return None
    count = np.maximum(np.bincount(cf, minlength=n), 1).astype(np.float64)
    centre = np.stack([np.bincount(cf, weights=c.co[cv][:, k], minlength=n) for k in range(3)], 1)
    return (centre / count[:, None])[keep]


def _dots_3d():
    context = bpy.context
    if whole_3d() or context.mode != 'EDIT_MESH':
        return
    if tuple(context.tool_settings.mesh_select_mode) != (False, False, True):
        return
    space = context.space_data
    if space is None or space.type != 'VIEW_3D' or not space.overlay.show_overlays:
        return
    from .preselect import caches
    pts = [p for p in (_face_centres(c) for _ob, c in caches(context)) if p is not None and len(p)]
    if not pts:
        return
    pts = np.concatenate(pts).astype(np.float32)
    shading = space.shading
    xray = shading.show_xray_wireframe if shading.type == 'WIREFRAME' else shading.show_xray
    shader = gpu.shader.from_builtin('POINT_UNIFORM_COLOR')
    batch = batch_for_shader(shader, 'POINTS', {"pos": pts})
    gpu.state.point_size_set(DOT_PX)
    gpu.state.depth_test_set('ALWAYS' if xray else 'LESS_EQUAL')
    gpu.state.depth_mask_set(False)
    shader.uniform_float("color", DOT)
    batch.draw(shader)
    gpu.state.depth_test_set('NONE')
    gpu.state.point_size_set(1.0)


def _dots_uv():
    context = bpy.context
    if whole_uv() or context.mode != 'EDIT_MESH':
        return
    space, region = context.space_data, context.region
    if space is None or getattr(space, "mode", 'UV') != 'UV' or region is None or not _uv_face_mode(context):
        return
    sx, sy, ox, oy = _uv_affine(region)
    synced = context.scene.tool_settings.use_uv_select_sync
    from . import uv_arrays
    pts = []
    for ob, bm, uv in list(_uv_meshes(context)):
        a = uv_arrays.read(ob, bm, uv, context.view_layer.depsgraph, cached=True)
        shown = ~a.face_hide & (True if synced else a.face_sel)
        if not shown.any():
            continue
        n = len(a.loop_start)
        count = np.maximum(np.bincount(a.corner_face, minlength=n), 1).astype(np.float64)
        cu = np.bincount(a.corner_face, weights=a.uv[:, 0], minlength=n) / count
        cv = np.bincount(a.corner_face, weights=a.uv[:, 1], minlength=n) / count
        pts.append(np.stack([cu[shown] * sx + ox, cv[shown] * sy + oy], 1))
    if not pts:
        return
    pts = np.concatenate(pts).astype(np.float32)
    shader = gpu.shader.from_builtin('POINT_UNIFORM_COLOR')
    batch = batch_for_shader(shader, 'POINTS', {"pos": pts})
    gpu.state.point_size_set(DOT_PX)
    shader.uniform_float("color", DOT)
    batch.draw(shader)
    gpu.state.point_size_set(1.0)


def register_draw():
    if not _handles:
        _handles.append((bpy.types.SpaceView3D, bpy.types.SpaceView3D.draw_handler_add(
            _dots_3d, (), 'WINDOW', 'POST_VIEW')))
        _handles.append((bpy.types.SpaceImageEditor, bpy.types.SpaceImageEditor.draw_handler_add(
            _dots_uv, (), 'WINDOW', 'POST_PIXEL')))


def unregister_draw():
    while _handles:
        space, h = _handles.pop()
        space.draw_handler_remove(h, 'WINDOW')


classes = (ALLSET_OT_face_box, ALLSET_OT_component_lasso)
