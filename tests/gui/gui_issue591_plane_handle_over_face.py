"""#591: in face mode a press-drag on a Move / Scale plane handle that lies over a face drives the handle.

Maya Workflow Kit layout, a cube in edit mode, face mode, the face toward the camera selected. For each tool (Move W,
Scale R) and each plane handle that lies over a face of the cube on screen: hover it, press, drag 40 px, release.
The selection stays the one face and the cube's points move (the handle ran, no click-select happened).
Then clicks (press + release, no drag) on axis and plane handles lying over another face: like Maya, the handle
becomes the active one and the selection stays; a click on a face away from the manipulator still selects it."""

import os
import sys
from importlib import import_module

import bmesh
import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d, region_2d_to_origin_3d, region_2d_to_vector_3d
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, run, step, setup, view3d, win, scale, load_maya_layout  # noqa: E402

C = {}
STEPS = 8
AXES = {'X': Vector((1, 0, 0)), 'Y': Vector((0, 1, 0)), 'Z': Vector((0, 0, 1))}


def mod(name):
    return import_module(f"{MODULE}.{name}")


def ob1():
    return bpy.data.objects["pCube1"]


def redraw():
    for a in win().screen.areas:
        a.tag_redraw()


def set_tool(name):
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.wm.tool_set_by_id(name=name)
    redraw()


def screen(world):
    _area, region = view3d()
    p = location_3d_to_region_2d(region, region.data, world)
    return Vector((region.x + p.x, region.y + p.y))


def px_world(at):
    _area, region = view3d()
    rv3d = region.data
    d = -(rv3d.view_matrix @ at).z
    lens = view3d()[0].spaces.active.lens
    return d * 72.0 / lens / max(region.width, region.height)


def arrow_len_px():
    manipulator = mod("ui.manipulator")
    return manipulator.ARROW_PX * bpy.context.preferences.view.gizmo_size / 75.0 * scale() * manipulator.SIZE[0]


def over_cube(p):
    """True when the window point ``p`` lies over the cube on screen (ray hits it)."""
    _area, region = view3d()
    rv3d = region.data
    co = (p.x - region.x, p.y - region.y)
    origin = region_2d_to_origin_3d(region, rv3d, co)
    direction = region_2d_to_vector_3d(region, rv3d, co)
    ob = ob1()
    inv = ob.matrix_world.inverted()
    bm = bmesh.from_edit_mesh(ob.data)
    from mathutils.bvhtree import BVHTree
    tree = BVHTree.FromBMesh(bm)
    hit = tree.ray_cast(inv @ origin, (inv.to_3x3() @ direction).normalized())
    return hit[0] is not None


def selected_faces():
    bm = bmesh.from_edit_mesh(ob1().data)
    return sorted(f.index for f in bm.faces if f.select)


def coords():
    bm = bmesh.from_edit_mesh(ob1().data)
    return [v.co.copy() for v in bm.verts]


def hover(p):
    ev('MOUSEMOVE', 'NOTHING', x=int(p.x), y=int(p.y))
    ev('MOUSEMOVE', 'NOTHING', x=int(p.x) + 1, y=int(p.y))
    ev('MOUSEMOVE', 'NOTHING', x=int(p.x), y=int(p.y))


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_cube():
    bpy.ops.allset.keymap_activate()
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.allset.create(kind='CUBE')
    ob = ob1()
    for o in bpy.context.view_layer.objects:
        o.select_set(o is ob)
    bpy.context.view_layer.objects.active = ob
    region.data.view_distance /= 10.0
    redraw()


@step
def s_face():
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.object.mode_set(mode='EDIT')
    ts = bpy.context.tool_settings
    ts.mesh_select_mode = (False, False, True)
    ob = ob1()
    bm = bmesh.from_edit_mesh(ob.data)
    view_z = region.data.view_matrix.inverted().col[2].xyz
    front = max(bm.faces, key=lambda f: (ob.matrix_world.to_3x3() @ f.normal).dot(view_z))
    for f in bm.faces:
        f.select_set(False)
    front.select_set(True)
    bm.select_flush_mode()
    bmesh.update_edit_mesh(ob.data)
    C["face"] = [front.index]
    C["centre"] = ob.matrix_world @ front.calc_center_median()
    bpy.ops.ed.undo_push(message="face picked")
    redraw()


