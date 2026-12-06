"""#659 in a real UI: the Snap Together Tool picks a point on the object to move and a point on the target with
clicks, draws an arrow and a dashed guide curve, and moves nothing until Enter. Esc clears the points and keeps
the tool, a click on the first object picks its point again, Enter moves the object (one undo step), Move object(s)
only with Snap to polygon face (set in the option box) moves without turning and uses the clicked faces' centres, and the W tool key leaves
the tool without moving anything."""

import os
import sys
from importlib import import_module

import bpy
from bpy_extras import view3d_utils
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, run, screenshot, setup, step, tap, view3d, win  # noqa: E402

C = {}
SHOT = os.environ.get("ALLSET_GUI_SHOTS", "")


def k():
    return import_module(MODULE + ".operators.units").maya_unit()


def v3d_ctx():
    area, region = view3d()
    return bpy.context.temp_override(window=win(), area=area, region=region, space_data=area.spaces.active)


def running():
    return any(op.bl_idname == "ALLSET_OT_snap_together" for op in win().modal_operators)


def px(world):
    area, region = view3d()
    p = view3d_utils.location_3d_to_region_2d(region, area.spaces.active.region_3d, world)
    return round(region.x + p.x), round(region.y + p.y)


def click(world):
    x, y = px(world)
    ev('MOUSEMOVE', 'NOTHING', x=x - 2, y=y)
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
    ev('LEFTMOUSE', 'PRESS', x=x, y=y)
    ev('LEFTMOUSE', 'RELEASE', x=x, y=y)


def hit(world, plane_no):
    """The world point a click at the whole pixel of ``world`` hits on the face plane through ``world``."""
    from mathutils.geometry import intersect_line_plane
    area, region = view3d()
    rv3d = area.spaces.active.region_3d
    x, y = px(world)
    xy = Vector((x - region.x, y - region.y))
    o = view3d_utils.region_2d_to_origin_3d(region, rv3d, xy)
    return intersect_line_plane(o, o + view3d_utils.region_2d_to_vector_3d(region, rv3d, xy), world, plane_no)


def cube(name, loc):
    bpy.ops.mesh.primitive_cube_add(size=1.0 * k(), location=loc)
    ob = bpy.context.active_object
    ob.name = name
    return ob


def a():
    return bpy.data.objects["A"]


def b():
    return bpy.data.objects["B"]


def start(**props):
    with v3d_ctx():
        bpy.ops.allset.snap_together('INVOKE_DEFAULT', **props)


def reset_a():
    a().matrix_world = Matrix.Identity(4)
    bpy.context.view_layer.update()



@step
def s_setup():
    setup()
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    with v3d_ctx():
        cube("A", (0.0, 0.0, 0.0))
        cube("B", (3.0 * k(), 0.0, 0.0))
    area, _region = view3d()
    rv3d = area.spaces.active.region_3d
    rv3d.view_perspective = 'PERSP'
    rv3d.view_location = (1.5 * k(), 0.0, 0.0)
    rv3d.view_rotation = Euler((1.1, 0.0, 0.0)).to_quaternion()      # from the front (-Y), a little above
    rv3d.view_distance = 9.0 * k()
    bpy.context.view_layer.update()
    for o in bpy.data.objects:
        o.select_set(False)
    with v3d_ctx():
        bpy.ops.ed.undo_push(message="Snap Together test scene")     # the undo check comes back to this scene
    C["top"] = Vector((0.0, 0.0, 0.5 * k()))
    C["a_front"] = Vector((0.0, -0.5 * k(), -0.15 * k()))
    C["b_front"] = Vector((3.0 * k(), -0.5 * k(), 0.1 * k()))


@step
def s_start():
    start()
    check("the tool starts and waits for clicks", running())


@step
def s_click_a():
    click(C["top"])


@step
def s_click_b():
    click(C["b_front"])


@step
def s_two_points():
    check("two clicks move nothing (the object waits for Enter)",
          a().matrix_world == Matrix.Identity(4) and running())
    cl = import_module(MODULE + ".command_line")
    with v3d_ctx():
        text = cl.help_text(bpy.context)
    check(f"the Help Line tells to press Enter ({text!r})", "Enter" in text)
    if SHOT:
        print("issue659 screenshot", SHOT, flush=True)
        screenshot(os.path.join(SHOT, "issue659_guides.png"))


@step
def s_esc():
    tap('ESC')


@step
def s_after_esc():
    check("Esc clears the points and keeps the tool", running() and a().matrix_world == Matrix.Identity(4))


@step
def s_enter_after_esc():
    tap('RET')


@step
def s_after_enter_no_points():
    check("Enter with no points leaves the tool without moving anything",
          not running() and a().matrix_world == Matrix.Identity(4))
    start()


@step
def s_pick_again_1():
    click(C["top"])


@step
def s_pick_again_2():
    C["hit_b"] = hit(C["b_front"], Vector((0.0, -1.0, 0.0)))
    click(C["b_front"])


@step
def s_pick_again_3():
    C["hit_a"] = hit(C["a_front"], Vector((0.0, -1.0, 0.0)))
    click(C["a_front"])          # on the first object again: its point is picked again


@step
def s_enter():
    check("a click on the first object picks its point again and still moves nothing",
          running() and a().matrix_world == Matrix.Identity(4))
    tap('RET')


@step
def s_result():
    mw = a().matrix_world
    moved = mw @ C["hit_a"]
    n = (mw.to_3x3() @ Vector((0.0, -1.0, 0.0))).normalized()
    check(f"Enter: the re-picked front point lands on the target point ({tuple(round(c / k(), 3) for c in moved)} vs "
          f"{tuple(round(c / k(), 3) for c in C['hit_b'])}) and faces it (normal {tuple(round(c, 3) for c in n)})",
          not running() and (moved - C["hit_b"]).length < 0.01 * k() and n.dot(Vector((0.0, 1.0, 0.0))) > 0.999)
    with v3d_ctx():
        bpy.ops.ed.undo()


@step
def s_undo():
    check("one undo puts the object back", a().matrix_world == Matrix.Identity(4))
    with v3d_ctx():         # the option box (Tool Settings) starts the tool with its values
        bpy.ops.allset.opt_snap_together_tool('EXEC_DEFAULT', mode="Move object(s) only", snap_polygon_face=True)
    check("the option box starts the tool", running())


@step
def s_move_only_1():
    click(Vector((0.2 * k(), 0.15 * k(), 0.5 * k())))      # off the top face's centre


@step
def s_move_only_2():
    click(C["b_front"])


@step
def s_move_only_enter():
    tap('RET')


@step
def s_move_only_result():
    mw = a().matrix_world
    top = mw @ Vector((0.0, 0.0, 0.5 * k()))
    want = Vector((3.0 * k(), -0.5 * k(), 0.0))
    check(f"Move object(s) only + Snap to polygon face: the top face centre lands on the front face centre "
          f"({tuple(round(c / k(), 4) for c in top)}), no turn",
          (top - want).length < 1e-5 * k() and mw.to_3x3() == Matrix.Identity(3))
    reset_a()
    start()


@step
def s_tool_key_1():
    click(C["top"])


@step
def s_tool_key_2():
    click(C["b_front"])


@step
def s_tool_key_3():
    tap('W')


@step
def s_tool_key_done():
    check("the W tool key leaves the tool without moving anything",
          not running() and a().matrix_world == Matrix.Identity(4))


run()
