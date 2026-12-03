"""Bevel's In-View box in a real UI: on a flat turn of two edges, Ctrl+B's box shows Fraction, Segments, Depth,
Mitering, Miter Along and Chamfer; a 200 px drag on Mitering picks Patch (one choice per 100 px) and the corner
becomes a square (two more vertices); a drag on the greyed Miter Along changes nothing."""

import os
import sys
from importlib import import_module

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, load_maya_layout, run, scale, setup, step, view3d, win  # noqa: E402

C = {}


def mod(name):
    return import_module(MODULE + name)


def iv():
    return mod(".ui.in_view")


def ctx():
    area, region = view3d()
    return bpy.context.temp_override(window=win(), area=area, region=region, space_data=area.spaces.active)


def redraw():
    for a in win().screen.areas:
        a.tag_redraw()


def node():
    with ctx():
        return iv().record(bpy.context)[1]


def layout():
    with ctx():
        return iv().current_layout(bpy.context)


def point(field, where="name"):
    """Window point on row ``field``: its name, or the middle of its value field."""
    _area, region = view3d()
    rec, lay = layout()
    if lay is None:
        return None
    row = next(r for r in lay["rows"] if r[0] == field)
    _f, x0, y0, x1, y1 = row
    if where == "name":
        x = x0 + 8 * scale()
    else:
        fx0, fx1 = iv().value_rect(row, scale(), iv().value_width(rec))
        x = (fx0 + fx1) / 2
    return region.x + round(x), region.y + round((y0 + y1) / 2)


def drag(field, dx, where="name"):
    def press():
        redraw()
        C["at"] = point(field, where)
        x, y = C["at"]
        ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
        ev('LEFTMOUSE', 'PRESS', x=x, y=y)

    def move():
        x, y = C["at"]
        for i in range(1, 9):
            ev('MOUSEMOVE', 'NOTHING', x=x + round(dx * scale()) * i // 8, y=y)

    def release():
        x, y = C["at"]
        ev('LEFTMOUSE', 'RELEASE', x=x + round(dx * scale()), y=y)
    for fn in (press, move, release):
        step(fn)


def click(field, where):
    def press():
        redraw()
        x, y = point(field, where)
        ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
        ev('LEFTMOUSE', 'PRESS', x=x, y=y)
        ev('LEFTMOUSE', 'RELEASE', x=x, y=y)
    step(press)


def turn_grid():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    mod(".operators.extrude").clear()
    me = bpy.data.meshes.new("pPlaneShape1")
    bm = bmesh.new()
    vs = {(x, y): bm.verts.new((x, y, 0.0)) for x in range(-2, 3) for y in range(-2, 3)}
    for x in range(-2, 2):
        for y in range(-2, 2):
            bm.faces.new([vs[x, y], vs[x + 1, y], vs[x + 1, y + 1], vs[x, y + 1]])
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("pPlane1", me)
    bpy.context.scene.collection.objects.link(ob)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    with ctx():
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_mode(type='EDGE')
        bpy.ops.mesh.select_all(action='DESELECT')
    bm = bmesh.from_edit_mesh(me)
    for e in bm.edges:
        ends = {(round(v.co.x), round(v.co.y)) for v in e.verts}
        e.select_set(ends in ({(-1, 0), (0, 0)}, {(0, 0), (0, 1)}))
    bm.select_flush_mode()
    bmesh.update_edit_mesh(me)
    return ob


def count():
    return len(bmesh.from_edit_mesh(bpy.context.active_object.data).verts)


@step
def s_setup():
    setup()
    load_maya_layout()
    bpy.ops.allset.keymap_activate()
    turn_grid()
    with ctx():
        bpy.ops.view3d.view_all()
        C["res"] = bpy.ops.allset.bevel('INVOKE_DEFAULT', True)
    redraw()


@step
def s_rows():
    rec, lay = layout()
    rows = lay and [r[0] for r in lay["rows"]]
    check(f"Bevel's box shows its six rows ({C['res']}, {rec and rec.name}, {rows})",
          rows == ["fraction", "segments", "depth", "mitering", "miter_along", "chamfer"])
    with ctx():
        check("Miter Along is greyed, Mitering is not",
              iv().greyed(rec, "miter_along") and not iv().greyed(rec, "mitering"))
    C["count"] = count()


drag("mitering", 200, "value")


@step
def s_patch():
    r = node()
    n = count()
    check(f"a 200 px drag on Mitering picks Patch and the corner gets two more vertices "
          f"({r and r.params['mitering']}, {C['count']} -> {n})",
          r is not None and r.params["mitering"] == 2 and n == C["count"] + 2)
    C["params"] = dict(r.params)


drag("miter_along", 200, "value")


@step
def s_miter_along():
    r = node()
    check(f"a drag on the greyed Miter Along changes nothing ({r and r.params['miter_along']})",
          r is not None and r.params == C["params"])


run()
