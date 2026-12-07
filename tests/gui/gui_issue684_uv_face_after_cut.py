"""#684 in the UV Editor window (UV Sync Selection on): every face picked with a marquee, Cut UV Edges, then one face
clicked and dragged with the Move manipulator moves only that face's UVs, whichever way Face mode was set (Blender's
header buttons / Select Mode operator in the 3D View or UV Editor, a script, the kit's components), like Maya.
Before, Blender's Select Mode operator left the sticky mode of Edge mode on, and the neighbouring faces' UVs at the
picked face's vertices moved with it."""

import os
import sys
from importlib import import_module

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, run, setup, step, view3d, win  # noqa: E402

C = {}


def mod(name):
    return import_module(MODULE + name)


def cube():
    return bpy.data.objects["Cube"]


def uv_window():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.ui_type == 'UV':
                return w, a
    return None, None


def uv_region():
    _w, area = uv_window()
    return area, next(r for r in area.regions if r.type == 'WINDOW')


def in_uv(fn):
    w, _a = uv_window()
    area, region = uv_region()
    with bpy.context.temp_override(window=w, area=area, region=region):
        return fn()


def uev(type, value, x, y, **mods):
    """A mouse event in the UV Editor's own window."""
    w, _a = uv_window()
    w.event_simulate(type=type, value=value, x=x, y=y, **mods)


def redraw():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            a.tag_redraw()


def to_px(u, v):
    _area, region = uv_region()
    x, y = region.view2d.view_to_region(u, v, clip=False)
    return int(region.x + x), int(region.y + y)


def manip():
    _area, region = uv_region()
    return mod(".ui.uv_manipulator").LAST.get(region.as_pointer())


def loops_uv():
    bm = bmesh.from_edit_mesh(cube().data)
    uv = bm.loops.layers.uv.active
    return {(f.index, i): tuple(l[uv].uv) for f in bm.faces for i, l in enumerate(f.loops)}


def state(tag):
    bm = bmesh.from_edit_mesh(cube().data)
    uv = bm.loops.layers.uv.active
    ts = bpy.context.scene.tool_settings
    print(tag, "sync_valid", getattr(bm, "uv_select_sync_valid", None), "sticky", ts.uv_sticky_select_mode,
          "mode", tuple(ts.mesh_select_mode), "faces sel", [f.index for f in bm.faces if f.select],
          "uvsel", sorted({l.face.index for f in bm.faces for l in f.loops if l.uv_select_vert}))


@step
def s_setup():
    setup()
    bpy.ops.allset.keymap_activate()
    bpy.context.view_layer.objects.active = cube()
    cube().select_set(True)
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.object.mode_set('EXEC_DEFAULT', True, mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        C["open"] = mod(".marking.modal").run_action(bpy.context, mod(".ui.menu_map").MAP["UV/UV Editor"])


@step
def s_wait_window():
    import sim
    C.setdefault("wait", 0)
    if uv_window()[1] is None and C["wait"] < 15:
        C["wait"] += 1
        sim._steps.insert(0, s_wait_window)



def comp(mode):
    in_uv(lambda: bpy.ops.allset.uv_component(mode=mode))


def reset():
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        if bpy.context.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o)
        bpy.ops.mesh.primitive_cube_add()
        bpy.context.active_object.name = "Cube"
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
    in_uv(lambda: bpy.ops.image.view_all(fit_view=True))
    in_uv(lambda: bpy.ops.wm.tool_set_by_id(name="builtin.move", space_type='IMAGE_EDITOR'))


def case(tag, cut_mode, click_mode):
    @step
    def s_reset():
        reset()
        comp(cut_mode)
        redraw()

    step(lambda: None)

    @step
    def s_marquee():
        _a, region = uv_region()
        x0, y0 = region.x + 5, region.y + 5
        x1, y1 = region.x + region.width - 5, region.y + region.height - 40
        uev('MOUSEMOVE', 'NOTHING', x0, y0)
        uev('LEFTMOUSE', 'PRESS', x0, y0)
        for k in range(1, 6):
            uev('MOUSEMOVE', 'NOTHING', x0 + (x1 - x0) * k // 5, y0 + (y1 - y0) * k // 5)
        uev('LEFTMOUSE', 'RELEASE', x1, y1)

    step(lambda: None)

    @step
    def s_cut():
        state(tag + " before cut")
        in_uv(lambda: bpy.ops.allset.uv_cut())
        state(tag + " after cut")
        if click_mode == "OPSFACE":
            area, region = view3d()
            with bpy.context.temp_override(window=win(), area=area, region=region):
                bpy.ops.mesh.select_mode(type='FACE')
        elif click_mode == "PYFACE":
            bpy.context.scene.tool_settings.mesh_select_mode = (False, False, True)
        elif click_mode == "UVOPSFACE":
            in_uv(lambda: bpy.ops.mesh.select_mode(type='FACE'))
        elif click_mode:
            comp(click_mode)
        redraw()

    step(lambda: None)

    @step
    def s_aim():
        state(tag + " click mode")
        pts = [p for (fi, _i), p in loops_uv().items() if fi == 1]
        C["p"] = to_px(sum(p[0] for p in pts) / 4, sum(p[1] for p in pts) / 4)
        uev('MOUSEMOVE', 'NOTHING', *C["p"])

    @step
    def s_click():
        uev('LEFTMOUSE', 'PRESS', *C["p"])
        uev('LEFTMOUSE', 'RELEASE', *C["p"])

    step(lambda: None)

    @step
    def s_press():
        state(tag + " after click")
        C["b"] = loops_uv()
        m = manip()
        print(tag, "manip", m)
        _a, region = uv_region()
        C["m"] = (int(region.x + m[0]), int(region.y + m[1])) if m else C["p"]
        uev('MOUSEMOVE', 'NOTHING', *C["m"])
        uev('LEFTMOUSE', 'PRESS', *C["m"])

    for k in range(1, 6):
        @step
        def s_drag(k=k):
            uev('MOUSEMOVE', 'NOTHING', C["m"][0] + 12 * k, C["m"][1] + 9 * k)

    @step
    def s_release():
        uev('LEFTMOUSE', 'RELEASE', C["m"][0] + 60, C["m"][1] + 45)

    step(lambda: None)

    @step
    def s_move():
        a = loops_uv()
        moved = sorted(k for k in a if abs(a[k][0] - C["b"][k][0]) > 1e-6 or abs(a[k][1] - C["b"][k][1]) > 1e-6)
        print(tag, "moved loops", moved)
        others = [k for k in moved if k[0] != 1]
        check(f"{tag}: only face 1 moves (others {others})", not others and len(moved) == 4)

for t, a, b in (("opsface", 'EDGE', "OPSFACE"), ("uvopsface", 'EDGE', "UVOPSFACE"), ("pyface", 'EDGE', "PYFACE"),
                ("face", 'FACE', None), ("edge_face", 'EDGE', 'FACE'), ("uv_face", 'UV', 'FACE'),
                ("shell_face", 'SHELL', 'FACE'), ("uvface", 'UV_FACE', None)):
    case(t, a, b)

run()
