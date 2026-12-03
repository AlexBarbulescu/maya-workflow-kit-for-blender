"""In a real UI (#603): a cube -> UV > UV Editor -> back to object mode -> the UV Editor still shows the cube's UVs
(the kit draws them at full strength; screenshot) -> RMB in the UV Editor opens its component marking menu (Face /
Edge / UV / Vertex / UV Shell) -> release on UV -> edit mode with the UV component, like Maya."""

import os
import sys
from importlib import import_module

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import check, run, setup, step, view3d, win  # noqa: E402

SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
C = {}


def mod(name):
    return import_module(sys.modules["sim"].MODULE + name)


def uv_window():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.ui_type == 'UV':
                return w, a, next(r for r in a.regions if r.type == 'WINDOW')
    return None, None, None


def shot(name, window=None):
    if SHOTS:
        with bpy.context.temp_override(window=window or win()):
            bpy.ops.screen.screenshot(filepath=os.path.join(SHOTS, name))


def uv_ev(type, value, x, y, **kw):
    down = sys.modules["sim"]._down
    if value == 'PRESS':
        down.add(type)
    elif value == 'RELEASE':
        down.discard(type)
    w, _a, _r = uv_window()
    w.event_simulate(type=type, value=value, x=x, y=y, **kw)


def session():
    return mod(".marking.draw").ACTIVE.get("session")


def redraw_all():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            a.tag_redraw()


def again(fn, cond, limit=15):
    import sim
    C.setdefault(fn.__name__, 0)
    if not cond() and C[fn.__name__] < limit:
        C[fn.__name__] += 1
        sim._steps.insert(0, fn)
        redraw_all()
        return True
    return False


@step
def s_setup():
    setup()
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        if bpy.context.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        for ob in list(bpy.data.objects):
            ob.select_set(False)
        bpy.ops.mesh.primitive_cube_add()
        C["cube"] = bpy.context.active_object.name
        mod(".marking.modal").run_action(bpy.context, mod(".ui.menu_map").MAP["UV/UV Editor"])


@step
def s_wait_uv_window():
    if again(s_wait_uv_window, lambda: uv_window()[1] is not None):
        return
    w, a, r = uv_window()
    check("a UV Editor window", a is not None)
    with bpy.context.temp_override(window=w, area=a, region=r):
        bpy.ops.image.view_all(fit_view=True)
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.object.mode_set(mode='OBJECT')
    a.tag_redraw()


@step
def s_drawn():
    _w, _a, r = uv_window()
    drawn = mod(".ui.uv_object_mode").LAST
    if again(s_drawn, lambda: drawn.get(r.as_pointer())):
        return
    check(f"object mode ({bpy.context.mode}): the UV Editor draws the selected cube's UVs ({drawn.get(r.as_pointer())})",
          bpy.context.mode == 'OBJECT' and drawn.get(r.as_pointer()) == 1)
    w, _a, _r = uv_window()
    shot("gui_issue603_object_mode.png", w)
    x, y = C["c"] = (r.x + r.width // 2, r.y + r.height // 2)
    uv_ev('MOUSEMOVE', 'NOTHING', x, y)
    uv_ev('RIGHTMOUSE', 'PRESS', x, y)


@step
def s_menu():
    s = session()
    name = getattr(s.stack[0][0].sub, "name", None) if s is not None else None
    check(f"RMB in the UV Editor in object mode opens the component menu (got {name})", name == "UV_EDITOR_RMB")
    if s is None:
        return
    ring = {k: it.label for k, it in s.layout.radial.items()}
    check(f"ring Face / Edge / UV / Vertex / UV Shell ({ring})",
          ring == {"S": "Face", "N": "Edge", "E": "UV", "W": "Vertex", "NW": "UV Shell"})
    w, _a, _r = uv_window()
    shot("gui_issue603_menu.png", w)
    item = s.layout.radial.get("E")
    box = item.rect
    x = C["c"][0] + int(s.center[0] - s.press[0] + (box[0] + box[2]) / 2)
    y = C["c"][1] + int(s.center[1] - s.press[1] + (box[1] + box[3]) / 2)
    C["release"] = (x, y)
    uv_ev('MOUSEMOVE', 'NOTHING', x, y)


@step
def s_release():
    uv_ev('RIGHTMOUSE', 'RELEASE', *C["release"])
    redraw_all()


@step
def s_uv_mode():
    if again(s_uv_mode, lambda: bpy.context.mode == 'EDIT_MESH'):
        return
    ts = bpy.context.scene.tool_settings
    check(f"UV picks the UV component: edit mode, UV Sync off ({bpy.context.mode}, {ts.use_uv_select_sync})",
          bpy.context.mode == 'EDIT_MESH' and not ts.use_uv_select_sync)
    check("menu closed", session() is None)


run()
