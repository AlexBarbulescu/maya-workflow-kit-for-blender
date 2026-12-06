"""#670 in a real UI: Ctrl+Shift+drag with the Move tool slides the selection the way the handle moves it, like Maya.
An 8-sided cylinder's middle loop: the up arrow dragged up slides every loop point up its side edge by the same
amount; the X arrow, the up arrow dragged sideways and the centre handle dragged sideways leave the loop where it was;
a side edge made longer gets the same fraction of its length as the others; Esc puts the loop back and one undo step
takes the whole slide back. Headless rule tests: tests/test_issue670_move_slide.py."""
import os
import sys
from importlib import import_module

import bmesh
import bpy
from mathutils import Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import check, ev, modal_names, run, setup, step, tap, view3d, win, MODULE, EDGE_MOVE  # noqa: E402

C = {}
ON = {"ctrl": True, "shift": True}


def mod(name):
    return import_module(MODULE + '.' + name)


def override():
    area, region = view3d()
    return bpy.context.temp_override(window=win(), area=area, region=region, space_data=area.spaces.active)


def ob():
    return bpy.data.objects['Cube']


def bm():
    return bmesh.from_edit_mesh(ob().data)


def coords():
    b = bm()
    b.verts.ensure_lookup_table()
    return [v.co.copy() for v in b.verts]


def screen(world):
    _area, region = view3d()
    p = location_3d_to_region_2d(region, region.data, world)
    return Vector((region.x + p.x, region.y + p.y))


def handle_point(role, data=None):
    gz = next(g for g, r, d in C['group'].handles if r == role and (data is None or d == data))
    local = {'AXIS': Vector((0, 0, 0.6)), 'CENTER': Vector()}[role]
    return screen(gz.matrix_world @ local)


def build(raise_top=0.0):
    """The cylinder with its middle loop (z = 0) picked; ``raise_top`` lifts one top-ring point."""
    with override():
        b = bm()
        bmesh.ops.delete(b, geom=list(b.verts), context='VERTS')
        bmesh.ops.create_cone(b, cap_ends=True, segments=8, radius1=1, radius2=1, depth=2)
        sides = [e for e in b.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 1.0]
        bmesh.ops.subdivide_edges(b, edges=sides, cuts=1)
        if raise_top:
            top = max((v for v in b.verts if v.co.z > 0.5), key=lambda v: (v.co.x, v.co.y))
            top.co.z += raise_top
        bpy.ops.mesh.select_mode(type='EDGE')
        for f in b.faces:
            f.select = False
        for e in b.edges:
            e.select = all(abs(v.co.z) < 1e-4 for v in e.verts)
        for v in b.verts:
            v.select = abs(v.co.z) < 1e-4
        b.select_flush_mode()
        bmesh.update_edit_mesh(ob().data)
    view3d()[0].tag_redraw()
    C['before'] = coords()
    C['loop'] = [i for i, p in enumerate(C['before']) if abs(p.z) < 1e-4]


def drag(prefix, start, delta, raise_top=0.0, end='RELEASE'):
    """Ctrl+Shift+drag from ``start()`` by ``delta``; ``end`` 'ESC' cancels it instead of letting go."""
    def s_build():
        build(raise_top)
        with override():
            bpy.ops.ed.undo_push(message="Cylinder")     # the undo step the slide's own step goes back to

    def s_hover():
        C['a'] = start()
        ev('MOUSEMOVE', 'NOTHING', x=int(C['a'].x), y=int(C['a'].y))
        ev('MOUSEMOVE', 'NOTHING', x=int(C['a'].x) + 1, y=int(C['a'].y))

    def s_press():
        ev('LEFT_CTRL', 'PRESS', ctrl=True)
        ev('LEFT_SHIFT', 'PRESS', **ON)
        ev('LEFTMOUSE', 'PRESS', x=int(C['a'].x) + 1, y=int(C['a'].y), **ON)

    def s_move():
        for i in range(1, 9):
            q = C['a'] + delta * (i / 8)
            ev('MOUSEMOVE', 'NOTHING', x=int(q.x) + 1, y=int(q.y), **ON)

    def s_during():
        C[prefix + '_ops'] = modal_names()
        C[prefix + '_during'] = coords()

    def s_release():
        q = C['a'] + delta
        if end == 'ESC':
            ev('ESC', 'PRESS', x=int(q.x) + 1, y=int(q.y), **ON)
            ev('ESC', 'RELEASE', x=int(q.x) + 1, y=int(q.y), **ON)
            ev('LEFTMOUSE', 'RELEASE', x=int(q.x) + 1, y=int(q.y), **ON)
        else:
            ev('LEFTMOUSE', 'RELEASE', x=int(q.x) + 1, y=int(q.y), **ON)
        ev('LEFT_SHIFT', 'RELEASE', ctrl=True)
        ev('LEFT_CTRL', 'RELEASE')

    def s_record():
        C[prefix + '_after'] = coords()
        C[prefix + '_before'] = C['before']
        C[prefix + '_loop'] = C['loop']
    for f in (s_build, s_hover, s_press, s_move, s_during, s_release, s_record):
        f.__name__ = f"s_{prefix}_{f.__name__[2:]}"
        step(f)


