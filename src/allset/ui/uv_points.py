# SPDX-License-Identifier: GPL-3.0-or-later
"""Selected UVs and vertices in the UV Editor drawn the Maya way (#686).

Maya's UV Editor shows which component is picked by the colour of the selected points: in UV mode the selected UVs
are small green squares, in Vertex mode the selected vertices are the 3D View's selected-vertex yellow, and in both
the edges between selected points keep the plain wire colour (only Edge and Face mode draw selected edges in the
selected-edge colour). Blender draws every selected UV point and the edges at a selected point in the theme's
orange, so all four modes looked the same.

Blender has no switch to hide its UV points and the kit does not change the theme, so while the kit's component
colours are on (the ``maya_component_colors`` preference) and the UV Editor picks points (UV mode: UV Sync Selection
off, UV vertex select; Vertex mode: UV Sync Selection on, vertex select) the kit draws over Blender's drawing: the
UV edge sides at a selected point again in the theme's wire colour, then each selected point as a square in the
component's colour, large enough to cover Blender's round point.

Selected points: with UV Sync Selection off (or on while Blender keeps a UV selection of its own) the corners' UV
selection, else the mesh vertex selection. While a UV drag runs the edit mesh is not read
(``operators/uv_arrays.EDIT_MODALS``): the points follow the drag from the corner loops kept before it.
"""

import bmesh
import bpy
import numpy as np

from .. import compat
from ..operators import uv_arrays
from . import component_colors

UV_SEL = "#00ff10"           # selected UVs (UV mode)
POINT_PX = 4.0               # the square's side at UI scale 1.0, at least Blender's own point (see side())
EDGE_COVER_PX = 2.0          # the wire drawn over Blender's selected edge colour, x the UI scale

_kept = {}            # (object pointer, synced) -> (selected loop mask, point loops, edge side loops, UV layer, BMesh)


def forget():
    _kept.clear()


def colour(ts):
    """sRGB colour of the selected points: Vertex mode (UV Sync Selection on) the 3D View's selected vertices,
    UV mode green."""
    return component_colors.srgb(component_colors.VERT_SEL if ts.use_uv_select_sync else UV_SEL)


def side(theme, scale):
    """Square side in pixels: small, grown to cover Blender's round point (theme vertex size + 2) and its soft
    edge."""
    return float(round(max(POINT_PX * scale, (theme.vertex_size + 2) * scale + 2.0)))


def _selected_loops(bm, uv, arrays, synced):
    """Bool mask over the loops: on a face the UV Editor shows, and its UV (UV mode) or vertex (Vertex mode)
    is selected."""
    shown = uv_arrays.shown_faces(arrays, synced)
    if compat.uv_selection_on_loops(bm, synced):
        sel = arrays.uv_sel(bm, uv, shown, uv_arrays.selection_epoch()).copy()
    else:
        sel = arrays.vert_sel[arrays.corner_vert].copy()
    sel &= shown[arrays.corner_face]
    return sel, shown


def _loops_at(bm, arrays, idx):
    """BMesh loops of the loop indices ``idx`` (face order, like ``arrays``)."""
    if not len(idx):
        return []
    bm.faces.ensure_lookup_table()
    fs = bm.faces
    face = arrays.corner_face[idx]
    corner = idx - arrays.loop_start[face]
    return [fs[f].loops[c] for f, c in zip(face.tolist(), corner.tolist())]


def _keep(key, sel, edges, arrays, bm, uv):
    """Keep the loops of the selected points and edge sides for a later drag (rebuilt when the selection changed)."""
    kept = _kept.get(key)
    if (kept is not None and kept[4] is bm and np.array_equal(kept[0], sel)
            and all(not k or k[0].is_valid for k in (kept[1], kept[2]))):
        return
    _kept[key] = (sel.copy(), _loops_at(bm, arrays, np.nonzero(sel)[0]),
                  _loops_at(bm, arrays, np.nonzero(edges)[0]), uv, bm)


def _uvs(loops, uv):
    return np.fromiter((c for l in loops for c in l[uv].uv), np.float32, 2 * len(loops)).reshape(-1, 2)


def marks(ob, synced, editing):
    """(selected point UVs (N x 2), UV line points (2M x 2) of the edge sides at a selected point) of ``ob``;
    None when nothing is known (no UV map, or a drag with nothing kept)."""
    key = (ob.as_pointer(), synced)
    if editing:
        kept = _kept.get(key)
        if kept is None or any(k and not k[0].is_valid for k in (kept[1], kept[2])):
            return None
        _sel, points, sides, uv, _bm = kept
        ends = [m for l in sides for m in (l, l.link_loop_next)]
        return _uvs(points, uv), _uvs(ends, uv)
    bm = bmesh.from_edit_mesh(ob.data)
    uv = bm.loops.layers.uv.active
    if uv is None:
        _kept.pop(key, None)
        return None
    arrays = uv_arrays.read(ob, bm, uv, bpy.context.view_layer.depsgraph, cached=True)
    sel, shown = _selected_loops(bm, uv, arrays, synced)
    nxt = arrays.corner_next
    edges = shown[arrays.corner_face] & (sel | sel[nxt])
    _keep(key, sel, edges, arrays, bm, uv)
    e = np.nonzero(edges)[0]
    lines = np.stack((arrays.uv[e], arrays.uv[nxt[e]]), axis=1).reshape(-1, 2)
    return arrays.uv[sel].astype(np.float32), lines.astype(np.float32)


def draw_edges(lines, to_region, theme, scale, region):
    """Blender's edge sides at a selected point again in the theme's wire colour (no selected-edge colour)."""
    import gpu
    from gpu_extras.batch import batch_for_shader
    if not len(lines):
        return
    sh = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
    gpu.state.blend_set('ALPHA')
    sh.uniform_float("viewportSize", (region.width, region.height))
    sh.uniform_float("lineWidth", EDGE_COVER_PX * scale)
    sh.uniform_float("color", (*tuple(theme.wire_edit)[:3], 1.0))
    batch_for_shader(sh, 'LINES', {"pos": to_region(lines).tolist()}).draw(sh)
    gpu.state.blend_set('NONE')


def draw_points(points, to_region, rgb, size):
    """Each selected point as a ``size`` pixel square in ``rgb``."""
    import gpu
    from gpu_extras.batch import batch_for_shader
    if not len(points):
        return
    c = np.round(to_region(points))        # an even square's edges fall on pixel edges
    h = size / 2.0
    quad = np.array(((-h, -h), (h, -h), (h, h), (-h, -h), (h, h), (-h, h)))
    tris = (c[:, None, :] + quad[None, :, :]).reshape(-1, 2)
    sh = gpu.shader.from_builtin('UNIFORM_COLOR')
    gpu.state.blend_set('NONE')
    sh.uniform_float("color", (*rgb, 1.0))
    batch_for_shader(sh, 'TRIS', {"pos": tris.tolist()}).draw(sh)
