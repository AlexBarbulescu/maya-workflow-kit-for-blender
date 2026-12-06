# SPDX-License-Identifier: GPL-3.0-or-later
"""UV Editor View > UV Distortion (7), like Maya (#674).

Each face is coloured by how much its UVs stretch the surface, against the other faces of its UV shell. A face's
stretch ``m`` is the sum of the squares of how much the UV map stretches the face along its two main directions
(for a rectangle whose sides become ``a`` and ``b`` times as long in UV space: ``a^2 + b^2``); the ratio
``r = m / mean m of the shell's faces``. ``r`` = 1 is white (the face gets its fair part of the UV space), ``r`` < 1 red
(too little UV space: the texture is stretched over it), ``r`` > 1 blue (too much: the texture is squeezed). The
colour deepens with ``s = max(r, 1 / r) - 1`` as ``1 - exp(-s / 9)``, so a face of half or twice its fair UV area is
lightly tinted and the colour saturates only far out. One colour per face; a shell of one face is always white. As
the squares add up, a shell much longer in one UV direction than in the 3D one is coloured mostly by that direction.

Shells are Maya's: faces that share a UV (the same vertex at the same UV position) belong to one shell. The surface
is the mesh's own (object space): scaling the object leaves the colours as they are, moving its points does not.

Drawn while ``WindowManager.allset_uv_distortion`` is on, for the meshes in Edit Mode (their shown faces) and, in
Object Mode, for the selected meshes (the UVs ``uv_object_mode`` draws). The fill takes the place of the Shaded
face colours. In Edit Mode the UV edges, the selected edges and (in a point mode) the UV points are drawn again over
the fill, like Maya draws its wireframe over the distortion colours. While a UV drag runs the edit mesh is not read
(``operators/uv_arrays.EDIT_MODALS``) and the fill is left out until the drag ends.
"""

from itertools import chain
from types import SimpleNamespace

import bmesh
import bpy
import gpu
import numpy as np
from bpy.props import BoolProperty
from gpu_extras.batch import batch_for_shader

from .. import compat, update_summary
from ..operators import uv_arrays

WHITE = 235.0 / 255.0                            # r = 1
# the colour runs from WHITE towards these (clamped to 1: red is full early, while green and blue still fall)
RED = np.array((312.0, 47.0, 60.0)) / 255.0      # far too little UV space (stretched)
BLUE = np.array((47.0, 62.0, 249.0)) / 255.0     # far too much UV space (squeezed)
SPREAD = 9.0                                     # s where the colour is 63 % of the way to RED / BLUE
ALPHA = 1.0                                      # an opaque fill: the texture does not show through
WIRE_PX = 1.0


# --- pure helpers (tests/test_issue674_uv_distortion.py) ---------------------------------------------------------

def stretch(co, corner_vert, uv, loop_start, loop_total):
    """(m per face, surface area per face): m = squared Frobenius norm of the map from the face's surface to its UVs
    (the sum of its two squared stretch factors), averaged over the face's fan triangles by their area."""
    face, tri = fan_triangles(loop_start, loop_total)
    nf = len(np.asarray(loop_total))
    co = np.asarray(co, np.float64).reshape(-1, 3)
    uv = np.asarray(uv, np.float64).reshape(-1, 2)
    if not len(tri):
        return np.zeros(nf), np.zeros(nf)
    p = co[np.asarray(corner_vert, np.int64)[tri]]
    q = uv[tri]
    e1, e2 = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]
    f1, f2 = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]
    g11, g22, g12 = (e1 * e1).sum(1), (e2 * e2).sum(1), (e1 * e2).sum(1)
    det = g11 * g22 - g12 * g12                  # = (2 x triangle area) ^ 2
    ok = det > 1e-30
    m = np.zeros(len(tri))
    m[ok] = ((g22 * (f1 * f1).sum(1) - 2.0 * g12 * (f1 * f2).sum(1) + g11 * (f2 * f2).sum(1))[ok] / det[ok])
    area = np.sqrt(np.maximum(det, 0.0)) * 0.5
    a_face = np.bincount(face, area, minlength=nf)
    m_face = np.divide(np.bincount(face, m * area, minlength=nf), a_face, out=np.zeros(nf), where=a_face > 0.0)
    return m_face, a_face


