# SPDX-License-Identifier: GPL-3.0-or-later
"""UV Editor in object mode (#603): like Maya, the UV Editor shows the UVs of the selected meshes whether or not a
component mode is on. Blender draws them only faintly outside edit mode, so the kit draws their UV edges at full
strength (and, with Shaded on, the front-facing / flipped face colours of ``uv_display``; ``uv_distortion`` fills the
faces instead while UV Distortion is on) for every selected, visible mesh object while the scene is in object mode. Picking UVs still needs a component mode: RMB in the UV Editor opens
the Face / Edge / UV / Vertex / UV Shell marking menu there (``marking.resolve``), like Maya.

The lines are read from the mesh's active UV map (``Mesh.uv_layers.active``) and cached per mesh until a depsgraph
update touches a mesh or object.
"""

import bpy
import gpu
import numpy as np
from gpu_extras.batch import batch_for_shader

from .. import update_summary

WIRE_RGBA = (0.78, 0.78, 0.78, 1.0)     # UV edges outside a component mode (the kit's choice)
WIRE_PX = 1.0

_cache = {}           # mesh pointer -> (edge points (2N x 2), front triangles (3M x 2), flipped triangles (3K x 2))
_handle = []
LAST = {}             # region pointer -> number of meshes drawn in the last redraw (tests read it)


# --- pure helpers (tests/test_issue603_uv_object_mode.py) ------------------------------------------------------

def edge_points(uv, loop_start, loop_total):
    """UV line points (2N x 2) of every face side: loop i to the next loop of its face (the last back to the
    first)."""
    uv = np.asarray(uv, dtype=np.float32).reshape(-1, 2)
    starts = np.asarray(loop_start, dtype=np.int64)
    totals = np.asarray(loop_total, dtype=np.int64)
    if not len(uv) or not len(starts):
        return np.zeros((0, 2), dtype=np.float32)
    nxt = np.arange(1, len(uv) + 1, dtype=np.int64)
    nxt[starts + totals - 1] = starts
    out = np.empty((len(uv) * 2, 2), dtype=np.float32)
    out[0::2] = uv
    out[1::2] = uv[nxt]
    return out


def triangle_sets(uv, tri_loops):
    """(front, flipped) UV triangle points (3N x 2): counter-clockwise triangles face the front."""
    uv = np.asarray(uv, dtype=np.float32).reshape(-1, 2)
    tris = np.asarray(tri_loops, dtype=np.int64).reshape(-1, 3)
    if not len(tris):
        empty = np.zeros((0, 2), dtype=np.float32)
        return empty, empty
    a, b, c = uv[tris[:, 0]], uv[tris[:, 1]], uv[tris[:, 2]]
    area = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
    pts = uv[tris].reshape(-1, 3, 2)
    return pts[area >= 0.0].reshape(-1, 2), pts[area < 0.0].reshape(-1, 2)


def mesh_arrays(me):
    """Cached (edge points, front triangles, flipped triangles) of ``me``'s active UV map, or None."""
    key = me.as_pointer()
    got = _cache.get(key)
    if got is not None:
        return got
    layer = me.uv_layers.active
    if layer is None or not len(me.loops):
        _cache[key] = None
        return None
    n = len(me.loops)
    uv = np.empty(n * 2, dtype=np.float32)
    layer.uv.foreach_get("vector", uv)
    starts = np.empty(len(me.polygons), dtype=np.int64)
    totals = np.empty(len(me.polygons), dtype=np.int64)
    me.polygons.foreach_get("loop_start", starts)
    me.polygons.foreach_get("loop_total", totals)
    me.calc_loop_triangles()
    tris = np.empty(len(me.loop_triangles) * 3, dtype=np.int64)
    me.loop_triangles.foreach_get("loops", tris)
    got = (edge_points(uv, starts, totals), *triangle_sets(uv, tris))
    _cache[key] = got
    return got


def shown_meshes(context):
    """Selected, visible mesh objects whose UVs the UV Editor shows in object mode."""
    out = []
    for ob in context.selected_objects:
        try:
            if ob.type == 'MESH' and ob.visible_get():
                out.append(ob)
        except RuntimeError:
            pass
    return out


# --- drawing ----------------------------------------------------------------------------------------------------

def _uv_editor(context):
    from . import shelf          # the Status Line / Shelf strips are Image Editors too
    space = context.space_data
    return (space is not None and space.type == 'IMAGE_EDITOR' and space.mode == 'UV'
            and not shelf.is_kit_row(space) and space.uv_editor.show_uv)


def _draw():
    context = bpy.context
    region = context.region
    if region is None:
        return
    LAST.pop(region.as_pointer(), None)
    try:
        if context.mode != 'OBJECT' or not _uv_editor(context):
            return
        obs = shown_meshes(context)
        if not obs:
            return
        v2d = region.view2d
        p0 = np.array(v2d.view_to_region(0.0, 0.0, clip=False), dtype=np.float32)
        p1 = np.array(v2d.view_to_region(1.0, 1.0, clip=False), dtype=np.float32)
        scale = p1 - p0
        if not scale[0] or not scale[1]:
            return
        got = [g for g in (mesh_arrays(ob.data) for ob in obs) if g is not None]
        if not got:
            return
        gpu.state.blend_set('ALPHA')
        wm = context.window_manager
        if wm.allset_uv_face_colors and not getattr(wm, "allset_uv_distortion", False):     # (UV Distortion instead)
            from .uv_display import FLIPPED_RGBA, FRONT_RGBA
            shader = gpu.shader.from_builtin('UNIFORM_COLOR')
            for i, rgba in ((1, FRONT_RGBA), (2, FLIPPED_RGBA)):
                pts = [g[i] for g in got if len(g[i])]
                if pts:
                    shader.uniform_float("color", rgba)
                    batch_for_shader(shader, 'TRIS', {"pos": (np.concatenate(pts) * scale + p0).tolist()}).draw(shader)
        lines = [g[0] for g in got if len(g[0])]
        if lines:
            shader = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
            shader.uniform_float("viewportSize", (region.width, region.height))
            shader.uniform_float("lineWidth", WIRE_PX * (context.preferences.system.ui_scale or 1.0))
            shader.uniform_float("color", WIRE_RGBA)
            batch_for_shader(shader, 'LINES', {"pos": (np.concatenate(lines) * scale + p0).tolist()}).draw(shader)
        gpu.state.blend_set('NONE')
        LAST[region.as_pointer()] = len(got)
    except (ReferenceError, AttributeError, ValueError, RuntimeError):
        _cache.clear()


@bpy.app.handlers.persistent
def _invalidate(_scene=None, depsgraph=None):
    if depsgraph is not None and not any(isinstance(u.id, (bpy.types.Mesh, bpy.types.Object))
                                         for u in update_summary.updates(depsgraph, _invalidate)):
        return
    _cache.clear()


@bpy.app.handlers.persistent
def _load_pre(*_args):
    _cache.clear()
    LAST.clear()


def register():
    _handle.append(bpy.types.SpaceImageEditor.draw_handler_add(_draw, (), 'WINDOW', 'POST_PIXEL'))
    bpy.app.handlers.depsgraph_update_post.append(_invalidate)
    bpy.app.handlers.load_pre.append(_load_pre)


def unregister():
    for h, lst in ((_invalidate, bpy.app.handlers.depsgraph_update_post), (_load_pre, bpy.app.handlers.load_pre)):
        if h in lst:
            lst.remove(h)
    while _handle:
        bpy.types.SpaceImageEditor.draw_handler_remove(_handle.pop(), 'WINDOW')
    _cache.clear()
    LAST.clear()
