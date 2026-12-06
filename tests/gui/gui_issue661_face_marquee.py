"""#661 in a real UI, face selection: a marquee picks faces by Maya's "Select faces with" rule. Whole face (the start
value) takes every face the box touches, also a box inside one face; Center only the faces whose centre is inside.
The 3D View: selecting through and not (Blender's own drag then, without X-ray); Shift toggles, Ctrl removes. The UV
Editor: Whole face by default with UV Sync Selection on and off, Center by its own preference. With Preselection
Highlight off the UV Editor shows no pre-selection either. In Center mode the face centres show as blue dots (3D View
and UV Editor), in Whole face mode not. The Lasso follows the same rule: Center takes only a face whose centre is
inside the outline, Whole face also a face the outline only touches (the kit's lasso while selecting through, Blender's
own lasso without it)."""
import os
import sys
from importlib import import_module

import bmesh
import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Quaternion, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import check, ev, run, screenshot, setup, step, view3d, win, MODULE  # noqa: E402

C = {}


def prefs():
    return import_module(MODULE + ".preferences").get()


def override():
    area, region = view3d()
    return bpy.context.temp_override(window=win(), area=area, region=region, space_data=area.spaces.active)


def bm():
    return bmesh.from_edit_mesh(bpy.context.edit_object.data)


def selected():
    return {f.index for f in bm().faces if f.select}


def screen(world):
    _area, region = view3d()
    p = location_3d_to_region_2d(region, region.data, world)
    return Vector((region.x + p.x, region.y + p.y))


def rect_3d(a, b):
    pa, pb = screen(Vector(a)), screen(Vector(b))
    return int(min(pa.x, pb.x)), int(min(pa.y, pb.y)), int(max(pa.x, pb.x)), int(max(pa.y, pb.y))


def uv_region():
    area = C["uv_area"]
    return area, next(r for r in area.regions if r.type == 'WINDOW')


def rect_uv(a, b):
    _area, region = uv_region()
    xa, ya = region.view2d.view_to_region(*a, clip=False)
    xb, yb = region.view2d.view_to_region(*b, clip=False)
    return region.x + min(xa, xb), region.y + min(ya, yb), region.x + max(xa, xb), region.y + max(ya, yb)


def drag(prefix, rect_of, shift=False, ctrl=False):
    def start():
        x0, y0, x1, y1 = C[prefix] = rect_of()
        ev('MOUSEMOVE', 'NOTHING', x=x0, y=y0)
        if ctrl:
            ev('LEFT_CTRL', 'PRESS', ctrl=True)
        if shift:
            ev('LEFT_SHIFT', 'PRESS', ctrl=ctrl, shift=True)
        ev('LEFTMOUSE', 'PRESS', x=x0, y=y0, ctrl=ctrl, shift=shift)

    def move():
        x0, y0, x1, y1 = C[prefix]
        for k in range(1, 6):
            ev('MOUSEMOVE', 'NOTHING', x=x0 + (x1 - x0) * k // 5, y=y0 + (y1 - y0) * k // 5, ctrl=ctrl, shift=shift)

    def release():
        x0, y0, x1, y1 = C[prefix]
        C[prefix + '_running'] = any(op.bl_idname == 'ALLSET_OT_face_box' for op in win().modal_operators)
        ev('LEFTMOUSE', 'RELEASE', x=x1, y=y1, ctrl=ctrl, shift=shift)
        if shift:
            ev('LEFT_SHIFT', 'RELEASE', ctrl=ctrl)
        if ctrl:
            ev('LEFT_CTRL', 'RELEASE')

    for f in (start, move, release):
        f.__name__ = f"s_{prefix}_{f.__name__}"
        step(f)


def shot_path():
    import tempfile
    return os.path.join(bpy.app.tempdir or tempfile.gettempdir(), "issue661_dots.png")


def dot_at(x, y):
    """The screenshot shows a blue dot pixel within 3 px of window point (x, y)."""
    img = bpy.data.images.load(shot_path())
    w, _h = img.size
    px = list(img.pixels)
    bpy.data.images.remove(img)
    for dy in range(-3, 4):
        for dx in range(-3, 4):
            i = ((int(y) + dy) * w + int(x) + dx) * 4
            if 0 <= i < len(px) - 3:
                r, g, b = px[i:i + 3]
                if b > 0.6 and g > 0.5 and r < 0.45:
                    return True
    return False


def deselect():
    with override():
        bpy.ops.mesh.select_all(action='DESELECT')


# the 4 x 4 grid (size 4, faces 1 x 1 from -2 to 2), seen from the top
def strip():         # a thin box across the two middle rows: touches 8 faces, holds no centre
    return rect_3d((-1.2, -0.3, 0), (1.2, 0.3, 0))


def in_face():       # a box inside the face from (0, 0) to (1, 1), round its centre
    return rect_3d((0.3, 0.3, 0), (0.7, 0.7, 0))


def faces_at(points):
    out = set()
    for f in bm().faces:
        c = f.calc_center_median()
        if any(abs(c.x - x) < 1e-4 and abs(c.y - y) < 1e-4 for x, y in points):
            out.add(f.index)
    return out


STRIP = [(x, y) for x in (-1.5, -0.5, 0.5, 1.5) for y in (-0.5, 0.5)]


@step
def s_setup():
    C['mouse'] = setup()
    with override():
        if bpy.context.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        for ob in list(bpy.data.objects):
            bpy.data.objects.remove(ob)
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=4, y_subdivisions=4, size=4)
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_mode(type='FACE')
        bpy.ops.mesh.select_all(action='DESELECT')
        bpy.ops.wm.tool_set_by_id(name='builtin.select_box')
        region = view3d()[1]
        region.data.view_rotation = Quaternion((1, 0, 0, 0))
        region.data.view_perspective = 'ORTHO'
        region.data.view_location = (0, 0, 0)
        region.data.view_distance = 9
        shading = view3d()[0].spaces.active.shading
        shading.type = 'SOLID'
        shading.show_xray = False
    check(f"Select faces with starts at Whole face, in the UV Editor too ({prefs().select_faces_with}, "
          f"{prefs().uv_select_faces_with})", prefs().select_faces_with == 'WHOLE'
          and prefs().uv_select_faces_with == 'WHOLE')
    prefs().select_through = True


