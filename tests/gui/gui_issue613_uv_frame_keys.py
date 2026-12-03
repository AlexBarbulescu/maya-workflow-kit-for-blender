"""#613 in a real UI: a grid whose UVs lie at U 2-3, V 1-2 -> UV > UV Editor. Like Maya, A (Frame All) and F (Frame
Selection) frame the UVs the editor shows: in object mode those of the selected mesh, in edit mode all of its UVs
(A) - not the 0-1 image area."""

import os
import sys
from importlib import import_module

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import check, run, setup, step, view3d, win  # noqa: E402

C = {}


def mod(name):
    return import_module(sys.modules["sim"].MODULE + name)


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


def centre():
    _w, _a, r = uv_window()
    return r.x + r.width // 2, r.y + r.height // 2


def view_centre():
    _w, _a, r = uv_window()
    u, v = r.view2d.region_to_view(r.width / 2, r.height / 2)
    return round(u, 3), round(v, 3)


def press(key):
    x, y = centre()
    uv_ev('MOUSEMOVE', 'NOTHING', x, y)
    uv_ev(key, 'PRESS', x, y)
    uv_ev(key, 'RELEASE', x, y)


def park_view():
    """Look far away first (the view centre away from both the image and the UVs)."""
    w, a, r = uv_window()
    with bpy.context.temp_override(window=w, area=a, region=r):
        bpy.ops.image.view_pan(offset=(-3000.0, -3000.0))


@step
def s_setup():
    setup()
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        if bpy.context.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        for ob in list(bpy.data.objects):
            ob.select_set(False)
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=4, y_subdivisions=4, size=2.0)
        ob = bpy.context.active_object
        C["grid"] = ob.name
        for d in ob.data.uv_layers.active.data:
            d.uv = (d.uv.x + 2.0, d.uv.y + 1.0)
        mod(".marking.modal").run_action(bpy.context, mod(".ui.menu_map").MAP["UV/UV Editor"])


@step
def s_wait_uv_window():
    import sim
    C.setdefault("wait_uv", 0)
    if uv_window()[1] is None and C["wait_uv"] < 15:
        C["wait_uv"] += 1
        sim._steps.insert(0, s_wait_uv_window)


def frame_case(tag, mode, key):
    @step
    def s_prepare():
        area, region = view3d()
        with bpy.context.temp_override(window=win(), area=area, region=region):
            if bpy.context.mode != mode:
                bpy.ops.object.mode_set(mode='EDIT' if mode == 'EDIT_MESH' else 'OBJECT')
        if mode == 'EDIT_MESH':
            ob = bpy.data.objects[C["grid"]]
            bpy.context.scene.tool_settings.use_uv_select_sync = True
            b = bmesh.from_edit_mesh(ob.data)
            for el in (*b.verts, *b.edges, *b.faces):
                el.select = key == 'F'
            bmesh.update_edit_mesh(ob.data)
        park_view()

    @step
    def s_settle():
        """The UV Editor redraws in the new mode before the key (its view and keymaps follow the mode)."""
        uv_window()[1].tag_redraw()

    @step
    def s_press():
        C[tag + "_before"] = view_centre()
        press(key)

    @step
    def s_check():
        u, v = view_centre()
        check(f"{tag}: {key} in {mode} frames the UVs at U 2-3, V 1-2 (view centre {C[tag + '_before']} -> "
              f"({u}, {v}))", abs(u - 2.5) < 0.05 and abs(v - 1.5) < 0.05)


frame_case("object_f", 'OBJECT', 'F')
frame_case("object_a", 'OBJECT', 'A')
frame_case("edit_a", 'EDIT_MESH', 'A')
frame_case("edit_f", 'EDIT_MESH', 'F')


run()
