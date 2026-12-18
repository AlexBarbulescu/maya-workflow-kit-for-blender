"""#733 in the Maya Workflow Kit layout: Ctrl+double-click removes from the selection what a double-click picks
(a face's or vertex's shell, an edge's loop); Ctrl+Shift+double-click adds it.
Event simulation can't send DOUBLE_CLICK, so the double-click's operator (``allset.loop_pick``, the "Mesh"
LEFTMOUSE DOUBLE_CLICK item) is invoked at the simulated mouse after a real Ctrl (Ctrl+Shift) select-tool click."""

import os
import sys

import bmesh
import bpy
from bpy_extras import view3d_utils
from mathutils import Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import check, ev, run, setup, step, view3d, win, load_maya_layout  # noqa: E402

C = {}


def edit():
    ob = bpy.context.edit_object
    return ob, bmesh.from_edit_mesh(ob.data)


def screen_of(ob, co):
    area, region = view3d()
    p = view3d_utils.location_3d_to_region_2d(region, area.spaces.active.region_3d, ob.matrix_world @ co)
    return region.x + int(p.x), region.y + int(p.y)


def invoke(**props):
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        return bpy.ops.allset.loop_pick('INVOKE_DEFAULT', True, **props)


def mods_click(ctrl=True, shift=False):
    keys = (["LEFT_CTRL"] if ctrl else []) + (["LEFT_SHIFT"] if shift else [])
    for k in keys:
        ev(k, 'PRESS', ctrl=ctrl, shift=shift)
    ev('LEFTMOUSE', 'PRESS', ctrl=ctrl, shift=shift)
    ev('LEFTMOUSE', 'RELEASE', ctrl=ctrl, shift=shift)
    for k in reversed(keys):
        ev(k, 'RELEASE')


def front_y(bm):
    return min(v.co.y for v in bm.verts)


def big_shell_faces(bm):
    """Faces of the big cube (the small one sits above it, apart)."""
    half = max(abs(v.co.x) for v in bm.verts)
    return {f.index for f in bm.faces if f.calc_center_median().z <= half + 1e-4}


def front_face(bm):
    y = front_y(bm)
    fs = [f for f in bm.faces if all(abs(v.co.y - y) < 1e-4 for v in f.verts)]
    return min(fs, key=lambda f: f.calc_center_median().x ** 2 + f.calc_center_median().z ** 2)


def hover(co):
    ob, _bm = edit()
    x, y = screen_of(ob, co)
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)


def select_all(mode):
    bpy.context.tool_settings.mesh_select_mode = mode
    bpy.ops.mesh.select_all(action='SELECT')


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_scene():
    bpy.ops.allset.keymap_activate()
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.allset.create(kind='CUBE')
        ob = bpy.context.active_object
        ob.scale = (4, 4, 4)
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.subdivide(number_cuts=2)
        ob, bm = edit()
        half = max(abs(c) for v in bm.verts for c in v.co)
        bmesh.ops.create_cube(bm, size=half * 0.3, matrix=Matrix.Translation((0.0, 0.0, half * 1.6)))
        bmesh.update_edit_mesh(ob.data)
        rv3d = area.spaces.active.region_3d
        rv3d.view_perspective = 'ORTHO'
        rv3d.view_rotation = (0.7071068, 0.7071068, 0.0, 0.0)      # front view: -Y faces the camera
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.view3d.view_selected()
    select_all((False, False, True))
    _ob, bm = edit()
    C["big"] = big_shell_faces(bm)
    C["faces"] = len(bm.faces)
    hover(front_face(bm).calc_center_median())


# --- faces ---------------------------------------------------------------------------------------------------------

@step
def s_face_ctrl_click():
    mods_click()


@step
def s_face_ctrl_double_click():
    got = invoke(deselect=True)
    _ob, bm = edit()
    sel = {f.index for f in bm.faces if f.select}
    want = set(range(C["faces"])) - C["big"]
    check(f"#733: Ctrl+double-click a face removes its shell from the selection ({got}, {len(sel)} faces left, "
          f"want {len(want)} of {C['faces']})", sel == want and 0 < len(want) < C["faces"])
    bpy.ops.mesh.select_all(action='DESELECT')


@step
def s_face_ctrl_shift_click():
    mods_click(shift=True)