drag('whole', strip)


@step
def s_check_whole():
    got = selected()
    check(f"Whole face: the kit's box runs ({C.get('whole_running')}) and picks every face it touches "
          f"({sorted(got)})", C.get('whole_running') and got == faces_at(STRIP))
    check("no X-ray was left on", not view3d()[0].spaces.active.shading.show_xray)
    deselect()


drag('inside', in_face)


@step
def s_check_inside():
    check(f"a box inside one face picks that face ({sorted(selected())})", selected() == faces_at([(0.5, 0.5)]))


drag('toggle', strip, shift=True)


@step
def s_check_toggle():
    want = faces_at(STRIP) - faces_at([(0.5, 0.5)])
    check(f"Shift toggles the touched faces ({sorted(selected())})", selected() == want)


drag('remove', strip, ctrl=True)


@step
def s_check_remove():
    check(f"Ctrl removes them ({sorted(selected())})", not selected())
    prefs().select_faces_with = 'CENTER'


drag('centre_strip', strip)


@step
def s_check_centre_strip():
    check(f"Center: a box holding no face centre picks nothing ({sorted(selected())})", not selected())


drag('centre_face', in_face)


@step
def s_check_centre_face():
    check(f"Center: the face whose centre is inside ({sorted(selected())})", selected() == faces_at([(0.5, 0.5)]))
    deselect()
    for a in win().screen.areas:
        a.tag_redraw()


@step
def s_shot_centre():
    screenshot(shot_path())


@step
def s_check_dots():
    p = screen(Vector((-1.5, 1.5, 0)))
    check(f"Center: a blue dot on an unselected face's centre (window {p.x:.0f}, {p.y:.0f})", dot_at(p.x, p.y))
    prefs().select_faces_with = 'WHOLE'
    for a in win().screen.areas:
        a.tag_redraw()


@step
def s_shot_whole():
    screenshot(shot_path())


@step
def s_check_no_dots():
    p = screen(Vector((-1.5, 1.5, 0)))
    check("Whole face: no dot there", not dot_at(p.x, p.y))
    prefs().select_faces_with = 'WHOLE'
    prefs().select_through = False


