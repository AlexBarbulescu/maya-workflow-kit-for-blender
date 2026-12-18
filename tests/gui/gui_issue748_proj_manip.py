"""#748: after UV > Planar / Cylindrical / Spherical the projection manipulator shows (like Maya, no T needed) with
its shape handles; dragging them changes the projection node's values and the UVs; the red cross switches to the
move / turn handles. Screenshots: gui_issue748_planar_manip.png, _planar_move.png, _cyl_manip.png, _sph_manip.png."""

import math
import os
import sys
from importlib import import_module

import bmesh
import bpy
from mathutils import Euler, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, run, screenshot, setup, step, view3d, win  # noqa: E402

GUI_TIMEOUT = 180
SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
C = {}


def shot(name):
    if SHOTS:
        screenshot(os.path.join(SHOTS, name))


def mod(name):
    return import_module(MODULE + name)


def redraw():
    for a in win().screen.areas:
        a.tag_redraw()


def v3d_ctx():
    area, region = view3d()
    return bpy.context.temp_override(window=win(), area=area, region=region, space_data=area.spaces.active)


def rec():
    return mod(".operators.extrude").active(bpy.context)[1]


def params():
    r = rec()
    return dict(r.params) if r is not None else {}


def entries():
    pm = mod(".ui.projection_manipulator")
    with v3d_ctx():
        ob, r = pm.proj_target(bpy.context)
        return pm.layout(bpy.context, ob, r) if r is not None else []


def handle(name):
    """Window point of handle ``name`` and its region-space point."""
    _area, region = view3d()
    for e in entries():
        if e["name"] == name:
            x, y = e["pts"][0] if e["kind"] != 'LINE' else e["pts"][len(e["pts"]) // 8]
            return region.x + round(x), region.y + round(y)
    return None


def away():
    ev('MOUSEMOVE', 'NOTHING', x=C["x"] - 400, y=C["y"] + 250)


def drag_steps(name, vec, done):
    """Hover, press, 8 moves by ``vec`` (window px, or a function of the press point), release, then ``done()``."""
    hold = {}

    @step
    def s_hover():
        p = handle(name)
        hold["p"] = p
        if p is None:
            return
        v = vec(p) if callable(vec) else vec
        hold["v"] = v
        hold["before"] = params()
        ev('MOUSEMOVE', 'NOTHING', x=p[0], y=p[1])

    @step
    def s_press():
        if hold.get("p"):
            ev('LEFTMOUSE', 'PRESS', x=hold["p"][0], y=hold["p"][1])

    @step
    def s_moves():
        if hold.get("p"):
            (x, y), (dx, dy) = hold["p"], hold["v"]
            for i in range(1, 9):
                ev('MOUSEMOVE', 'NOTHING', x=x + round(dx * i / 8), y=y + round(dy * i / 8))

    @step
    def s_release():
        if hold.get("p"):
            (x, y), (dx, dy) = hold["p"], hold["v"]
            ev('LEFTMOUSE', 'RELEASE', x=x + round(dx), y=y + round(dy))

    @step
    def s_done():
        if hold.get("p") is None:
            check(f"{name}: handle shown", False)
            return
        done(hold["before"], params())
        away()
        redraw()


def outward(p):
    """40 px from the manipulator centre's screen point through ``p``."""
    c = C["c2"]
    d = Vector((p[0] - c[0], p[1] - c[1]))
    d = d.normalized() if d.length > 1e-6 else Vector((1, 0))
    return (d.x * 40, d.y * 40)


def centre_window():
    pm = mod(".ui.projection_manipulator")
    from bpy_extras import view3d_utils
    area, region = view3d()
    r = rec()
    unit = mod(".operators.units").maya_unit(bpy.context.scene)
    c, _axes = pm.frame(r.params, unit)
    q = view3d_utils.location_3d_to_region_2d(region, area.spaces.active.region_3d, c)
    return region.x + q.x, region.y + q.y


def changed(before, after, eps=1e-4):
    return sorted(k for k in after if abs(after[k] - before.get(k, after[k])) > eps)


def project(item):
    ob = bpy.context.view_layer.objects.active
    with v3d_ctx():
        res = bpy.ops.allset.menu_item(item=item)
    bm = bmesh.from_edit_mesh(ob.data)
    check(f"{item} runs in edit mode, faces stay selected ({res})",
          res == {'FINISHED'} and all(f.select for f in bm.faces))
    redraw()


@step
def s_setup():
    C["x"], C["y"] = setup()
    area, _region = view3d()
    rv3d = area.spaces.active.region_3d
    rv3d.view_perspective = 'PERSP'
    rv3d.view_rotation = Euler((math.radians(65), 0, math.radians(35))).to_quaternion()
    rv3d.view_location = (0, 0, 0)
    rv3d.view_distance = 9.0
    cube = bpy.data.objects["Cube"]
    bpy.context.view_layer.objects.active = cube
    cube.select_set(True)
    with v3d_ctx():
        bpy.ops.object.mode_set('EXEC_DEFAULT', True, mode='EDIT')
    bpy.context.scene.tool_settings.mesh_select_mode = (False, False, True)
    bm = bmesh.from_edit_mesh(cube.data)
    for f in bm.faces:
        f.select_set(True)
    bm.select_flush_mode()
    bmesh.update_edit_mesh(cube.data)
    away()
    redraw()


@step
def s_planar():
    project("UV/Planar")


@step
def s_planar_shown():
    names = [e["name"] for e in entries() if e["role"]]
    check(f"Planar: the manipulator shows its shape handles right away ({names})",
          {"T", "C++", "C-+", "C+-", "W+", "W-", "H+", "H-", "M"} <= set(names))
    C["c2"] = centre_window()
    shot("gui_issue748_planar_manip.png")


drag_steps("C++", outward, lambda b, a: check(
    f"Planar corner out: width and height grow together ({changed(b, a)}: "
    f"{b.get('projection_width')} -> {a.get('projection_width')}, {a.get('projection_height')})",
    changed(b, a) == ["projection_height", "projection_width"] and a["projection_width"] > b["projection_width"] * 1.05
    and abs(a["projection_width"] / a["projection_height"] - b["projection_width"] / b["projection_height"]) < 1e-3))


@step
def s_undo():
    C["before_undo"] = params()
    ev('Z', 'PRESS', ctrl=True)
    ev('Z', 'RELEASE', ctrl=True)


@step
def s_undone():
    p = params()
    check(f"one Ctrl+Z takes the corner drag back ({p.get('projection_width')})",
          p and p["projection_width"] < C["before_undo"]["projection_width"] - 1e-3)
    C["c2"] = centre_window()
    redraw()


drag_steps("W+", outward, lambda b, a: check(
    f"Planar red side handle: only Projection Width ({changed(b, a)})",
    changed(b, a) == ["projection_width"] and a["projection_width"] > b["projection_width"]))
drag_steps("M", (30, -20), lambda b, a: check(
    f"Planar centre handle: moves the centre in the projection plane ({changed(b, a)})",
    changed(b, a) and set(changed(b, a)) <= {"projection_center_x", "projection_center_y", "projection_center_z"}))


@step
def s_toggle_hover():
    p = handle("T")
    C["t"] = p
    ev('MOUSEMOVE', 'NOTHING', x=p[0], y=p[1])


@step
def s_toggle_press():
    ev('LEFTMOUSE', 'PRESS', x=C["t"][0], y=C["t"][1])


@step
def s_toggle_release():
    C["before_toggle"] = params()
    ev('LEFTMOUSE', 'RELEASE', x=C["t"][0], y=C["t"][1])


@step
def s_toggled():
    names = [e["name"] for e in entries() if e["role"]]
    check(f"a click on the red cross: move / turn handles, no value changed ({names})",
          {"AX", "AY", "AZ", "MV", "VR"} <= set(names) and "C++" not in names
          and not changed(C["before_toggle"], params()))
    away()
    C["c2"] = centre_window()
    redraw()


@step
def s_toggled_shot():
    shot("gui_issue748_planar_move.png")


drag_steps("AY", outward, lambda b, a: check(
    f"move arrow Y: moves the centre ({changed(b, a)})",
    changed(b, a) and set(changed(b, a)) <= {"projection_center_x", "projection_center_y", "projection_center_z"}))
drag_steps("VR", lambda p: (0, 50), lambda b, a: check(
    f"view ring: turns the projection ({changed(b, a)})",
    changed(b, a) and set(changed(b, a)) <= {"rotate_x", "rotate_y", "rotate_z"}))


@step
def s_sphere():
    with v3d_ctx():
        bpy.ops.object.mode_set('EXEC_DEFAULT', True, mode='OBJECT')
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1.5, location=(0, 0, 0))
        bpy.data.objects["Cube"].hide_set(True)
        bpy.ops.object.mode_set('EXEC_DEFAULT', True, mode='EDIT')
    ob = bpy.context.view_layer.objects.active
    bm = bmesh.from_edit_mesh(ob.data)
    for f in bm.faces:
        f.select_set(True)
    bm.select_flush_mode()
    bmesh.update_edit_mesh(ob.data)
    redraw()


