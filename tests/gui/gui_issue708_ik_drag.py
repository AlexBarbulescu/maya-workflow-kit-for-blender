"""#708: in a real UI: Joint Tool 4 clicks (3 bones) -> Enter -> a 20-row cylinder around the chain -> Bind Skin ->
Create IK Handle (first joint, then the last) -> the handle dragged straight down with the mouse (move, Z only): after
every mouse move of the drag and after the release, every joint sits where Maya's rule puts it for the handle there
(the same solve, computed afresh) and the end joint is at the handle; the skin follows the joints."""

import math
import os
import sys
from importlib import import_module

import bpy
import numpy as np
from bpy_extras import view3d_utils
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from sim import MODULE, check, ev, load_maya_layout, run, screenshot, setup, step, win  # noqa: E402

SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
C = {"worst": 0.0, "reach": 0.0, "n": 0}


def mod(name):
    return import_module(MODULE + name)


def main_view():
    toolbox = mod(".ui.toolbox")
    areas = [a for a in win().screen.areas if a.type == 'VIEW_3D' and not toolbox.is_toolbox(a.spaces.active)]
    area = max(areas, key=lambda a: a.width * a.height)
    return area, next(r for r in area.regions if r.type == 'WINDOW')


def ov():
    area, region = main_view()
    return bpy.context.temp_override(window=win(), area=area, region=region)


def screen_of(world):
    _a, r = main_view()
    p = view3d_utils.location_3d_to_region_2d(r, r.data, world)
    return int(round(r.x + p.x)), int(round(r.y + p.y))


def at(f, g):
    _a, r = main_view()
    return r.x + int(r.width * f), r.y + int(r.height * g)


def rig():
    return bpy.data.objects[C["rig"]]


def joint(i):
    ob = rig()
    return ob.matrix_world @ ob.pose.bones[C["names"][i]].head


def handle():
    return bpy.data.objects.get("ikHandle1")


def click_at(x, y):
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
    ev('LEFTMOUSE', 'PRESS', x=x, y=y)
    ev('LEFTMOUSE', 'RELEASE', x=x, y=y)


def expected():
    ik_rp = mod(".operators.ik_rp")
    multi = mod(".operators.ik_rp_multi")
    h = handle()
    arm, bones, _con = ik_rp.multi_chain(h)
    k = mod(".operators.units").maya_unit()
    chain, _axes, _sig = ik_rp.kit_chain(arm, bones, k)
    goal = (arm.matrix_world.inverted() @ h.matrix_world.translation) / k
    pv = arm.matrix_world.to_3x3().inverted() @ ik_rp.pole_vector(h)
    _x, _t, pos = multi.Solver(chain).solve(np.array(goal), np.array(pv),
                                             math.radians(float(h.get(ik_rp.TWIST, 0.0))))
    return [arm.matrix_world @ Vector((p * k).tolist()) for p in pos]


def measure():
    """Joints as drawn now (no extra evaluation) against Maya's rule for the handle where it is."""
    k = mod(".operators.units").maya_unit()
    want = expected()
    got = [joint(i) for i in range(len(want))]
    worst = max((g - w).length for g, w in zip(got, want)) / k
    C["worst"] = max(C["worst"], worst)
    C["n"] += 1
    return got


def bends(pts):
    return [round(math.degrees((pts[i] - pts[i - 1]).angle(pts[i + 1] - pts[i])), 1) for i in range(1, len(pts) - 1)]


@step
def s_setup():
    setup()
    bpy.ops.allset.make_maya(open_layout=False)
    load_maya_layout()


@step
def s_tool():
    for ob in list(bpy.data.objects):
        if ob.type in {'MESH', 'ARMATURE', 'EMPTY'}:
            bpy.data.objects.remove(ob)
    with ov():
        bpy.ops.allset.hb_view(view='RIGHT')      # the side view, like the report
        bpy.ops.allset.joint_tool('INVOKE_DEFAULT')


# a chain clicked along a vertical line on the screen, by hand (not quite straight)
for _i, (_f, _g) in enumerate(((0.50, 0.20), (0.515, 0.42), (0.49, 0.62), (0.502, 0.82))):
    def _mk(f=_f, g=_g, i=_i):
        @step
        def s_click():
            click_at(*at(f, g))
        s_click.__name__ = f"s_joint{i + 1}"
    _mk()


@step
def s_enter():
    x, y = at(0.9, 0.1)
    ev('RET', 'PRESS', x=x, y=y)
    ev('RET', 'RELEASE', x=x, y=y)


