"""#684: with UV Sync Selection on, the UV Editor's sticky mode follows the component mode whichever way it was set
(Blender's Select Mode operator included), and the UV Statistics count a picked face's own shell only (Maya's
"(1/6) UV shells" for one face of a cube cut into six shells), not the shells of its neighbours at the same
vertices. GUI: tests/gui/gui_issue684_uv_face_after_cut.py."""

from importlib import import_module

import bmesh
import bpy

import kit

uv_components = import_module(kit.MODULE + ".operators.uv_components")
uv_arrays = import_module(kit.MODULE + ".operators.uv_arrays")
uv_hud = import_module(kit.MODULE + ".ui.uv_hud")


def _cut_cube():
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    bpy.ops.mesh.primitive_cube_add()
    ob = bpy.context.active_object
    bpy.ops.object.mode_set(mode='EDIT')
    ts = bpy.context.scene.tool_settings
    ts.use_uv_select_sync = True
    ts.mesh_select_mode = (False, False, True)
    bpy.ops.mesh.select_all(action='SELECT')
    assert 'FINISHED' in bpy.ops.allset.uv_cut()
    return ob


def _pick_face(ob, index):
    bm = bmesh.from_edit_mesh(ob.data)
    for f in bm.faces:
        f.select_set(False)
    bm.faces.ensure_lookup_table()
    bm.faces[index].select_set(True)
    bm.select_flush_mode()
    bmesh.update_edit_mesh(ob.data)
    return bm


def _counts(ob, bm):
    uv = bm.loops.layers.uv.active
    a = uv_arrays.read(ob, bm, uv, bpy.context.view_layer.depsgraph)
    fast = uv_arrays.statistics(a, bm, uv, True, uv_hud.STACK_EPS)
    slow = uv_hud.mesh_statistics(bm, uv, True)
    return fast[:2], slow[:2]


def test_one_face_is_one_selected_shell():
    ob = _cut_cube()
    bm = _pick_face(ob, 1)
    fast, slow = _counts(ob, bm)
    assert fast == (6, 1), f"six shells, the picked face's one selected: {fast}"
    assert slow == fast, (slow, fast)


def test_one_face_with_its_own_uv_selection():
    ob = _cut_cube()
    bm = _pick_face(ob, 1)
    if not hasattr(bm, "uv_select_sync_from_mesh"):
        raise kit.Skip("no UV selection of its own with UV Sync Selection on")
    bm.uv_select_sync_from_mesh()
    assert bm.uv_select_sync_valid
    fast, slow = _counts(ob, bm)
    assert fast == (6, 1) and slow == fast, (fast, slow)


def test_vertex_mode_counts_every_shell_at_the_vertex():
    # vertices and edges are the mesh's: every shell that has the picked vertex is selected
    ob = _cut_cube()
    bpy.context.scene.tool_settings.mesh_select_mode = (True, False, False)
    bm = bmesh.from_edit_mesh(ob.data)
    for v in bm.verts:
        v.select_set(False)
    bm.verts.ensure_lookup_table()
    bm.verts[0].select_set(True)
    bm.select_flush_mode()
    bmesh.update_edit_mesh(ob.data)
    fast, slow = _counts(ob, bm)
    assert fast == (6, 3) and slow == fast, (fast, slow)


def test_sticky_follows_the_select_mode_operator():
    _cut_cube()
    ts = bpy.context.scene.tool_settings
    bpy.ops.mesh.select_mode(type='EDGE')
    uv_components._on_depsgraph(bpy.context.scene)
    assert ts.uv_sticky_select_mode == 'SHARED_VERTEX', ts.uv_sticky_select_mode
    bpy.ops.mesh.select_mode(type='FACE')
    uv_components._on_depsgraph(bpy.context.scene)
    assert ts.uv_sticky_select_mode == 'SHARED_LOCATION', ts.uv_sticky_select_mode


def test_sticky_picked_by_hand_stays():
    _cut_cube()
    ts = bpy.context.scene.tool_settings
    uv_components._on_depsgraph(bpy.context.scene)
    ts.uv_sticky_select_mode = 'SHARED_VERTEX'
    uv_components._on_depsgraph(bpy.context.scene)
    assert ts.uv_sticky_select_mode == 'SHARED_VERTEX', "no select mode change: the hand-picked mode stays"


def test_sync_turned_off_picks_one_uv():
    """UV Sync Selection turned off outside the kit's UV mode (the header button, a script) after the vertex sticky
    mode was set: a click picks only the UVs at that place, not the vertex's UVs on the other shells."""
    _cut_cube()
    ts = bpy.context.scene.tool_settings
    ts.use_uv_select_sync = True
    bpy.ops.mesh.select_mode(type='VERT')
    uv_components._on_depsgraph(bpy.context.scene)
    assert ts.uv_sticky_select_mode == 'SHARED_VERTEX', ts.uv_sticky_select_mode
    ts.use_uv_select_sync = False
    uv_components._on_depsgraph(bpy.context.scene)
    assert ts.uv_sticky_select_mode == 'SHARED_LOCATION', ts.uv_sticky_select_mode
    ts.uv_sticky_select_mode = 'DISABLED'
    uv_components._on_depsgraph(bpy.context.scene)
    assert ts.uv_sticky_select_mode == 'DISABLED', "sync stays off: the hand-picked mode stays"