def lasso_drag(prefix, corners, shift=False):
    """A Lasso drag round the world rectangle ``corners`` ((x0, y0), (x1, y1)) on the grid."""
    def start():
        (x0, y0), (x1, y1) = corners
        loop = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        pts = []
        for a, b in zip(loop, loop[1:] + loop[:1]):
            for k in range(6):
                pts.append(screen(Vector((a[0] + (b[0] - a[0]) * k / 6, a[1] + (b[1] - a[1]) * k / 6, 0))))
        C[prefix] = [(int(p.x), int(p.y)) for p in pts]
        x, y = C[prefix][0]
        ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
        ev('LEFTMOUSE', 'PRESS', x=x, y=y)

    def move():
        for x, y in C[prefix][1:]:
            ev('MOUSEMOVE', 'NOTHING', x=x, y=y)

    def release():
        x, y = C[prefix][0]
        ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
        C[prefix + '_running'] = any(op.bl_idname == 'ALLSET_OT_component_lasso' for op in win().modal_operators)
        ev('LEFTMOUSE', 'RELEASE', x=x, y=y)

    for f in (start, move, release):
        f.__name__ = f"s_{prefix}_{f.__name__}"
        step(f)


CORNER_ONLY = ((0.1, 0.1), (0.35, 0.35))       # inside the face from (0, 0) to (1, 1), away from its centre
ROUND_CENTRE = ((0.4, 0.4), (0.6, 0.6))


@step
def s_lasso_setup():
    with override():
        bpy.ops.wm.tool_set_by_id(name='builtin.select_lasso')
    deselect()
    prefs().select_faces_with = 'CENTER'
    prefs().select_through = True


lasso_drag('lasso_c_corner', CORNER_ONLY)


@step
def s_check_lasso_c_corner():
    check(f"Lasso, Center: the kit's lasso ({C.get('lasso_c_corner_running')}) takes no face whose centre is outside "
          f"({sorted(selected())})", C.get('lasso_c_corner_running') and not selected())


lasso_drag('lasso_c_centre', ROUND_CENTRE)


@step
def s_check_lasso_c_centre():
    check(f"Lasso, Center: round a centre takes that face ({sorted(selected())})",
          selected() == faces_at([(0.5, 0.5)]))
    deselect()
    prefs().select_faces_with = 'WHOLE'


lasso_drag('lasso_w_through', CORNER_ONLY)


@step
def s_check_lasso_w_through():
    check(f"Lasso, Whole face, selecting through: the kit's lasso ({C.get('lasso_w_through_running')}) takes the "
          f"face it only touches ({sorted(selected())})",
          C.get('lasso_w_through_running') and selected() == faces_at([(0.5, 0.5)]))
    deselect()
    prefs().select_through = False


lasso_drag('lasso_w_own', CORNER_ONLY)


@step
def s_check_lasso_w_own():
    check(f"Lasso, Whole face, not through: Blender's own lasso ({C.get('lasso_w_own_running')}) takes the face it "
          f"only touches ({sorted(selected())})",
          not C.get('lasso_w_own_running') and selected() == faces_at([(0.5, 0.5)]))
    check("and turns no X-ray on", not view3d()[0].spaces.active.shading.show_xray)
    deselect()
    with override():
        bpy.ops.wm.tool_set_by_id(name='builtin.select_box')


drag('own', strip)


@step
def s_check_own():
    check(f"Whole face without selecting through: Blender's own drag ({C.get('own_running')}) takes the touched "
          f"faces ({sorted(selected())})", not C.get('own_running') and selected() == faces_at(STRIP))
    check("and turns no X-ray on", not view3d()[0].spaces.active.shading.show_xray)
    deselect()
    prefs().select_through = True
    # the Properties editor on the right becomes a UV Editor; the grid's UVs: a 4 x 4 layout over 0..1
    area = max((a for a in win().screen.areas if a.type == 'PROPERTIES'), key=lambda a: a.height)
    area.type = 'IMAGE_EDITOR'
    area.ui_type = 'UV'
    C["uv_area"] = area
    bpy.context.scene.tool_settings.use_uv_select_sync = True


@step
def s_uv_view():
    area, region = uv_region()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.image.view_all(fit_view=True)
    uv = bm().loops.layers.uv.active
    C['uv_of'] = {f.index: sum((lp[uv].uv for lp in f.loops), Vector((0, 0))) / 4 for f in bm().faces}


def uv_strip():     # across the two middle rows of UV cells (each 0.25), holding no centre
    return rect_uv((0.2, 0.45), (0.8, 0.55))


def uv_touched():
    return {i for i, c in C['uv_of'].items() if 0.0 < c.x < 1.0 and 0.25 < c.y < 0.75 and abs(c.y - 0.5) < 0.2}