@step
def s_skin():
    arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    check(f"Joint Tool made the chain ({len(arms)})", len(arms) == 1)
    C["rig"] = arms[0].name
    C["names"] = [b.name for b in rig().data.bones]
    check(f"four joints ({len(C['names'])})", len(C["names"]) == 4)
    a, b = joint(0), joint(3)
    length = (b - a).length
    create = mod(".operators.create")
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    with ov():
        cyl = create.create(bpy.context, 'CYLINDER', overrides={"subdivisionsHeight": 20})
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    # Maya cylinder: height 2 along Maya Y (Blender Z), radius 1 -> around the chain, radius a sixth of its length
    up = (b - a).normalized()
    rot = Vector((0, 0, 1)).rotation_difference(up).to_matrix().to_4x4()
    cyl.matrix_world = (Matrix.Translation((a + b) / 2) @ rot
                        @ Matrix.Diagonal((length / 6, length / 6, length / 2, 1.0)))
    C["cyl"] = cyl.name
    for ob in bpy.context.selected_objects:
        ob.select_set(False)
    rig().select_set(True)
    cyl.select_set(True)
    bpy.context.view_layer.objects.active = rig()
    with ov():
        check("Bind Skin", bpy.ops.allset.bind_skin() == {'FINISHED'})
    for ob in bpy.context.selected_objects:
        ob.select_set(False)
    with ov():
        bpy.ops.allset.menu_item(item="Skeleton/Create IK Handle")


@step
def s_click_start():
    click_at(*screen_of(joint(0)))


@step
def s_click_end():
    click_at(*screen_of(joint(3)))


@step
def s_handle():
    h = handle()
    check("Create IK Handle made ikHandle1", h is not None)
    ik_rp = mod(".operators.ik_rp")
    check("the kit solves the 3-bone RP chain", h is not None and h.get(ik_rp.MULTI) == 1)
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in bpy.context.selected_objects:
        ob.select_set(False)
    h.select_set(True)
    bpy.context.view_layer.objects.active = h
    C["start"] = screen_of(h.matrix_world.translation)
    C["top"] = joint(3).copy()
    C["length"] = sum((joint(i + 1) - joint(i)).length for i in range(3))
    x, y = C["start"]
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
    with ov():
        bpy.ops.transform.translate('INVOKE_DEFAULT', constraint_axis=(False, False, True), orient_type='GLOBAL')


DRAG = 12


for _i in range(1, DRAG + 1):
    def _mk(i=_i):
        @step
        def s_drag():
            if i > 1:
                measure()
            # down the screen toward the root, to about a third of the chain from it
            _a, r = main_view()
            x, y0 = C["start"]
            y1 = screen_of(joint(0))[1]
            ev('MOUSEMOVE', 'NOTHING', x=x, y=int(y0 + (y1 - y0) * 0.65 * i / DRAG))
        s_drag.__name__ = f"s_drag{i}"
    _mk()


@step
def s_release():
    measure()
    x, y = C["start"]
    y1 = screen_of(joint(0))[1]
    yy = int(y + (y1 - y) * 0.65)
    ev('LEFTMOUSE', 'PRESS', x=x, y=yy)
    ev('LEFTMOUSE', 'RELEASE', x=x, y=yy)


@step
def s_done():
    got = measure()
    h = handle()
    down = C["top"].z - h.matrix_world.translation.z
    check(f"the handle went down {down / C['length']:.2f} chain lengths", down > 0.3 * C["length"])
    reach = (got[-1] - h.matrix_world.translation).length / C["length"]
    check(f"while dragging and after: joints on Maya's rule (worst {C['worst']:.1e} over {C['n']} moves), "
          f"the end joint at the handle ({reach:.1e}); bends {bends(got)}",
          C["worst"] < 1e-4 and reach < 1e-4)
    cyl = bpy.data.objects[C["cyl"]]
    ev_mesh = cyl.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    top = max(range(len(cyl.data.vertices)), key=lambda i: (cyl.matrix_world @ cyl.data.vertices[i].co).z)
    moved = (cyl.matrix_world @ ev_mesh.vertices[top].co - cyl.matrix_world @ cyl.data.vertices[top].co).length
    check(f"the skin follows ({moved / C['length']:.2f})", moved > 0.2 * C["length"])
    for ob in bpy.context.selected_objects:
        ob.select_set(False)
    cyl.select_set(True)
    with ov():
        bpy.ops.view3d.view_selected()


@step
def s_wait():
    pass


@step
def s_shot():
    if SHOTS:
        screenshot(os.path.join(SHOTS, "gui_issue708_dragged.png"))


@step
def s_end():
    pass


run()