def manip_frame():
    """World centre and axes the manipulator is drawn with now."""
    m = mod("ui.manipulator")
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        ctx = bpy.context
        kind = m.tool_kind(ctx)
        frame = m.axes_of(ctx, m.slot_type(ctx.scene, kind), region.data)
        pts, act = m._edit_points(ctx)
        centre = m.center_of(pts, act, ctx.scene.tool_settings.transform_pivot_point, ctx.scene.cursor.location)
    return centre, frame


def plane_point(plane):
    at = mod("ui.manipulator").PLANE_AT
    c, frame = manip_frame()
    a, b = plane
    d = frame @ (AXES[a] + AXES[b])
    return screen(c + d * at * arrow_len_px() * px_world(c))


def run_case(tool, plane):
    name = f"{tool}_{plane}"

    def s_tool():
        set_tool(tool)
        C[name + "_before"] = coords()

    def s_hover():
        p = plane_point(plane)
        C[name + "_p"] = p
        C[name + "_over"] = over_cube(p)
        hover(p)

    def s_press():
        p = C[name + "_p"]
        ev('LEFTMOUSE', 'PRESS', x=int(p.x), y=int(p.y))

    def s_move1():
        p = C[name + "_p"]
        ev('MOUSEMOVE', 'NOTHING', x=int(p.x) + 5, y=int(p.y) + 5)

    def s_move2():
        p = C[name + "_p"]
        for i in range(1, STEPS + 1):
            ev('MOUSEMOVE', 'NOTHING', x=int(p.x) + 5 + 5 * i, y=int(p.y) + 5 + 5 * i)

    def s_release():
        p = C[name + "_p"]
        ev('LEFTMOUSE', 'RELEASE', x=int(p.x) + 45, y=int(p.y) + 45)

    def s_check():
        moved = max((a - b).length for a, b in zip(coords(), C[name + "_before"]))
        sel = selected_faces()
        ops = bpy.context.window_manager.operators
        last = ops[-1] if len(ops) else None
        axes = tuple(getattr(last.properties, "constraint_axis", ())) if last else ()
        plane_axes = tuple(a in plane for a in "XYZ")
        print(f"ISSUE591 {name}: last op {last and last.bl_idname} axes {axes}", flush=True)
        over = C[name + "_over"]
        print(f"ISSUE591 {name}: over cube {over}, moved {moved:.5f}, selection {sel} (was {C['face']})", flush=True)
        if over:
            check(f"{name}: drag on the plane handle over a face moves the face ({moved:.4f}) and keeps the "
                  f"selection {sel} == {C['face']}", moved > 1e-3 and sel == C["face"])
            check(f"{name}: the drag ran on the {plane} plane handle ({last and last.bl_idname} {axes})",
                  axes == plane_axes or (last and last.bl_idname == "ALLSET_OT_manip_scale"))
            C["over_cases"] = C.get("over_cases", 0) + 1
        area, region = view3d()
        with bpy.context.temp_override(window=win(), area=area, region=region):
            bpy.ops.ed.undo()
        redraw()

    for s in (s_tool, s_hover, s_press, s_move1, s_move2, s_release, s_check):
        step(s)


for _tool in ("builtin.move", "builtin.scale"):
    for _plane in ("YZ", "XZ", "XY"):
        run_case(_tool, _plane)


# --- clicks (press + release, no drag) ---------------------------------------------------------------------------

def axis_point(axis):
    c, frame = manip_frame()
    return screen(c + (frame @ AXES[axis]) * 0.75 * arrow_len_px() * px_world(c))


