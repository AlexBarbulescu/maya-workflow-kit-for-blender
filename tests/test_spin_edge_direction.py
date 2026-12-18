"""Edit Mesh > Spin Edge Forward turns the edge between two quads counter-clockwise seen from the faces' normal side,
Spin Edge Backward clockwise, like Maya; Ctrl+Alt+Right / Left and the Shift+RMB marking menu do the same."""

from importlib import import_module

import bmesh
import bpy

import kit

# two quads side by side, normals +Z; the shared edge runs from (1, 0) to (1, 1)
VERTS = [(0, 0, 0), (1, 0, 0), (2, 0, 0), (2, 1, 0), (1, 1, 0), (0, 1, 0)]
FACES = [(0, 1, 4, 5), (1, 2, 3, 4)]


def _strip():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    me = bpy.data.meshes.new("strip")
    me.from_pydata(VERTS, [], FACES)
    ob = bpy.data.objects.new("strip", me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_mode(type='EDGE')
    bm = bmesh.from_edit_mesh(me)
    for el in (*bm.faces, *bm.edges, *bm.verts):
        el.select_set(False)
    next(e for e in bm.edges if not e.is_boundary).select_set(True)
    bmesh.update_edit_mesh(me)
    return ob


def _inner_edge(ob):
    bm = bmesh.from_edit_mesh(ob.data)
    e = next(e for e in bm.edges if not e.is_boundary)
    return sorted(tuple(round(c) for c in v.co[:2]) for v in e.verts)


def _spin(path):
    ob = _strip()
    try:
        assert bpy.ops.allset.menu_item(item=path) == {'FINISHED'}
        return _inner_edge(ob)
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')


def test_forward_is_counter_clockwise():
    # each end moves one vertex on counter-clockwise round the two faces: (1, 0) -> (2, 0), (1, 1) -> (0, 1)
    assert _spin("Edit Mesh/Spin Edge Forward") == [(0, 1), (2, 0)]


def test_backward_is_clockwise():
    assert _spin("Edit Mesh/Spin Edge Backward") == [(0, 0), (2, 1)]


def test_keys_and_marking_menu_match_the_menu():
    mm = import_module(kit.MODULE + ".ui.menu_map").MAP
    fwd = mm["Edit Mesh/Spin Edge Forward"][1]["use_ccw"]
    back = mm["Edit Mesh/Spin Edge Backward"][1]["use_ccw"]
    assert fwd is True and back is False
    km = kit.maya_kc().keymaps["Mesh"]
    keys = {it.type: it.properties.use_ccw for it in km.keymap_items
            if it.idname == "mesh.edge_rotate" and it.ctrl and it.alt and not it.shift}
    assert keys == {'RIGHT_ARROW': fwd, 'LEFT_ARROW': back}, keys
    menus = import_module(kit.MODULE + ".marking.menus")
    found = {}

    def walk(radial):
        for label, action in radial.values():
            sub = getattr(action, "radial", None)
            if sub:
                walk(sub)
            elif label in ("Spin Forward", "Spin Backward"):
                found[label] = action[1]["use_ccw"]
    for m in menus.MENUS.values():
        walk(getattr(m, "radial", {}) or {})
    assert found == {"Spin Forward": fwd, "Spin Backward": back}, found