def shells(corner_vert, uv, loop_start, loop_total):
    """Shell id per face: faces sharing a UV (same vertex, UV within uv_tools.EPS) are one shell."""
    loop_total = np.asarray(loop_total, np.int64)
    nf = len(loop_total)
    a = SimpleNamespace(corner_vert=np.asarray(corner_vert, np.int64), uv=np.asarray(uv, np.float64).reshape(-1, 2))
    n = len(a.corner_vert)
    if not n:
        return np.arange(nf)
    pid, _first = uv_arrays.uv_points(a, np.arange(n))
    corner_face = np.repeat(np.arange(nf), loop_total)
    return uv_arrays.components(nf + int(pid.max()) + 1, corner_face, nf + pid)[:nf]


def ratios(m, area3d, shell):
    """r per face: its stretch ``m`` over the mean ``m`` of its shell's faces. Faces with no surface area are left
    out of the mean and get 1."""
    m = np.asarray(m, np.float64)
    area3d = np.asarray(area3d, np.float64)
    shell = np.asarray(shell, np.int64)
    if not len(shell):
        return np.zeros(0)
    ok = area3d > 0.0
    count = np.bincount(shell[ok], minlength=int(shell.max()) + 1).astype(np.float64)
    total = np.bincount(shell[ok], m[ok], minlength=len(count))
    mean = np.divide(total, count, out=np.zeros_like(total), where=count > 0)[shell]
    r = np.ones(len(shell))
    good = ok & (mean > 0.0)
    r[good] = m[good] / mean[good]
    return r


def colours(r):
    """RGBA (N x 4) for the ratios ``r``: white at 1, towards RED below 1, towards BLUE above."""
    r = np.asarray(r, np.float64)
    with np.errstate(divide="ignore", over="ignore"):
        s = np.where(r > 0.0, np.maximum(r, 1.0 / np.where(r > 0.0, r, 1.0)) - 1.0, np.inf)
    t = (1.0 - np.exp(-s / SPREAD))[:, None]
    end = np.where((r < 1.0)[:, None], RED, BLUE)
    out = np.empty((len(r), 4))
    out[:, :3] = np.minimum(WHITE * (1.0 - t) + end * t, 1.0)
    out[:, 3] = ALPHA
    return out


def fan_triangles(loop_start, loop_total):
    from .uv_face_stipple import fan_triangles as fan
    return fan(loop_start, loop_total)


def face_colours(co, corner_vert, uv, loop_start, loop_total):
    """RGBA per face (F x 4) of one mesh."""
    m, a3 = stretch(co, corner_vert, uv, loop_start, loop_total)
    return colours(ratios(m, a3, shells(corner_vert, uv, loop_start, loop_total)))


# --- reading the meshes ------------------------------------------------------------------------------------------

_object = {}          # (object pointer, mesh pointer) -> (triangle UV points (3T x 2), triangle colours (3T x 4))
_edit = {}            # object pointer -> (Arrays, face colours (F x 4))
_handle = []
LAST = {}             # region pointer -> number of meshes coloured in the last redraw (tests read it)


def _ints(coll, name, n):
    buf = np.empty(n, np.int32)
    coll.foreach_get(name, buf)
    return buf.astype(np.int64)


