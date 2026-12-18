"""#721 In-View Editor in a real UI: an edge of a cube -> Ctrl+B -> polyBevel1 with Fraction selected -> a middle drag in
an empty part of the view with Ctrl held changes Fraction at a tenth of the plain rate (0.01 per px), with Ctrl+Shift
at a hundredth (0.001 per px), with Shift ten times faster; the view doesn't move (like Maya's slider keys)."""

import os
import sys
from importlib import import_module

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import check, ev, px, run, setup, step, view3d, win  # noqa: E402

C = {}


def mod(name):
    return import_module(sys.modules["sim"].MODULE + name)


def cube():
    return bpy.data.objects["Cube"]


def v3d_ctx():
    area, region = view3d()
    return bpy.context.temp_override(window=win(), area=area, region=region, space_data=area.spaces.active)


def node():
    with v3d_ctx():
        return mod(".ui.in_view").target(bpy.context)[1]


def scale():
    return bpy.context.preferences.system.ui_scale


def mmb_drag(x, y, dx, **mods):
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y, **mods)
    ev('MIDDLEMOUSE', 'PRESS', x=x, y=y, **mods)
    for i in range(1, 9):
        ev('MOUSEMOVE', 'NOTHING', x=x + dx * i // 8, y=y, **mods)
    ev('MIDDLEMOUSE', 'RELEASE', x=x + dx, y=y, **mods)


def view_state():
    rv3d = view3d()[0].spaces.active.region_3d
    return (tuple(round(v, 5) for v in rv3d.view_location), round(rv3d.view_distance, 5),
            tuple(round(v, 5) for v in rv3d.view_rotation))


@step
def s_setup():
    C["x"], C["y"] = setup()
    bpy.context.view_layer.objects.active = cube()
    cube().select_set(True)
    with v3d_ctx():
        bpy.ops.object.mode_set('EXEC_DEFAULT', True, mode='EDIT')
    bpy.context.scene.tool_settings.mesh_select_mode = (False, True, False)
    bm = bmesh.from_edit_mesh(cube().data)
    for e in bm.edges:
        e.select_set(False)
    bm.edges.ensure_lookup_table()
    bm.edges[0].select_set(True)
    bm.select_flush_mode()
    bmesh.update_edit_mesh(cube().data)
    C["empty"] = (C["x"] - px(200), C["y"] - px(150))
    ev('MOUSEMOVE', 'NOTHING', x=C["empty"][0], y=C["empty"][1])


@step
def s_bevel():
    ev('B', 'PRESS', ctrl=True)
    ev('B', 'RELEASE', ctrl=True)


def fraction():
    r = node()
    return None if r is None else r.params.get("fraction")


@step
def s_shown():
    r = node()
    iv = mod(".ui.in_view")
    field = iv.rows(r)[iv._state["hot"]] if r is not None else None
    check(f"Ctrl+B: a bevel node with its In-View Editor, Fraction selected ({r and r.name}, {field})",
          r is not None and field == "fraction")
    C["f0"] = fraction()
    C["view"] = view_state()
    mmb_drag(*C["empty"], round(20 * scale()), ctrl=True)


@step
def s_ctrl():
    f = fraction()
    check(f"Ctrl+middle drag +20 px in an empty part of the view: Fraction {C['f0']} -> {f} (0.01 per px)",
          f is not None and abs(f - (C["f0"] + 0.2)) < 0.02)
    check("the view didn't move", view_state() == C["view"])
    C["f1"] = f
    mmb_drag(*C["empty"], -round(100 * scale()), ctrl=True, shift=True)


@step
def s_ctrl_shift():
    f = fraction()
    check(f"Ctrl+Shift+middle drag -100 px: Fraction {C['f1']} -> {f} (0.001 per px)",
          f is not None and abs(f - (C["f1"] - 0.1)) < 0.01)
    check("the view didn't move", view_state() == C["view"])
    C["f2"] = f
    mmb_drag(*C["empty"], -round(20 * scale()), shift=True)


@step
def s_shift():
    f = fraction()
    check(f"Shift+middle drag -20 px: Fraction {C['f2']} -> {f} (stops at 0)", f is not None and abs(f) < 1e-6)
    check("the view didn't move", view_state() == C["view"])


run()
