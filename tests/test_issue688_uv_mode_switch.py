"""UV Editor component switch and To UV Shell: the "UV" entry (RMB marking menu, F12) only changes the component type
like Maya. From Vertex / Edge / Face mode it picks no UVs (the vertex / edge / face selection is not converted, and
comes back with F9 / F10 / F11); in UV mode it changes nothing. To UV Shell (Ctrl+RMB menu, UV Editor Select >
Convert Selection) keeps the component type and grows the selection to the whole UV shells it touches."""
from importlib import import_module

import bmesh
import bpy

import kit

menus = import_module(kit.MODULE + ".marking.menus")
editor_menu_map = import_module(kit.MODULE + ".ui.editor_menu_map")

N = 2          # faces per side of each grid


def _two_grids():
    """One mesh, two 2 x 2 grids (vertices 0..8, 9..17); UV shells: grid A at u 0..1, grid B at u 2..3."""
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    me = bpy.data.meshes.new("grids")
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("map1")
    for shell in range(2):
        x0 = shell * 10.0
        vs = [[bm.verts.new((x0 + i, j, 0.0)) for i in range(N + 1)] for j in range(N + 1)]
        for j in range(N):
            for i in range(N):
                f = bm.faces.new((vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i]))
                for lp in f.loops:
                    lp[uv].uv = (shell * 2.0 + (lp.vert.co.x - x0) / N, lp.vert.co.y / N)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("grids", me)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    return ob


def _bm(ob):
    return bmesh.from_edit_mesh(ob.data)


def _mesh_sel(ob):
    bm = _bm(ob)
    return ({v.index for v in bm.verts if v.select}, {e.index for e in bm.edges if e.select},
            {f.index for f in bm.faces if f.select})


def _uv_sel(ob):
    """Selected UV corners as (face index, vertex index)."""
    return {(f.index, lp.vert.index) for f in _bm(ob).faces for lp in f.loops if lp.uv_select_vert}


def _pick_verts(ob, idx):
    bm = _bm(ob)
    for el in (*bm.verts, *bm.edges, *bm.faces):
        el.select = False
    for i in idx:
        bm.verts[i].select = True
    bm.select_flush_mode()
    bmesh.update_edit_mesh(ob.data)


def _vertex_mode_with(ob, idx):
    assert bpy.ops.allset.uv_component(mode='VERTEX') == {'FINISHED'}
    _bm(ob).verts.ensure_lookup_table()
    _pick_verts(ob, idx)


def test_uv_from_vertex_mode_converts_nothing():
    ob = _two_grids()
    _vertex_mode_with(ob, [0])
    assert bpy.ops.allset.uv_component(mode='UV') == {'FINISHED'}
    ts = bpy.context.scene.tool_settings
    assert not ts.use_uv_select_sync and ts.uv_select_mode == 'VERTEX'
    assert _uv_sel(ob) == set(), sorted(_uv_sel(ob))
    # back to Vertex: the picked vertex again
    assert bpy.ops.allset.uv_component(mode='VERTEX') == {'FINISHED'}
    assert _mesh_sel(ob)[0] == {0}, _mesh_sel(ob)


def test_uv_from_face_mode_converts_nothing():
    ob = _two_grids()
    assert bpy.ops.allset.uv_component(mode='FACE') == {'FINISHED'}
    bm = _bm(ob)
    bm.faces.ensure_lookup_table()
    for el in (*bm.verts, *bm.edges, *bm.faces):
        el.select = False
    bm.faces[1].select_set(True)
    bmesh.update_edit_mesh(ob.data)
    assert bpy.ops.allset.uv_component(mode='UV') == {'FINISHED'}
    assert _uv_sel(ob) == set(), sorted(_uv_sel(ob))
    assert bpy.ops.allset.uv_component(mode='FACE') == {'FINISHED'}
    assert _mesh_sel(ob)[2] == {1}, _mesh_sel(ob)


