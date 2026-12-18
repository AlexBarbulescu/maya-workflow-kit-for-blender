# SPDX-License-Identifier: GPL-3.0-or-later
"""Texture border edges in the 3D View (#729).

Maya draws the UV shell border edges of a mesh thick in the 3D view ("texture borders"): the same edges the UV
Editor draws thick (``ui/uv_display.py``), white, over the component wire. Two switches show them:

- UV Editor View > Texture Borders (9, ``WindowManager.allset_uv_texture_borders``, on by default): while a UV
  Editor is open, the meshes it shows draw their texture borders in the 3D View too, so turning it off in the UV
  Editor takes them away in both.
- Display > Polygons > Texture Border Edges (``WindowManager.allset_texture_border_edges``, off by default): the
  3D View draws them with no UV Editor open. Reset Display turns it off.

The 3D Cut and Sew UV Tool shows them while it is the active tool.

Borders come from the UVs, not from seams: a mesh whose UVs came from its creation (a cube) shows its shell
borders at once, and a cut edge (a seam) shows as a border at once even inside one shell (operators/uv_arrays
``border_loops``, the UV Editor's rule over every unhidden face). Drawn on the meshes in edit mode, after the kit's
and Blender's edge wire, each point pulled a little toward the eye so the line stays over the wire on its own face;
in edge mode a selected border edge is drawn again, as thick, in the selected-edge colour (the UV Editor does the
same, ui/uv_display.py).
While a transform / mesh modal runs the mesh is not read (operators/uv_arrays.EDIT_MODALS): the lines kept from
before it are drawn.
"""

import bmesh
import bpy
import gpu
import numpy as np
from bpy.props import BoolProperty
from gpu_extras.batch import batch_for_shader

from .. import update_summary
from ..operators import uv_arrays

BORDER_RGB = (0.95, 0.95, 0.95)     # white, thick
BORDER_PX = 3.0
TOWARD_EYE = 1e-3                   # share of the eye distance each point is pulled toward the eye

_cache = {}          # object pointer -> (float64 (2N x 3) world line points, (N,) edge indices)
_sel = {}            # object pointer -> bool (N,) selected border edges, last read
_handle = []


def uv_editor_open(wm):
    """True when some window shows a UV Editor."""
    for win in wm.windows:
        screen = win.screen
        if screen is None:
            continue
        for area in screen.areas:
            if area.type == 'IMAGE_EDITOR' and getattr(area, "ui_type", "") == 'UV':
                return True
    return False


def shown(context):
    """True when the 3D View draws texture borders now (either switch, or the Cut and Sew tool)."""
    wm = context.window_manager
    if getattr(wm, "allset_texture_border_edges", False):
        return True
    if getattr(wm, "allset_uv_texture_borders", False) and uv_editor_open(wm):
        return True
    from ..operators import cut_sew
    return cut_sew.tool_active(context)


def border_edges(arrays):
    """((N,) edge indices, (N x 2) vertex indices) of the texture border edges among the unhidden faces."""
    b = uv_arrays.border_loops(arrays, ~arrays.face_hide)
    if not len(b):
        return np.zeros(0, np.int64), np.zeros((0, 2), np.int64)
    edges, first = np.unique(arrays.corner_edge[b], return_index=True)
    loops = b[first]
    return edges, np.stack((arrays.corner_vert[loops], arrays.corner_vert[arrays.corner_next[loops]]), axis=1)


def world_lines(ob, edge_mode=False):
    """float64 (2N x 3) world points of ``ob``'s texture border edges (its edit mesh), cached until a mesh update,
    and with ``edge_mode`` the bool (N,) mask of the selected ones (read from the BMesh each time: a click changes
    the selection without a depsgraph update), else None."""
    key = ob.as_pointer()
    got = _cache.get(key)
    bm = bmesh.from_edit_mesh(ob.data)
    if got is None:
        uv = bm.loops.layers.uv.active
        pts, edges = np.zeros((0, 3), np.float64), np.zeros(0, np.int64)
        if uv is not None and len(bm.faces):
            arrays = uv_arrays.read(ob, bm, uv, bpy.context.view_layer.depsgraph, cached=True)
            edges, pairs = border_edges(arrays)
            if len(pairs):
                bm.verts.ensure_lookup_table()
                verts = bm.verts
                local = np.array([verts[i].co[:] for i in pairs.reshape(-1).tolist()], np.float64).reshape(-1, 3)
                m = np.array(ob.matrix_world, np.float64)
                pts = local @ m[:3, :3].T + m[:3, 3]
        got = _cache[key] = (pts, edges)
    pts, edges = got
    sel = None
    if edge_mode and len(edges):
        bm.edges.ensure_lookup_table()
        es = bm.edges
        sel = np.fromiter((es[i].select for i in edges.tolist()), bool, len(edges))
        _sel[key] = sel
    return pts, sel


