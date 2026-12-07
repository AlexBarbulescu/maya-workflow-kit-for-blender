"""#690 in the Maya Workflow Kit layout: Surfaces > Revolve (the menu item) on a profile curve, then the profile's
CVs are moved in the curve's Edit Mode with Blender's move: the revolved surface follows while the curve is still in
Edit Mode (construction history), and after leaving Edit Mode too; moving the curve object moves the surface."""

import os
import sys
from importlib import import_module

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, load_maya_layout, run, setup, step, view3d, win  # noqa: E402

C = {}


def smaya():
    return import_module(MODULE + ".operators.surfaces_maya")


def v3d():
    area, region = view3d()
    return bpy.context.temp_override(window=win(), area=area, region=region)


def surf_points():
    return [Vector(p.co[:3]) for p in C["surf"].data.splines[0].points]


def fresh_err():
    """Distance between the surface and a fresh Revolve of the curve as it is now."""
    sm = smaya()
    rec = sm.surface_history(C["surf"])
    s = sm._clamp_degrees(sm.BUILDERS["revolve"]([C["curve"]], rec["opts"]))
    exp = [Vector(p) for row in sm.sm.blender_grid(s)["rows"] for p in row]
    got = surf_points()
    return max((a - b).length for a, b in zip(exp, got)) if len(exp) == len(got) else float("inf")


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_scene():
    cmaya = import_module(MODULE + ".operators.curves_maya")
    pts = [(1.0, 0.0, 0.0), (2.0, 0.0, 1.0), (1.5, 0.0, 2.0), (1.0, 0.0, 3.0), (2.0, 0.0, 4.0)]
    mc = cmaya.MCurve(pts, [0.0, 0.0, 0.0, 1.0, 2.0, 2.0, 2.0], 3, None, False)
    data = bpy.data.curves.new("profile", 'CURVE')
    data.dimensions = '3D'
    cmaya.write_spline(data, mc)
    c = bpy.data.objects.new("profile", data)
    bpy.context.scene.collection.objects.link(c)
    for o in bpy.context.scene.objects:
        o.select_set(False)
    c.select_set(True)
    bpy.context.view_layer.objects.active = c
    area, region = view3d()
    ev('MOUSEMOVE', 'NOTHING', x=region.x + region.width // 2, y=region.y + region.height // 2)
    with v3d():
        bpy.ops.allset.menu_item(item="Surfaces/Revolve")
    C["curve"] = c
    C["surf"] = next(o for o in bpy.data.objects if o.name.startswith("revolvedSurface"))


@step
def s_edit():
    check("Revolve made a surface with history", smaya().surface_history(C["surf"]) is not None)
    C["before"] = surf_points()
    c = C["curve"]
    for o in bpy.context.scene.objects:
        o.select_set(False)
    c.select_set(True)
    bpy.context.view_layer.objects.active = c
    with v3d():
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.curve.select_all(action='DESELECT')
    c.data.splines[0].points[2].select = True
    with v3d():
        bpy.ops.transform.translate('EXEC_DEFAULT', True, value=(1.0, 0.0, 0.0))


@step
def s_edit_check():
    moved = max((a - b).length for a, b in zip(C["before"], surf_points()))
    check(f"#690: the surface follows a CV move while the curve is in Edit Mode (moved {moved:.3f})", moved > 0.3)
    check(f"#690: it matches a fresh Revolve of the edited curve ({fresh_err():.2e})", fresh_err() < 1e-4)
    check(f"the curve stays in Edit Mode ({C['curve'].mode})", C["curve"].mode == 'EDIT')
    with v3d():
        bpy.ops.object.mode_set(mode='OBJECT')


@step
def s_object():
    check(f"#690: still the edited shape after leaving Edit Mode ({fresh_err():.2e})", fresh_err() < 1e-4)
    C["before"] = surf_points()
    with v3d():
        bpy.ops.transform.translate('EXEC_DEFAULT', True, value=(0.0, 0.0, 2.0))


@step
def s_object_check():
    zs = [p.z for p in surf_points()]
    check(f"#690: moving the curve object moves the surface (lowest z {min(zs):.2f})", min(zs) > 1.5)
    check(f"#690: and it matches a fresh Revolve ({fresh_err():.2e})", fresh_err() < 1e-4)
    with v3d():
        bpy.ops.ed.undo()


@step
def s_undo():
    C["surf"] = next(o for o in bpy.data.objects if o.name.startswith("revolvedSurface"))   # undo reloads the data
    zs = [p.z for p in surf_points()]
    check(f"undo takes the curve move and the surface back (lowest z {min(zs):.2f})", min(zs) < 0.5)


run()