def moves(prefix):
    before, after = C[prefix + '_before'], C[prefix + '_after']
    return [after[i] - before[i] for i in range(len(after))]


def ran(prefix, what):
    check(f"{what}: Ctrl+Shift+drag runs the Move tool's edge slide ({C.get(prefix + '_ops')})",
          EDGE_MOVE in (C.get(prefix + '_ops') or ()))


@step
def s_setup():
    C['mouse'] = setup()
    ui = mod('ui.manipulator')
    original = ui.ALLSET_GGT_xform.draw_prepare

    def spy(self, context):
        original(self, context)
        C['group'] = self
    ui.ALLSET_GGT_xform.draw_prepare = spy
    with override():
        o = ob()
        bpy.ops.object.select_all(action='DESELECT')
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        bpy.context.tool_settings.use_snap = False
        bpy.context.tool_settings.use_transform_correct_face_attributes = False
        bpy.ops.object.mode_set(mode='EDIT')
        region = view3d()[1]
        eye = Vector((7, -9, 5.5))       # looking down at the loop, world up drawn straight up
        region.data.view_rotation = (-eye).to_track_quat('-Z', 'Y')
        region.data.view_location = (0, 0, 0)
        region.data.view_distance = eye.length
        mod('preferences').get(bpy.context).transform_constraint = 'NONE'


@step
def s_w():
    ev('MOUSEMOVE', 'NOTHING', x=C['mouse'][0], y=C['mouse'][1])
    tap('W')


UP, RIGHT = Vector((0, 24)), Vector((90, 0))

drag('up', lambda: handle_point('AXIS', 'Z'), UP)


@step
def s_up_check():
    ran('up', "up arrow dragged up")
    m = moves('up')
    loop = C['up_loop']
    rises = [m[i].z for i in loop]
    check(f"up arrow dragged up: every loop point slid up its side edge by the same amount "
          f"({[round(z, 3) for z in rises]})",
          0.05 < min(rises) and max(rises) < 0.95 and max(rises) - min(rises) < 1e-4
          and all(m[i].xy.length < 1e-4 for i in loop))
    check("... nothing else moved", all(m[i].length < 1e-4 for i in range(len(m)) if i not in loop))


@step
def s_undo():
    with override():
        bpy.ops.ed.undo()


@step
def s_undo_check():
    back = coords()
    gap = max((back[i] - C['up_before'][i]).length for i in range(len(back)))
    check(f"one undo step takes the whole slide back ({gap:.5f})", gap < 1e-4)


drag('x', lambda: handle_point('AXIS', 'X'), RIGHT)
drag('side', lambda: handle_point('AXIS', 'Z'), RIGHT)
drag('centre', lambda: handle_point('CENTER'), RIGHT)


@step
def s_still_check():
    for prefix, what in (('x', "X arrow dragged along it"), ('side', "up arrow dragged sideways"),
                         ('centre', "centre handle dragged sideways")):
        ran(prefix, what)
        most = max(v.length for v in moves(prefix))
        check(f"{what}: like Maya, the loop stays where it was (largest move {most:.4f})", most < 0.01)


drag('long', lambda: handle_point('AXIS', 'Z'), UP, raise_top=1.0)


@step
def s_long_check():
    ran('long', "one side edge twice as long")
    m = moves('long')
    before = C['long_before']
    b = bm()
    b.verts.ensure_lookup_table()
    fractions = []
    for i in C['long_loop']:
        up = max((e.other_vert(b.verts[i]) for e in b.verts[i].link_edges), key=lambda u: before[u.index].z)
        fractions.append(m[i].length / (before[up.index] - before[i]).length)
    lengths = [m[i].length for i in C['long_loop']]
    check(f"one side edge twice as long: every loop point goes the same fraction of its edge "
          f"({[round(f, 3) for f in fractions]})",
          0.02 < min(fractions) and max(fractions) < 0.95 and max(fractions) - min(fractions) < 1e-4)
    check(f"... so the point under the long edge goes further ({[round(v, 3) for v in lengths]})",
          max(lengths) > min(lengths) * 1.5)


drag('esc', lambda: handle_point('AXIS', 'Z'), UP, end='ESC')


@step
def s_esc_check():
    during = max((C['esc_during'][i] - C['esc_before'][i]).length for i in C['esc_loop'])
    most = max(v.length for v in moves('esc'))
    check(f"Esc during the slide: the loop had slid ({during:.3f}) and is back where it was ({most:.5f})",
          during > 0.05 and most < 1e-4)


run()
