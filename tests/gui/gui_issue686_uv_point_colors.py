"""#686: in the UV Editor the selected points show which component is picked, like Maya: UV mode draws the selected
UVs green, Vertex mode draws the selected vertices in the 3D View's selected-vertex yellow, and in both the edges
between selected points keep the plain wire colour (only Edge and Face mode draw selected edges orange). With the
Component Colors preference off the UV Editor keeps its own theme colours. Shots: ALLSET_GUI_SHOTS."""

import os
import sys
import tempfile
from importlib import import_module

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, run, setup, step, view3d, win, load_maya_layout  # noqa: E402

GUI_TIMEOUT = 300
SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
UV_GREEN = (0x00 / 255, 0xff / 255, 0x10 / 255)
VERT_YELLOW = (0xfd / 255, 0xff / 255, 0x88 / 255)
S = {}


def mod(name):
    return import_module(MODULE + name)


def prefs():
    return mod(".preferences").get()


def ob():
    return bpy.data.objects[S["name"]]


def ctx():
    area, r = view3d()
    return bpy.context.temp_override(window=win(), area=area, region=r)


def uv_window():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.ui_type == 'UV':
                return w, a, next(r for r in a.regions if r.type == 'WINDOW')
    return None, None, None


def redraw_all():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            a.tag_redraw()


def wait():
    step(lambda: redraw_all())
    step(lambda: None)


def shot(name):
    path = os.path.join(S.setdefault("dir", SHOTS or tempfile.mkdtemp()), name)
    with bpy.context.temp_override(window=uv_window()[0]):
        bpy.ops.screen.screenshot(filepath=path)
    return path


def pixels(path):
    img = bpy.data.images.load(path, check_existing=False)
    try:
        w, h = img.size
        return w, h, img.pixels[:]
    finally:
        bpy.data.images.remove(img)


def block(shot_px, x, y, r):
    """sRGB colours of the (2r + 1)^2 window pixels around (x, y) (bottom-left origin)."""
    w, _h, px = shot_px
    return [tuple(px[((y + dy) * w + x + dx) * 4 + k] for k in range(3))
            for dx in range(-r, r + 1) for dy in range(-r, r + 1)]


def near(c, rgb, tol=0.06):
    return all(abs(a - b) <= tol for a, b in zip(c, rgb))


def theme_orange():
    return tuple(bpy.context.preferences.themes[0].image_editor.vertex_select)[:3]


def orange(c):
    """Blender's selected UV point / edge colour, also where it blends into the neighbouring pixels."""
    o = theme_orange()
    return near(c, o, 0.12)


def top_face(bm):
    return max(bm.faces, key=lambda f: f.calc_center_median().z)


def to_px(u, v):
    _w, _a, r = uv_window()
    x, y = r.view2d.view_to_region(u, v, clip=False)
    return r.x + int(round(x)), r.y + int(round(y))


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_cube():
    with ctx():
        bpy.ops.allset.create(kind='CUBE')
        S["name"] = bpy.context.view_layer.objects.active.name
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
    with ctx():
        S["open"] = mod(".marking.modal").run_action(bpy.context, mod(".ui.menu_map").MAP["UV/UV Editor"])


@step
def s_wait_uv_window():
    import sim
    S.setdefault("wait_uv", 0)
    if uv_window()[1] is None and S["wait_uv"] < 15:
        S["wait_uv"] += 1
        sim._steps.insert(0, s_wait_uv_window)


@step
def s_frame():
    w, a, r = uv_window()
    check(f"UV Editor window open ({S['open']})", a is not None)
    with bpy.context.temp_override(window=w, area=a, region=r):
        bpy.ops.image.view_all(fit_view=True)
    redraw_all()


wait()


