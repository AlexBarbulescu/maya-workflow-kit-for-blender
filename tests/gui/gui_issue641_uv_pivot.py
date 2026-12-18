"""#641 in a real UI: D / Insert edit the pivot of the UV Editor's manipulator, like Maya.

With the Move tool and D held the U arrow drags the pivot along U and the centre drags it freely; the UVs stay. After D
the manipulator sits on the placed pivot; Ctrl+Z / Shift+Z take each pivot drag back and forward; the Rotate ring
turns the UVs about the pivot; a Move drag takes the pivot along (and Ctrl+Z takes both back); a new UV selection
drops the pivot. X held, or pressed during a pivot drag, puts the pivot on the UV grid point nearest the mouse (every
0.05); J and C leave the drag as it is (the tool stays), and so does V on an arrow; V with the
centre handle puts the pivot on the shown UV nearest the mouse. A middle drag anywhere drags the pivot freely, with
the same snapping. Insert and a short D tap toggle the edit, a click away from the manipulator ends it, and with the
Select tool D does nothing."""

import math
import os
import sys
from importlib import import_module

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, load_maya_layout, run, screenshot, setup, step, tap  # noqa: E402

GUI_TIMEOUT = 600
SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
C = {}
N = 4
STEPS = 8


def mod(name):
    return import_module(MODULE + name)


def um():
    return mod(".ui.uv_manipulator")


def uvp():
    return mod(".operators.uv_pivot")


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


def space():
    return uv_window()[1].spaces.active


def grid():
    return bpy.data.objects[C["grid"]]


def bm():
    return bmesh.from_edit_mesh(grid().data)


def all_uvs():
    b = bm()
    lay = b.loops.layers.uv.active
    return [tuple(l[lay].uv) for f in b.faces for l in f.loops]


def picked_uvs():
    b = bm()
    lay = b.loops.layers.uv.active
    return [Vector(l[lay].uv) for f in b.faces if f.select for l in f.loops]


def same(a, b, eps=1e-6):
    return len(a) == len(b) and all(abs(p[0] - q[0]) + abs(p[1] - q[1]) < eps for p, q in zip(a, b))


def pivot():
    return Vector(mod(".operators.uv_transform").cursor_uv(space()))


def r3(v):
    return tuple(round(x, 4) for x in v)


def centre_px():
    """Window pixels of the manipulator's centre as last drawn."""
    _w, _a, r = uv_window()
    c = um().LAST.get(r.as_pointer())
    return None if c is None else (r.x + c[0], r.y + c[1])


def manip_point(handle, frac=0.6):
    c = centre_px()
    length = in_uv(lambda: um().length_px(bpy.context))
    dx, dy = {'U': (length * frac, 0), 'V': (0, length * frac), 'R': (0, -length)}.get(handle, (0, 0))
    return c[0] + dx, c[1] + dy


def win_xy(u, v):
    _w, _a, r = uv_window()
    x, y = r.view2d.view_to_region(u, v, clip=False)
    return r.x + x, r.y + y


def tool_set(idname):
    in_uv(lambda: bpy.ops.wm.tool_set_by_id(name=idname, space_type='IMAGE_EDITOR'))


def pick_face(index):
    b = bm()
    for el in (*b.verts, *b.edges, *b.faces):
        el.select = False
    b.faces.ensure_lookup_table()
    f = b.faces[index]
    f.select = True
    for v in f.verts:
        v.select = True
    b.select_flush_mode()
    bmesh.update_edit_mesh(grid().data)


def hover_uv():
    _w, _a, r = uv_window()
    ev('MOUSEMOVE', 'NOTHING', x=r.x + int(r.width * 0.9), y=r.y + int(r.height * 0.1))


def drag(name, start, to, button='LEFTMOUSE'):
    def s_aim():
        p = start()
        C[name] = (p, to(p))
        ev('MOUSEMOVE', 'NOTHING', x=int(p[0]), y=int(p[1]))
        ev('MOUSEMOVE', 'NOTHING', x=int(p[0]) + 1, y=int(p[1]))

    def s_press():
        p, _q = C[name]
        ev(button, 'PRESS', x=int(p[0]), y=int(p[1]))

    def mover(i):
        def mv():
            p, q = C[name]
            ev('MOUSEMOVE', 'NOTHING', x=int(p[0] + (q[0] - p[0]) * i / STEPS), y=int(p[1] + (q[1] - p[1]) * i / STEPS))
        return mv

    def s_look():
        w = uv_window()[0]
        C[name + "_ops"] = [op.bl_idname for op in w.modal_operators]

    def s_release():
        _p, q = C[name]
        ev(button, 'RELEASE', x=int(q[0]), y=int(q[1]))

    for fn in (s_aim, s_press, *[mover(i) for i in range(1, STEPS + 1)], s_look, s_release):
        step(fn)


