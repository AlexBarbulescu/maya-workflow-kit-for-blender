"""#687 in the Maya Workflow Kit layout: in Edit Mode, Tab held + LMB drag selects the components the cursor passes
over, only the visible ones (Maya's drag selection): no modifier replaces the selection, Shift adds, Ctrl removes;
vertices too; one undo step takes the drag back. A Tab tap without a click keeps the Tab key's own action (the
operator search; the mode stays)."""

import os
import sys

import bmesh
import bpy
from bpy_extras import view3d_utils
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import check, ev, load_maya_layout, modal_names, run, setup, step, view3d, win  # noqa: E402

C = {}


def edit():
    ob = bpy.context.edit_object
    return ob, bmesh.from_edit_mesh(ob.data)


def screen_of(co):
    area, region = view3d()
    ob = bpy.context.edit_object
    p = view3d_utils.location_3d_to_region_2d(region, area.spaces.active.region_3d, ob.matrix_world @ Vector(co))
    return region.x + int(p.x), region.y + int(p.y)


def faces():
    """(selected front faces, selected back faces, all front faces): front = normal toward -Y (the camera)."""
    _ob, bm = edit()
    side = [f for f in bm.faces if abs(f.normal.z) < 0.5]
    front = [f for f in side if f.normal.y < -0.2]
    back = [f for f in side if f.normal.y > 0.2]
    return [f.index for f in front if f.select], [f.index for f in back if f.select], len(front)


def drag(shift=False, ctrl=False):
    """Tab down, LMB drag left to right across the middle of the cylinder, LMB up, Tab up."""
    x0, y0 = screen_of((-3.0, 0.0, 0.2))
    x1, y1 = screen_of((3.0, 0.0, 0.0))
    ev('MOUSEMOVE', 'NOTHING', x=x0, y=y0)
    ev('TAB', 'PRESS')
    ev('LEFTMOUSE', 'PRESS', shift=shift, ctrl=ctrl)
    for i in range(1, 13):
        t = i / 12
        ev('MOUSEMOVE', 'NOTHING', x=int(x0 + (x1 - x0) * t), y=int(y0 + (y1 - y0) * t), shift=shift, ctrl=ctrl)
    ev('LEFTMOUSE', 'RELEASE', shift=shift, ctrl=ctrl)
    ev('TAB', 'RELEASE')


def v3d():
    area, region = view3d()
    return bpy.context.temp_override(window=win(), area=area, region=region)


def select_faces(idx):
    ob, bm = edit()
    bm.faces.ensure_lookup_table()
    for f in bm.faces:
        f.select_set(False)
    for i in idx:
        bm.faces[i].select_set(True)
    bm.select_flush_mode()
    bmesh.update_edit_mesh(ob.data)


def back_face():
    _ob, bm = edit()
    return next(f.index for f in bm.faces if f.normal.y > 0.9)


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_scene():
    bpy.ops.allset.keymap_activate()
    area, region = view3d()
    with v3d():
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=2, depth=4, end_fill_type='NOTHING')
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.subdivide(number_cuts=3)
        bpy.context.tool_settings.mesh_select_mode = (False, False, True)
        bpy.ops.wm.tool_set_by_id(name="builtin.select_box")
        rv3d = area.spaces.active.region_3d
        rv3d.view_perspective = 'ORTHO'
        rv3d.view_rotation = (0.7071068, 0.7071068, 0.0, 0.0)      # front view: -Y faces the camera
        rv3d.view_location = (0.0, 0.0, 0.0)
        rv3d.view_distance = 9.0
        bpy.ops.mesh.select_all(action='DESELECT')
    C["back"] = back_face()
    select_faces([C["back"]])
    bpy.ops.ed.undo_push(message="test start")


@step
def s_drag():
    drag()           # a step later: the view's matrices are those of the front view after a redraw


@step
def s_plain():
    front, back, n_front = faces()
    check(f"#687: Tab + drag selects faces under the stroke ({len(front)} front)", len(front) >= 4)
    check(f"#687: only visible faces, none on the far side ({back})", not back)
    check(f"#687: fewer than the whole front ({len(front)} of {n_front}): only the row the stroke crosses",
          len(front) < n_front)
    check(f"#687: the mode stays Edit Mode ({bpy.context.mode})", bpy.context.mode == 'EDIT_MESH')
    check(f"no modal left running ({modal_names()})", "ALLSET_OT_tap_hold" not in modal_names())
    C["plain"] = sorted(front)
    with v3d():
        bpy.ops.ed.undo()


@step
def s_undo():
    front, back, _n = faces()
    check(f"#687: one undo takes the drag back ({front}, {back})", not front and back == [C["back"]])
    select_faces([C["back"]])
    drag(shift=True)


@step
def s_shift():
    front, back, _n = faces()
    check(f"#687: Shift + Tab drag adds ({sorted(front)}, {back})", sorted(front) == C["plain"] and back == [C["back"]])
    with v3d():
        bpy.ops.mesh.select_all(action='SELECT')
    drag(ctrl=True)


@step
def s_ctrl():
    front, back, n_front = faces()
    check(f"#687: Ctrl + Tab drag removes the stroke's faces ({len(front)} of {n_front} front left)",
          not set(C["plain"]) & set(front) and len(front) == n_front - len(C["plain"]))
    check(f"#687: Ctrl + Tab drag leaves the far side selected ({len(back)})", len(back) == n_front)
    bpy.context.tool_settings.mesh_select_mode = (True, False, False)
    with v3d():
        bpy.ops.mesh.select_all(action='DESELECT')
    drag()


@step
def s_verts():
    _ob, bm = edit()
    sel = [v for v in bm.verts if v.select]
    check(f"#687: vertices too: picks visible vertices only ({len(sel)}, y {[round(v.co.y, 2) for v in sel]})",
          sel and all(v.co.y < 0.2 for v in sel))
    x, y = screen_of((0.0, -2.0, 0.0))
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
    ev('TAB', 'PRESS')
    ev('TAB', 'RELEASE')


@step
def s_tap():
    check(f"#687: a Tab tap keeps Edit Mode ({bpy.context.mode})", bpy.context.mode == 'EDIT_MESH')
    check(f"no modal left running after the tap ({modal_names()})", "ALLSET_OT_tap_hold" not in modal_names())
    ev('ESC', 'PRESS')          # the operator search the Tab tap opens
    ev('ESC', 'RELEASE')


run()