def uv_point(u, v):
    _area, region = uv_region()
    x, y = region.view2d.view_to_region(u, v, clip=False)
    return region.x + x, region.y + y


@step
def s_uv_lasso_setup():
    area, region = uv_region()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.wm.tool_set_by_id(name='builtin.select_lasso', space_type='IMAGE_EDITOR')
    loop = [(0.2, 0.45), (0.8, 0.45), (0.8, 0.55), (0.2, 0.55)]
    C['uv_lasso'] = [uv_point(a[0] + (b[0] - a[0]) * k / 6, a[1] + (b[1] - a[1]) * k / 6)
                     for a, b in zip(loop, loop[1:] + loop[:1]) for k in range(6)]
    x, y = C['uv_lasso'][0]
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
    ev('LEFTMOUSE', 'PRESS', x=x, y=y)


@step
def s_uv_lasso_move():
    for x, y in C['uv_lasso'][1:] + C['uv_lasso'][:1]:
        ev('MOUSEMOVE', 'NOTHING', x=x, y=y)


@step
def s_uv_lasso_release():
    C['uv_lasso_running'] = any(op.bl_idname == 'ALLSET_OT_component_lasso' for op in win().modal_operators)
    x, y = C['uv_lasso'][0]
    ev('LEFTMOUSE', 'RELEASE', x=x, y=y)


@step
def s_check_uv_lasso():
    got = selected()
    check(f"UV Editor Lasso, Whole face: the kit's lasso ({C.get('uv_lasso_running')}) picks every face it touches "
          f"({len(got)}: {sorted(got)})", C.get('uv_lasso_running') and got == uv_touched() and len(got) == 8)
    deselect()
    area, region = uv_region()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.wm.tool_set_by_id(name='builtin.select_box', space_type='IMAGE_EDITOR')


drag('uv_whole', uv_strip)


@step
def s_check_uv_whole():
    got = selected()
    check(f"UV Editor, UV Sync on: the kit's box ({C.get('uv_whole_running')}) picks every face it touches "
          f"({len(got)}: {sorted(got)})", C.get('uv_whole_running') and got == uv_touched() and len(got) == 8)
    deselect()
    ts = bpy.context.scene.tool_settings
    ts.use_uv_select_sync = False
    ts.uv_select_mode = 'FACE'
    with override():
        bpy.ops.mesh.select_all(action='SELECT')       # UV Sync off: the UV Editor shows the selected faces
    b = bm()
    for f in b.faces:
        for lp in f.loops:
            lp.uv_select_vert = lp.uv_select_edge = False
        f.uv_select = False
    bmesh.update_edit_mesh(bpy.context.edit_object.data)


drag('uv_off', uv_strip)


def uv_picked():
    return {f.index for f in bm().faces if all(lp.uv_select_edge for lp in f.loops)}


@step
def s_check_uv_off():
    got = uv_picked()
    check(f"UV Sync off: whole faces too ({len(got)}: {sorted(got)})", got == uv_touched())
    prefs().uv_select_faces_with = 'CENTER'
    b = bm()
    for f in b.faces:
        for lp in f.loops:
            lp.uv_select_vert = lp.uv_select_edge = False
        f.uv_select = False
    bmesh.update_edit_mesh(bpy.context.edit_object.data)


drag('uv_centre', uv_strip)


@step
def s_check_uv_centre():
    check(f"UV Editor Center: no centre inside, nothing picked ({sorted(uv_picked())})", not uv_picked())
    C['uv_area'].tag_redraw()


@step
def s_shot_uv():
    screenshot(shot_path())


@step
def s_check_uv_dots():
    _area, region = uv_region()
    c = C['uv_of'][max(C['uv_of'], key=lambda i: C['uv_of'][i].y - C['uv_of'][i].x)]
    x, y = region.view2d.view_to_region(c.x, c.y, clip=False)
    check(f"UV Editor Center: a blue dot on a face centre (window {region.x + x}, {region.y + y})",
          dot_at(region.x + x, region.y + y))
    prefs().uv_select_faces_with = 'WHOLE'
    shell_preview = import_module(MODULE + ".ui.uv_shell_preview")
    area, region = uv_region()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        on = shell_preview.enabled(bpy.context)
        prefs().preselect_highlight = False
        off = shell_preview.enabled(bpy.context)
        prefs().preselect_highlight = True
    check(f"Preselection Highlight off also turns the UV Editor's pre-selection off ({on} -> {off})", on and not off)


run()
