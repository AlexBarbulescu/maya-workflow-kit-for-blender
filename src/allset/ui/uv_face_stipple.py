# SPDX-License-Identifier: GPL-3.0-or-later
"""Selected faces in the UV Editor drawn the Maya way (#621).

Maya's UV Editor shows every selected face (face mode) the same way: a 1-in-4 pixel stipple in the selected-face
colour over the editor, no fill on the other faces, and no face drawn differently from the rest. In UV, UV shell,
vertex and edge mode no face is filled.

Blender fills the faces itself (``SpaceUVEditor.show_faces``): every face lightly, the selected ones in the theme's
selected-face colour, and the active face (the last one picked) in another colour, so one selected face looked
unselected, like a second shell lying over the first. Blender has no switch for the active face alone, so while
the kit's component colours are on (the ``maya_component_colors`` preference, the same switch as the 3D View look)
the kit switches each UV Editor's ``show_faces`` off (editor data, not preferences; from a timer, never inside the
draw) and draws the selected faces itself with the 3D View's face stipple (``component_colors``). Only a switch the
kit made is undone: when the preference goes off and on unregister (switching back to Blender); a saved file keeps
the fill on.

Selected faces: with UV Sync Selection off (or on while Blender keeps a UV selection of its own) the faces'
UV selection (``BMFace.uv_select``), read on every redraw (a UV selection change sends no depsgraph update); with it
on, the mesh face selection. Faces are split in fans in UV space. While a UV drag runs the edit mesh is not read
(``operators/uv_arrays.EDIT_MODALS``): the stipple follows the drag from the face loops kept before it.
"""

from operator import attrgetter

import bmesh
import bpy
import numpy as np

from .. import compat, live_refs
from ..operators import uv_arrays
from . import component_colors

_off = set()          # SpaceImageEditor pointers whose uv_editor.show_faces the kit switched off
_pending = {}         # SpaceImageEditor pointer -> show_faces value the timer writes
_tris = {}            # object pointer -> (Arrays, triangle face (T,), triangle loops (T x 3))
_kept = {}            # (object pointer, synced) -> (selected face mask, loops, UV layer, BMesh, local triangles)


def enabled():
    return component_colors._enabled()


# --- show_faces switch ----------------------------------------------------------------------------------------

def _apply_pending():
    todo = dict(_pending)
    _pending.clear()
    for ptr, value in todo.items():
        _w, area, space = live_refs.find_space(ptr)
        if space is not None and space.type == 'IMAGE_EDITOR' and space.uv_editor.show_faces != value:
            space.uv_editor.show_faces = value
            area.tag_redraw()
    return None


def switch(space, want_off):
    """Keep ``space``'s face fill off while the kit draws the faces (``want_off``); undo only the kit's own switch."""
    key = space.as_pointer()
    value, ours = component_colors.face_overlay_action(want_off, space.uv_editor.show_faces, key in _off)
    if ours:
        _off.add(key)
    else:
        _off.discard(key)
    if value is not None and _pending.get(key) != value:
        _pending[key] = value
        if not bpy.app.timers.is_registered(_apply_pending):
            bpy.app.timers.register(_apply_pending, first_interval=0.0)


def restore():
    """Show Blender's face fill again in every UV Editor the kit switched (unregister)."""
    if bpy.app.timers.is_registered(_apply_pending):
        bpy.app.timers.unregister(_apply_pending)
    _pending.clear()
    for key in list(_off):
        _pending[key] = True
    _off.clear()
    _apply_pending()
    forget()


def _set_all(value):
    for key in _off:
        _w, area, space = live_refs.find_space(key)
        if space is not None and space.type == 'IMAGE_EDITOR':
            space.uv_editor.show_faces = value


@bpy.app.handlers.persistent
def save_pre(*_args):
    """A saved file keeps Blender's face fill on: opened later in Blender (or without the kit) its UV Editors fill
    their faces as before."""
    _set_all(True)


@bpy.app.handlers.persistent
def save_post(*_args):
    _set_all(False)


def register():
    bpy.app.handlers.save_pre.append(save_pre)
    bpy.app.handlers.save_post.append(save_post)


def unregister():
    for h, lst in ((save_pre, bpy.app.handlers.save_pre), (save_post, bpy.app.handlers.save_post)):
        if h in lst:
            lst.remove(h)
    restore()


def forget():
    _tris.clear()
    _kept.clear()


# --- selected faces ----------------------------------------------------------------------------------------

