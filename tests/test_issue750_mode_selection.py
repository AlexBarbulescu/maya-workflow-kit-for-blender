"""#750: each component mode keeps its own selection, like Maya: switching Vertex / Edge / Face mode (keys, marking
menu) shows what was picked in that mode before and converts nothing; a mode entered for the first time starts empty;
the kept selections outlast a trip to Object Mode; Convert Selection still converts, and the mode converted from keeps
its selection."""

import bmesh
import bpy

import kit


def _sphere():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    kit.enable()
    bpy.ops.mesh.primitive_uv_sphere_add()
    ob = bpy.context.object
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.context.scene.tool_settings.mesh_select_mode = (False, False, True)
    bpy.ops.mesh.select_all(action='DESELECT')
    return ob


def _pick(ob, kind, indices):
    bm = bmesh.from_edit_mesh(ob.data)
    for el in (*bm.verts, *bm.edges, *bm.faces):
        el.select = False
    seq = {"VERT": bm.verts, "EDGE": bm.edges, "FACE": bm.faces}[kind]
    seq.ensure_lookup_table()
    for i in indices:
        seq[i].select_set(True)
    bm.select_flush_mode()
    bmesh.update_edit_mesh(ob.data)


def _picked(ob):
    bm = bmesh.from_edit_mesh(ob.data)
    return {"VERT": {v.index for v in bm.verts if v.select}, "EDGE": {e.index for e in bm.edges if e.select},
            "FACE": {f.index for f in bm.faces if f.select}}


def _mode(kind):
    assert bpy.ops.allset.component_mode(type=kind) == {'FINISHED'}
    want = {"VERT": (True, False, False), "EDGE": (False, True, False), "FACE": (False, False, True)}[kind]
    assert tuple(bpy.context.scene.tool_settings.mesh_select_mode) == want


def test_each_mode_brings_back_its_own_selection():
    ob = _sphere()
    _pick(ob, "FACE", [0, 1, 2, 3])
    _mode("VERT")
    assert _picked(ob)["VERT"] == set(), "a mode entered the first time starts with nothing picked"
    _pick(ob, "VERT", [100, 101, 102])
    _mode("EDGE")
    assert _picked(ob)["EDGE"] == set()
    _pick(ob, "EDGE", [50])
    _mode("FACE")
    assert _picked(ob)["FACE"] == {0, 1, 2, 3}, _picked(ob)["FACE"]
    _mode("VERT")
    assert _picked(ob)["VERT"] == {100, 101, 102}, _picked(ob)["VERT"]
    _mode("EDGE")
    assert _picked(ob)["EDGE"] == {50}, _picked(ob)["EDGE"]


def test_marking_menu_and_object_mode_trip_keep_them():
    ob = _sphere()
    _pick(ob, "FACE", [5, 6])
    _mode("VERT")
    _pick(ob, "VERT", [200])
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.context.window_manager.allset_mm_target = ob.name
    assert bpy.ops.allset.mm_component(type='VERT') == {'FINISHED'}
    assert _picked(ob)["VERT"] == {200}
    assert bpy.ops.allset.mm_component(type='FACE') == {'FINISHED'}
    assert _picked(ob)["FACE"] == {5, 6}, _picked(ob)["FACE"]


def test_convert_selection_still_converts_and_keeps_the_source():
    ob = _sphere()
    _pick(ob, "FACE", [10])
    bm = bmesh.from_edit_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    corners = {v.index for v in bm.faces[10].verts}
    assert bpy.ops.allset.convert_selection(type='VERT') == {'FINISHED'}
    assert _picked(ob)["VERT"] == corners, "Ctrl+F9 converts the faces to their vertices"
    _mode("FACE")
    assert _picked(ob)["FACE"] == {10}
    _mode("VERT")
    assert _picked(ob)["VERT"] == corners, "the converted vertices are Vertex mode's selection now"


def test_changed_mesh_starts_the_mode_empty():
    ob = _sphere()
    _pick(ob, "FACE", [0])
    _mode("VERT")
    _pick(ob, "VERT", [1])
    _mode("FACE")
    bpy.ops.mesh.extrude_region_move()
    _mode("VERT")
    assert _picked(ob)["VERT"] == set(), "kept indices of a mesh whose elements changed are dropped"


def test_multi_component_mode_converts_as_before():
    ob = _sphere()
    _pick(ob, "FACE", [0])
    _mode("VERT")
    assert bpy.ops.allset.component_mode(type='MULTI') == {'FINISHED'}
    _pick(ob, "FACE", [3])
    _mode("VERT")
    assert len(_picked(ob)["VERT"]) == 4, "out of Multi-Component the vertices of the picked face stay picked"
