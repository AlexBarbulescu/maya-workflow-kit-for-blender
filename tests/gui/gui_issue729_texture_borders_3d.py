"""#729: texture border edges in the 3D View. Maya layout, the cube in edit mode, edge mode:
(1) no UV Editor, Display > Polygons > Texture Border Edges off: no thick white borders in the 3D View;
(2) Texture Border Edges on: the cube's own UV shell borders (no seams) drawn white, also over a selected border edge;
(3) off again, UV > UV Editor: drawn while the UV Editor is open; its Texture Borders switch (9) off takes them away.
Shots: ALLSET_GUI_SHOTS."""

import os
import sys
import tempfile
from importlib import import_module

import bmesh
import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import check, ev, run, setup, step, view3d, win, load_maya_layout  # noqa: E402

SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
C = {}
WHITE = (0.95, 0.95, 0.95)


def mod(name):
    return import_module(sys.modules["sim"].MODULE + name)


def cube():
    return C["cube"]


def redraw_all():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            a.tag_redraw()


def uv_window():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.ui_type == 'UV':
                return w, a
    return None, None


def menu(item):
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        return bpy.ops.allset.menu_item(item=item)


def edge_points():
    """(border edge window points, inner edge window points): the midpoints of cube edges with a face toward the
    view, inside the 3D View."""
    area, region = view3d()
    rv3d = region.data
    ob = cube()
    bm = bmesh.from_edit_mesh(ob.data)
    uv = bm.loops.layers.uv.active
    borders = set(mod(".operators.cut_sew").border_edges(bm, uv))
    eye = rv3d.view_matrix.inverted().translation
    mw = ob.matrix_world
    out = ([], [])
    for e in bm.edges:
        mid = mw @ ((e.verts[0].co + e.verts[1].co) / 2)
        faces_eye = [f for f in e.link_faces if (mw.to_3x3() @ f.normal).dot(eye - mid) > 0.05]
        if len(faces_eye) < 2:          # both faces toward the eye: an edge across the visible surface
            continue
        p = location_3d_to_region_2d(region, rv3d, mid)
        if p is None or not (10 < p.x < region.width - 10 and 10 < p.y < region.height - 10):
            continue
        out[0 if e in borders else 1].append((e.index, region.x + int(round(p.x)), region.y + int(round(p.y))))
    return out


def colour(path, x, y):
    img = bpy.data.images.load(path, check_existing=False)
    try:
        w, _h = img.size
        px = img.pixels[:]
        cs = [tuple(px[((y + dy) * w + x + dx) * 4 + k] for k in range(3)) for dx in (-1, 0, 1) for dy in (-1, 0, 1)]
    finally:
        bpy.data.images.remove(img)
    return max(cs, key=sum)         # the brightest pixel of the 3 x 3 block around the edge's middle


def white(c):
    return all(abs(a - b) <= 0.1 for a, b in zip(c, WHITE))


def shoot(name):
    C["shot"] = os.path.join(SHOTS or tempfile.mkdtemp(), name)
    with bpy.context.temp_override(window=win()):
        bpy.ops.screen.screenshot(filepath=C["shot"])


def look(tag, want_border, extra=""):
    borders, inner = C["pts"]
    got = [(i, colour(C["shot"], x, y)) for i, x, y in borders]
    check(f"{tag}: border edges {'white' if want_border else 'not white'} {extra}"
          f"{[(i, tuple(round(v, 2) for v in c)) for i, c in got]}",
          bool(got) and all(white(c) == want_border for _i, c in got))
    got = [(i, colour(C["shot"], x, y)) for i, x, y in inner]
    check(f"{tag}: inner edges not white {[(i, tuple(round(v, 2) for v in c)) for i, c in got]}",
          not any(white(c) for _i, c in got))


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_edit():
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.mesh.primitive_cube_add()       # Blender's cube: its UVs come with it, no seams
        C["cube"] = ob = bpy.context.view_layer.objects.active
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_mode(type='EDGE')
        bpy.ops.mesh.select_all(action='DESELECT')
        bpy.ops.view3d.view_all()
    ev('MOUSEMOVE', 'NOTHING', x=region.x + 20, y=region.y + 40)     # off the cube: no pre-selection highlight
    bm = bmesh.from_edit_mesh(ob.data)
    check("the cube has no seams (its UVs came with it)", not any(e.seam for e in bm.edges))
    redraw_all()


@step
def s_points():
    C["pts"] = edge_points()
    check(f"visible border / inner edges found {[len(p) for p in C['pts']]}", C["pts"][0] and C["pts"][1])
    wm = bpy.context.window_manager
    check("defaults: Texture Border Edges off, UV Editor Texture Borders on",
          not wm.allset_texture_border_edges and wm.allset_uv_texture_borders)


@step
def s_shot_off():
    shoot("gui_issue729_off.png")
    look("no UV Editor, Texture Border Edges off", False)


@step
def s_on():
    check("Display > Polygons > Texture Border Edges", menu("Display/Polygons/Texture Border Edges") == {'FINISHED'})
    check("Texture Border Edges on", bpy.context.window_manager.allset_texture_border_edges)
    redraw_all()


@step
def s_wait1():
    pass


@step
def s_shot_on():
    shoot("gui_issue729_display_on.png")
    look("Texture Border Edges on", True)


def select_border(on):
    ob = cube()
    bm = bmesh.from_edit_mesh(ob.data)
    bm.edges.ensure_lookup_table()
    bm.edges[C["pts"][0][0][0]].select_set(on)
    bm.select_flush_mode()
    bmesh.update_edit_mesh(ob.data)
    redraw_all()


@step
def s_select():
    select_border(True)


@step
def s_wait_sel():
    pass


@step
def s_shot_selected():
    shoot("gui_issue729_selected.png")
    i, x, y = C["pts"][0][0]
    want = mod(".ui.uv_borders_3d").selected_rgb(bpy.context)
    got = colour(C["shot"], x, y)
    check(f"a selected border edge drawn in the selected-edge colour {tuple(round(v, 2) for v in want)} over the "
          f"white: {tuple(round(v, 2) for v in got)}",
          not white(got) and all(abs(a - b) <= 0.1 for a, b in zip(got, want)))
    select_border(False)


@step
def s_uv_editor():
    menu("Display/Polygons/Texture Border Edges")
    check("Texture Border Edges off again", not bpy.context.window_manager.allset_texture_border_edges)
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        C["open"] = mod(".marking.modal").run_action(bpy.context, mod(".ui.menu_map").MAP["UV/UV Editor"])


@step
def s_wait_uv():
    import sim
    C.setdefault("wait_uv", 0)
    if uv_window()[1] is None and C["wait_uv"] < 15:
        C["wait_uv"] += 1
        sim._steps.insert(0, s_wait_uv)
    redraw_all()


@step
def s_wait2():
    redraw_all()


@step
def s_shot_uv():
    check(f"UV Editor open ({C['open']})", uv_window()[1] is not None)
    shoot("gui_issue729_uv_editor.png")
    look("UV Editor open, Texture Borders on", True)
    bpy.context.window_manager.allset_uv_texture_borders = False


@step
def s_wait3():
    pass


@step
def s_shot_uv_off():
    shoot("gui_issue729_uv_borders_off.png")
    look("UV Editor Texture Borders off", False)
    bpy.context.window_manager.allset_uv_texture_borders = True


run()