def test_uv_in_uv_mode_changes_nothing():
    ob = _two_grids()
    _vertex_mode_with(ob, [4])
    assert bpy.ops.allset.uv_component(mode='UV') == {'FINISHED'}
    bm = _bm(ob)
    picked = next(lp for f in bm.faces for lp in f.loops if lp.vert.index == 4)
    picked.uv_select_vert = True
    bmesh.update_edit_mesh(ob.data)
    before = _uv_sel(ob)
    assert len(before) == 1
    assert bpy.ops.allset.uv_component(mode='UV') == {'FINISHED'}
    assert _uv_sel(ob) == before, sorted(_uv_sel(ob))
    assert not bpy.context.scene.tool_settings.use_uv_select_sync
    # F9 still brings the vertex selection from before UV mode back
    assert bpy.ops.allset.uv_component(mode='VERTEX') == {'FINISHED'}
    assert _mesh_sel(ob)[0] == {4}, _mesh_sel(ob)


def test_to_uv_shell_entry_is_the_conversion():
    entry = menus.UV_CONVERT.radial["SE"]
    assert entry[0] == "To UV Shell"
    target = editor_menu_map.MAP["UV Editor/Select/Convert Selection/To UV Shell"] \
        if hasattr(editor_menu_map, "MAP") else None
    if target is not None:
        assert target[0] == "allset.select_convert" and target[1] == {"kind": 'UV_SHELL'}, target


def _to_uv_shell():
    return bpy.ops.allset.select_convert(kind='UV_SHELL')


def test_to_uv_shell_vertices_stay_vertices():
    ob = _two_grids()
    _vertex_mode_with(ob, [0])
    assert _to_uv_shell() == {'FINISHED'}
    ts = bpy.context.scene.tool_settings
    assert tuple(ts.mesh_select_mode) == (True, False, False) and ts.use_uv_select_sync
    assert _mesh_sel(ob)[0] == set(range(9)), _mesh_sel(ob)


def test_to_uv_shell_faces_stay_faces():
    ob = _two_grids()
    assert bpy.ops.allset.uv_component(mode='FACE') == {'FINISHED'}
    bm = _bm(ob)
    bm.faces.ensure_lookup_table()
    for el in (*bm.verts, *bm.edges, *bm.faces):
        el.select = False
    bm.faces[5].select_set(True)
    bmesh.update_edit_mesh(ob.data)
    assert _to_uv_shell() == {'FINISHED'}
    assert tuple(bpy.context.scene.tool_settings.mesh_select_mode) == (False, False, True)
    assert _mesh_sel(ob)[2] == {4, 5, 6, 7}, _mesh_sel(ob)


def test_to_uv_shell_faces_show_in_the_uv_editor():
    """#702: with UV Sync on, 5.x keeps a UV selection of its own (``uv_select_sync_valid``) and the UV Editor draws
    that one: To UV Shell from Face mode selects the whole shell there too, not only the face it started from."""
    ob = _two_grids()
    assert bpy.ops.allset.uv_component(mode='FACE') == {'FINISHED'}
    bm = _bm(ob)
    if not hasattr(bm, "uv_select_sync_from_mesh"):
        raise kit.Skip("this Blender keeps no separate synced UV selection")
    bm.faces.ensure_lookup_table()
    for el in (*bm.verts, *bm.edges, *bm.faces):
        el.select = False
    bm.faces[5].select_set(True)
    bm.uv_select_sync_from_mesh()
    bm.uv_select_sync_valid = True          # what a click in the UV Editor leaves behind
    bmesh.update_edit_mesh(ob.data)
    assert _to_uv_shell() == {'FINISHED'}
    assert _mesh_sel(ob)[2] == {4, 5, 6, 7}, _mesh_sel(ob)
    bm = _bm(ob)
    shown = {f.index for f in bm.faces if all(lp.uv_select_vert for lp in f.loops)}
    assert shown == {4, 5, 6, 7}, (shown, getattr(bm, "uv_select_sync_valid", None))


def test_to_uv_shell_uvs_stay_uvs():
    ob = _two_grids()
    _vertex_mode_with(ob, [9])
    assert bpy.ops.allset.uv_component(mode='UV') == {'FINISHED'}
    bm = _bm(ob)
    lp = next(lp for f in bm.faces for lp in f.loops if lp.vert.index == 9)
    lp.uv_select_vert = True
    bmesh.update_edit_mesh(ob.data)
    assert _to_uv_shell() == {'FINISHED'}
    ts = bpy.context.scene.tool_settings
    assert not ts.use_uv_select_sync and ts.uv_select_mode == 'VERTEX'
    got = _uv_sel(ob)
    want = {(f.index, l.vert.index) for f in _bm(ob).faces if f.index >= 4 for l in f.loops}
    assert got == want, sorted(got ^ want)
