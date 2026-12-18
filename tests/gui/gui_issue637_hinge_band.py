"""#637 in a real UI: edges picked in edge mode all look the same, like Maya, with nothing marking the last one.

Maya layout, a cube in edge mode (F10): the four top edges clicked one after another (the face then counts as
selected too), or every edge selected and one clicked, draw no thick band on the last edge; Smooth Wireframe on and
the Component Colors preference off show no band either, and Multi-Component mode (F7) with four edges picked
neither. The Wedge hinge mark stays where Maya shows a picked edge apart from a face: the top face clicked in face
mode (F11), edge mode by the header's mode buttons, then one of its edges Shift+clicked; or in Multi-Component
mode the face clicked and the edge Shift+clicked. F10 shows edge mode's own picks (#750, like Maya): no face, no mark. The UV Editor draws the last-picked edge like the others.
Switching to Blender removes the mark's drawing. Shots: ALLSET_GUI_SHOTS."""

import os
import sys
import tempfile
from importlib import import_module

import bmesh
import bpy
from bpy_extras import view3d_utils

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, run, setup, step, tap, view3d, win, load_maya_layout  # noqa: E402

GUI_TIMEOUT = 300
SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
S = {}


def mod(name):
    return import_module(MODULE + name)


def ob():
    return bpy.data.objects[S["name"]]


def ctx():
    area, r = view3d()
    return bpy.context.temp_override(window=win(), area=area, region=r)


def redraw_all():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            a.tag_redraw()


def wait():
    step(lambda: redraw_all())
    step(lambda: None)


def shot(name, window=None):
    path = os.path.join(S.setdefault("dir", SHOTS or tempfile.mkdtemp()), name + "_" +
                        ".".join(map(str, bpy.app.version[:2])) + ".png")
    with bpy.context.temp_override(window=window or win()):
        bpy.ops.screen.screenshot(filepath=path)
    return path


def pixels(path):
    img = bpy.data.images.load(path, check_existing=False)
    try:
        w, _h = img.size
        return w, img.pixels[:]
    finally:
        bpy.data.images.remove(img)


def whites(path, x, y, r=6):
    """Near-white pixels in the (2r)^2 block around window point (x, y): the hinge mark's colour (theme active)."""
    w, px = pixels(path)
    n = 0
    for dx in range(-r, r):
        for dy in range(-r, r):
            i = ((y + dy) * w + x + dx) * 4
            if min(px[i:i + 3]) > 0.9:
                n += 1
    return n


def top_face(bm):
    return max(bm.faces, key=lambda f: f.calc_center_median().z)


def top_edges():
    """World midpoints of the top face's edges, in a fixed order (front, right, back, left by angle)."""
    bm = bmesh.from_edit_mesh(ob().data)
    f = top_face(bm)
    c = f.calc_center_median()
    import math
    mids = [((e.verts[0].co + e.verts[1].co) / 2) for e in f.edges]
    mids.sort(key=lambda m: math.atan2(m.y - c.y, m.x - c.x))
    return [ob().matrix_world @ m for m in mids], ob().matrix_world @ c


def screen(world):
    _area, region = view3d()
    p = view3d_utils.location_3d_to_region_2d(region, region.data, world)
    return int(region.x + p.x), int(region.y + p.y)


def click(world, shift=False):
    x, y = screen(world)
    ev('MOUSEMOVE', 'NOTHING', x=x - 1, y=y)
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
    if shift:
        ev('LEFT_SHIFT', 'PRESS', shift=True)
    ev('LEFTMOUSE', 'PRESS', x=x, y=y, shift=shift)
    ev('LEFTMOUSE', 'RELEASE', x=x, y=y, shift=shift)
    if shift:
        ev('LEFT_SHIFT', 'RELEASE')
    _area, region = view3d()                            # parked in the view, off the cube: no pre-selection
    ev('MOUSEMOVE', 'NOTHING', x=region.x + 40, y=region.y + 40)  # highlight on the sampled edge, keys reach the view


def shown():
    bm = bmesh.from_edit_mesh(ob().data)
    e = mod(".operators.wedge_hinge").shown_hinge(ob(), bm)
    return None if e is None else tuple(sorted(v.index for v in e.verts))