@step
def s_cyl():
    project("UV/Cylindrical")


@step
def s_cyl_shown():
    names = [e["name"] for e in entries() if e["role"]]
    check(f"Cylindrical: shape handles and the turn ring ({names})",
          {"T", "C++", "S+", "S-", "V+", "V-", "RY"} <= set(names))
    C["c2"] = centre_window()
    shot("gui_issue748_cyl_manip.png")


drag_steps("V+", lambda p: (0, 40), lambda b, a: check(
    f"Cylindrical green handle: only Projection Height ({changed(b, a)})",
    changed(b, a) == ["projection_height"] and a["projection_height"] > b["projection_height"]))
drag_steps("S+", lambda p: (-40, 0), lambda b, a: check(
    f"Cylindrical red handle: only Projection Horizontal Sweep ({changed(b, a)})",
    changed(b, a) == ["projection_horizontal_sweep"]))
drag_steps("RY", lambda p: (40, 0), lambda b, a: check(
    f"Cylindrical red ring: Rotate about the projection's own Y only ({changed(b, a)})",
    changed(b, a) == ["rotate_y"]))


@step
def s_sph():
    project("UV/Spherical")


@step
def s_sph_shown():
    names = [e["name"] for e in entries() if e["role"]]
    check(f"Spherical: shape handles and two turn rings ({names})",
          {"T", "C++", "S+", "V+", "RY", "RX"} <= set(names))
    C["c2"] = centre_window()
    shot("gui_issue748_sph_manip.png")


drag_steps("V+", lambda p: (0, 30), lambda b, a: check(
    f"Spherical green handle: only Projection Vertical Sweep ({changed(b, a)})",
    changed(b, a) == ["projection_vertical_sweep"]))
drag_steps("C++", outward, lambda b, a: check(
    f"Spherical corner: both sweeps by the same factor ({changed(b, a)})",
    changed(b, a) == ["projection_horizontal_sweep", "projection_vertical_sweep"] and abs(
        a["projection_horizontal_sweep"] / b["projection_horizontal_sweep"]
        - a["projection_vertical_sweep"] / b["projection_vertical_sweep"]) < 1e-3))


run()
