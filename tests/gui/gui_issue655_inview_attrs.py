"""#655 In-View rows that change the mesh, in a real UI: after Extrude, a drag on the Smoothing Angle row turns the
extrusion's side edges soft (and Ctrl+Z hard again in one step); a drag on Local Direction Y turns the faces' local
X axis (Local Translate X then moves them along world Y); a drag on Pivot Y moves where Rotate X turns them; on an
edge extrusion a drag on Translate Z lifts the new edge; a click on Duplicate's value takes the copied faces' source
faces out (Extract) and back. Every edit is one undo step."""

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


def unit():
    return mod(".operators.units").maya_unit(bpy.context.scene)


def caps_mean(ob):
    bm = bmesh.from_edit_mesh(ob.data)
    pts = [v.co.copy() for f in bm.faces if f.select for v in f.verts]
    return sum(pts, pts[0] * 0) / len(pts)


@step
def s_setup():
    setup()
    load_maya_layout()
    bpy.ops.allset.keymap_activate()
    pins().forget_all()
    C["ob"] = fresh_cube(cuts=0)
    pick_faces(C["ob"], lambda f: f.normal.z > 0.9)
    with ctx():
        bpy.ops.view3d.view_all()
        bpy.ops.allset.extrude('INVOKE_DEFAULT', True, local_translate_z=0.5)
    redraw()


@step
def s_pin():
    pin("smoothing_angle", "local_direction_y", "pivot_y", "local_translate_x", "rotate_x")
    lay = layout()[1]
    rows = [r[0] for r in lay["rows"]] if lay else None
    check(f"the extrusion's box shows the picked rows, not greyed ({rows})",
          rows is not None and "smoothing_angle" in rows
          and not any(iv().greyed(node(), f) for f in ("smoothing_angle", "local_direction_y", "pivot_y")))
    hard = side_hard(C["ob"])
    check(f"Smoothing Angle 30: the sides meeting at 90 degrees are hard ({hard})", len(hard) == 4 and all(hard))


drag("smoothing_angle", 60)


@step
def s_smoothing():
    r = node()
    a = r.params["smoothing_angle"]
    hard = side_hard(C["ob"])
    check(f"a drag on Smoothing Angle raises it past 90 and the sides turn soft ({a:.1f}, {hard})",
          a > 90.0 and not any(hard))


undo()


@step
def s_smoothing_undone():
    r = node()
    hard = side_hard(C["ob"])
    check(f"Ctrl+Z takes it back in one step ({r and r.params['smoothing_angle']}, {hard})",
          r is not None and abs(r.params["smoothing_angle"] - 30.0) < 1e-4 and all(hard))
    with ctx():
        extrude().set_params(bpy.context, local_translate_x=1.0)
    C["mean"] = caps_mean(C["ob"])


drag("local_direction_y", 10)


@step
def s_direction():
    r = node()
    m = caps_mean(C["ob"])
    d = m - C["mean"]
    check(f"Local Direction Y 1 turns the local X towards world Y: Local Translate X moves the faces diagonally "
          f"({r.params['local_direction_y']:.2f}, {tuple(round(c, 3) for c in d)})",
          abs(r.params["local_direction_y"] - 1.0) < 0.15 and d.y > 0.5 * unit() and d.x < -0.2 * unit())


undo()


@step
def s_direction_undone():
    r = node()
    check(f"Ctrl+Z takes Local Direction back ({r and r.params['local_direction_y']})",
          r is not None and r.params["local_direction_y"] == 0.0)
    with ctx():
        extrude().set_params(bpy.context, local_translate_x=0.0, rotate_x=90.0)
    C["mean"] = caps_mean(C["ob"])


drag("pivot_y", 10)


@step
def s_pivot():
    r = node()
    m = caps_mean(C["ob"])
    check(f"moving Pivot Y moves where Rotate X turns the faces ({r.params['pivot_y']:.2f}, "
          f"{tuple(round(c, 3) for c in m - C['mean'])})",
          r.params["pivot_y"] > 0.5 and (m - C["mean"]).length > 0.5 * unit())


undo()


@step
def s_pivot_undone():
    r = node()
    check(f"Ctrl+Z takes Pivot back ({r and r.params['pivot_y']})", r is not None and abs(r.params["pivot_y"]) < 1e-6)
    ob = fresh_cube('EDGE', 0)
    bm = bmesh.from_edit_mesh(ob.data)
    edge = next(e for e in bm.edges if all(v.co.z > 0.99 and v.co.y < -0.99 for v in e.verts))
    edge.select_set(True)
    bmesh.update_edit_mesh(ob.data)
    C["ob"] = ob
    with ctx():
        bpy.ops.allset.extrude('INVOKE_DEFAULT', True)
    redraw()


@step
def s_edge():
    r = node()
    check(f"Extrude on an edge shows polyExtrudeEdge ({r and r.name})", r is not None and r.spec.node == "polyExtrudeEdge")
    pin("translate_z")


drag("translate_z", 10)


@step
def s_edge_translate():
    r = node()
    bm = bmesh.from_edit_mesh(C["ob"].data)
    top = max(v.co.z for v in bm.verts)
    k = mod(".operators.units").maya_unit(bpy.context.scene)
    check(f"a drag on Translate Z lifts the new edge ({r.params['translate_z']:.2f}, top {top:.3f})",
          abs(r.params["translate_z"] - 1.0) < 0.15 and abs(top - (1.0 + r.params["translate_z"] * k)) < 1e-3)


undo()


@step
def s_edge_undone():
    bm = bmesh.from_edit_mesh(C["ob"].data)
    top = max(v.co.z for v in bm.verts)
    check(f"Ctrl+Z puts the edge back ({top:.3f})", abs(top - 1.0) < 1e-4)
    ob = fresh_cube('FACE', 1)
    pick_faces(ob, lambda f: f.normal.z > 0.9 and f.calc_center_median().x > 0)
    C["ob"] = ob
    C["faces"] = len(bmesh.from_edit_mesh(ob.data).faces)
    with ctx():
        bpy.ops.allset.duplicate_face('INVOKE_DEFAULT', True, separate=False)
    redraw()


@step
def s_dup():
    pin("duplicate")
    n = len(bmesh.from_edit_mesh(C["ob"].data).faces)
    check(f"Duplicate copies the faces ({C['faces']} -> {n})", n == C["faces"] + 2)


click("duplicate")


@step
def s_dup_off():
    r = node()
    n = len(bmesh.from_edit_mesh(C["ob"].data).faces)
    check(f"a click on Duplicate's value turns it off: the source faces leave ({r.params['duplicate']}, {n})",
          r.params["duplicate"] is False and n == C["faces"])


undo()


@step
def s_dup_undone():
    r = node()
    n = len(bmesh.from_edit_mesh(C["ob"].data).faces)
    check(f"Ctrl+Z turns it back on ({r and r.params['duplicate']}, {n})",
          r is not None and r.params["duplicate"] is True and n == C["faces"] + 2)
    pins().forget_all()


run()
