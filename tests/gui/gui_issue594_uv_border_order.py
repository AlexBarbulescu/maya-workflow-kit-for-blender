"""#594: in the UV Editor the thick shell border lines are drawn under the selected UV points and under the
manipulator, so a selected UV on a border and the manipulator handles stay visible. Cube -> UV > UV Editor,
Move tool, UV vertex mode: (1) UV Sync Selection off, the UVs of one face selected; (2) one UV on a border corner
selected, so the U arrow lies on a border line; (3) UV Sync Selection on, the same UV's vertex selected.
Shots: ALLSET_GUI_SHOTS."""

import os
import sys
import tempfile
from importlib import import_module

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import check, run, setup, step, view3d, win  # noqa: E402

SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
C = {}


def mod(name):
    return import_module(sys.modules["sim"].MODULE + name)


def cube():
    return bpy.data.objects["Cube"]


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


def uv_px(u, v):
    _w, _a, r = uv_window()
    x, y = r.view2d.view_to_region(u, v, clip=False)
    return r.x + int(round(x)), r.y + int(round(y))


def block(path, x, y, n=1):
    """sRGB colours of the (2n+1)^2 window pixels around (x, y) (bottom-left origin) in a screenshot."""
    img = bpy.data.images.load(path, check_existing=False)
    try:
        w, _h = img.size
        px = img.pixels[:]
        return [tuple(px[((y + dy) * w + x + dx) * 4 + k] for k in range(3))
                for dx in range(-n, n + 1) for dy in range(-n, n + 1)]
    finally:
        bpy.data.images.remove(img)


def near(c, rgb, tol=0.12):
    return all(abs(a - b) <= tol for a, b in zip(c, rgb))


@step
def s_setup():
    setup()
    bpy.context.view_layer.objects.active = cube()
    cube().select_set(True)
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        import sim
        sim.uv_edit_mode()
        C["open"] = mod(".marking.modal").run_action(bpy.context, mod(".ui.menu_map").MAP["UV/UV Editor"])


@step
def s_wait_uv_window():
    import sim
    C.setdefault("wait_uv", 0)
    if uv_window()[1] is None and C["wait_uv"] < 15:
        C["wait_uv"] += 1
        sim._steps.insert(0, s_wait_uv_window)


@step
def s_select_face_uvs():
    w, a, r = uv_window()
    check(f"UV Editor window open ({C['open']})", a is not None and cube().mode == 'EDIT')
    if a is None:
        return
    ts = bpy.context.scene.tool_settings
    ts.use_uv_select_sync = False
    ts.uv_select_mode = 'VERTEX'
    with bpy.context.temp_override(window=w, area=a, region=r):
        bpy.ops.image.view_all(fit_view=True)
        bpy.ops.wm.tool_set_by_id(name="builtin.move", space_type='IMAGE_EDITOR')
    bm = bmesh.from_edit_mesh(cube().data)
    uv = bm.loops.layers.uv.active
    for el in (*bm.verts, *bm.edges, *bm.faces):
        el.select = True        # every face shown in the UV Editor (sync off)
    compat = mod(".compat")
    for f in bm.faces:
        for l in f.loops:
            compat.set_uv_vert_selected(l, uv, False)
            compat.set_uv_edge_selected(l, uv, False)
    face = bm.faces[0]
    C["pts"] = [tuple(l[uv].uv) for l in face.loops]
    for l in face.loops:            # every loop at the face's UV corners, like a click on the UV
        for g in bm.faces:
            for m in g.loops:
                if tuple(m[uv].uv) in C["pts"]:
                    compat.set_uv_vert_selected(m, uv, True)
    bmesh.update_edit_mesh(cube().data)
    check(f"one face's UVs selected ({len(C['pts'])})", len(C["pts"]) == 4)
    redraw_all()


def shoot(name):
    w, _a, _r = uv_window()
    C["shot"] = os.path.join(SHOTS or tempfile.mkdtemp(), name)
    with bpy.context.temp_override(window=w):
        bpy.ops.screen.screenshot(filepath=C["shot"])


def check_points(tag, pts):
    theme = bpy.context.preferences.themes[0].image_editor
    sel_rgb = tuple(theme.vertex_select)[:3]
    for p in pts:
        cs = block(C["shot"], *uv_px(*p), n=0)
        check(f"{tag}: selected UV {tuple(round(v, 3) for v in p)} drawn over the border in the selection colour "
              f"{tuple(round(v, 2) for v in sel_rgb)}: {[tuple(round(v, 2) for v in c) for c in cs]}",
              all(near(c, sel_rgb) for c in cs))


@step
def s_wait1():
    pass


@step
def s_wait2():
    pass


@step
def s_face_shot():
    shoot("gui_issue594_face_uvs.png")
    check("Texture Borders on (the thick border lines are drawn)", bpy.context.window_manager.allset_uv_texture_borders)
    check_points("one face's UVs", C["pts"])


CORNER = (0.625, 0.5)       # the bottom-left UV of the right-hand face: borders run right and down from it


def select_corner(synced):
    ts = bpy.context.scene.tool_settings
    ts.use_uv_select_sync = synced
    compat = mod(".compat")
    bm = bmesh.from_edit_mesh(cube().data)
    uv = bm.loops.layers.uv.active
    on = [l for f in bm.faces for l in f.loops if tuple(round(x, 4) for x in l[uv].uv) == CORNER]
    if synced:
        ts.mesh_select_mode = (True, False, False)
        for el in (*bm.verts, *bm.edges, *bm.faces):
            el.select = False
        on[0].vert.select = True
        bm.select_flush_mode()
        compat.uv_sync_from_mesh(bm)
    else:
        for f in bm.faces:
            for l in f.loops:
                compat.set_uv_vert_selected(l, uv, l in on)
                compat.set_uv_edge_selected(l, uv, False)
    bmesh.update_edit_mesh(cube().data)
    redraw_all()


@step
def s_corner():
    select_corner(False)


@step
def s_wait3():
    pass


@step
def s_wait4():
    pass


@step
def s_corner_shot():
    shoot("gui_issue594_corner.png")
    check_points("one border corner UV", [CORNER])
    _w, _a, r = uv_window()
    um = mod(".ui.uv_manipulator")
    centre = um.LAST.get(r.as_pointer())
    check(f"the Move manipulator is shown at the selected UV ({centre})", centre is not None)
    if centre is None:
        return
    length = um.length_px(bpy.context)
    cx, cy = r.x + int(round(centre[0])), r.y + int(round(centre[1]))
    red = mod(".ui.manipulator").axis_colours()["X"]
    # the U arrow runs along the border line to the right of the UV: its shaft is drawn over the border
    for f in (0.35, 0.5, 0.65):
        cs = block(C["shot"], cx + int(length * f), cy, n=0)
        check(f"U arrow at {f:.2f} of its length drawn over the border line in its colour "
              f"{tuple(round(v, 2) for v in red)}: {[tuple(round(v, 2) for v in c) for c in cs]}",
              all(near(c, red, 0.2) for c in cs))


@step
def s_sync():
    select_corner(True)


@step
def s_wait5():
    pass


@step
def s_wait6():
    pass


@step
def s_sync_shot():
    shoot("gui_issue594_sync.png")
    check_points("UV Sync Selection on, the vertex selected", [CORNER])


run()