def pick(component):
    """The kit's UV component (UV / Vertex / Edge), then the top face's corners selected (UV mode: its UVs and every
    UV lying on them; Vertex / Edge mode: its mesh vertices / edges)."""
    w, a, r = uv_window()
    with bpy.context.temp_override(window=w, area=a, region=r):
        bpy.ops.allset.uv_component(mode=component)
    compat = mod(".compat")
    me = ob().data
    bm = bmesh.from_edit_mesh(me)
    uv = bm.loops.layers.uv.active
    top = top_face(bm)
    spots = [tuple(l[uv].uv) for l in top.loops]
    S["spots"] = spots
    ts = bpy.context.scene.tool_settings
    if ts.use_uv_select_sync:
        for v in bm.verts:
            v.select_set(False)
        bm.select_flush(False)
        if component == 'EDGE':
            for e in top.edges:
                e.select_set(True)
        else:
            for v in top.verts:
                v.select_set(True)
        bm.select_flush_mode()
        compat.uv_sync_from_mesh(bm)
    else:
        on = set()
        for f in bm.faces:
            for l in f.loops:
                hit = any((l[uv].uv - type(l[uv].uv)(s)).length < 1e-5 for s in spots)
                compat.set_uv_vert_selected(l, uv, hit)
                if hit:
                    on.add(l)
        for f in bm.faces:
            for l in f.loops:
                compat.set_uv_edge_selected(l, uv, l in on and l.link_loop_next in on)
            compat.set_uv_face_selected(f, uv, all(l in on for l in f.loops))
    bmesh.update_edit_mesh(me)
    mod(".operators.uv_arrays").selection_changed()


def points_and_edges(path):
    """(colours at each selected point centre, every colour within 3 px of a selected point, colours along the
    middle of the selected top face's edges)."""
    px = pixels(path)
    spots = [to_px(*s) for s in S["spots"]]
    centres = [block(px, x, y, 1) for x, y in spots]
    around = [c for x, y in spots for c in block(px, x, y, 3)]
    mids = []
    for i, (x0, y0) in enumerate(spots):
        x1, y1 = spots[(i + 1) % len(spots)]
        for t in (0.35, 0.5, 0.65):
            mids += block(px, int(round(x0 + (x1 - x0) * t)), int(round(y0 + (y1 - y0) * t)), 2)
    return centres, around, mids


def most(cs, rgb):
    return sum(near(c, rgb) for c in cs) * 2 >= len(cs)


def named(fn, name):
    fn.__name__ = name
    return fn


def case(name, component, colour, cname):
    step(named(lambda: pick(component), "s_pick_" + name))
    wait()

    def s_check():
        centres, around, mids = points_and_edges(shot(f"gui_issue686_{name}.png"))
        for i, cs in enumerate(centres):
            check(f"{name}: selected point {i} drawn {cname} like Maya ({[tuple(round(v, 2) for v in c) for c in cs[:3]]})",
                  most(cs, colour))
        left = [c for c in around if orange(c)]
        check(f"{name}: none of Blender's orange point colour left around the selected points ({len(left)} px)",
              not left)
        hot = [c for c in mids if orange(c)]
        check(f"{name}: the edges between selected points keep the wire colour, not orange ({len(hot)} px)", not hot)
    s_check.__name__ = "s_check_" + name
    step(s_check)


case("uv_mode", 'UV', UV_GREEN, "green")
case("vertex_mode", 'VERTEX', VERT_YELLOW, "yellow")


step(named(lambda: pick('EDGE'), "s_pick_edge"))
wait()


@step
def s_check_edge():
    _c, _a, mids = points_and_edges(shot("gui_issue686_edge_mode.png"))
    check(f"edge mode: the selected edges stay in the selected-edge colour ({sum(orange(c) for c in mids)} px)",
          sum(orange(c) for c in mids) * 4 >= len(mids))


@step
def s_prefs_off():
    prefs().maya_component_colors = False
    pick('UV')


wait()


@step
def s_check_off():
    centres, _a, _m = points_and_edges(shot("gui_issue686_prefs_off.png"))
    check("Component Colors off: the UV Editor keeps its own (theme) selected point colour",
          all(any(orange(c) for c in cs) for cs in centres))
    prefs().maya_component_colors = True


run()
