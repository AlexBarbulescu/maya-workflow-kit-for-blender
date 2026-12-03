"""#600 in a real UI: Mesh > Mirror on a half cube shows the polyMirror1 In-View Editor at once (object mode);
dragging its Offset row moves the mirror plane live, one Ctrl+Z takes the drag back, dragging the Border row one
step to the right (a choice row moves one entry per 100 px) turns the seam into bridge faces (the row shows
the choice's name), dragging the manipulator's Z rotate ring turns the mirror plane (Mirror Plane Rotate Z) and
dragging its centre square along the arrow moves Offset."""

import math
import os
import sys
from importlib import import_module

import bmesh
import bpy
from bpy_extras import view3d_utils
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, load_maya_layout, run, setup, step, view3d, win  # noqa: E402

C = {}


def mod(name):
    return import_module(MODULE + name)


def k():
    return mod(".operators.units").maya_unit()


def v3d_ctx():
    area, region = view3d()
    return bpy.context.temp_override(window=win(), area=area, region=region, space_data=area.spaces.active)


def redraw():
    for a in win().screen.areas:
        a.tag_redraw()


def ob():
    return bpy.data.objects["pCube1"]


def xs():
    return sorted({round(v.co.x / k(), 3) for v in ob().data.vertices})


def node():
    with v3d_ctx():
        return mod(".ui.in_view").record(bpy.context)[1]


def rows():
    _area, region = view3d()
    with v3d_ctx():
        _r, lay = mod(".ui.in_view").current_layout(bpy.context)
    if lay is None:
        return None
    return {f: (region.x + round((x0 + x1) / 2), region.y + round((y0 + y1) / 2)) for f, x0, y0, x1, y1 in lay["rows"]}


def drag_row(field, dx):
    def press():
        redraw()
        x, y = C["rows"][field]
        ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
        ev('LEFTMOUSE', 'PRESS', x=x, y=y)

    def move():
        x, y = C["rows"][field]
        for i in range(1, 9):
            ev('MOUSEMOVE', 'NOTHING', x=x + dx * i // 8, y=y)

    def release():
        x, y = C["rows"][field]
        ev('LEFTMOUSE', 'RELEASE', x=x + dx, y=y)
    for fn in (press, move, release):
        step(fn)


@step
def s_setup():
    setup()
    load_maya_layout()
    bpy.ops.allset.keymap_activate()
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0 * k(), calc_uvs=True)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().x < -1e-6], context='FACES')
    me = bpy.data.meshes.new("pCubeShape1")
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("pCube1", me)
    bpy.context.scene.collection.objects.link(o)
    for other in bpy.context.view_layer.objects:
        other.select_set(other is o)
    bpy.context.view_layer.objects.active = o
    with v3d_ctx():
        bpy.ops.view3d.view_selected()
        bpy.ops.ed.undo_push(message="#600 half cube")
    redraw()


@step
def s_mirror():
    with v3d_ctx():
        C["result"] = bpy.ops.allset.mirror('INVOKE_DEFAULT', True)      # one undo step, as from the menu
    redraw()


@step
def s_shown():
    n = node()
    C["rows"] = rows()
    check(f"Mirror leaves polyMirror1 and its In-View Editor shows at once ({C['result']}, {n and n.name}, "
          f"{C['rows'] and list(C['rows'])}, {bpy.context.mode})",
          n is not None and n.name == "polyMirror1" and C["rows"] is not None and "offset" in C["rows"]
          and "merge_mode" in C["rows"] and bpy.context.mode == 'OBJECT')
    with v3d_ctx():
        arrow = mod(".ui.in_view").arrow_visible(bpy.context)
    check(f"its manipulator shows too (an arrow that drags Offset: {arrow})", arrow)
    check(f"the mirrored cube is whole, merged at x = 0 ({len(ob().data.vertices)} points, {xs()})",
          len(ob().data.vertices) == 26 and xs() == [-0.5, 0.0, 0.5])


drag_row("offset", -5)        # 0.1 per px


@step
def s_offset_done():
    n = node()
    o = n.params["offset"] if n is not None else None
    want = [2 * o - 0.5, o, 0.5] if o is not None else []
    check(f"dragging Offset left moves the mirror plane live: the halves meet on it ({xs()}, offset "
          f"{o and round(o, 3)})", o is not None and o <= -0.05 and len(xs()) == 3
          and all(abs(a - b) < 2e-3 for a, b in zip(xs(), want)))
    ev('Z', 'PRESS', ctrl=True)
    ev('Z', 'RELEASE', ctrl=True)


@step
def s_undo_done():
    redraw()
    n = node()
    check(f"one Ctrl+Z takes the Offset drag back, the node stays ({xs()}, {n and n.name})",
          xs() == [-0.5, 0.0, 0.5] and n is not None and n.name == "polyMirror1")
    C["rows"] = rows() or C["rows"]


drag_row("merge_mode", 40)


@step
def s_border_short():
    n = node()
    check(f"a 40 px drag on a choice row stays on its entry ({n and n.params['merge_mode']})",
          n is not None and n.params["merge_mode"] == 1)


drag_row("merge_mode", 110)


