# SPDX-License-Identifier: GPL-3.0-or-later
"""Each mesh component mode keeps its own selection, like Maya (#750): leaving Vertex, Edge or Face mode (a mode key,
the marking menu or a Convert Selection command) keeps what was picked in it, and coming back to that mode by a mode
key or the marking menu shows it again instead of converting the selection from the other mode. A mode entered for
the first time starts with nothing picked. Multi-Component mode (F7) keeps nothing and converts, as before.

Entry points: remember(context), restore(context, kind), forget()."""

import bmesh

KINDS = ("VERT", "EDGE", "FACE")
_kept = {}      # mesh name -> {kind: ((verts, edges, faces) counts, selected indices)}; the selection is the mesh's


def single_kind(select_mode):
    """'VERT' / 'EDGE' / 'FACE' when exactly one mesh select mode is on, else None."""
    on = [k for k, v in zip(KINDS, select_mode) if v]
    return on[0] if len(on) == 1 else None


def _counts(bm):
    return len(bm.verts), len(bm.edges), len(bm.faces)


def _seq(bm, kind):
    return {"VERT": bm.verts, "EDGE": bm.edges, "FACE": bm.faces}[kind]


def _edit_meshes(context):
    return [ob for ob in getattr(context, "objects_in_mode_unique_data", ()) or () if ob.type == 'MESH']


def remember(context, select_mode=None):
    """Keep the selection of the mode shown now (``select_mode``: the mesh select mode it was picked in)."""
    if context.mode != 'EDIT_MESH':
        return
    kind = single_kind(tuple(context.scene.tool_settings.mesh_select_mode) if select_mode is None else select_mode)
    if kind is None:
        return
    for ob in _edit_meshes(context):
        bm = bmesh.from_edit_mesh(ob.data)
        _kept.setdefault(ob.data.name, {})[kind] = (_counts(bm), [el.index for el in _seq(bm, kind) if el.select])


def restore(context, kind):
    """Pick what was kept for ``kind`` (nothing when it was never left, or the mesh's element counts changed since);
    the mesh select mode is ``kind`` already."""
    for ob in _edit_meshes(context):
        bm = bmesh.from_edit_mesh(ob.data)
        saved = _kept.get(ob.data.name, {}).get(kind)
        for seq in (bm.verts, bm.edges, bm.faces):      # all off first: a face's ``select = False`` keeps no vertex
            for el in seq:
                el.select = False
        if saved is not None and saved[0] == _counts(bm):
            seq = _seq(bm, kind)
            seq.ensure_lookup_table()
            for i in saved[1]:
                el = seq[i]
                if not el.hide:
                    el.select_set(True)
        bm.select_history.clear()
        bm.select_mode = {kind}
        bm.select_flush_mode()
        bmesh.update_edit_mesh(ob.data, loop_triangles=False, destructive=False)


def forget():
    """After a file load: mesh names belong to another file."""
    _kept.clear()