def undo():
    ev('Z', 'PRESS', ctrl=True)
    ev('Z', 'RELEASE', ctrl=True)


def redo():
    ev('LEFT_SHIFT', 'PRESS', shift=True)
    ev('Z', 'PRESS', shift=True)
    ev('Z', 'RELEASE', shift=True)
    ev('LEFT_SHIFT', 'RELEASE')


# --- scene --------------------------------------------------------------------------------------------------------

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
    C["ws"] = mod(".switch").append_workspace(bpy.context.window_manager.windows[0], "UV Editing")
    check("Maya UV Editing workspace", C["ws"] is not None)


@step
def s_wait_ws():
    pass


@step
def s_frame():
    w, a, _r = uv_window()
    check("a UV Editor", w is not None)
    in_uv(lambda: bpy.ops.image.view_all(fit_view=True))
    ts = bpy.context.scene.tool_settings
    ts.use_uv_select_sync = True
    ts.mesh_select_mode = (False, False, True)
    ts.use_snap_uv = False
    a.spaces.active.pivot_point = 'BOUNDING_BOX_CENTER'
    pick_face(5)
    tool_set("builtin.move")
    in_uv(lambda: bpy.ops.ed.undo_push(message="test start"))
    hover_uv()


@step
def s_wait_tool():
    pass


@step
def s_d_press():
    C["uvs0"] = all_uvs()
    C["p0"] = pivot()
    ev('D', 'PRESS')


@step
def s_d_held():
    check("D held in the UV Editor starts the pivot edit", uvp().EDIT.on)
    check(f"the Pivot Point is the 2D cursor ({space().pivot_point})", space().pivot_point == 'CURSOR')
    b = in_uv(lambda: um().selected_uv_bounds(bpy.context))
    mid = Vector(((b[0] + b[2]) / 2, (b[1] + b[3]) / 2))
    check(f"the pivot starts on the selection's centre ({r3(pivot())} vs {r3(mid)})", (pivot() - mid).length < 1e-5)
    C["p0"] = pivot()
    if SHOTS:
        screenshot(os.path.join(SHOTS, "gui_issue641_uv_d_held.png"))


drag("pivU", lambda: manip_point('U'), lambda p: (p[0] + 70, p[1] + 25))


@step
def s_pivu():
    d = pivot() - C["p0"]
    check(f"the U arrow drags the pivot along U {r3(d)} ({C['pivU_ops']})", d.x > 0.02 and abs(d.y) < 1e-6)
    check("the UVs stay (U arrow)", same(all_uvs(), C["uvs0"]))
    C["p1"] = pivot()


drag("pivC", lambda: manip_point('C'), lambda p: (p[0] + 30, p[1] + 40))


@step
def s_pivc():
    d = pivot() - C["p1"]
    check(f"the centre drags the pivot freely {r3(d)}", d.x > 0.01 and d.y > 0.01)
    check("the UVs stay (centre)", same(all_uvs(), C["uvs0"]))
    C["p2"] = pivot()
    ev('D', 'RELEASE')


@step
def s_released():
    check(f"D released: the placed pivot stays ({space().pivot_point}, custom {uvp().EDIT.custom})",
          not uvp().EDIT.on and uvp().EDIT.custom and space().pivot_point == 'CURSOR')


@step
def s_redraw():
    pass


@step
def s_drawn():
    c = centre_px()
    want = win_xy(*C["p2"])
    check(f"the manipulator sits on the placed pivot ({c} vs {want})",
          c is not None and abs(c[0] - want[0]) < 1.5 and abs(c[1] - want[1]) < 1.5)
    if SHOTS:
        screenshot(os.path.join(SHOTS, "gui_issue641_uv_placed.png"))
    undo()


@step
def s_undo1():
    check(f"Ctrl+Z takes the centre drag back ({r3(pivot())} vs {r3(C['p1'])})", (pivot() - C["p1"]).length < 1e-6)
    undo()


@step
def s_undo2():
    check(f"Ctrl+Z again takes the U drag back ({r3(pivot())} vs {r3(C['p0'])})", (pivot() - C["p0"]).length < 1e-6)
    check("the UVs stay (undo)", same(all_uvs(), C["uvs0"]))
    redo()


@step
def s_redo1():
    check(f"Shift+Z brings the U drag forward ({r3(pivot())} vs {r3(C['p1'])})", (pivot() - C["p1"]).length < 1e-6)
    redo()