@step
def s_face_ctrl_shift_double_click():
    got = invoke(extend=True)
    _ob, bm = edit()
    sel = {f.index for f in bm.faces if f.select}
    check(f"#733: Ctrl+Shift+double-click a face adds its shell ({got}, {len(sel)} faces, shell {len(C['big'])})",
          sel == C["big"])
    # vertices: all selected, hover a vertex of the big cube's front side
    select_all((True, False, False))
    _ob, bm = edit()
    y = front_y(bm)
    v = min((v for v in bm.verts if abs(v.co.y - y) < 1e-4), key=lambda v: v.co.x ** 2 + v.co.z ** 2)
    C["big_verts"] = {u.index for f in bm.faces if f.index in C["big"] for u in f.verts}
    C["verts"] = len(bm.verts)
    hover(v.co)


# --- vertices ------------------------------------------------------------------------------------------------------

@step
def s_vert_ctrl_click():
    mods_click()


@step
def s_vert_ctrl_double_click():
    got = invoke(deselect=True)
    _ob, bm = edit()
    sel = {v.index for v in bm.verts if v.select}
    want = set(range(C["verts"])) - C["big_verts"]
    check(f"#733: Ctrl+double-click a vertex removes its shell's vertices ({got}, {len(sel)} left, want "
          f"{len(want)} of {C['verts']})", sel == want and 0 < len(want) < C["verts"])
    # edges: all selected, hover an edge of the front side's middle row
    select_all((False, True, False))
    _ob, bm = edit()
    y = front_y(bm)
    half = max(abs(u.co.x) for u in bm.verts)
    rows = sorted({round(v.co.z, 6) for v in bm.verts if abs(v.co.z) < half})
    z = rows[len(rows) // 2 - 1] if len(rows) % 2 == 0 else rows[len(rows) // 2]
    tol = 1e-4
    row = [e for e in bm.edges if all(abs(v.co.y - y) < tol and abs(v.co.z - z) < tol for v in e.verts)]
    e = min(row, key=lambda e: abs(sum(v.co.x for v in e.verts)))
    C["edges"] = len(bm.edges)
    hover((e.verts[0].co + e.verts[1].co) / 2)


# --- edges ---------------------------------------------------------------------------------------------------------

@step
def s_edge_ctrl_click():
    mods_click()


@step
def s_edge_ctrl_double_click():
    got = invoke(deselect=True)
    _ob, bm = edit()
    off = [e for e in bm.edges if not e.select]
    y = front_y(bm)
    zs = {round(v.co.z, 4) for e in off for v in e.verts}
    check(f"#733: Ctrl+double-click an edge removes its edge loop ({got}, {len(off)} edges off of {C['edges']}, "
          f"a loop round the cube = 12)", len(off) == 12 and len(zs) == 1
          and any(all(abs(v.co.y - y) < 1e-4 for v in e.verts) for e in off))



# --- edges on an n-gon cap's rim: Maya's loop of a rim edge is that edge alone ------------------------------------

@step
def s_rim_scene():
    ob, bm = edit()
    bmesh.ops.delete(bm, geom=list(bm.verts), context='VERTS')
    bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=2.0, radius2=2.0, depth=4.0)
    bmesh.update_edit_mesh(ob.data)
    select_all((False, True, False))
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        area.spaces.active.region_3d.view_rotation = (0.8660254, 0.5, 0.0, 0.0)   # front, looking down 30 degrees
        bpy.ops.view3d.view_selected()
    ob, bm = edit()
    top = max(v.co.z for v in bm.verts)
    rim = [e for e in bm.edges if all(abs(v.co.z - top) < 1e-4 for v in e.verts)]
    e = min(rim, key=lambda e: sum(v.co.y for v in e.verts))
    C["rim"] = len(rim)
    C["rim_edge"] = sorted(tuple(round(c, 4) for c in v.co) for v in e.verts)
    C["rim_mid"] = (e.verts[0].co + e.verts[1].co) / 2


@step
def s_rim_hover():
    hover(C["rim_mid"])         # a step after the view change, so the view's matrices are the new ones


@step
def s_rim_ctrl_click():
    mods_click()


@step
def s_rim_ctrl_double_click():
    got = invoke(deselect=True)
    _ob, bm = edit()
    off = [sorted(tuple(round(c, 4) for c in v.co) for v in e.verts) for e in bm.edges if not e.select]
    check(f"Ctrl+double-click a cap rim edge removes Maya's loop of it, the edge alone ({got}, off {len(off)}, "
          f"rim {C['rim']})", off == [C["rim_edge"]])


run()
