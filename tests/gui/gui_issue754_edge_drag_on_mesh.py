"""#754: in Edge mode with an edge already picked, a drag that starts on the mesh (inside a face, where the Maya
pre-selection highlight shows an edge) is a marquee with the Move, Rotate and Scale tools too, like Maya: it picks the
same edges as with the Select tool (Shift+drag adds them) and moves nothing."""

import os
import sys

import bmesh
import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import check, ev, run, setup, step, view3d, win, load_maya_layout  # noqa: E402

GUI_TIMEOUT = 300
S = {}
TOOLS = ("builtin.select_box", "builtin.move", "builtin.rotate", "builtin.scale")   # the Select tool first: reference


def ctx():
    area, r = view3d()
    return bpy.context.temp_override(window=win(), area=area, region=r)


def ob():
    return bpy.data.objects[S["name"]]


def px(co):
    _area, r = view3d()
    p = location_3d_to_region_2d(r, r.data, ob().matrix_world @ co)
    return r.x + int(round(p.x)), r.y + int(round(p.y))


def picked():
    bm = bmesh.from_edit_mesh(ob().data)
    return {e.index for e in bm.edges if e.select}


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
        bpy.context.scene.tool_settings.mesh_select_mode = (False, True, False)
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.view3d.view_selected()
        bpy.ops.mesh.select_all(action='DESELECT')


def case(tool, shift):
    name = f"{tool.split('.')[1]}{' shift' if shift else ''}"

    @step
    def s_pick():
        with ctx():
            bpy.ops.wm.tool_set_by_id(name=tool)
        bm = bmesh.from_edit_mesh(ob().data)
        for el in (*bm.verts, *bm.edges, *bm.faces):
            el.select = False
        low = min(bm.edges, key=lambda e: sum(v.co.z + v.co.y for v in e.verts))    # one edge picked, far away
        low.select_set(True)
        bm.select_flush_mode()
        bmesh.update_edit_mesh(ob().data)
        S["first"] = low.index
        # a drag from the middle of the top face (the pre-selection highlight shows an edge there) out past a corner
        top = max(bm.faces, key=lambda f: f.calc_center_median().z)
        c = top.calc_center_median()
        far = max(top.verts, key=lambda v: v.co.x + v.co.y).co
        S["start"], S["end"] = px(c), px(far + (far - c) * 0.4)
        S["coords"] = [v.co.copy() for v in bm.verts]
        ev('MOUSEMOVE', 'NOTHING', x=S["start"][0], y=S["start"][1])

    @step
    def s_drag():
        (x0, y0), (x1, y1) = S["start"], S["end"]
        if shift:
            ev('LEFT_SHIFT', 'PRESS', shift=True)
        ev('LEFTMOUSE', 'PRESS', x=x0, y=y0, shift=shift)
        for i in range(1, 11):
            ev('MOUSEMOVE', 'NOTHING', x=int(x0 + (x1 - x0) * i / 10), y=int(y0 + (y1 - y0) * i / 10), shift=shift)

    @step
    def s_release():
        ev('LEFTMOUSE', 'RELEASE', x=S["end"][0], y=S["end"][1], shift=shift)
        if shift:
            ev('LEFT_SHIFT', 'RELEASE')

    @step
    def s_wait():
        pass

    @step
    def s_check():
        got = picked()
        bm = bmesh.from_edit_mesh(ob().data)
        moved = any((v.co - c).length > 1e-6 for v, c in zip(bm.verts, S["coords"]))
        if tool == TOOLS[0]:
            S[("ref", shift)] = got
            check(f"{name}: the marquee picks edges ({sorted(got)})",
                  len(got - {S['first']}) >= 1 and (S["first"] in got) == shift and not moved)
        else:
            want = S[("ref", shift)]
            check(f"{name}: a drag starting on the mesh is a marquee (want {sorted(want)}, got {sorted(got)}, "
                  f"mesh moved: {moved})", got == want and not moved)
        if moved:
            with ctx():
                bpy.ops.ed.undo()


for _shift in (False, True):
    for _tool in TOOLS:
        case(_tool, _shift)

run()