def object_arrays(ob):
    """(triangle UV points, triangle colours) of an object-mode mesh, or None (no UV map)."""
    me = ob.data
    key = (ob.as_pointer(), me.as_pointer())
    if key in _object:
        return _object[key]
    got = None
    layer = me.uv_layers.active
    if layer is not None and len(me.polygons):
        nf, nl, nv = len(me.polygons), len(me.loops), len(me.vertices)
        starts, totals = _ints(me.polygons, "loop_start", nf), _ints(me.polygons, "loop_total", nf)
        cv = me.attributes.get(".corner_vert")
        corner_vert = _ints(cv.data, "value", nl) if cv is not None else _ints(me.loops, "vertex_index", nl)
        uv = np.empty(nl * 2, np.float32)
        layer.uv.foreach_get("vector", uv)
        uv = uv.reshape(-1, 2)
        co = np.empty(nv * 3, np.float32)
        me.vertices.foreach_get("co", co)
        rgba = face_colours(co, corner_vert, uv, starts, totals)
        tri_face, tri_loops = fan_triangles(starts, totals)
        got = (uv[tri_loops].reshape(-1, 2), np.repeat(rgba[tri_face], 3, axis=0).astype(np.float32))
    _object[key] = got
    return got


def edit_arrays(ob, synced):
    """(triangle UV points, triangle colours, Arrays, BMesh, UV layer, shown face mask) of an edit mesh, or None."""
    bm = bmesh.from_edit_mesh(ob.data)
    uv = bm.loops.layers.uv.active
    if uv is None:
        return None
    arrays = uv_arrays.read(ob, bm, uv, bpy.context.view_layer.depsgraph, cached=True)
    hit = _edit.get(ob.as_pointer())
    if hit is not None and hit[0] is arrays:
        rgba = hit[1]
    else:
        co = np.fromiter(chain.from_iterable(v.co for v in bm.verts), np.float64, 3 * len(bm.verts))
        rgba = face_colours(co, arrays.corner_vert, arrays.uv, arrays.loop_start,
                            arrays.loop_total)
        _edit[ob.as_pointer()] = (arrays, rgba)
    shown = uv_arrays.shown_faces(arrays, synced)
    tri_face, tri_loops = fan_triangles(arrays.loop_start, arrays.loop_total)
    keep = shown[tri_face]
    pts = arrays.uv[tri_loops[keep]].reshape(-1, 2).astype(np.float32)
    cols = np.repeat(rgba[tri_face[keep]], 3, axis=0).astype(np.float32)
    return pts, cols, arrays, bm, uv, shown


def loop_selection(bm, uv, arrays, shown, synced):
    """Per-loop UV selection as the UV Editor shows it."""
    if compat.uv_selection_on_loops(bm, synced):
        return arrays.uv_sel(bm, uv, shown, uv_arrays.selection_epoch())
    return arrays.vert_sel[arrays.corner_vert]


# --- drawing -----------------------------------------------------------------------------------------------------

def enabled(context):
    return getattr(context.window_manager, "allset_uv_distortion", False)


def _uv_editor(context):
    from . import shelf
    space = context.space_data
    return (space is not None and space.type == 'IMAGE_EDITOR' and space.mode == 'UV'
            and not shelf.is_kit_row(space) and space.uv_editor.show_uv)


def _fill(pts, cols, p0, scale):
    shader = gpu.shader.from_builtin('SMOOTH_COLOR')
    batch_for_shader(shader, 'TRIS', {"pos": (pts * scale + p0).tolist(), "color": cols.tolist()}).draw(shader)


def _lines(region, pts, rgba, scale_ui):
    shader = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
    shader.uniform_float("viewportSize", (region.width, region.height))
    shader.uniform_float("lineWidth", WIRE_PX * scale_ui)
    shader.uniform_float("color", rgba)
    batch_for_shader(shader, 'LINES', {"pos": pts.tolist()}).draw(shader)


def _edit_overlay(context, region, got, p0, scale, synced):
    """The UV edges, selected edges and UV points of the shown faces, over the fill."""
    from . import uv_display
    theme = context.preferences.themes[0].image_editor
    ui = context.preferences.system.ui_scale or 1.0
    for _pts, _cols, arrays, bm, uv, shown in got:
        loops = np.nonzero(np.repeat(shown, arrays.loop_total))[0]
        if not len(loops):
            continue
        nxt = arrays.corner_next[loops]
        sel = loop_selection(bm, uv, arrays, shown, synced)
        side_sel = sel[loops] & sel[nxt]
        seg = np.stack((arrays.uv[loops], arrays.uv[nxt]), axis=1).astype(np.float32)
        seg = seg * scale + p0
        _lines(region, seg.reshape(-1, 2), (*tuple(theme.wire_edit)[:3], 1.0), ui)
        if side_sel.any():
            _lines(region, seg[side_sel].reshape(-1, 2), (*tuple(theme.edge_select)[:3], 1.0), ui)
        if uv_display.point_mode(context.scene.tool_settings):
            uv_display._draw_points([(arrays.uv[loops].astype(np.float32), sel[loops])], tuple(p0),
                                    tuple(p0 + scale), theme, ui)