def selected_rgb(context):
    """The selected-edge colour the 3D View shows: the kit's Maya component colour, else the theme's."""
    from . import component_colors
    if component_colors._enabled():
        return component_colors.srgb(component_colors.EDGE_SEL)
    return tuple(context.preferences.themes[0].view_3d.edge_select)[:3]


def toward_eye(pts, rv3d):
    """``pts`` pulled ``TOWARD_EYE`` toward the eye along the view ray (the same pixels, a little nearer)."""
    inv = np.array(rv3d.view_matrix.inverted(), np.float64)
    if rv3d.is_perspective:
        eye = inv[:3, 3]
        return pts + (eye - pts) * TOWARD_EYE
    back = inv[:3, 2]                  # the view's +Z: toward the viewer
    return pts + back * (rv3d.view_distance * TOWARD_EYE)


def _edit_meshes(context):
    return [o for o in (getattr(context, "objects_in_mode_unique_data", None) or ()) if o.type == 'MESH']


def _draw():
    context = bpy.context
    try:
        if context.mode != 'EDIT_MESH' or not shown(context):
            return
        space, rv3d, region = context.space_data, context.region_data, context.region
        if rv3d is None or region is None or space is None or not space.overlay.show_overlays:
            return
        from . import toolbox
        if toolbox.is_toolbox(space):
            return
        reading = not uv_arrays.editing_now(context.window_manager)
        edge_mode = context.tool_settings.mesh_select_mode[1]
        lines, chosen = [], []
        for ob in _edit_meshes(context):
            key = ob.as_pointer()
            if reading:
                pts, sel = world_lines(ob, edge_mode)
            else:           # a modal edits the mesh: the lines and selection kept from before it
                pts, sel = _cache.get(key, (None, None))[0], _sel.get(key) if edge_mode else None
            if pts is None or not len(pts):
                continue
            lines.append(pts)
            if sel is not None and len(sel) * 2 == len(pts) and sel.any():
                chosen.append(pts.reshape(-1, 2, 3)[sel].reshape(-1, 3))
        if not lines:
            return
        scale = context.preferences.system.ui_scale or 1.0
        shader = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
        gpu.state.blend_set('ALPHA')
        gpu.state.depth_test_set('LESS_EQUAL')
        shader.uniform_float("viewportSize", (region.width, region.height))
        shader.uniform_float("lineWidth", BORDER_PX * scale)
        # a selected border edge is drawn again in the selected-edge colour, so it shows like any selected edge
        for group, rgb in ((lines, BORDER_RGB), (chosen, selected_rgb(context) if chosen else None)):
            if group:
                pts = toward_eye(np.concatenate(group), rv3d).astype(np.float32)
                shader.uniform_float("color", (*rgb, 1.0))
                batch_for_shader(shader, 'LINES', {"pos": pts}).draw(shader)
        gpu.state.depth_test_set('NONE')
        gpu.state.blend_set('NONE')
    except (ReferenceError, AttributeError, ValueError, IndexError):
        _cache.clear()
        _sel.clear()


@bpy.app.handlers.persistent
def _invalidate(_scene=None, depsgraph=None):
    if depsgraph is not None and not any(isinstance(u.id, (bpy.types.Mesh, bpy.types.Object))
                                         for u in update_summary.updates(depsgraph, _invalidate)):
        return
    _cache.clear()
    _sel.clear()


def redraw_3d_views(_self=None, _context=None):
    wm = bpy.context.window_manager
    for win in wm.windows:
        for area in win.screen.areas if win.screen else ():
            if area.type == 'VIEW_3D':
                area.tag_redraw()


def register():
    bpy.types.WindowManager.allset_texture_border_edges = BoolProperty(
        name="Texture Border Edges", default=False, update=redraw_3d_views,
        description="Maya Display > Polygons > Texture Border Edges: UV shell border edges drawn thick in the 3D View")
    _handle.append(bpy.types.SpaceView3D.draw_handler_add(_draw, (), 'WINDOW', 'POST_VIEW'))
    bpy.app.handlers.depsgraph_update_post.append(_invalidate)


def unregister():
    if _invalidate in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(_invalidate)
    while _handle:
        bpy.types.SpaceView3D.draw_handler_remove(_handle.pop(), 'WINDOW')
    if hasattr(bpy.types.WindowManager, "allset_texture_border_edges"):
        del bpy.types.WindowManager.allset_texture_border_edges
    _cache.clear()
    _sel.clear()
