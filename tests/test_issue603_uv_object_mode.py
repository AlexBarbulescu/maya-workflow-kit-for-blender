"""#603: in object mode the UV Editor shows the selected meshes' UVs (every face side as a line, Shaded colours by
winding) and RMB there opens the Face / Edge / UV / Vertex / UV Shell marking menu, like Maya."""

import types
from importlib import import_module

import bpy
import numpy as np

import kit

uom = import_module(kit.MODULE + ".ui.uv_object_mode")
marking = import_module(kit.MODULE + ".marking")


def test_edge_points_close_each_face():
    # a quad and a triangle: 4 + 3 sides, each from a loop to the next one of its face
    uv = [(0, 0), (1, 0), (1, 1), (0, 1), (2, 0), (3, 0), (2, 1)]
    pts = uom.edge_points(uv, [0, 4], [4, 3])
    assert pts.shape == (14, 2)
    pairs = [tuple(map(tuple, pts[i:i + 2])) for i in range(0, 14, 2)]
    assert ((0.0, 1.0), (0.0, 0.0)) in pairs          # the quad's last side back to its first loop
    assert ((2.0, 1.0), (2.0, 0.0)) in pairs          # the triangle's
    assert len(uom.edge_points([], [], [])) == 0


def test_triangle_sets_split_by_winding():
    uv = [(0, 0), (1, 0), (0, 1)]
    front, flipped = uom.triangle_sets(uv, [0, 1, 2, 0, 2, 1])
    assert len(front) == 3 and len(flipped) == 3
    assert np.allclose(front[1], (1, 0)) and np.allclose(flipped[1], (0, 1))


def test_mesh_arrays_read_the_active_uv_map():
    bpy.ops.mesh.primitive_cube_add()
    ob = bpy.context.active_object
    uom._cache.clear()
    pts, front, flipped = uom.mesh_arrays(ob.data)
    assert len(pts) == 2 * len(ob.data.loops)
    assert len(front) + len(flipped) == 3 * 12           # 6 quads -> 12 triangles
    assert uom.shown_meshes(bpy.context) == [ob]
    ob.hide_set(True)
    assert uom.shown_meshes(bpy.context) == []
    ob.hide_set(False)
    bpy.data.objects.remove(ob)


def test_rmb_in_the_uv_editor_in_object_mode_opens_the_component_menu():
    bpy.ops.mesh.primitive_plane_add()
    ob = bpy.context.active_object
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    ctx = types.SimpleNamespace(mode='OBJECT', active_object=ob, scene=bpy.context.scene,
                                space_data=types.SimpleNamespace(type='IMAGE_EDITOR', mode='UV'))
    kind, name = marking.resolve("RMB", ctx)
    assert kind == "pie" and name.endswith("UV_EDITOR_RMB"), name
    assert marking.resolve("SHIFT_RMB", ctx) is None
    ob.select_set(False)
    assert marking.resolve("RMB", ctx) is None            # nothing selected: Blender's own RMB
    ctx.space_data.mode = 'VIEW'
    ob.select_set(True)
    assert marking.resolve("RMB", ctx) is None            # an image, not UVs
    bpy.data.objects.remove(ob)


def test_image_keymap_has_the_rmb_item():
    km = kit.maya_kc().keymaps["Image"]
    items = [k for k in km.keymap_items if k.idname == "allset.marking_menu" and k.type == 'RIGHTMOUSE']
    assert items and items[0].properties.trigger == "RMB" and not (items[0].shift or items[0].ctrl)
