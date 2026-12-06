"""In a real UI (#602): a 4 x 4 grid -> UV > UV Editor -> face mode, one face selected -> LMB drag that starts on the
selected face draws a marquee and selects the faces inside it (like Maya's Pick/Marquee), the UVs stay where they
are; a drag from empty space selects too. The Maya keys C (snap to curves) and D (pivot) pressed over the UV Editor
leave the select tool on, so a drag still draws a marquee (Blender's tool keys there switch to the Cursor / Annotate
tool, whose drag moves the 2D cursor or draws)."""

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


def to_win(u, v):
    _w, _a, r = uv_window()
    x, y = r.view2d.view_to_region(u, v, clip=False)
    return r.x + x, r.y + y


def uvs():
    b = bmesh.from_edit_mesh(grid().data)
    lay = b.loops.layers.uv.active
    return [tuple(round(c, 5) for c in l[lay].uv) for f in b.faces for l in f.loops]


def selected_faces():
    b = bmesh.from_edit_mesh(grid().data)
    return sorted(f.index for f in b.faces if f.select)


def face_at(b, u, v):
    lay = b.loops.layers.uv.active
    for f in b.faces:
        us = [l[lay].uv.x for l in f.loops]
        vs = [l[lay].uv.y for l in f.loops]
        if min(us) < u < max(us) and min(vs) < v < max(vs):
            return f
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
def s_select_face():
    w, a, r = uv_window()
    check("a UV Editor window", a is not None)
    if a is None:
        return
    with bpy.context.temp_override(window=w, area=a, region=r):
        bpy.ops.image.view_all(fit_view=True)
        tool = bpy.context.workspace.tools.from_space_image_mode('UV', create=False)
    C["tool"] = tool.idname if tool else ""
    ts = bpy.context.scene.tool_settings
    C["sync0"] = ts.use_uv_select_sync
    ts.use_uv_select_sync = True
    ts.mesh_select_mode = (False, False, True)
    b = bmesh.from_edit_mesh(grid().data)
    for el in (*b.verts, *b.edges, *b.faces):
        el.select = False
    f = face_at(b, 0.375, 0.375)
    f.select_set(True)
    bmesh.update_edit_mesh(grid().data)
    C["sel0"] = selected_faces()
    C["uv0"] = uvs()
    a.tag_redraw()


@step
def s_drag_from_selected():
    x0, y0 = to_win(0.375, 0.375)          # on the selected face
    x1, y1 = to_win(0.9, 0.9)              # over the faces up and right
    C["drag"] = (x0, y0, x1, y1)
    uv_ev('MOUSEMOVE', 'NOTHING', x0, y0)
    uv_ev('LEFTMOUSE', 'PRESS', x0, y0)
    for i in range(1, 9):
        uv_ev('MOUSEMOVE', 'NOTHING', x0 + (x1 - x0) * i // 8, y0 + (y1 - y0) * i // 8)


@step
def s_release():
    _x0, _y0, x1, y1 = C["drag"]
    uv_ev('LEFTMOUSE', 'RELEASE', x1, y1)


@step
def s_check():
    moved = uvs() != C["uv0"]
    sel = selected_faces()
    check(f"active UV tool {C['tool']!r}, UV Sync after opening {C['sync0']}", True)
    check(f"drag from the selected face does not move the UVs (moved {moved})", not moved)
    check(f"it draws a marquee: the faces inside it are selected ({C['sel0']} -> {sel})",
          len(sel) >= 4 and sel != C["sel0"])
    x, y = key_point()
    uv_ev('MOUSEMOVE', 'NOTHING', x, y)
    for k in ('C', 'D'):
        uv_ev(k, 'PRESS', x, y)
        uv_ev(k, 'RELEASE', x, y)


def key_point():
    """Inside the UV Editor's view, in empty space below left of the UVs."""
    _w, _a, r = uv_window()
    return r.x + 30, r.y + 30


def active_tool():
    w, a, r = uv_window()
    with bpy.context.temp_override(window=w, area=a, region=r):
        tool = bpy.context.workspace.tools.from_space_image_mode('UV', create=False)
    return tool.idname if tool else ""


@step
def s_keys_check():
    C["tool_after_keys"] = active_tool()
    check(f"C and D over the UV Editor keep the select tool ({C['tool']!r} -> {C['tool_after_keys']!r})",
          C["tool_after_keys"] == C["tool"])
    b = bmesh.from_edit_mesh(grid().data)
    for f in b.faces:
        f.select_set(False)
    bmesh.update_edit_mesh(grid().data)
    C["uv1"] = uvs()
    _w, _a, r = uv_window()
    x0, y0 = r.x + 12, r.y + 12             # empty space below left of the UVs
    x1, y1 = to_win(0.6, 0.6)
    C["drag2"] = (x0, y0, x1, y1)
    uv_ev('MOUSEMOVE', 'NOTHING', x0, y0)
    uv_ev('LEFTMOUSE', 'PRESS', x0, y0)
    for i in range(1, 9):
        uv_ev('MOUSEMOVE', 'NOTHING', x0 + (x1 - x0) * i // 8, y0 + (y1 - y0) * i // 8)


@step
def s_release2():
    _x0, _y0, x1, y1 = C["drag2"]
    uv_ev('LEFTMOUSE', 'RELEASE', x1, y1)


@step
def s_check2():
    sel = selected_faces()
    check(f"after C / D a drag from empty space still selects the faces inside ({sel})", len(sel) >= 4)
    check("... and moves no UV", uvs() == C["uv1"])
    b = bmesh.from_edit_mesh(grid().data)
    for f in b.faces:
        f.select_set(False)
    face_at(b, 0.875, 0.875).select_set(True)          # one face up right: the manipulator sits there
    bmesh.update_edit_mesh(grid().data)
    x, y = key_point()
    uv_ev('MOUSEMOVE', 'NOTHING', x, y)
    uv_ev('W', 'PRESS', x, y)                            # Maya Move tool


@step
def s_w_release():
    uv_ev('W', 'RELEASE', *key_point())


@step
def s_move_tool():
    import sim
    C.setdefault("wait_w", 0)
    if active_tool() != "builtin.move" and C["wait_w"] < 10:
        C["wait_w"] += 1
        sim._steps.insert(0, s_move_tool)
        return
    C["move_tool"] = active_tool()
    C["uv2"] = uvs()
    _w, _a, r = uv_window()
    x0, y0 = r.x + 12, r.y + 12
    x1, y1 = to_win(0.6, 0.6)
    C["drag3"] = (x0, y0, x1, y1)
    uv_ev('MOUSEMOVE', 'NOTHING', x0, y0)
    uv_ev('LEFTMOUSE', 'PRESS', x0, y0)
    for i in range(1, 9):
        uv_ev('MOUSEMOVE', 'NOTHING', x0 + (x1 - x0) * i // 8, y0 + (y1 - y0) * i // 8)


@step
def s_release3():
    _x0, _y0, x1, y1 = C["drag3"]
    uv_ev('LEFTMOUSE', 'RELEASE', x1, y1)


@step
def s_check3():
    sel = selected_faces()
    moved = uvs() != C["uv2"]
    check(f"W: the Move tool ({C['move_tool']!r})", C["move_tool"] == "builtin.move")
    check(f"with the Move tool a drag from empty space moves no UV (moved {moved})", not moved)
    check(f"... and draws a marquee: the faces inside it are selected ({sel})", len(sel) >= 4 and 15 not in sel)


run()
