"""Select > Shrink on edges: a selected edge goes when one of its vertices has an unselected edge, and so does a
selected edge on an open border of the mesh."""
from importlib import import_module

import bmesh
import bpy

import kit

ps = import_module(kit.MODULE + ".operators.prim_shapes")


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


def shrink(ob, test):
    """Select the edges that pass ``test``, shrink, return the selected edges' (x, z) end points."""
    bm = bmesh.from_edit_mesh(ob.data)
    for el in (*bm.faces, *bm.edges, *bm.verts):
        el.select_set(False)
    for e in bm.edges:
        if test(e):
            e.select_set(True)
    bm.select_flush_mode()
    bmesh.update_edit_mesh(ob.data)
    assert 'FINISHED' in bpy.ops.allset.shrink_selection()
    return sorted(tuple(sorted((round(v.co.x, 3) + 0.0, round(v.co.z, 3) + 0.0) for v in e.verts))
                  for e in bmesh.from_edit_mesh(ob.data).edges if e.select)


PLANE = ("polyPlane", {"width": 4.0, "height": 4.0, "subdivisionsWidth": 4, "subdivisionsHeight": 4})


def test_whole_plane_keeps_inner_edges():
    ob = mesh(*PLANE)
    got = shrink(ob, lambda e: True)
    assert len(got) == 24, len(got)      # the 16 border edges go
    assert all(not (abs(a[0]) == abs(b[0]) == 2 or abs(a[1]) == abs(b[1]) == 2) for a, b in got)


def test_corner_block():
    """The top-left corner of the plane selected (a ragged block): the two inner edges at (-1, 1) stay."""
    ob = mesh(*PLANE)

    def in_block(e):
        (ax, az), (bx, bz) = [(v.co.x, v.co.z) for v in e.verts]
        horiz = abs(az - bz) < 1e-6
        if horiz:
            return (az > 1.5 and min(ax, bx) > -2.5) or (abs(az - 1) < 1e-6 and max(ax, bx) < 0.5)
        return (min(az, bz) > 0.5 and max(ax, bx) < 1.5) or (abs(ax + 2) < 1e-6 and min(az, bz) > -0.5) \
            or (abs(ax + 1) < 1e-6 and min(az, bz) > -0.5) or (abs(ax - 2) < 1e-6 and min(az, bz) > 0.5)
    assert shrink(ob, in_block) == [((-2.0, 1.0), (-1.0, 1.0)), ((-1.0, 1.0), (-1.0, 2.0))]


def test_closed_mesh_all_stays():
    ob = mesh("polyCube", {"width": 3.0, "height": 3.0, "depth": 3.0, "subdivisionsWidth": 3,
                           "subdivisionsHeight": 3, "subdivisionsDepth": 3})
    assert len(shrink(ob, lambda e: True)) == 108


def test_lone_edges_go():
    ob = mesh(*PLANE)
    assert shrink(ob, lambda e: abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-6
                  and abs(e.verts[0].co.z) < 1e-6) == []
