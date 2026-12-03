"""UV Editor Scale manipulator: the factor follows the drag length, like Maya and the 3D View's Scale drag: 1 plus
the horizontal drag (the drag along V for the V box) over a fixed screen length (SCALE_PX at UI scale 1
and the default manipulator size), wherever the handle was grabbed; a middle drag up or down changes nothing, a middle drag
to the left shrinks."""

import os
import sys
from importlib import import_module

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, run, setup, step, load_maya_layout  # noqa: E402

GUI_TIMEOUT = 300
C = {}
N = 4
STEPS = 6
SCALE_PX = 113.5


def mod(name):
    return import_module(MODULE + name)


def uv_window():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == 'IMAGE_EDITOR' and a.ui_type == 'UV':
                return w, a, next(r for r in a.regions if r.type == 'WINDOW')
    return None, None, None


def in_uv(fn):
    w, a, r = uv_window()
    with bpy.context.temp_override(window=w, area=a, region=r):
        return fn()


def grid():
    return bpy.data.objects[C["grid"]]


def all_uvs():
    b = bmesh.from_edit_mesh(grid().data)
    lay = b.loops.layers.uv.active
    return [tuple(l[lay].uv) for f in b.faces for l in f.loops]


def set_all_uvs(vals):
    b = bmesh.from_edit_mesh(grid().data)
    lay = b.loops.layers.uv.active
    i = 0
    for f in b.faces:
        for l in f.loops:
            l[lay].uv = vals[i]
            i += 1
    bmesh.update_edit_mesh(grid().data)


def length_px():
    prefs = bpy.context.preferences
    return SCALE_PX * prefs.view.ui_scale * prefs.view.gizmo_size / 75.0 * mod(".ui.manipulator").SIZE[0]


def handle_px(frac):
    um = mod(".ui.uv_manipulator")

    def get():
        cx, cy = um.center_px(bpy.context, um.selected_uv_bounds(bpy.context))
        return cx, cy, um.length_px(bpy.context)
    cx, cy, length = in_uv(get)
    _w, _a, r = uv_window()
    return r.x + cx + length * frac, r.y + cy


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_grid():
    from sim import view3d
    area, r = view3d()
    with bpy.context.temp_override(window=bpy.context.window_manager.windows[0], area=area, region=r):
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=N, y_subdivisions=N, size=2.0)
        C["grid"] = bpy.context.active_object.name
        bpy.ops.object.mode_set(mode='EDIT')
    mod(".switch").append_workspace(bpy.context.window_manager.windows[0], "UV Editing")


@step
def s_wait():
    pass


@step
def s_frame():
    _w, a, _r = uv_window()
    in_uv(lambda: bpy.ops.image.view_all(fit_view=True))
    ts = bpy.context.scene.tool_settings
    ts.use_uv_select_sync = True
    ts.mesh_select_mode = (False, False, True)
    ts.use_snap_uv = False
    a.spaces.active.pivot_point = 'BOUNDING_BOX_CENTER'
    b = bmesh.from_edit_mesh(grid().data)
    for el in (*b.verts, *b.edges, *b.faces):
        el.select = False
    f = max(b.faces, key=lambda f: -abs(f.calc_center_median().x) - abs(f.calc_center_median().y))
    f.select = True
    b.select_flush_mode()
    bmesh.update_edit_mesh(grid().data)
    C["uvs0"] = all_uvs()
    in_uv(lambda: bpy.ops.wm.tool_set_by_id(name="builtin.scale", space_type='IMAGE_EDITOR'))


def factors(box):
    s, e = box["start"], box["end"]
    moved = [i for i in range(len(s)) if abs(s[i][0] - e[i][0]) + abs(s[i][1] - e[i][1]) > 1e-7]
    if not moved:
        return 1.0, 1.0
    picked = [i for i in range(len(s)) if any(abs(s[i][0] - s[j][0]) + abs(s[i][1] - s[j][1]) < 1e-9 for j in moved)]

    def span(pts, k):
        return max(p[k] for p in pts) - min(p[k] for p in pts)
    p0 = [s[i] for i in picked]
    p1 = [e[i] for i in picked]
    return span(p1, 0) / span(p0, 0), span(p1, 1) / span(p0, 1)


def case(name, button, start, d, want_u, want_v):
    box = C.setdefault(name, {})

    def prepare():
        set_all_uvs(C["uvs0"])
        box["p"] = start()
        ev('MOUSEMOVE', 'NOTHING', x=int(box["p"][0]), y=int(box["p"][1]))

    def press():
        box["start"] = all_uvs()
        ev(button, 'PRESS', x=int(box["p"][0]), y=int(box["p"][1]))

    def mover(i):
        def fn():
            dx, dy = d()
            ev('MOUSEMOVE', 'NOTHING', x=int(box["p"][0] + dx * i / STEPS), y=int(box["p"][1] + dy * i / STEPS))
        return fn

    def release():
        dx, dy = d()
        ev(button, 'RELEASE', x=int(box["p"][0] + dx), y=int(box["p"][1] + dy))

    def done():
        box["end"] = all_uvs()
        fu, fv = factors(box)
        check(f"{name}: U factor {fu:.3f} (want {want_u})", abs(fu - want_u) < 0.03)
        check(f"{name}: V factor {fv:.3f} (want {want_v})", abs(fv - want_v) < 0.03)

    for fn in [lambda: None, lambda: None, prepare, lambda: None, press] + [mover(i) for i in range(1, STEPS + 1)] \
            + [release, done]:
        step(fn)


def beside():
    um = mod(".ui.uv_manipulator")

    def get():
        return um.center_px(bpy.context, um.selected_uv_bounds(bpy.context))
    cx, cy = in_uv(get)
    _w, _a, r = uv_window()
    return r.x + cx + 60, r.y + cy - 150


case("u_box_near", 'LEFTMOUSE', lambda: handle_px(0.95), lambda: (length_px() * 0.5, 12), 1.5, 1.0)
case("u_box_mid", 'LEFTMOUSE', lambda: handle_px(0.85), lambda: (length_px() * 0.5, -12), 1.5, 1.0)
case("mmb_right", 'MIDDLEMOUSE', beside, lambda: (length_px() * 0.5, 30), 1.5, 1.5)
case("mmb_up", 'MIDDLEMOUSE', beside, lambda: (0, 90), 1.0, 1.0)
case("mmb_left", 'MIDDLEMOUSE', beside, lambda: (-length_px() * 0.5, 0), 0.5, 0.5)

run()