def face_mode(ts):
    """Faces are picked as faces in the UV Editor (Maya's face mode): only then are selected faces stippled."""
    if ts.use_uv_select_sync:
        return tuple(ts.mesh_select_mode) == (False, False, True)
    return ts.uv_select_mode == 'FACE' and not compat.uv_island_mode(ts)


def fan_triangles(loop_start, loop_total):
    """(triangle face (T,), triangle loops (T x 3)): every face split in a fan from its first corner."""
    starts = np.asarray(loop_start, np.int64)
    n = np.maximum(np.asarray(loop_total, np.int64) - 2, 0)
    face = np.repeat(np.arange(len(starts)), n)
    if not len(face):
        return face, np.zeros((0, 3), np.int64)
    k = np.arange(int(n.sum())) - np.repeat(np.cumsum(n) - n, n)
    s = starts[face]
    return face, np.stack((s, s + k + 1, s + k + 2), axis=1)


def _triangles(ob, arrays):
    hit = _tris.get(ob.as_pointer())
    if hit is not None and hit[0] is arrays:
        return hit[1], hit[2]
    face, loops = fan_triangles(arrays.loop_start, arrays.loop_total)
    _tris[ob.as_pointer()] = (arrays, face, loops)
    return face, loops


def selected_faces(bm, arrays, synced):
    """Bool mask over the faces: shown in the UV Editor and selected."""
    shown = uv_arrays.shown_faces(arrays, synced)
    if compat.uv_selection_on_loops(bm, synced):
        sel = np.fromiter(map(attrgetter("uv_select"), bm.faces), bool, len(bm.faces))
    else:
        sel = arrays.face_sel
    return shown & sel


def _keep(key, sel, arrays, bm, uv, tri_loops):
    """Keep the loops of the selected faces for a later drag (rebuilt only when the selection changed)."""
    kept = _kept.get(key)
    if kept is not None and kept[3] is bm and np.array_equal(kept[0], sel) and (not kept[1] or kept[1][0].is_valid):
        return
    faces = np.nonzero(sel)[0]
    sel_loops = uv_arrays._face_loops(arrays, faces)
    loops = []
    if len(faces):
        bm.faces.ensure_lookup_table()
        fs = bm.faces
        loops = [l for i in faces.tolist() for l in fs[i].loops]
    local = np.searchsorted(sel_loops, tri_loops)
    _kept[key] = (sel.copy(), loops, uv, bm, local)


def points(ob, synced, editing):
    """UV triangle points (3N x 2) of ``ob``'s selected faces; None when nothing is known (no UV map)."""
    key = (ob.as_pointer(), synced)
    if editing:
        kept = _kept.get(key)
        if kept is None or not kept[1] or not kept[1][0].is_valid:
            return None
        _sel, loops, uv, _bm, local = kept
        uvs = np.fromiter((c for l in loops for c in l[uv].uv), np.float32, 2 * len(loops)).reshape(-1, 2)
        return uvs[local].reshape(-1, 2)
    bm = bmesh.from_edit_mesh(ob.data)
    uv = bm.loops.layers.uv.active
    if uv is None:
        _kept.pop(key, None)
        return None
    arrays = uv_arrays.read(ob, bm, uv, bpy.context.view_layer.depsgraph, cached=True)
    tri_face, tri_loops = _triangles(ob, arrays)
    sel = selected_faces(bm, arrays, synced)
    chosen = tri_loops[sel[tri_face]]
    _keep(key, sel, arrays, bm, uv, chosen)
    return arrays.uv[chosen].reshape(-1, 2).astype(np.float32)


def draw(pts, to_region):
    """The 1-in-4 pixel stipple over the UV triangles ``pts`` (region pixels from ``to_region``)."""
    import gpu
    from gpu_extras.batch import batch_for_shader
    reg = to_region(pts)
    pos = np.zeros((len(reg), 3), np.float32)
    pos[:, :2] = reg
    sh = component_colors._stipple()
    gpu.state.blend_set('NONE')
    sh.bind()
    mvp = gpu.matrix.get_projection_matrix() @ gpu.matrix.get_model_view_matrix()
    sh.uniform_float("ModelViewProjectionMatrix", mvp)
    sh.uniform_float("color", component_colors._linear(component_colors.FACE_SEL))     # scene linear, like the 3D View
    batch_for_shader(sh, 'TRIS', {"pos": pos.tolist()}).draw(sh)
