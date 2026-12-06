"""#621: in the UV Editor every selected face looks the same, like Maya: face mode draws the 3D View's face stipple
on each of them (none drawn differently because it was picked last), the unselected faces stay unfilled, and vertex
mode fills no face. UV Sync Selection on and off; the stipple follows a UV drag. The 3D View in the Maya layout shows
no last-picked face or vertex either. The UV Editor's own face fill comes back with the Component Colors preference
off and after switching to Blender. Shots: ALLSET_GUI_SHOTS."""

import os
import sys
import tempfile
from importlib import import_module

import bmesh
import bpy
from bpy_extras import view3d_utils

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, run, setup, step, view3d, win, load_maya_layout  # noqa: E402

GUI_TIMEOUT = 300
SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
FACE_SEL = (0xe3 / 255, 0xac / 255, 0x79 / 255)
S = {}


def mod(name):
    return import_module(MODULE + name)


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


def block(path, x, y, r=3):
    """sRGB colours of the (2r) x (2r) window pixels around (x, y) (bottom-left origin) in a screenshot."""
    img = bpy.data.images.load(path, check_existing=False)
    try:
        w, _h = img.size
        px = img.pixels[:]
        return [tuple(px[((y + dy) * w + x + dx) * 4 + k] for k in range(3))
                for dx in range(-r, r) for dy in range(-r, r)]
    finally:
        bpy.data.images.remove(img)


def mean(cs):
    return tuple(sum(c[k] for c in cs) / len(cs) for k in range(3))


def near(c, rgb, tol=0.04):
    return all(abs(a - b) <= tol for a, b in zip(c, rgb))


def stippled(cs):
    return any(near(c, FACE_SEL) for c in cs)


def top_face(bm):
    return max(bm.faces, key=lambda f: f.calc_center_median().z)


def uv_centre(face, uv):
    us = [l[uv].uv for l in face.loops]
    return sum(u.x for u in us) / len(us), sum(u.y for u in us) / len(us)


def shot(name, window):
    path = os.path.join(S.setdefault("dir", SHOTS or tempfile.mkdtemp()), name)
    with bpy.context.temp_override(window=window):
        bpy.ops.screen.screenshot(filepath=path)
    return path


def uv_faces(path):
    """{face index: colours around its UV centre} in the UV Editor shot ``path``."""
    _w, _a, r = uv_window()
    bm = bmesh.from_edit_mesh(ob().data)
    uv = bm.loops.layers.uv.active
    out = {}
    for f in bm.faces:
        x, y = r.view2d.view_to_region(*uv_centre(f, uv), clip=False)
        out[f.index] = block(path, r.x + int(x), r.y + int(y))
    return out


def wait():
    step(lambda: redraw_all())
    step(lambda: None)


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
    view3d()[0].spaces.active.region_3d.view_distance *= 1.6
    with ctx():
        import sim
        sim.uv_edit_mode()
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


def some(bm):
    """Two faces left unselected: the bottom one and a side one (never the top face)."""
    by_z = sorted(bm.faces, key=lambda f: f.calc_center_median().z)
    return by_z[0].index, by_z[1].index


def configure(sync, mode, unselected=(), active=True):
    """Every face selected but ``unselected`` (or ``some``); the top face the active (last picked) one when
    ``active``."""
    ts = bpy.context.scene.tool_settings
    ts.use_uv_select_sync = sync
    ts.mesh_select_mode = (mode == 'VERT', mode == 'EDGE', mode == 'FACE')
    if not sync:
        ts.uv_select_mode = mode if mode != 'VERT' else 'VERTEX'
    me = ob().data
    bm = bmesh.from_edit_mesh(me)
    bm.select_history.clear()
    if unselected == "some":
        unselected = some(bm)
    S["unselected"] = unselected
    for f in bm.faces:
        f.select_set(sync and f.index not in unselected or not sync)
    if not sync:
        compat = mod(".compat")
        uv = bm.loops.layers.uv.active
        for f in bm.faces:
            compat.set_uv_face_selected(f, uv, f.index not in unselected)
    bm.faces.active = top_face(bm) if active else None
    if active and mode == 'VERT':
        bm.select_history.add(top_face(bm).verts[0])
    elif active and mode == 'EDGE':
        bm.select_history.add(top_face(bm).edges[0])
    bmesh.update_edit_mesh(me)
    S["top"] = top_face(bm).index


def uv_case(name, sync, mode, unselected=()):
    def s_conf():
        configure(sync, mode, unselected)
    s_conf.__name__ = "s_conf_" + name
    step(s_conf)
    wait()

    def s_check():
        uv_space = uv_window()[1].spaces.active
        check(f"{name}: the UV Editor's own face fill is off ({uv_space.uv_editor.show_faces})",
              not uv_space.uv_editor.show_faces)
        faces = uv_faces(shot(f"gui_issue621_{name}.png", uv_window()[0]))
        unsel = S["unselected"]
        sel = [i for i in faces if i not in unsel]
        top = faces[S["top"]]
        for i in sel:
            if mode == 'FACE':
                check(f"{name}: selected face {i} stippled like Maya", stippled(faces[i]))
            else:
                check(f"{name}: face {i} not filled in {mode} mode", not stippled(faces[i]))
            if i != S["top"]:
                m, t = mean(faces[i]), mean(top)
                check(f"{name}: the last-picked face looks like selected face {i}: "
                      f"{tuple(round(v, 3) for v in t)} / {tuple(round(v, 3) for v in m)}", near(m, t, 0.03))
        for i in unsel:
            check(f"{name}: unselected face {i} not stippled", not stippled(faces[i]))
    s_check.__name__ = "s_check_" + name
    step(s_check)