def _draw():
    context = bpy.context
    region = context.region
    if region is None:
        return
    LAST.pop(region.as_pointer(), None)
    try:
        if not enabled(context) or not _uv_editor(context):
            return
        v2d = region.view2d
        p0 = np.array(v2d.view_to_region(0.0, 0.0, clip=False), dtype=np.float32)
        p1 = np.array(v2d.view_to_region(1.0, 1.0, clip=False), dtype=np.float32)
        scale = p1 - p0
        if not scale[0] or not scale[1]:
            return
        from . import uv_manipulator
        if context.mode == 'OBJECT':
            from .uv_object_mode import shown_meshes
            got = [g for g in (object_arrays(ob) for ob in shown_meshes(context)) if g is not None]
            edit = False
        elif context.mode == 'EDIT_MESH':
            if uv_arrays.editing_now(context.window_manager):
                return
            from .uv_display import _edit_meshes
            synced = context.scene.tool_settings.use_uv_select_sync
            got = [g for g in (edit_arrays(ob, synced) for ob in _edit_meshes(context)) if g is not None]
            edit = True
        else:
            return
        pts = [g[0] for g in got if len(g[0])]
        if not pts:
            return
        gpu.state.blend_set('ALPHA')
        _fill(np.concatenate(pts), np.concatenate([g[1] for g in got if len(g[0])]), p0, scale)
        if edit:
            _edit_overlay(context, region, got, p0, scale, synced)
        gpu.state.blend_set('NONE')
        uv_manipulator.draw_again(uv_manipulator.DRAWN.get(region.as_pointer(), ()))
        LAST[region.as_pointer()] = len(pts)
    except (ReferenceError, AttributeError, ValueError, RuntimeError):
        _forget()


def _forget():
    _object.clear()
    _edit.clear()


@bpy.app.handlers.persistent
def _invalidate(_scene=None, depsgraph=None):
    if depsgraph is not None and not any(isinstance(u.id, (bpy.types.Mesh, bpy.types.Object))
                                         for u in update_summary.updates(depsgraph, _invalidate)):
        return
    _forget()


@bpy.app.handlers.persistent
def _load_pre(*_args):
    _forget()
    LAST.clear()


def _redraw(_self, _context):
    from .uv_display import redraw_uv_editors
    redraw_uv_editors()


def register():
    bpy.types.WindowManager.allset_uv_distortion = BoolProperty(
        name="UV Distortion", default=False, update=_redraw,
        description="Maya UV Editor UV Distortion (7): faces white where their UVs stretch the surface as much as "
                    "the rest of their UV shell does, red where they have too little UV space (stretched), blue where they have too much")
    _handle.append(bpy.types.SpaceImageEditor.draw_handler_add(_draw, (), 'WINDOW', 'POST_PIXEL'))
    bpy.app.handlers.depsgraph_update_post.append(_invalidate)
    bpy.app.handlers.load_pre.append(_load_pre)


def unregister():
    for h, lst in ((_invalidate, bpy.app.handlers.depsgraph_update_post), (_load_pre, bpy.app.handlers.load_pre)):
        if h in lst:
            lst.remove(h)
    while _handle:
        bpy.types.SpaceImageEditor.draw_handler_remove(_handle.pop(), 'WINDOW')
    if hasattr(bpy.types.WindowManager, "allset_uv_distortion"):
        del bpy.types.WindowManager.allset_uv_distortion
    _forget()
    LAST.clear()
