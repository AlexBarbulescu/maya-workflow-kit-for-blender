"""In a real UI (#742): a 4 x 4 grid -> UV > UV Editor -> one edge selected -> Shift+RMB opens the UV Editor's edge
editing marking menu -> release on Optimize (east) with Shift still held -> Optimize runs with its saved options, its
option box (Optimize UVs Options) does not open."""

import os
import sys
from importlib import import_module

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import check, run, setup, step, view3d, win  # noqa: E402

C = {"box": [], "ran": []}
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


def uv_ev(type, value, x=None, y=None, **kw):
    """sim.ev for the UV Editor window (keeps sim's simulated key state: the menu engine reads it)."""
    down = sys.modules["sim"]._down
    if value == 'PRESS':
        down.add(type)
    elif value == 'RELEASE':
        down.discard(type)
    w, _a, _r = uv_window()
    if x is None:
        x, y = C["uvpos"]
    C["uvpos"] = (x, y)
    w.event_simulate(type=type, value=value, x=x, y=y, **kw)


def centre():
    _w, _a, r = uv_window()
    return r.x + r.width // 2, r.y + r.height // 2


def session():
    return mod(".marking.draw").ACTIVE.get("session")


def spy():
    """Record option box opens (without opening one) and Optimize runs."""
    box_cls = mod(".ui.menu_sets").ALLSET_OT_menu_option_box
    opt_cls = mod(".operators.uv_optimize").ALLSET_OT_uv_optimize
    run_optimize = opt_cls.execute

    def box(self, context):
        C["box"].append(self.item)
        return {'FINISHED'}

    def optimize(self, context):
        C["ran"].append(True)
        return run_optimize(self, context)
    box_cls.execute = box
    opt_cls.execute = optimize


@step
def s_setup():
    C["x"], C["y"] = setup()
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
    spy()


@step
def s_wait_uv_window():
    import sim
    C.setdefault("wait_uv", 0)
    if uv_window()[1] is None and C["wait_uv"] < 15:
        C["wait_uv"] += 1
        sim._steps.insert(0, s_wait_uv_window)


@step
def s_select_edge():
    w, a, r = uv_window()
    check("a UV Editor window", a is not None)
    if a is None:
        return
    with bpy.context.temp_override(window=w, area=a, region=r):
        bpy.ops.image.view_all(fit_view=True)
    ts = bpy.context.scene.tool_settings
    ts.use_uv_select_sync = True
    ts.mesh_select_mode = (False, True, False)
    b = bmesh.from_edit_mesh(grid().data)
    for el in (*b.verts, *b.edges, *b.faces):
        el.select = False
    b.edges[len(b.edges) // 2].select_set(True)
    bmesh.update_edit_mesh(grid().data)
    C["uvpos"] = centre()
    uv_ev('MOUSEMOVE', 'NOTHING', *centre())


@step
def s_press():
    x, y = C["c"] = centre()
    uv_ev('MOUSEMOVE', 'NOTHING', x, y)
    uv_ev('LEFT_SHIFT', 'PRESS', x, y)
    uv_ev('RIGHTMOUSE', 'PRESS', x, y, shift=True)


@step
def s_menu_open():
    s = session()
    check("Shift+RMB opens a marking menu", s is not None)
    if s is None:
        return
    item = s.layout.radial.get("E")
    check(f"east is Optimize ({getattr(item, 'label', None)})", item is not None and item.label == "Optimize")
    if item is None:
        return
    box = item.rect
    x = C["c"][0] + int(s.center[0] - s.press[0] + (box[0] + box[2]) / 2)
    y = C["c"][1] + int(s.center[1] - s.press[1] + (box[1] + box[3]) / 2)
    C["release"] = (x, y)
    uv_ev('MOUSEMOVE', 'NOTHING', x, y, shift=True)


@step
def s_release():
    x, y = C["release"]
    uv_ev('RIGHTMOUSE', 'RELEASE', x, y, shift=True)    # Shift still down while the item runs


@step
def s_shift_up():
    x, y = C["release"]
    uv_ev('LEFT_SHIFT', 'RELEASE', x, y)


@step
def s_ran_not_boxed():
    check(f"no option box opened with Shift held ({C['box']})", C["box"] == [])
    check(f"Optimize ran ({len(C['ran'])})", len(C["ran"]) == 1)
    check("menu closed", not mod(".marking.draw").ACTIVE)


run()