def click_case(tool, where, pick_face):
    name = f"click_{tool}_{where}_{pick_face}"

    def s_sel():
        set_tool(tool)
        ob = ob1()
        bm = bmesh.from_edit_mesh(ob.data)
        bm.faces.ensure_lookup_table()
        for f in bm.faces:
            f.select_set(False)
        f = bm.faces[pick_face]
        f.select_set(True)
        bm.select_history.clear()
        bm.select_history.add(f)
        bm.select_flush_mode()
        bmesh.update_edit_mesh(ob.data)
        C["centre"] = ob.matrix_world @ f.calc_center_median()
        C[name + "_sel"] = selected_faces()
        redraw()

    def s_hover():
        p = plane_point(where) if len(where) == 2 else axis_point(where)
        C[name + "_p"] = p
        C[name + "_over"] = over_face(p)
        hover(p)

    def s_press():
        p = C[name + "_p"]
        ev('LEFTMOUSE', 'PRESS', x=int(p.x), y=int(p.y))

    def s_release():
        p = C[name + "_p"]
        ev('LEFTMOUSE', 'RELEASE', x=int(p.x), y=int(p.y))

    def s_check():
        kind = 'TRANSLATE' if tool.endswith("move") else 'RESIZE'
        h = mod("operators.manip").HANDLES.get(kind)
        got = h and tuple(h.get('constraint_axis', ()))
        hit = kind in mod("operators.manip").HANDLES     # the press picked a handle (the centre stores None)
        under, before, after = C[name + '_over'], C[name + '_sel'], selected_faces()
        print(f"ISSUE591C {name}: face under {under}, selection {before} -> {after}, active handle {got}", flush=True)
        if under is not None and [under] != before:
            # (where handles overlap on screen the click may pick a neighbour handle: any handle counts)
            check(f"{name}: a click on the {where} handle over face {under} makes a handle active ({got}) and "
                  f"keeps the selection {before} -> {after}", hit and after == before)
            C["click_cases"] = C.get("click_cases", 0) + 1
        mod("operators.manip").HANDLES.clear()

    for s in (s_sel, s_hover, s_press, s_release, s_check):
        step(s)


def over_face(p):
    _area, region = view3d()
    rv3d = region.data
    co = (p.x - region.x, p.y - region.y)
    origin = region_2d_to_origin_3d(region, rv3d, co)
    direction = region_2d_to_vector_3d(region, rv3d, co)
    ob = ob1()
    inv = ob.matrix_world.inverted()
    from mathutils.bvhtree import BVHTree
    tree = BVHTree.FromBMesh(bmesh.from_edit_mesh(ob.data))
    return tree.ray_cast(inv @ origin, (inv.to_3x3() @ direction).normalized())[2]


def control_case():
    @step
    def s_sel():
        set_tool("builtin.move")
        ob = ob1()
        bm = bmesh.from_edit_mesh(ob.data)
        bm.faces.ensure_lookup_table()
        for f in bm.faces:
            f.select_set(False)
        bm.faces[C["face"][0]].select_set(True)
        bm.select_flush_mode()
        bmesh.update_edit_mesh(ob.data)
        redraw()

    @step
    def s_find():
        # a point over another face, away from the manipulator
        _area, region = view3d()
        c = screen(C["centre"])
        best = None
        for fx in range(1, 20):
            for fy in range(1, 20):
                p = Vector((region.x + region.width * fx / 20, region.y + region.height * fy / 20))
                f = over_face(p)
                if f is not None and f != C["face"][0] and (best is None or (p - c).length > (best[0] - c).length):
                    best = (p, f)
        C["ctrl"] = best if best and (best[0] - c).length > 1.6 * arrow_len_px() else None
        if best:
            hover(best[0])

    @step
    def s_click():
        if C["ctrl"]:
            p = C["ctrl"][0]
            ev('LEFTMOUSE', 'PRESS', x=int(p.x), y=int(p.y))
            ev('LEFTMOUSE', 'RELEASE', x=int(p.x), y=int(p.y))

    @step
    def s_check():
        check(f"a click on face {C['ctrl'] and C['ctrl'][1]} away from the manipulator still selects it "
              f"({selected_faces()})", C["ctrl"] is not None and selected_faces() == [C["ctrl"][1]])


control_case()


for _tool in ("builtin.move", "builtin.scale"):
    for _face in range(6):
        for _where in ("YZ", "XZ", "XY", "X", "Y", "Z"):
            click_case(_tool, _where, _face)


@step
def s_done():
    check(f"some plane handles lay over the cube ({C.get('over_cases', 0)} cases)", C.get("over_cases", 0) >= 2)
    check(f"some handle clicks over another face ({C.get('click_cases', 0)} cases)", C.get("click_cases", 0) >= 10)


run()
