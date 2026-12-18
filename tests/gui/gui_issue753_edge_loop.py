"""#753: double-click on the rim of an n-gon cap keeps just that edge (its vertices have three edges, where Maya's
edge loop stops); double-click on an open-border edge selects the whole border, round the corners.
Event simulation can't send DOUBLE_CLICK, so the double-click's operator (``allset.loop_pick``) is invoked at the
simulated mouse after a real select-tool click."""

import os
import sys
from importlib import import_module

import bmesh
import bpy
from bpy_extras import view3d_utils

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, run, setup, step, view3d, win, load_maya_layout  # noqa: E402

C = {}


def edit():
    ob = bpy.context.edit_object
    return ob, bmesh.from_edit_mesh(ob.data)


def screen_of(ob, co):
    area, region = view3d()
    p = view3d_utils.location_3d_to_region_2d(region, area.spaces.active.region_3d, ob.matrix_world @ co)
    return region.x + int(p.x), region.y + int(p.y)


def mid(e):
    return (e.verts[0].co + e.verts[1].co) / 2


def invoke():
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        return bpy.ops.allset.loop_pick('INVOKE_DEFAULT')


def new_mesh(node, attrs):
    ps = import_module(MODULE + ".operators.prim_shapes")
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        if bpy.context.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o)
        m = ps.build(node, attrs)
        me = bpy.data.meshes.new(node)
        # Maya's Y up -> Blender's Z up
        me.from_pydata([(x, -z, y) for x, y, z in m.verts], [], [list(f) for f in m.faces])
        ob = bpy.data.objects.new(node, me)
        bpy.context.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.context.tool_settings.mesh_select_mode = (False, True, False)
        bpy.ops.mesh.select_all(action='SELECT')
        rv3d = area.spaces.active.region_3d
        rv3d.view_perspective = 'ORTHO'
        rv3d.view_rotation = (0.8660254, 0.5, 0.0, 0.0)     # front, looking down 30 degrees
        bpy.ops.view3d.view_selected()
        bpy.ops.mesh.select_all(action='DESELECT')
    return ob


def hover(test):
    ob, bm = edit()
    bm.edges.index_update()
    e = min((e for e in bm.edges if test(e)), key=lambda e: mid(e).y)       # the one nearest the camera
    C["edge"] = e.index
    C["x"], C["y"] = screen_of(ob, mid(e))
    ev('MOUSEMOVE', 'NOTHING', x=C["x"], y=C["y"])


@step
def s_setup():
    setup()
    load_maya_layout()
    bpy.ops.allset.keymap_activate()


@step
def s_cylinder():
    new_mesh("polyCylinder", {"subdivisionsAxis": 8, "subdivisionsHeight": 2, "subdivisionsCaps": 0})


@step
def s_cylinder_hover():
    top = max(v.co.z for v in edit()[1].verts)
    hover(lambda e: all(abs(v.co.z - top) < 1e-4 for v in e.verts))


@step
def s_cylinder_click():
    ev('LEFTMOUSE', 'PRESS')
    ev('LEFTMOUSE', 'RELEASE')


@step
def s_cylinder_double_click():
    got = invoke()
    _ob, bm = edit()
    sel = [e.index for e in bm.edges if e.select]
    check(f"#753: double-click on the top rim of an n-gon cap keeps the edge ({got}, {sel}, picked {C['edge']})",
          sel == [C["edge"]])


@step
def s_plane():
    new_mesh("polyPlane", {"width": 4.0, "height": 4.0, "subdivisionsWidth": 4, "subdivisionsHeight": 4})


@step
def s_plane_hover():
    hover(lambda e: e.is_boundary and not any(len(v.link_edges) == 2 for v in e.verts))


@step
def s_plane_click():
    ev('LEFTMOUSE', 'PRESS')
    ev('LEFTMOUSE', 'RELEASE')


@step
def s_plane_double_click():
    got = invoke()
    _ob, bm = edit()
    sel = [e for e in bm.edges if e.select]
    check(f"#753: double-click on a border edge selects the whole border ({got}, {len(sel)} edges, border 16)",
          len(sel) == 16 and all(e.is_boundary for e in sel))


@step
def s_middle_ring():
    # all four-edge vertices: the whole ring, as before
    new_mesh("polyCylinder", {"subdivisionsAxis": 8, "subdivisionsHeight": 2, "subdivisionsCaps": 0})


@step
def s_middle_hover():
    hover(lambda e: all(abs(v.co.z) < 1e-4 for v in e.verts))


@step
def s_middle_click():
    ev('LEFTMOUSE', 'PRESS')
    ev('LEFTMOUSE', 'RELEASE')


@step
def s_middle_double_click():
    got = invoke()
    _ob, bm = edit()
    n = sum(1 for e in bm.edges if e.select)
    check(f"double-click on the middle ring of the side selects the ring ({got}, {n} edges)", n == 8)


run()