@step
def s_border_done():
    n = node()
    text = mod(".ui.in_view").value_text(n, "merge_mode") if n is not None else None
    faces = len(ob().data.polygons)
    check(f"dragging Border one step: Bridge border edges, the seam is bridged ({text}, {faces} faces)",
          text == "Bridge border edges" and faces == 32)


def ring_point():
    """(window px on the Z rotate ring away from the arrow and the other rings, window px of the drag's end)."""
    area, region = view3d()
    rv3d = area.spaces.active.region_3d
    with v3d_ctx():
        ui = mod(".ui.extrude_manipulator")
        o, r = mod(".ui.in_view").record(bpy.context)
        centre, axes, _arrow = r.spec.rings(o, r)
        upx = ui.unit_px(bpy.context)
    c2 = view3d_utils.location_3d_to_region_2d(region, rv3d, centre)
    w = view3d_utils.region_2d_to_location_3d(region, rv3d, c2 + Vector((1.0, 0.0)), centre) - centre
    rad = ui.PLANE_RING_R * upx * w.length
    view = (rv3d.view_rotation @ Vector((0, 0, 1))).normalized()
    best = max((math.radians(a) for a in (45, 135, 225, 315)),
               key=lambda a: (axes.col[0] * math.cos(a) + axes.col[1] * math.sin(a)).dot(view))
    on = centre + (axes.col[0] * math.cos(best) + axes.col[1] * math.sin(best)) * rad
    ahead = centre + (axes.col[0] * math.cos(best + 0.3) + axes.col[1] * math.sin(best + 0.3)) * rad
    p = view3d_utils.location_3d_to_region_2d(region, rv3d, on)
    q = view3d_utils.location_3d_to_region_2d(region, rv3d, ahead)
    return (round(region.x + p.x), round(region.y + p.y)), (round(region.x + q.x), round(region.y + q.y))


@step
def s_ring_setup():
    C["pts0"] = sorted(tuple(round(c, 4) for c in v.co) for v in ob().data.vertices)
    C["ring"] = ring_point()
    (x, y), _e = C["ring"]
    ev('MOUSEMOVE', 'NOTHING', x=x - 3, y=y)
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
    redraw()


@step
def s_ring_press():
    (x, y), _e = C["ring"]
    ev('LEFTMOUSE', 'PRESS', x=x, y=y)


@step
def s_ring_move():
    (x, y), (x1, y1) = C["ring"]
    for i in range(1, 9):
        ev('MOUSEMOVE', 'NOTHING', x=x + (x1 - x) * i // 8, y=y + (y1 - y) * i // 8)


@step
def s_ring_release():
    _p, (x1, y1) = C["ring"]
    ev('LEFTMOUSE', 'RELEASE', x=x1, y=y1)


@step
def s_ring_done():
    n = node()
    rot = tuple(round(n.params.get(f, 0.0), 3) for f in ("plane_rotate_x", "plane_rotate_y", "plane_rotate_z"))         if n is not None else None
    pts = sorted(tuple(round(c, 4) for c in v.co) for v in ob().data.vertices)
    check(f"dragging the Z rotate ring turns the mirror plane about Z only, the mesh follows ({rot})",
          rot is not None and abs(rot[2]) > 2.0 and rot[0] == 0.0 and rot[1] == 0.0 and pts != C["pts0"])


def centre_drag():
    """(window px of the manipulator centre, window px 40 px further along the arrow on screen)."""
    area, region = view3d()
    rv3d = area.spaces.active.region_3d
    with v3d_ctx():
        o, r = mod(".ui.in_view").record(bpy.context)
        centre, _axes, arrow = r.spec.rings(o, r)
    c2 = view3d_utils.location_3d_to_region_2d(region, rv3d, centre)
    a2 = view3d_utils.location_3d_to_region_2d(region, rv3d, centre + arrow * 0.05 * k())
    d = (a2 - c2).normalized() * 40
    return (round(region.x + c2.x), round(region.y + c2.y)), (round(region.x + c2.x + d.x), round(region.y + c2.y + d.y))


@step
def s_centre_setup():
    n = node()
    C["off0"] = n.params["offset"]
    C["rot0"] = n.params["plane_rotate_z"]
    C["centre"] = centre_drag()
    (x, y), _e = C["centre"]
    ev('MOUSEMOVE', 'NOTHING', x=x - 3, y=y)
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
    redraw()


@step
def s_centre_press():
    (x, y), _e = C["centre"]
    ev('LEFTMOUSE', 'PRESS', x=x, y=y)


@step
def s_centre_move():
    (x, y), (x1, y1) = C["centre"]
    for i in range(1, 9):
        ev('MOUSEMOVE', 'NOTHING', x=x + (x1 - x) * i // 8, y=y + (y1 - y) * i // 8)


@step
def s_centre_release():
    _p, (x1, y1) = C["centre"]
    ev('LEFTMOUSE', 'RELEASE', x=x1, y=y1)


@step
def s_centre_done():
    n = node()
    off = n.params["offset"] if n is not None else None
    check(f"dragging the centre square along the arrow moves Offset, the turn stays ({C['off0']} -> {off})",
          off is not None and off > C["off0"] + 0.05 and n.params["plane_rotate_z"] == C["rot0"])


run()
