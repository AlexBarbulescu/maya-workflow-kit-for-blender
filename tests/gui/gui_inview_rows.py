"""In-View Editor rows in a real UI: after Extrude, dragging the Thickness row 10 px adds 1.0 (0.1 per px) and
dragging Divisions 30 px adds 3; a click on Keep Faces Together's name selects the row without toggling it,
a drag on it changes nothing, a click on its value toggles it. Add Divisions on an edge shows polySubdEdge1 with
Divisions, which a drag far left stops at 0. Transform Component shows its manipulator but no box. Circularize
shows its nine rows with Supporting Edges greyed out: a drag on it changes nothing. Merge to Center shows no box
until T. Smooth in object mode shows polySmoothFace1 at once. With T, a new cube's Width drags 0.1 per px and stops at the
slider end 100."""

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


def fresh_cube(mode='FACE', cuts=1):
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    mod(".operators.extrude").clear()
    me = bpy.data.meshes.new("pCubeShape1")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    if cuts:
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True)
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


def select_top(ob, n=1):
    bm = bmesh.from_edit_mesh(ob.data)
    faces = sorted((f for f in bm.faces if f.normal.z > 0.9), key=lambda f: tuple(f.calc_center_median()))
    for f in faces[:n] if n else faces:
        f.select_set(True)
    bm.select_flush_mode()
    bmesh.update_edit_mesh(ob.data)


@step
def s_setup():
    setup()
    load_maya_layout()
    bpy.ops.allset.keymap_activate()
    ob = fresh_cube()
    select_top(ob, 1)
    with ctx():
        bpy.ops.view3d.view_all()
        C["res"] = bpy.ops.allset.extrude('INVOKE_DEFAULT', True)
    redraw()


@step
def s_extruded():
    rec, lay = layout()
    check(f"Extrude shows its box ({C['res']}, {rec and rec.name}, {lay and [r[0] for r in lay['rows']]})",
          lay is not None and [r[0] for r in lay["rows"]] == list(mod(".operators.extrude").FIELDS))


drag("thickness", 10)


@step
def s_thickness():
    r = node()
    t = r and r.params["thickness"]
    check(f"a 10 px drag on Thickness adds 1.0, 0.1 per px ({t})", t is not None and abs(t - 1.0) < 0.15)


drag("divisions", 30)


@step
def s_divisions():
    r = node()
    d = r and r.params["divisions"]
    check(f"a 30 px drag on Divisions adds 3, one per 10 px ({d})", d == 4)
    C["kft"] = r.params["keep_faces_together"]


click("keep_faces_together", "name")


@step
def s_kft_name():
    r = node()
    hot = iv()._state["hot"]
    check(f"a click on Keep Faces Together's name selects the row and leaves it ({iv().rows(r)[hot]}, "
          f"{r.params['keep_faces_together']})",
          iv().rows(r)[hot] == "keep_faces_together" and r.params["keep_faces_together"] == C["kft"])


drag("keep_faces_together", 60, "value")


@step
def s_kft_drag():
    r = node()
    check(f"a drag on an On / Off row changes nothing ({r.params['keep_faces_together']})",
          r.params["keep_faces_together"] == C["kft"])


click("keep_faces_together", "value")


@step
def s_kft_value():
    r = node()
    check(f"a click on its value toggles it ({r.params['keep_faces_together']})",
          r.params["keep_faces_together"] == (not C["kft"]))
    ob = fresh_cube('EDGE', 0)
    bm = bmesh.from_edit_mesh(ob.data)
    bm.edges.ensure_lookup_table()
    bm.edges[0].select_set(True)
    bmesh.update_edit_mesh(ob.data)
    with ctx():
        C["res"] = bpy.ops.allset.subdivide('INVOKE_DEFAULT', True)
    redraw()


@step
def s_subd_edge():
    rec, lay = layout()
    check(f"Add Divisions on an edge shows polySubdEdge1 with Divisions ({C['res']}, {rec and rec.name}, "
          f"{lay and [r[0] for r in lay['rows']]})",
          rec is not None and rec.name == "polySubdEdge1" and lay is not None
          and [r[0] for r in lay["rows"]] == ["divisions"])


drag("divisions", -600)


@step
def s_subd_zero():
    r = node()
    check(f"a drag far left stops Divisions at 0, like Maya ({r and r.params['divisions']})",
          r is not None and r.params["divisions"] == 0)
    ob = fresh_cube('FACE', 1)
    select_top(ob, 1)
    with ctx():
        C["res"] = bpy.ops.allset.transform_component('INVOKE_DEFAULT', True)
    redraw()