def state():
    bm = bmesh.from_edit_mesh(ob().data)
    act = bm.select_history.active
    return (tuple(bpy.context.tool_settings.mesh_select_mode), sum(f.select for f in bm.faces),
            sum(e.select for e in bm.edges), type(act).__name__)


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
        bpy.ops.view3d.view_selected()
        bpy.ops.mesh.select_all(action='DESELECT')
        bpy.ops.object.mode_set(mode='OBJECT')
    view3d()[0].spaces.active.region_3d.view_distance *= 1.3


def reset(mode_key):
    """Object mode, nothing selected in the mesh, then the component key (enters Edit Mode)."""
    def s_reset():
        if ob().mode == 'EDIT':
            with ctx():
                bpy.ops.mesh.select_all(action='DESELECT')
                bpy.ops.object.mode_set(mode='OBJECT')
        for p in ob().data.polygons:
            p.select = False
        for e in ob().data.edges:
            e.select = False
        for v in ob().data.vertices:
            v.select = False
        _area, region = view3d()
        ev('MOUSEMOVE', 'NOTHING', x=region.x + 40, y=region.y + 40)
        tap(mode_key)
    step(s_reset)
    wait()


def band_case(name, picks, want_band, last=3):
    """``picks``: steps run in order (each a function); then the last-picked top edge ``last`` is sampled."""
    for fn in picks:
        step(fn)
        wait()

    def s_check():
        mids, _c = top_edges()
        path = shot("gui_issue637_" + name)
        x, y = screen(mids[last])
        n = whites(path, x, y)
        st, hinge = state(), shown()
        if want_band:
            check(f"{name}: the Wedge hinge mark drawn on the picked edge ({n} white px, {st}, hinge {hinge})",
                  n >= 8 and hinge is not None)
        else:
            check(f"{name}: no band on the last-picked edge ({n} white px, {st}, hinge {hinge})",
                  n == 0 and hinge is None)
        S[name] = (n, st)
    s_check.__name__ = "s_check_" + name
    step(s_check)


def pick_edge(i, shift):
    def fn():
        mids, _c = top_edges()
        click(mids[i], shift=shift)
    return fn


def pick_face(shift=False):
    def fn():
        _mids, c = top_edges()
        click(c, shift=shift)
    return fn


FOUR = [pick_edge(0, False), pick_edge(1, True), pick_edge(2, True), pick_edge(3, True)]


def four_check():
    def fn():
        st = state()
        check(f"four top edges picked: the top face counts as selected ({st})", st[1] == 1 and st[2] == 4)
    return fn


def select_all_then_one():
    def fn():
        with ctx():
            bpy.ops.mesh.select_all(action='SELECT')
    return fn


reset('F10')
band_case("edge_four", FOUR + [four_check()], False)
reset('F10')
band_case("edge_all_then_one", [select_all_then_one(), pick_edge(3, True)], False)
reset('F11')
band_case("wedge_f10", [pick_face(), lambda: tap('F10'), pick_edge(3, True)], False)   # F10: no face kept (#750)
reset('F11')


def header_edge():
    bpy.context.scene.tool_settings.mesh_select_mode = (False, True, False)


band_case("wedge_header", [pick_face(), header_edge, pick_edge(3, True)], True)
reset('F7')
band_case("multi_four", FOUR, False)
reset('F7')
band_case("multi_face_edge", [pick_face(), pick_edge(3, True)], True)


# --- Smooth Wireframe on: Blender's own active edge must not show around the antialiased line ------------------

def smooth(on):
    def fn():
        sw = mod(".ui.selection_wire_show")
        if sw.antialiasing(bpy.context) != on:
            sw.toggle_antialiasing(bpy.context)
    return fn


reset('F10')
band_case("edge_four_smooth", [smooth(True)] + FOUR, False)
step(smooth(False))


# --- Component Colors off: Blender's own edit look, no kit band ---------------------------------------------

def prefs():
    return bpy.context.preferences.addons[MODULE].preferences


def cc(on):
    def fn():
        prefs().maya_component_colors = on
    return fn


reset('F10')


@step
def s_cc_off_pick():
    cc(False)()