@step
def s_redo2():
    check(f"Shift+Z brings the centre drag forward ({r3(pivot())} vs {r3(C['p2'])})", (pivot() - C["p2"]).length < 1e-6)
    C["sel0"] = picked_uvs()
    tool_set("builtin.rotate")


@step
def s_wait_rot():
    pass


drag("ring", lambda: manip_point('R'), lambda p: (p[0] + 80, p[1] + 30))


@step
def s_rotated():
    now = picked_uvs()
    p = pivot()
    turned = max((a - b).length for a, b in zip(now, C["sel0"]))
    kept = max(abs((a - p).length - (b - p).length) for a, b in zip(now, C["sel0"]))
    check(f"the Rotate ring turns the UVs ({turned:.4f}) ({C['ring_ops']})", turned > 0.01)
    check(f"... about the placed pivot (distance change {kept:.7f})", kept < 1e-5)
    check("... which stays", (p - C["p2"]).length < 1e-6)
    C["sel1"] = picked_uvs()
    tool_set("builtin.move")


@step
def s_wait_move():
    pass


drag("moveU", lambda: manip_point('U'), lambda p: (p[0] + 60, p[1]))


@step
def s_moved():
    d = picked_uvs()[0] - C["sel1"][0]
    check(f"a Move drag moves the UVs {r3(d)}", d.x > 0.02)
    check(f"... and takes the pivot along ({r3(C['p2'])} -> {r3(pivot())})", (pivot() - (C["p2"] + d)).length < 1e-5)
    undo()


@step
def s_move_undone():
    check("Ctrl+Z takes the UVs back", same(picked_uvs(), C["sel1"]))
    check(f"... and the pivot ({r3(pivot())} vs {r3(C['p2'])})", (pivot() - C["p2"]).length < 1e-6)
    pick_face(10)


@step
def s_wait_sel():
    pass


@step
def s_wait_sel2():
    pass


@step
def s_newsel():
    check(f"a new UV selection drops the pivot ({space().pivot_point}, custom {uvp().EDIT.custom})",
          not uvp().EDIT.custom and space().pivot_point == 'BOUNDING_BOX_CENTER')
    hover_uv()
    tap('INSERT')


@step
def s_insert_on():
    check("Insert toggles the pivot edit on", uvp().EDIT.on and uvp().EDIT.toggled)
    tap('INSERT')


@step
def s_insert_off():
    check("Insert again ends it", not uvp().EDIT.on)
    tap('D')


@step
def s_tap_on():
    check("a short D tap toggles the pivot edit on", uvp().EDIT.on and uvp().EDIT.toggled)
    tap('D')


@step
def s_tap_off():
    check("D again ends it", not uvp().EDIT.on)
    tap('INSERT')


@step
def s_click_away_on():
    check("Insert on again", uvp().EDIT.on)
    x, y = win_xy(1.35, 1.35)
    ev('MOUSEMOVE', 'NOTHING', x=int(x), y=int(y))
    ev('LEFTMOUSE', 'PRESS', x=int(x), y=int(y))
    ev('LEFTMOUSE', 'RELEASE', x=int(x), y=int(y))


@step
def s_clicked_away():
    check("a click away from the manipulator ends the pivot edit", not uvp().EDIT.on)
    pick_face(5)
    tool_set("builtin.select_box")
    hover_uv()


@step
def s_select_tool():
    ev('D', 'PRESS')


@step
def s_select_tool_d():
    check("with the Select tool D does nothing", not uvp().EDIT.on)
    ev('D', 'RELEASE')


@step
def s_back():
    tool_set("builtin.move")
    pick_face(5)
    hover_uv()


def snap_step():
    return mod(".ui.uv_grid").snap_step()


def uv_at(p):
    _w, _a, r = uv_window()
    return Vector(r.view2d.region_to_view(p[0] - r.x, p[1] - r.y))


def on_grid(x, step):
    k = x / step
    return abs(k - round(k)) < 1e-4


def tool_id():
    return in_uv(lambda: bpy.context.workspace.tools.from_space_image_mode('UV', create=False).idname)


