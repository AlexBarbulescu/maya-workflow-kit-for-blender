"""#753: an edge loop goes on only through vertices with four edges, so on the rim of an n-gon cap it keeps just the
picked edge; an edge on an open border takes the whole border, round the corners. Select > Convert Selection >
To Edge Loop and the double-click loop (after Blender's loop pick) both follow it."""

from importlib import import_module

import bmesh
import bpy

import kit

ps = import_module(kit.MODULE + ".operators.prim_shapes")
loop_pick = import_module(kit.MODULE + ".operators.loop_pick")


def mesh(node, attrs):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    m = ps.build(node, attrs)
    me = bpy.data.meshes.new(node)
    me.from_pydata([tuple(v) for v in m.verts], [], [list(f) for f in m.faces])
    ob = bpy.data.objects.new(node, me)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.context.scene.tool_settings.mesh_select_mode = (False, True, False)
    return ob


def find_edge(ob, test):
    """Index of the first edge that passes ``test``."""
    bm = bmesh.from_edit_mesh(ob.data)
    bm.edges.index_update()
    return next(e.index for e in bm.edges if test(e))


def rim(e):
    """A side-to-cap rim edge: one of its faces has more than four corners."""
    return any(len(f.verts) > 4 for f in e.link_faces)


def selected(ob):
    return sorted(e.index for e in bmesh.from_edit_mesh(ob.data).edges if e.select)


def pick(ob, edge_index):
    bm = bmesh.from_edit_mesh(ob.data)
    for e in bm.edges:
        e.select_set(False)
    for v in bm.verts:
        v.select_set(False)
    bm.edges.ensure_lookup_table()
    bm.edges[edge_index].select_set(True)
    bm.select_history.add(bm.edges[edge_index])
    bmesh.update_edit_mesh(ob.data)


def to_edge_loop(ob, edge_index):
    pick(ob, edge_index)
    bpy.ops.allset.select_loops(ring=False, border=True)
    return selected(ob)


CYL0 = ("polyCylinder", {"subdivisionsAxis": 8, "subdivisionsHeight": 2, "subdivisionsCaps": 0})


def test_to_edge_loop_on_an_ngon_rim_keeps_the_edge():
    ob = mesh(*CYL0)
    e = find_edge(ob, rim)
    assert to_edge_loop(ob, e) == [e]
    ob = mesh("polyCone", {"subdivisionsAxis": 8, "subdivisionsHeight": 2, "subdivisionsCap": 0})
    e = find_edge(ob, rim)
    assert to_edge_loop(ob, e) == [e]


def test_to_edge_loop_elsewhere():
    ob = mesh(*CYL0)
    # the middle ring of the side: all its vertices have four edges -> the whole ring
    mid = find_edge(ob, lambda e: not rim(e) and abs(e.verts[0].co.y) < 1e-6 and abs(e.verts[1].co.y) < 1e-6)
    assert len(to_edge_loop(ob, mid)) == 8
    # a vertical side edge ends on rim vertices (three edges): it stops there
    side = find_edge(ob, lambda e: abs(e.verts[0].co.y - e.verts[1].co.y) > 0.5)
    assert len(to_edge_loop(ob, side)) == 2
    ob = mesh("polyPlane", {"width": 4.0, "height": 4.0, "subdivisionsWidth": 4, "subdivisionsHeight": 4})
    border = find_edge(ob, lambda e: e.is_boundary)
    assert len(to_edge_loop(ob, border)) == 16
    inner = find_edge(ob, lambda e: not e.is_boundary and not any(v.is_boundary for v in e.verts))
    assert len(to_edge_loop(ob, inner)) == 4
    ob = mesh("polySphere", {"radius": 1.0, "subdivisionsAxis": 8, "subdivisionsHeight": 6})
    meridian = find_edge(ob, lambda e: abs(e.verts[0].co.y - e.verts[1].co.y) > 0.2
                         and all(abs(v.co.y) < 0.99 for v in e.verts))
    assert len(to_edge_loop(ob, meridian)) == 6     # stops at both poles (eight edges there)


def test_double_click_loop_follows_maya():
    """loops_like_maya: Blender's loop pick ran round the rim; the picked (active) edge's Maya loop replaces it."""
    ob = mesh(*CYL0)
    e = find_edge(ob, rim)
    before = loop_pick.edge_selection(bpy.context)
    pick(ob, e)
    bpy.ops.mesh.select_edge_loop_multi()          # Blender's walker: the whole rim
    assert len(selected(ob)) == 8
    loop_pick.loops_like_maya(bpy.context, before, add=False)
    assert selected(ob) == [e]
    # added to an earlier selection (Ctrl+Shift+double-click)
    other = find_edge(ob, lambda x: rim(x) and x.index != e)
    before = {ob.name: {other}}
    pick(ob, e)
    bm = bmesh.from_edit_mesh(ob.data)
    bm.edges.ensure_lookup_table()
    bm.edges[other].select_set(True)
    bmesh.update_edit_mesh(ob.data)
    bpy.ops.mesh.select_edge_loop_multi()
    loop_pick.loops_like_maya(bpy.context, before, add=True)
    assert selected(ob) == sorted({e, other})
    # an open border edge: the whole border, round the corners
    ob = mesh("polyPlane", {"width": 4.0, "height": 4.0, "subdivisionsWidth": 4, "subdivisionsHeight": 4})
    b = find_edge(ob, lambda x: x.is_boundary)
    before = loop_pick.edge_selection(bpy.context)
    pick(ob, b)
    loop_pick.loops_like_maya(bpy.context, before, add=False)
    assert len(selected(ob)) == 16