uv_case("sync_faces_all", True, 'FACE')
uv_case("sync_faces_some", True, 'FACE', unselected="some")
uv_case("uv_faces_all", False, 'FACE')
uv_case("uv_faces_some", False, 'FACE', unselected="some")
uv_case("sync_verts_all", True, 'VERT')


# --- a UV drag: the stipple follows the moving faces ---------------------------------------------------------

def uev(type, value, x=None, y=None):
    w, _a, _r = uv_window()
    p = S.setdefault("upos", [0, 0])
    if x is not None:
        p[:] = [int(x), int(y)]
    w.event_simulate(type=type, value=value, x=p[0], y=p[1])


def right_face():
    bm = bmesh.from_edit_mesh(ob().data)
    uv = bm.loops.layers.uv.active
    return max(bm.faces, key=lambda f: uv_centre(f, uv)[0]).index


def face_px(i):
    _w, _a, r = uv_window()
    bm = bmesh.from_edit_mesh(ob().data)
    bm.faces.ensure_lookup_table()
    uv = bm.loops.layers.uv.active
    x, y = r.view2d.view_to_region(*uv_centre(bm.faces[i], uv), clip=False)
    return r.x + int(x), r.y + int(y)


DRAG = 90


@step
def s_drag_conf():
    configure(False, 'FACE')
    S["right"] = right_face()
    S["from"] = face_px(S["right"])


wait()


@step
def s_drag_start():
    uev('MOUSEMOVE', 'NOTHING', *S["from"])
    w, a, r = uv_window()
    with bpy.context.temp_override(window=w, area=a, region=r):
        bpy.ops.transform.translate('INVOKE_DEFAULT')


for _k in range(1, 7):
    step(lambda k=_k: uev('MOUSEMOVE', 'NOTHING', S["from"][0] + DRAG * k // 6, S["from"][1]))
step(lambda: None)


@step
def s_drag_check():
    uva = mod(".operators.uv_arrays")
    running = uva.editing_now(bpy.context.window_manager)
    path = shot("gui_issue621_drag.png", uv_window()[0])
    x, y = S["from"]
    cs = block(path, x + DRAG, y)
    check(f"UV drag running ({running}); the moved face stippled where it is now", running and stippled(cs))
    uev('LEFTMOUSE', 'PRESS')
    uev('LEFTMOUSE', 'RELEASE')


wait()


@step
def s_drag_after():
    path = shot("gui_issue621_drag_after.png", uv_window()[0])
    x, y = face_px(S["right"])
    check(f"after the drag the face moved ({S['from']} -> {(x, y)}) and is stippled there",
          x > S["from"][0] + DRAG // 2 and stippled(block(path, x, y)))


wait()


def view_case(name, mode, at):
    """The 3D View pixel block at ``at`` (the top face / its first vertex / first edge) with and without the
    last-picked element."""
    def s_conf_a():
        configure(True, mode, active=True)
    step(s_conf_a)
    wait()

    def s_shot_a():
        S[name] = shot(f"gui_issue621_view_{name}_active.png", win())
        configure(True, mode, active=False)
    step(s_shot_a)
    wait()

    def s_check():
        b = shot(f"gui_issue621_view_{name}_none.png", win())
        area, region = view3d()
        bm = bmesh.from_edit_mesh(ob().data)
        p = view3d_utils.location_3d_to_region_2d(region, region.data, ob().matrix_world @ at(top_face(bm)))
        x, y = region.x + int(p.x), region.y + int(p.y)
        ca, cb = block(S[name], x, y, 2), block(b, x, y, 2)
        same = all(near(u, v, 0.02) for u, v in zip(ca, cb))
        check(f"3D View {name}: nothing drawn differently for the last-picked element "
              f"({tuple(round(v, 3) for v in mean(ca))} / {tuple(round(v, 3) for v in mean(cb))})", same)
    step(s_check)


view_case("face", 'FACE', lambda f: f.calc_center_median())
view_case("vertex", 'VERT', lambda f: f.verts[0].co)


def prefs():
    return bpy.context.preferences.addons[MODULE].preferences


@step
def s_pref_off():
    configure(True, 'FACE')
    prefs().maya_component_colors = False


wait()


@step
def s_pref_off_check():
    uv_space = uv_window()[1].spaces.active
    check("Component Colors off: the UV Editor's own face fill is back", uv_space.uv_editor.show_faces)
    prefs().maya_component_colors = True


wait()


@step
def s_pref_on_check():
    uv_space = uv_window()[1].spaces.active
    check("Component Colors on again: the UV Editor's own face fill is off", not uv_space.uv_editor.show_faces)
    mod(".switch").set_mode(False, layout=False)


wait()


@step
def s_blender_check():
    w, a, _r = uv_window()
    check("switched to Blender: the UV Editor's own face fill is back",
          a is not None and a.spaces.active.uv_editor.show_faces)


run()
