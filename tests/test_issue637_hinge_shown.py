"""#637: the Wedge hinge mark is drawn only on an edge picked on a face that was picked as a face.

Edges picked in edge mode all look the same, like Maya, with nothing marking the last one: four edges picked around
a face (the face then counts as selected too), or every edge selected and one clicked, show no hinge. A face picked
in face mode, then edge mode and an edge picked on it, still shows the hinge Wedge will use when Blender's
header button keeps the face (kit F10 shows the edge mode's own selection, #750);
in Multi-Component mode a clicked or box-selected face too. Vertex mode shows none."""

import bmesh
import bpy

import kit

EDGE, FACE, VERT, MULTI = (False, True, False), (False, False, True), (True, False, False), (True, True, True)


def _hinge():
    return __import__(kit.MODULE + ".operators.wedge_hinge", fromlist=["x"])


def _cube(mode):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    kit.enable()
    bpy.ops.mesh.primitive_cube_add(size=2)
    ob = bpy.context.object
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.context.tool_settings.mesh_select_mode = mode
    bm = bmesh.from_edit_mesh(ob.data)
    for el in (*bm.verts, *bm.edges, *bm.faces):
        el.select = False
    bm.select_history.clear()
    bmesh.update_edit_mesh(ob.data)
    _hinge().clear()
    return ob


def _top(bm):
    return next(f for f in bm.faces if f.normal.z > 0.9)


def _pick_edges(ob, edges):
    bm = bmesh.from_edit_mesh(ob.data)
    for e in edges:
        e.select_set(True)
        bm.select_history.add(e)
    bm.select_flush_mode()
    bmesh.update_edit_mesh(ob.data)


def _key(e):
    return tuple(sorted(v.index for v in e.verts))


def _draw(ob):
    """What one viewport draw shows: the mode tracking, then the hinge's vertex indices (or None)."""
    h = _hinge()
    mode = tuple(bpy.context.tool_settings.mesh_select_mode)
    bm = bmesh.from_edit_mesh(ob.data)
    h.follow_active(ob, bm, mode)
    h.follow_faces(ob, bm, mode)
    e = h.shown_hinge(ob, bm, mode)
    return None if e is None else _key(e)


def test_four_edges_picked_around_a_face_show_no_hinge():
    ob = _cube(EDGE)
    bm = bmesh.from_edit_mesh(ob.data)
    _pick_edges(ob, list(_top(bm).edges))
    bm = bmesh.from_edit_mesh(ob.data)
    assert _top(bm).select, "the face counts as selected once its four edges are"
    assert _draw(ob) is None


def test_every_edge_selected_then_one_clicked_shows_no_hinge():
    ob = _cube(EDGE)
    bpy.ops.mesh.select_all(action='SELECT')
    bm = bmesh.from_edit_mesh(ob.data)
    bm.select_history.clear()
    bm.select_history.add(_top(bm).edges[0])
    bmesh.update_edit_mesh(ob.data)
    assert _draw(ob) is None


def _face_then_edge_mode(switch):
    ob = _cube(FACE)
    bm = bmesh.from_edit_mesh(ob.data)
    top = _top(bm)
    top.select_set(True)
    bm.select_history.add(top)
    bmesh.update_edit_mesh(ob.data)
    assert _draw(ob) is None                                   # face mode: nothing picked as an edge
    switch()
    bm = bmesh.from_edit_mesh(ob.data)
    top = _top(bm)
    assert top.select and tuple(bpy.context.tool_settings.mesh_select_mode) == EDGE
    edge = top.edges[0]
    bm.select_history.clear()
    bm.select_history.add(edge)
    key = _key(edge)
    bmesh.update_edit_mesh(ob.data)
    return ob, key


def test_face_picked_in_face_mode_then_kit_edge_mode_shows_the_edge_selection():
    """Kit F10 shows what was picked in edge mode (nothing the first time), like Maya (#750): no face, no hinge;
    F11 brings the face back."""
    ob = _cube(FACE)
    bm = bmesh.from_edit_mesh(ob.data)
    top = _top(bm)
    top.select_set(True)
    bm.select_history.add(top)
    bmesh.update_edit_mesh(ob.data)
    assert bpy.ops.allset.component_mode(type='EDGE') == {'FINISHED'}
    bm = bmesh.from_edit_mesh(ob.data)
    assert not any(e.select for e in bm.edges) and not _top(bm).select
    _pick_edges(ob, [_top(bm).edges[0]])
    assert _draw(ob) is None
    assert bpy.ops.allset.component_mode(type='FACE') == {'FINISHED'}
    bm = bmesh.from_edit_mesh(ob.data)
    assert _top(bm).select and sum(f.select for f in bm.faces) == 1


def test_face_picked_in_face_mode_then_edge_shows_the_hinge_any_switch():
    def header():
        bpy.context.tool_settings.mesh_select_mode = EDGE
    ob, key = _face_then_edge_mode(header)
    assert _draw(ob) == key


def test_deselected_then_reselected_by_edges_shows_no_hinge():
    def header():
        bpy.context.tool_settings.mesh_select_mode = EDGE
    ob, key = _face_then_edge_mode(header)
    assert _draw(ob) == key
    bpy.ops.mesh.select_all(action='DESELECT')
    assert _draw(ob) is None
    bm = bmesh.from_edit_mesh(ob.data)
    bm.select_history.clear()
    _pick_edges(ob, list(_top(bm).edges))
    assert _draw(ob) is None


def test_multi_component():
    ob = _cube(MULTI)
    bm = bmesh.from_edit_mesh(ob.data)
    _pick_edges(ob, list(_top(bm).edges))
    assert _draw(ob) is None, "four edges picked in Multi-Component mode"
    ob = _cube(MULTI)
    bm = bmesh.from_edit_mesh(ob.data)
    top = _top(bm)
    top.select_set(True)
    bm.select_history.add(top)
    edge = top.edges[1]
    key = _key(edge)
    bm.select_history.add(edge)
    bmesh.update_edit_mesh(ob.data)
    assert _draw(ob) == key, "face clicked, then an edge of it"
    bm = bmesh.from_edit_mesh(ob.data)
    bm.select_history.clear()
    bm.verts.ensure_lookup_table()
    a, b = (bm.verts[i] for i in key)
    bm.select_history.add(next(e for e in a.link_edges if e.other_vert(a) is b))
    bmesh.update_edit_mesh(ob.data)
    assert _draw(ob) == key, "face box selected, then an edge of it"


def test_vertex_mode_shows_no_hinge():
    ob = _cube(VERT)
    bpy.ops.mesh.select_all(action='SELECT')
    bm = bmesh.from_edit_mesh(ob.data)
    bm.select_history.add(_top(bm).edges[0])
    bmesh.update_edit_mesh(ob.data)
    assert _draw(ob) is None
