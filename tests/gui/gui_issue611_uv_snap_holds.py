"""In a real UI: a grid -> UV > UV Editor, Move tool. Over the UV Editor the Maya snap keys snap UVs only while they
are held, like Maya: X = grid, V = UV points, J = step snapping. Releasing the key puts UV snapping back the way it
was, and none of them touches the 3D View's snapping. A held X then moves a UV onto the UV grid."""

import os
import sys
from importlib import import_module

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import check, run, setup, step, view3d, win  # noqa: E402

C = {}
N = 4


def mod(name):
    return import_module(sys.modules["sim"].MODULE + name)


def grid():
    return bpy.data.objects[C["grid"]]


def uv_window():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.ui_type == 'UV':
                return w, a, next(r for r in a.regions if r.type == 'WINDOW')
    return None, None, None


def uv_ev(type, value, x, y, **kw):
    down = sys.modules["sim"]._down
    if value == 'PRESS':
        down.add(type)
    elif value == 'RELEASE':
        down.discard(type)
    w, _a, _r = uv_window()
    w.event_simulate(type=type, value=value, x=x, y=y, **kw)


def key_point():
    _w, _a, r = uv_window()
    return r.x + 30, r.y + 30


def to_win(u, v):
    _w, _a, r = uv_window()
    x, y = r.view2d.view_to_region(u, v, clip=False)
    return r.x + x, r.y + y


def snap_state():
    ts = bpy.context.scene.tool_settings
    return {"uv": ts.use_snap_uv, "uv_elements": set(ts.snap_uv_element), "3d": ts.use_snap,
            "3d_elements": set(ts.snap_elements)}


def active_tool():
    w, a, r = uv_window()
    with bpy.context.temp_override(window=w, area=a, region=r):
        tool = bpy.context.workspace.tools.from_space_image_mode('UV', create=False)
    return tool.idname if tool else ""


def corner_uv():
    b = bmesh.from_edit_mesh(grid().data)
    lay = b.loops.layers.uv.active
    v = C["vert"]
    for f in b.faces:
        for lp in f.loops:
            if lp.vert.index == v:
                return tuple(lp[lay].uv)
    return None


@step
def s_setup():
    setup()
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        if bpy.context.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        for ob in list(bpy.data.objects):
            ob.select_set(False)
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=N, y_subdivisions=N, size=2.0)
        C["grid"] = bpy.context.active_object.name
        import sim
        sim.uv_edit_mode()
        mod(".marking.modal").run_action(bpy.context, mod(".ui.menu_map").MAP["UV/UV Editor"])


@step
def s_wait_uv_window():
    import sim
    C.setdefault("wait_uv", 0)
    if uv_window()[1] is None and C["wait_uv"] < 15:
        C["wait_uv"] += 1
        sim._steps.insert(0, s_wait_uv_window)


@step
def s_prepare():
    w, a, r = uv_window()
    check("a UV Editor window", a is not None)
    if a is None:
        return
    with bpy.context.temp_override(window=w, area=a, region=r):
        bpy.ops.image.view_all(fit_view=True)
    ts = bpy.context.scene.tool_settings
    ts.use_uv_select_sync = True
    ts.mesh_select_mode = (True, False, False)
    ts.use_snap = False
    ts.use_snap_uv = False
    ts.snap_uv_element = {'INCREMENT'}
    b = bmesh.from_edit_mesh(grid().data)
    for el in (*b.verts, *b.edges, *b.faces):
        el.select = False
    # the inner vertex nearest UV (0.5, 0.5) moves by a free amount first, so it sits off the grid
    lay = b.loops.layers.uv.active
    best = min(((lp.vert, lp) for f in b.faces for lp in f.loops),
               key=lambda p: (p[1][lay].uv - __import__("mathutils").Vector((0.5, 0.5))).length)
    vert = best[0]
    for lp in vert.link_loops:
        lp[lay].uv = (0.5 + 0.0137, 0.5 + 0.0219)
    vert.select = True
    C["vert"] = vert.index
    bmesh.update_edit_mesh(grid().data)
    C["before"] = snap_state()
    x, y = key_point()
    uv_ev('MOUSEMOVE', 'NOTHING', x, y)
    uv_ev('W', 'PRESS', x, y)


@step
def s_w_release():
    uv_ev('W', 'RELEASE', *key_point())


def hold_case(key, element):
    @step
    def s_press():
        import sim
        C.setdefault("wait_w", 0)
        if active_tool() != "builtin.move" and C["wait_w"] < 10:
            C["wait_w"] += 1
            sim._steps.insert(0, s_press)
            return
        uv_ev(key, 'PRESS', *key_point())

    @step
    def s_held():
        st = snap_state()
        C[key + "_held"] = st
        check(f"{key} held over the UV Editor: UV snapping on with {element} ({st})",
              st["uv"] and st["uv_elements"] == {element})
        check(f"{key} held: the 3D View's snapping is left alone", st["3d"] == C["before"]["3d"]
              and st["3d_elements"] == C["before"]["3d_elements"])
        check(f"{key} held: the Move tool stays ({active_tool()!r})", active_tool() == "builtin.move")
        uv_ev(key, 'RELEASE', *key_point())

    @step
    def s_released():
        st = snap_state()
        check(f"{key} released: UV and 3D snapping back as before ({st})", st == C["before"])


for _key, _element in (("X", 'GRID'), ("V", 'VERTEX'), ("J", 'INCREMENT')):
    hold_case(_key, _element)


@step
def s_drag_with_x():
    C["uv0"] = corner_uv()
    uv_ev('X', 'PRESS', *key_point())
    x0, y0 = to_win(*C["uv0"])              # the Move manipulator's centre sits on the selected UV
    x1, y1 = to_win(C["uv0"][0] + 0.0917, C["uv0"][1] + 0.0733)
    C["drag"] = (x0, y0, x1, y1)
    uv_ev('MOUSEMOVE', 'NOTHING', x0, y0)


@step
def s_drag_press():
    x0, y0, x1, y1 = C["drag"]
    uv_ev('LEFTMOUSE', 'PRESS', x0, y0)
    for i in range(1, 9):
        uv_ev('MOUSEMOVE', 'NOTHING', x0 + (x1 - x0) * i // 8, y0 + (y1 - y0) * i // 8)


@step
def s_drag_release():
    _x0, _y0, x1, y1 = C["drag"]
    uv_ev('LEFTMOUSE', 'RELEASE', x1, y1)


@step
def s_x_release():
    C["uv1"] = corner_uv()
    uv_ev('X', 'RELEASE', *key_point())


def on_grid(c):
    return min(abs(c * k - round(c * k)) for k in (4, 8, 10, 16, 20, 40, 80)) < 1e-4


@step
def s_check_drag():
    u0, v0 = C["uv0"]
    u1, v1 = C["uv1"]
    check(f"X held + drag on the Move manipulator: the UV moved ({u0:.4f}, {v0:.4f}) -> ({u1:.4f}, {v1:.4f})",
          abs(u1 - u0) + abs(v1 - v0) > 1e-3)
    check(f"... and lands on the UV grid ({u1:.4f}, {v1:.4f})", on_grid(u1) and on_grid(v1))
    st = snap_state()
    check(f"after X: UV and 3D snapping back as before ({st})", st == C["before"])


run()
