"""Edit Mesh > Extrude on vertices (polyExtrudeVertex): like Maya, the tip and every new vertex (base ring and the
Divisions rings) end up selected, from the menu item and when the node is rebuilt."""

from importlib import import_module

import bmesh
import bpy

import kit

eev = import_module(kit.MODULE + ".operators.extrude_edge_vertex")


def _cube_corner():
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    bpy.ops.mesh.primitive_cube_add()
    ob = bpy.context.active_object
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_mode(type='VERT')
    bpy.ops.mesh.select_all(action='DESELECT')
    bm = bmesh.from_edit_mesh(ob.data)
    bm.verts.ensure_lookup_table()
    bm.verts[0].select = True
    bm.select_flush_mode()
    bmesh.update_edit_mesh(ob.data)
    return ob


def _selected(ob):
    return sum(v.select for v in bmesh.from_edit_mesh(ob.data).verts)


def test_menu_extrude_selects_tip_and_base_ring():
    ob = _cube_corner()
    assert bpy.ops.allset.extrude() == {'FINISHED'}
    bm = bmesh.from_edit_mesh(ob.data)
    assert len(bm.verts) == 11, len(bm.verts)
    assert _selected(ob) == 4, _selected(ob)          # the tip and its three base vertices


def test_divisions_rings_are_selected_too():
    ob = _cube_corner()
    assert bpy.ops.allset.extrude(divisions=3) == {'FINISHED'}
    bm = bmesh.from_edit_mesh(ob.data)
    assert len(bm.verts) == 17, len(bm.verts)          # 7 kept + tip + 3 base + 2 rings x 3
    assert _selected(ob) == 10, _selected(ob)          # tip, base ring and both rings; the other corners not


def test_two_neighbours_share_nothing_left_unselected():
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=3, y_segments=3, size=1.5)
    bm.verts.ensure_lookup_table()
    inner = [v for v in bm.verts if len(v.link_faces) == 4][:2]
    before = set(bm.verts)
    eev.extrude_vertices(bm, inner, width=0.5, length=1.0, divisions=2)
    new = [v for v in bm.verts if v not in before]
    assert new and all(v.select for v in new + inner)
    assert not any(v.select for v in before if v not in inner)
    bm.free()
