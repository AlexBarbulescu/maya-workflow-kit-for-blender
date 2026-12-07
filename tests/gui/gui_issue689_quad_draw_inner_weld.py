"""#689: Quad Draw with Auto-weld on: dragging a vertex of the retopo mesh onto any other vertex in reach (border or
inner, an edge neighbour, across a face or further away) merges the two on release, like Maya; a face whose corners
meet goes away. A release outside the weld distance only moves the vertex."""
import os
import sys
from importlib import import_module
import bmesh
import bpy
from mathutils import Quaternion, Vector
from bpy_extras import view3d_utils
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, setup, load_maya_layout, step, run, ev, view3d, win, check  # noqa: E402

C = {}


def mod(n):
    return import_module(MODULE + '.' + n)


def override():
    a, r = view3d()
    return bpy.context.temp_override(window=win(), area=a, region=r)


def bm():
    b = bmesh.from_edit_mesh(bpy.context.edit_object.data)
    b.verts.ensure_lookup_table()
    return b


def world(x, y):
    return Vector((x, y, (9 - x * x - y * y) ** .5))


def point(p):
    a, r = view3d()
    xy = view3d_utils.location_3d_to_region_2d(r, a.spaces.active.region_3d, Vector(p))
    return r.x + round(xy.x), r.y + round(xy.y)


def grid_index(i, j):
    return j * 4 + i


GRID = [(-1.2 + 0.8 * i, -1.2 + 0.8 * j) for j in range(4) for i in range(4)]


def target(dst, dx=0):
    x, y = point(world(*GRID[dst]))
    return x + dx, y


def drag(src, dst, dx=0):
    x0, y0 = point(world(*GRID[src]))
    x1, y1 = target(dst, dx)
    ev('MOUSEMOVE', 'NOTHING', x=x0, y=y0)
    ev('LEFTMOUSE', 'PRESS', x=x0, y=y0)
    for k in range(1, 9):
        ev('MOUSEMOVE', 'NOTHING', x=round(x0 + (x1 - x0) * k / 8), y=round(y0 + (y1 - y0) * k / 8))


def release(dst, dx=0):
    x1, y1 = target(dst, dx)
    ev('LEFTMOUSE', 'RELEASE', x=x1, y=y1)


def undo():
    ev('Z', 'PRESS', ctrl=True)
    ev('Z', 'RELEASE', ctrl=True)


@step
def prepare():
    setup()
    load_maya_layout()


@step
def surface():
    with override():
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=3, segments=64, ring_count=32)
        mod('operators.live').set_objects(bpy.context.scene, [bpy.context.object])
        co = [world(x, y) for x, y in GRID]
        faces = [(grid_index(i, j), grid_index(i + 1, j), grid_index(i + 1, j + 1), grid_index(i, j + 1))
                 for j in range(3) for i in range(3)]
        me = bpy.data.meshes.new('retopo')
        me.from_pydata(co, [], faces)
        ob = bpy.data.objects.new('retopo', me)
        bpy.context.scene.collection.objects.link(ob)
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.allset.quad_draw_start()
        b = bm()
        for el in (*b.verts, *b.edges, *b.faces):
            el.select = False
        bmesh.update_edit_mesh(me)
        a, r = view3d()
        rv = a.spaces.active.region_3d
        rv.view_rotation = Quaternion((1, 0, 0, 0))
        rv.view_perspective = 'ORTHO'
        rv.view_location = (0, 0, 2)
        rv.view_distance = 6
        mod('operators.poly_draw').settings().qd_auto_weld = True
        bpy.ops.ed.undo_push(message='Quad Draw grid fixture')


@step
def inner_to_border():
    drag(grid_index(1, 1), grid_index(1, 0), 0)


@step
def inner_to_border_release():
    C['inner_to_border'] = bool(mod('operators.quad_draw').STATE['snap'])
    release(grid_index(1, 0), 0)


@step
def inner_to_border_check():
    b = bm()
    check(f"#689: inner -> border neighbour: weld target shown = {C['inner_to_border']}", C['inner_to_border'] is True)
    check(f"#689: inner -> border neighbour: {len(b.verts)} verts {len(b.faces)} faces", (len(b.verts), len(b.faces)) == (15, 9))
    undo()


@step
def inner_to_inner():
    check(f"undo restores the grid ({len(bm().verts)})", len(bm().verts) == 16)
    drag(grid_index(2, 1), grid_index(1, 1), 0)


@step
def inner_to_inner_release():
    C['inner_to_inner'] = bool(mod('operators.quad_draw').STATE['snap'])
    release(grid_index(1, 1), 0)


@step
def inner_to_inner_check():
    b = bm()
    check(f"#689: inner -> inner neighbour: weld target shown = {C['inner_to_inner']}", C['inner_to_inner'] is True)
    check(f"#689: inner -> inner neighbour: {len(b.verts)} verts {len(b.faces)} faces", (len(b.verts), len(b.faces)) == (15, 9))
    undo()


@step
def diagonal():
    check(f"undo restores the grid ({len(bm().verts)})", len(bm().verts) == 16)
    drag(grid_index(1, 1), grid_index(2, 2), 0)


@step
def diagonal_release():
    C['diagonal'] = bool(mod('operators.quad_draw').STATE['snap'])
    release(grid_index(2, 2), 0)


@step
def diagonal_check():
    b = bm()
    check(f"#689: inner -> inner across a face (that face goes away): weld target shown = {C['diagonal']}", C['diagonal'] is True)
    check(f"#689: inner -> inner across a face (that face goes away): {len(b.verts)} verts {len(b.faces)} faces", (len(b.verts), len(b.faces)) == (15, 8))
    undo()


@step
def far():
    check(f"undo restores the grid ({len(bm().verts)})", len(bm().verts) == 16)
    drag(grid_index(1, 1), grid_index(3, 3), 0)


@step
def far_release():
    C['far'] = bool(mod('operators.quad_draw').STATE['snap'])
    release(grid_index(3, 3), 0)


@step
def far_check():
    b = bm()
    check(f"#689: inner -> border corner two faces away: weld target shown = {C['far']}", C['far'] is True)
    check(f"#689: inner -> border corner two faces away: {len(b.verts)} verts {len(b.faces)} faces", (len(b.verts), len(b.faces)) == (15, 9))
    undo()


@step
def out_of_reach():
    check(f"undo restores the grid ({len(bm().verts)})", len(bm().verts) == 16)
    drag(grid_index(2, 1), grid_index(1, 1), 25)


@step
def out_of_reach_release():
    C['out_of_reach'] = bool(mod('operators.quad_draw').STATE['snap'])
    release(grid_index(1, 1), 25)


@step
def out_of_reach_check():
    b = bm()
    check(f"#689: release 25 px from the target (weld distance 10) only moves: weld target shown = {C['out_of_reach']}", C['out_of_reach'] is False)
    check(f"#689: release 25 px from the target (weld distance 10) only moves: {len(b.verts)} verts {len(b.faces)} faces", (len(b.verts), len(b.faces)) == (16, 9))
    undo()


@step
def last_undo():
    check(f"undo restores the grid ({len(bm().verts)})", len(bm().verts) == 16)


run()