wait()
for _fn in FOUR:
    step(_fn)
    wait()


@step
def s_cc_off_check():
    mids, _c = top_edges()
    path = shot("gui_issue637_cc_off")
    x, y = screen(mids[3])
    n = whites(path, x, y)
    # Blender's own look marks the active edge white in its line width only (no band around it)
    lw = max(1, round(bpy.context.preferences.system.pixel_size))
    check(f"Component Colors off: no hinge mark ({shown()}), only Blender's own active edge line "
          f"({n} white px in the 12 x 12 block, line width {lw})", shown() is None and n <= 12 * 2 * lw)
    cc(True)()


wait()


# --- UV Editor: the last-picked edge looks like the other picked edges --------------------------------------

def uv_window():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.ui_type == 'UV':
                return w, a, next(r for r in a.regions if r.type == 'WINDOW')
    return None, None, None


reset('F10')
for _fn in FOUR:
    step(_fn)
    wait()


@step
def s_uv_open():
    with ctx():
        import sim
        sim.uv_edit_mode()
        S["open"] = mod(".marking.modal").run_action(bpy.context, mod(".ui.menu_map").MAP["UV/UV Editor"])


@step
def s_uv_wait():
    import sim
    S.setdefault("wait_uv", 0)
    if uv_window()[1] is None and S["wait_uv"] < 15:
        S["wait_uv"] += 1
        sim._steps.insert(0, s_uv_wait)


@step
def s_uv_frame():
    w, a, r = uv_window()
    check(f"UV Editor window open ({S['open']})", a is not None)
    with bpy.context.temp_override(window=w, area=a, region=r):
        bpy.ops.image.view_all(fit_view=True)
    redraw_all()


wait()


@step
def s_uv_check():
    w, _a, r = uv_window()
    path = shot("gui_issue637_uv_edges", w)
    width, px = pixels(path)
    bm = bmesh.from_edit_mesh(ob().data)
    uv = bm.loops.layers.uv.active
    f = top_face(bm)
    act = bm.select_history.active
    cols = {}
    for loop in f.loops:
        e = loop.edge
        a, b = loop[uv].uv, loop.link_loop_next[uv].uv
        x, y = r.view2d.view_to_region((a.x + b.x) / 2, (a.y + b.y) / 2, clip=False)
        x, y = r.x + int(x), r.y + int(y)
        block = [tuple(px[((y + dy) * width + x + dx) * 4 + k] for k in range(3))
                 for dx in range(-2, 2) for dy in range(-2, 2)]
        cols[e is act] = cols.get(e is act, []) + [max(block, key=lambda c: c[0] - c[2])]
    last, others = cols.get(True, []), cols.get(False, [])

    def close(c, d):
        return all(abs(p - q) < 0.06 for p, q in zip(c, d))
    check(f"UV Editor: the last-picked edge {[tuple(round(v, 2) for v in c) for c in last]} looks like the other "
          f"picked edges {[tuple(round(v, 2) for v in c) for c in others]}",
          len(last) == 1 and len(others) == 3 and any(close(last[0], o) for o in others))
    with bpy.context.temp_override(window=w):
        bpy.ops.wm.window_close()


wait()


# --- switching to Blender removes the mark's drawing ----------------------------------------------------------

reset('F11')
for _fn in (pick_face(), lambda: tap('F10'), pick_edge(3, True)):
    step(_fn)
    wait()


@step
def s_blender():
    S["handles_maya"] = len(mod(".operators.wedge_hinge")._handles)
    mod(".switch").set_mode(False, layout=False)


wait()


@step
def s_blender_check():
    mids, _c = top_edges()
    path = shot("gui_issue637_blender")
    x, y = screen(mids[3])
    n = whites(path, x, y)
    lw = max(1, round(bpy.context.preferences.system.pixel_size))
    check(f"switched to Blender: the mark's drawing removed ({S['handles_maya']} -> "
          f"{len(mod('.operators.wedge_hinge')._handles)} handlers; {n} white px = Blender's own active edge only)",
          S["handles_maya"] == 1 and not mod(".operators.wedge_hinge")._handles and n <= 12 * 2 * lw)


run()
