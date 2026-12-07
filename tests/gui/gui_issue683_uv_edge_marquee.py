"""Issue #683: in the UV Editor with edges (UV Sync Selection on), a marquee picks every edge it touches, like Maya:
an edge with one end inside or crossing the box, not only edges wholly inside it. A picked edge is a mesh edge, so
its UV sides on the other shells show selected too. Shift toggles, Ctrl removes. A lasso takes the edges it touches
as well. A cube with every face its own UV shell (a 3 x 2 layout of squares)."""

import os
import sys

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import check, ev, run, screenshot, setup, step, view3d, win  # noqa: E402

C = {}
CELL, SIZE = 1 / 3, 0.25


def bm():
    return bmesh.from_edit_mesh(bpy.context.edit_object.data)


def uv_region():
    area = C["uv_area"]
    return area, next(r for r in area.regions if r.type == 'WINDOW')


def to_px(u, v):
    _area, region = uv_region()
    x, y = region.view2d.view_to_region(u, v, clip=False)
    return int(region.x + x), int(region.y + y)


def corner(i):
    """Lower left UV corner of face ``i``'s square."""
    return (i % 3) * CELL + 0.04, (i // 3) * 0.5 + 0.1


def sel_edges():
    return {e.index for e in bm().edges if e.select}


def uv_sides_selected(edges):
    """Every UV side (loop) of the mesh edges ``edges`` drawn selected in the UV Editor."""
    from importlib import import_module
    from sim import MODULE
    compat = import_module(MODULE + ".compat")
    b = bm()
    uv = b.loops.layers.uv.active
    if not getattr(b, "uv_select_sync_valid", False):
        return True                 # no UV selection of its own: the UV Editor draws the mesh selection
    return all(compat.uv_edge_selected(l, uv) for e in b.edges if e.index in edges for l in e.link_loops)


@step
def s_setup():
    setup()
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        for ob in list(bpy.data.objects):
            bpy.data.objects.remove(ob)
        bpy.ops.mesh.primitive_cube_add()
        bpy.ops.object.mode_set(mode='EDIT')
    b = bm()
    uv = b.loops.layers.uv.active
    b.faces.ensure_lookup_table()
    for f in b.faces:                           # every face its own shell
        u0, v0 = corner(f.index)
        for l, (du, dv) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            l[uv].uv = (u0 + du * SIZE, v0 + dv * SIZE)
    bmesh.update_edit_mesh(bpy.context.edit_object.data)
    ts = bpy.context.scene.tool_settings
    ts.use_uv_select_sync = True
    ts.mesh_select_mode = (False, True, False)
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.mesh.select_all(action='DESELECT')
    big = max((a for a in win().screen.areas if a.type == 'PROPERTIES'), key=lambda a: a.height)
    big.type = 'IMAGE_EDITOR'
    big.ui_type = 'UV'
    C["uv_area"] = big


@step
def s_view():
    area, region = uv_region()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.image.view_all(fit_view=True)
        bpy.ops.wm.tool_set_by_id(name='builtin.select_box')
        # a UV click on empty space first: Blender then keeps a UV selection of its own (drawn instead of the mesh's)
        bpy.ops.uv.select(location=(-2.0, -2.0), deselect_all=True)
        bpy.ops.uv.select_box(xmin=0, ymin=0, xmax=4, ymax=4, mode='SET')


def drag(name, a, b, shift=False, ctrl=False):
    def start():
        C[name] = to_px(*a) + to_px(*b)
        x0, y0, _x1, _y1 = C[name]
        ev('MOUSEMOVE', 'NOTHING', x=x0, y=y0)
        if ctrl:
            ev('LEFT_CTRL', 'PRESS', ctrl=True)
        if shift:
            ev('LEFT_SHIFT', 'PRESS', ctrl=ctrl, shift=True)
        ev('LEFTMOUSE', 'PRESS', x=x0, y=y0, ctrl=ctrl, shift=shift)

    def move():
        x0, y0, x1, y1 = C[name]
        for k in range(1, 6):
            ev('MOUSEMOVE', 'NOTHING', x=x0 + (x1 - x0) * k // 5, y=y0 + (y1 - y0) * k // 5, ctrl=ctrl, shift=shift)

    def release():
        _x0, _y0, x1, y1 = C[name]
        ev('LEFTMOUSE', 'RELEASE', x=x1, y=y1, ctrl=ctrl, shift=shift)
        if shift:
            ev('LEFT_SHIFT', 'RELEASE', ctrl=ctrl)
        if ctrl:
            ev('LEFT_CTRL', 'RELEASE')
    for f in (start, move, release):
        f.__name__ = f"s_{name}_{f.__name__}"
        step(f)


def face_edges(i, sides):
    """Mesh edges of face ``i`` by the sides of its UV square ('B'ottom, 'R'ight, 'T'op, 'L'eft)."""
    b = bm()
    b.faces.ensure_lookup_table()
    f = b.faces[i]
    return {f.loops[k].edge.index for k, s in enumerate("BRTL") if s in sides}


# a box over the upper right part of face 0's square: crosses its top and right sides, holds no whole edge
u0, v0 = corner(0)
drag("box", (u0 + SIZE * 0.6, v0 + SIZE * 0.6), (u0 + SIZE * 1.3, v0 + SIZE * 1.3))


@step
def s_check_box():
    want = face_edges(0, "RT")
    C["want"] = want
    check(f"the marquee picked the two edges it touches ({sorted(sel_edges())}, want {sorted(want)})",
          sel_edges() == want)
    b = bm()
    uv = b.loops.layers.uv.active
    flags = [(e.index, [l.uv_select_edge for l in e.link_loops]) for e in b.edges if e.index in want]
    check(f"their UV sides on the other shells show selected too (sync valid "
          f"{getattr(b, 'uv_select_sync_valid', None)}, {flags})", uv_sides_selected(want))


@step
def s_shot():
    path = os.environ.get("ALLSET_GUI_SHOTS", "")
    if path:
        screenshot(os.path.join(path, "gui_issue683_uv_edges.png"))


# Shift: the same box toggles them off again
drag("toggle", (u0 + SIZE * 0.6, v0 + SIZE * 0.6), (u0 + SIZE * 1.3, v0 + SIZE * 1.3), shift=True)


@step
def s_check_toggle():
    check(f"Shift toggled them off ({sorted(sel_edges())})", not sel_edges())


# a box across the lower left corner of face 0: bottom and left sides
drag("corner", (u0 - 0.03, v0 - 0.03), (u0 + SIZE * 0.3, v0 + SIZE * 0.3))


@step
def s_check_corner():
    want = face_edges(0, "BL")
    check(f"a box on a corner picked both edges there ({sorted(sel_edges())}, want {sorted(want)})",
          sel_edges() == want)


# Ctrl removes the left one only
drag("remove", (u0 - 0.03, v0 + SIZE * 0.4), (u0 + SIZE * 0.1, v0 + SIZE * 0.6), ctrl=True)


@step
def s_check_remove():
    want = face_edges(0, "B")
    check(f"Ctrl removed the edge it touched ({sorted(sel_edges())}, want {sorted(want)})", sel_edges() == want)


run()
