"""#655 more In-View rows that change the mesh, in a real UI: a click on Smooth's Keep Hard Edge keeps the hard edges
in place; a drag on Add Divisions' Subd Method row switches it to Linear and Divisions U cuts the face into more
columns; a click on Bevel's Subdivide Ngons makes each corner of three bevelled edges one polygon. Every edit is one
undo step (Ctrl+Z)."""

import os
import sys
from importlib import import_module

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, load_maya_layout, run, scale, setup, step, view3d, win  # noqa: E402

class _Names(dict):
    """Objects are kept by name: Ctrl+Z reloads the scene's data, so an object read before an undo is gone after it."""
    def __setitem__(self, key, value):
        if isinstance(value, bpy.types.Object):
            value = ("ob", value.name)
        super().__setitem__(key, value)

    def __getitem__(self, key):
        value = super().__getitem__(key)
        if isinstance(value, tuple) and len(value) == 2 and value[0] == "ob":
            return bpy.data.objects[value[1]]
        return value


C = _Names()


def mod(name):
    return import_module(MODULE + name)


def iv():
    return mod(".ui.in_view")


def pins():
    return mod(".ui.in_view_pins")


def extrude():
    return mod(".operators.extrude")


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
    _area, region = view3d()
    rec, lay = layout()
    if lay is None:
        return None
    row = next((r for r in lay["rows"] if r[0] == field), None)
    if row is None:
        return None
    _f, x0, y0, x1, y1 = row
    if where == "name":
        x = x0 + 8 * scale()
    else:
        fx0, fx1 = iv().value_rect(row, scale(), iv().value_width(rec))
        x = (fx0 + fx1) / 2
    return region.x + round(x), region.y + round((y0 + y1) / 2)


def pin(*fields):
    """Show ``fields`` as rows of the current node (the configure menu's check list)."""
    rec = node()
    with ctx():
        for f in fields:
            if f not in iv().rows(rec):
                bpy.ops.allset.inview_pin(field=f)
    redraw()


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


def click(field, where="value"):
    def press():
        redraw()
        x, y = point(field, where)
        ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
        ev('LEFTMOUSE', 'PRESS', x=x, y=y)
        ev('LEFTMOUSE', 'RELEASE', x=x, y=y)
    step(press)


def undo():
    def press():
        _area, region = view3d()
        ev('MOUSEMOVE', 'NOTHING', x=region.x + 40, y=region.y + 40)
        ev('Z', 'PRESS', ctrl=True)
        ev('Z', 'RELEASE', ctrl=True)
    step(press)


def fresh_cube(mode='FACE', cuts=1, hard=None):
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    extrude().clear()
    me = bpy.data.meshes.new("pCubeShape1")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    if cuts:
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True)
    for e in bm.edges:
        e.smooth = hard is None or not hard(e)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("pCube1", me)
    bpy.context.scene.collection.objects.link(ob)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    with ctx():
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_mode(type=mode)
        bpy.ops.mesh.select_all(action='DESELECT')
    return ob


def pick_faces(ob, test):
    bm = bmesh.from_edit_mesh(ob.data)
    for f in bm.faces:
        f.select_set(bool(test(f)))
    bm.select_flush_mode()
    bmesh.update_edit_mesh(ob.data)


def side_hard(ob):
    """Hard / soft of the extrusion's four vertical side edges (both ends above the old top)."""
    bm = bmesh.from_edit_mesh(ob.data)
    sides = [e for e in bm.edges if min(v.co.z for v in e.verts) > 0.99
             and abs(e.verts[0].co.z - e.verts[1].co.z) > 1e-4]
    return [not e.smooth for e in sides]


def caps_mean(ob):
    bm = bmesh.from_edit_mesh(ob.data)
    pts = [v.co.copy() for f in bm.faces if f.select for v in f.verts]
    return sum(pts, pts[0] * 0) / len(pts)


def counts(ob):
    bm = bmesh.from_edit_mesh(ob.data)
    return len(bm.verts), len(bm.faces)


def on_top(ob):
    return sum(1 for v in bmesh.from_edit_mesh(ob.data).verts if v.co.z > 0.9999)


@step
def s_setup():
    setup()
    load_maya_layout()
    bpy.ops.allset.keymap_activate()
    pins().forget_all()
    C["ob"] = fresh_cube('FACE', 0, hard=lambda e: all(v.co.z > 0.99 for v in e.verts))
    with ctx():
        bpy.ops.view3d.view_all()
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.allset.smooth('INVOKE_DEFAULT', True)
    redraw()


@step
def s_smooth():
    pin("keep_hard_edge")
    C["top"] = on_top(C["ob"])


click("keep_hard_edge")


@step
def s_keep_hard():
    r = node()
    top = on_top(C["ob"])
    check(f"Keep Hard Edge on keeps the hard top edges in place ({r.params['keep_hard_edge']}, "
          f"vertices on top {C['top']} -> {top})", r.params["keep_hard_edge"] is True and C["top"] == 1 and top == 9)


undo()


@step
def s_keep_hard_undone():
    r = node()
    top = on_top(C["ob"])
    check(f"Ctrl+Z takes it back ({r and r.params['keep_hard_edge']}, {top})",
          r is not None and r.params["keep_hard_edge"] is False and top == C["top"])
    ob = fresh_cube('FACE', 0)
    pick_faces(ob, lambda f: f.normal.z > 0.9)
    C["ob"] = ob
    with ctx():
        bpy.ops.allset.subdivide('INVOKE_DEFAULT', True)
    redraw()


@step
def s_subd():
    pin("subd_method", "divisions_u")
    C["counts"] = counts(C["ob"])


drag("subd_method", 100, "value")


@step
def s_subd_linear():
    r = node()
    check(f"a drag on Subd Method switches it to Linear: the face is one piece (1 x 1) ({r.params['subd_method']}, "
          f"{counts(C['ob'])})", r.params["subd_method"] == 1 and counts(C["ob"]) == (8, 6))


drag("divisions_u", 20)


@step
def s_subd_u():
    r = node()
    check(f"a drag on Divisions U cuts the face into columns ({r.params['divisions_u']}, {counts(C['ob'])})",
          r.params["divisions_u"] == 3 and counts(C["ob"]) == (12, 8))


undo()
undo()


@step
def s_subd_undone():
    r = node()
    check(f"two Ctrl+Z take both edits back ({r and r.params['subd_method']}, {counts(C['ob'])})",
          r is not None and r.params["subd_method"] == 0 and counts(C["ob"]) == C["counts"])
    ob = fresh_cube('EDGE', 0)
    C["ob"] = ob
    with ctx():
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.allset.bevel('INVOKE_DEFAULT', True, segments=2, fraction=0.3)
    redraw()


@step
def s_bevel():
    pin("subdivide_ngons")
    C["counts"] = counts(C["ob"])


click("subdivide_ngons")


@step
def s_bevel_ngons():
    r = node()
    n = counts(C["ob"])
    check(f"Subdivide Ngons off: every corner one polygon ({C['counts']} -> {n})",
          r.params["subdivide_ngons"] is False and n == (C["counts"][0] - 8, C["counts"][1] - 16))


undo()


@step
def s_bevel_undone():
    r = node()
    check(f"Ctrl+Z turns it back on ({r and r.params['subdivide_ngons']}, {counts(C['ob'])})",
          r is not None and r.params["subdivide_ngons"] is True and counts(C["ob"]) == C["counts"])
    pins().forget_all()


run()