def snap_case(tag, key, when, handle='U', target=None):
    """A pivot drag of ``handle`` ('U', 'C' = the centre, 'M' = a middle drag from an empty spot) with ``key`` held
    from before the press ('before') or pressed at mid drag ('during'); ``target`` (a UV) = the drag ends 4 px beside
    that UV."""
    button = 'MIDDLEMOUSE' if handle == 'M' else 'LEFTMOUSE'

    @step
    def s_d():
        ev('D', 'PRESS')

    @step
    def s_key():
        C[tag + "_p0"] = pivot()
        C[tag + "_uvs"] = all_uvs()
        if when == 'before':
            ev(key, 'PRESS')

    def s_aim():
        if handle == 'M':
            p = win_xy(0.9, 0.1)                     # away from the manipulator
        else:
            p = manip_point(handle)
        if target is None:
            C[tag] = (p, (p[0] + 77, p[1] - 6))
        else:
            t = win_xy(*target)
            C[tag] = (p, (t[0] + 3, t[1] - 3))
        ev('MOUSEMOVE', 'NOTHING', x=int(p[0]), y=int(p[1]))
        ev('MOUSEMOVE', 'NOTHING', x=int(p[0]) + 1, y=int(p[1]))

    def s_press():
        p, _q = C[tag]
        ev(button, 'PRESS', x=int(p[0]), y=int(p[1]))

    def mover(i):
        def mv():
            p, q = C[tag]
            if i == STEPS // 2 and when == 'during':
                ev(key, 'PRESS', x=int(p[0] + (q[0] - p[0]) * i / STEPS), y=int(p[1]))
            ev('MOUSEMOVE', 'NOTHING', x=int(p[0] + (q[0] - p[0]) * i / STEPS), y=int(p[1] + (q[1] - p[1]) * i / STEPS))
        return mv

    def s_look():
        C[tag + "_mid"] = pivot()
        C[tag + "_tool"] = tool_id()
        C[tag + "_on"] = uvp().EDIT.on

    def s_release():
        _p, q = C[tag]
        ev(button, 'RELEASE', x=int(q[0]), y=int(q[1]))
        ev(key, 'RELEASE', x=int(q[0]), y=int(q[1]))
        ev('D', 'RELEASE', x=int(q[0]), y=int(q[1]))

    for fn in (s_aim, s_press, *[mover(i) for i in range(1, STEPS + 1)], s_look, s_release):
        step(fn)

    @step
    def s_check():
        p0, now = C[tag + "_p0"], pivot()
        st = snap_step()
        p, q = C[tag]
        check(f"{tag}: the tool stays Move and the pivot edit on during the drag ({C[tag + '_tool']})",
              C[tag + "_tool"] == "builtin.move" and C[tag + "_on"])
        check(f"{tag}: the UVs stay", same(all_uvs(), C[tag + "_uvs"]))
        check(f"{tag}: snapping off after the keys", not bpy.context.scene.tool_settings.use_snap_uv)
        if key == 'V' and handle in ('C', 'M'):
            check(f"{tag}: V with a free drag puts the pivot on the UV beside the mouse ({r3(now)} vs "
                  f"{target})", abs(now.x - target[0]) < 1e-6 and abs(now.y - target[1]) < 1e-6)
            undo()
            return
        mouse = uv_at(q)
        if key == 'X':
            check(f"{tag}: X puts the pivot on the U grid point nearest the mouse ({now.x:.5f}, step {st:.5f}, mouse "
                  f"{mouse.x:.5f})", on_grid(now.x, st) and abs(now.x - mouse.x) <= st / 2 + 1e-6)
            if handle != 'U':
                check(f"{tag}: and on the V grid point nearest the mouse ({now.y:.5f}, mouse {mouse.y:.5f})",
                      on_grid(now.y, st) and abs(now.y - mouse.y) <= st / 2 + 1e-6)
        else:
            want = p0 + (mouse - uv_at(p))
            check(f"{tag}: {key} leaves the pivot drag as it is ({r3(now)} vs {r3(want)})",
                  abs(now.x - want.x) < 1e-3 and (handle == 'U' or abs(now.y - want.y) < 1e-3))
        if handle == 'U':
            check(f"{tag}: along U only", abs(now.y - p0.y) < 1e-6)
        undo()

    @step
    def s_undone():
        check(f"{tag}: Ctrl+Z takes the drag back", (pivot() - C[tag + "_p0"]).length < 1e-6)


snap_case("x_before", 'X', 'before')
snap_case("x_during", 'X', 'during')
snap_case("j_before", 'J', 'before')
snap_case("v_before", 'V', 'before')
snap_case("v_centre", 'V', 'before', handle='C', target=(1.0, 0.25))
snap_case("v_centre_during", 'V', 'during', handle='C', target=(0.0, 0.75))
# #740: X on the centre handle, the middle drag anywhere (free, X, V) and C (no snapping, the tool stays)
snap_case("x_centre", 'X', 'before', handle='C')
snap_case("mmb_free", 'J', 'before', handle='M')
snap_case("mmb_x", 'X', 'before', handle='M')
snap_case("mmb_x_during", 'X', 'during', handle='M')
snap_case("mmb_v", 'V', 'before', handle='M', target=(0.5, 0.75))
snap_case("c_centre", 'C', 'before', handle='C')
snap_case("c_arrow", 'C', 'before')


run()