@step
def s_transform():
    rec, lay = layout()
    with ctx():
        shown = iv().manip_visible(bpy.context)
    check(f"Transform Component shows its manipulator and no box ({C['res']}, {rec and rec.name}, shown {shown}, "
          f"box {lay is not None})", shown and lay is None)
    ob = fresh_cube('FACE', 2)
    select_top(ob, 0)
    with ctx():
        C["res"] = bpy.ops.allset.circularize('INVOKE_DEFAULT', True)
    redraw()


@step
def s_circularize():
    rec, lay = layout()
    rows = lay and [r[0] for r in lay["rows"]]
    check(f"Circularize shows polyCircularize1 with its nine rows ({C['res']}, {rec and rec.name}, {rows})",
          rec is not None and rec.name == "polyCircularize1" and rows == list(mod(".operators.poly_nodes").CIRC_VIEW))
    C["params"] = dict(rec.params) if rec is not None else {}


drag("supporting_edges", 200, "value")


@step
def s_grey():
    r = node()
    check(f"a drag on the greyed Supporting Edges row changes nothing ({r and r.params['supporting_edges']})",
          r is not None and r.params == C["params"])
    ob = fresh_cube('VERT', 0)
    bm = bmesh.from_edit_mesh(ob.data)
    bm.verts.ensure_lookup_table()
    for v in bm.verts[:3]:
        v.select_set(True)
    bmesh.update_edit_mesh(ob.data)
    with ctx():
        C["res"] = bpy.ops.allset.merge_to_center('INVOKE_DEFAULT', True)
    redraw()


@step
def s_merge_center():
    rec, lay = layout()
    check(f"Merge to Center shows no box until T ({C['res']}, box {lay is not None})", lay is None)
    x, y = C["at"]
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
    ev('T', 'PRESS', x=x, y=y)
    ev('T', 'RELEASE', x=x, y=y)


@step
def s_merge_center_t():
    rec, lay = layout()
    check(f"T shows polyMergeVert's Distance Threshold ({rec and rec.name}, {lay and [r[0] for r in lay['rows']]})",
          rec is not None and rec.name.startswith("polyMergeVert") and lay is not None
          and [r[0] for r in lay["rows"]] == ["distance"])
    with ctx():
        bpy.ops.object.mode_set(mode='OBJECT')
        C["res"] = bpy.ops.allset.smooth('INVOKE_DEFAULT', True)
    redraw()


@step
def s_smooth():
    rec, lay = layout()
    check(f"Smooth in object mode shows polySmoothFace1 at once ({C['res']}, {rec and rec.name}, "
          f"{lay and [r[0] for r in lay['rows']]}, {bpy.context.mode})",
          rec is not None and rec.name.startswith("polySmoothFace") and lay is not None
          and [r[0] for r in lay["rows"]] == ["divisions"] and bpy.context.mode == 'OBJECT')
    with ctx():
        C["res"] = bpy.ops.allset.remesh('INVOKE_DEFAULT', True)
    redraw()


@step
def s_remesh():
    rec, lay = layout()
    check(f"Remesh in object mode shows polyRemesh1 at once ({C['res']}, {rec and rec.name}, "
          f"{lay and [r[0] for r in lay['rows']]}, {bpy.context.mode})",
          rec is not None and rec.name.startswith("polyRemesh") and lay is not None
          and [r[0] for r in lay["rows"]] == ["max_edge_length", "collapse_threshold", "smooth_strength"]
          and bpy.context.mode == 'OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    mod(".operators.extrude").clear()
    with ctx():
        C["res"] = bpy.ops.allset.create('EXEC_DEFAULT', kind='CUBE')
    redraw()


@step
def s_cube_t():
    area, region = view3d()
    x, y = region.x + region.width // 2, region.y + region.height // 2
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
    ev('T', 'PRESS', x=x, y=y)
    ev('T', 'RELEASE', x=x, y=y)


@step
def s_cube():
    rec, lay = layout()
    check(f"T on a new cube shows polyCube1's rows ({C['res']}, {rec and rec.name}, {lay and [r[0] for r in lay['rows']]})",
          lay is not None and [r[0] for r in lay["rows"]][:1] == ["width"])


drag("width", 600)


@step
def s_width_61():
    r = node()
    w = r and r.params["width"]
    check(f"a 600 px drag on Width adds 60 ({w})", w is not None and abs(w - 61.0) < 1.5)


drag("width", 600)


@step
def s_width_100():
    r = node()
    w = r and r.params["width"]
    check(f"the next 600 px stop at the slider end ({w})", w is not None and abs(w - 100.0) < 1e-6)


run()
