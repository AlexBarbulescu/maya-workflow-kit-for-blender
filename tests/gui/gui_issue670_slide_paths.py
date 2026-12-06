"""#670 in a real UI, every way into a Move tool slide: Ctrl+Shift+drag on the centre, plane and axis handles,
Ctrl+Shift+middle-drag anywhere (with or without a handle picked first), for a vertex, one edge (not a loop), an edge
loop and a face; the Move tool picked from the toolbar, with Q then W, or set up again after it carried Blender's own
gizmo. The slide follows the handle, like Maya: a horizontal handle leaves a middle-row edge or loop where it was.
A Ctrl+Shift+left-drag away from the manipulator box-adds to the selection and moves nothing, like Maya."""
import os
import sys
import time
from importlib import import_module

import bmesh
import bpy
from mathutils import Quaternion, Vector
from mathutils.geometry import intersect_point_line
from bpy_extras.view3d_utils import location_3d_to_region_2d

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import check, ev, modal_names, run, setup, step, tap, view3d, win, MODULE, SLIDE_OPS  # noqa: E402

C = {}
SLIDES = SLIDE_OPS
ON = {"ctrl": True, "shift": True}


def mod(name):
    return import_module(MODULE + '.' + name)


def override():
    area, region = view3d()
    return bpy.context.temp_override(window=win(), area=area, region=region, space_data=area.spaces.active)


def cube():
    return bpy.data.objects['Cube']


def bm():
    return bmesh.from_edit_mesh(cube().data)


def coords():
    b = bm()
    b.verts.ensure_lookup_table()
    return [v.co.copy() for v in b.verts]


def running(names):
    return [name for name in modal_names() if name in names]


def screen(world):
    _area, region = view3d()
    p = location_3d_to_region_2d(region, region.data, world)
    return Vector((region.x + p.x, region.y + p.y))


def handle_point(role, data=None):
    gz = next(g for g, r, d in C['group'].handles if r == role and (data is None or d == data))
    at = mod('ui.manipulator').PLANE_AT
    local = {'AXIS': Vector((0, 0, 0.6)), 'PLANE': Vector((at, at, 0)), 'CENTER': Vector()}[role]
    return screen(gz.matrix_world @ local)


def empty_point():
    _area, region = view3d()
    return Vector((region.x + region.width * 0.15, region.y + region.height * 0.2))


def reset():
    with override():
        b = bm()
        b.verts.ensure_lookup_table()
        for v, co in zip(b.verts, C['start']):
            v.co = co
        b.normal_update()
        bmesh.update_edit_mesh(cube().data)


# --- selections on the cube with a middle loop (z = 0) ---------------------------------------------------------

def sel_vert(b):
    v = next(v for v in b.verts if (v.co - Vector((1, 1, 0))).length < 1e-4)
    v.select = True


def sel_edge(b):
    e = next(e for e in b.edges if all(abs(v.co.z) < 1e-4 and abs(v.co.x - 1) < 1e-4 for v in e.verts))
    e.select = True


def sel_loop(b):
    for e in b.edges:
        if all(abs(v.co.z) < 1e-4 for v in e.verts):
            e.select = True


def sel_face(b):
    f = next(f for f in b.faces if all(abs(v.co.z - 1) < 1e-4 for v in f.verts))
    f.select = True


SELECTIONS = {'VERT': sel_vert, 'EDGE': sel_edge, 'LOOP': sel_loop, 'FACE': sel_face}


def select(kind):
    reset()
    with override():
        bpy.ops.mesh.select_mode(type={'LOOP': 'EDGE'}.get(kind, kind))
        bpy.ops.mesh.select_all(action='DESELECT')
        b = bm()
        SELECTIONS[kind](b)
        b.select_flush_mode()
        bmesh.update_edit_mesh(cube().data)
    view3d()[0].tag_redraw()
    C['before'] = coords()
    C['edges'] = [(e.verts[0].index, e.verts[1].index) for e in bm().edges]
    C['selected'] = sum(1 for v in bm().verts if v.select)


def slid_on_edges():
    """(moved vertex count, every moved vertex lies on one of its own edges as they were before the drag)."""
    after = coords()
    before = C['before']
    moved = [i for i in range(len(after)) if (after[i] - before[i]).length > 1e-3]

    def on_own_edge(i):
        for a, b in C['edges']:
            if i in (a, b):
                j = b if a == i else a
                p, t = intersect_point_line(after[i], before[i], before[j])
                if 0.0 <= t <= 1.0 + 1e-4 and (p - after[i]).length < 1e-4:
                    return True
        return False
    return len(moved), all(on_own_edge(i) for i in moved)


def drag_steps(prefix, start, delta, button='LEFTMOUSE', mods=ON):
    def s_hover():
        C['a'] = start()
        ev('MOUSEMOVE', 'NOTHING', x=int(C['a'].x), y=int(C['a'].y))
        ev('MOUSEMOVE', 'NOTHING', x=int(C['a'].x) + 1, y=int(C['a'].y))

    def s_press():
        if mods:
            ev('LEFT_CTRL', 'PRESS', ctrl=True)
            ev('LEFT_SHIFT', 'PRESS', ctrl=True, shift=True)
        ev(button, 'PRESS', x=int(C['a'].x) + 1, y=int(C['a'].y), **mods)

    def s_move():
        for f in (0.25, 0.5):
            q = C['a'] + delta * f
            ev('MOUSEMOVE', 'NOTHING', x=int(q.x), y=int(q.y), **mods)
        C[prefix] = running(SLIDES)
        C[prefix + '_all'] = modal_names()
        for f in (0.75, 1.0):
            q = C['a'] + delta * f
            ev('MOUSEMOVE', 'NOTHING', x=int(q.x), y=int(q.y), **mods)

    def s_release():
        q = C['a'] + delta
        ev(button, 'RELEASE', x=int(q.x), y=int(q.y), **mods)
        if mods:
            ev('LEFT_SHIFT', 'RELEASE', ctrl=True)
            ev('LEFT_CTRL', 'RELEASE')
    for f in (s_hover, s_press, s_move, s_release):
        f.__name__ = f"s_{prefix}_{f.__name__[2:]}"
        step(f)


def case(prefix, what, kind, start, delta=Vector((-30, -40)), button='LEFTMOUSE', before=(), stays=False):
    """``stays``: like Maya, the handle's move has no part along any edge the selection may slide on (a middle-row
    edge or loop dragged by a horizontal handle), so the slide runs and nothing moves."""
    def s_select():
        select(kind)
    s_select.__name__ = f"s_{prefix}_select"
    step(s_select)
    for f in before:
        step(f)
    drag_steps(prefix, start, delta, button)

    def s_check():
        ran = C.get(prefix) or ()
        n, ok = slid_on_edges()
        check(f"{what}: a slide runs ({ran}; modal {C.get(prefix + '_all')})", bool(ran))
        if stays:
            check(f"{what}: the selection stays where it was ({n} vertices moved)", n == 0)
        else:
            check(f"{what}: the selection slid along its edges ({n} vertices moved)", n > 0 and ok)
    s_check.__name__ = f"s_{prefix}_check"
    step(s_check)


def tool_id():
    tool = bpy.context.workspace.tools.from_space_view3d_mode('EDIT_MESH')
    return tool.idname if tool else None, tool.widget if tool else None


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
        ob = cube()
        bpy.ops.object.select_all(action='DESELECT')
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.context.tool_settings.use_snap = False
        bpy.ops.object.mode_set(mode='EDIT')
        b = bm()
        sides = [e for e in b.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 1.0]
        bmesh.ops.subdivide_edges(b, edges=sides, cuts=1, use_grid_fill=True)
        bmesh.update_edit_mesh(cube().data)
        region = view3d()[1]
        region.data.view_rotation = Quaternion((0.82, 0.42, 0.17, 0.34))
        region.data.view_location = (0, 0, 0)
        region.data.view_distance = 9
        mod('preferences').get(bpy.context).transform_constraint = 'NONE'
    C['start'] = coords()


@step
def s_w_key():
    ev('MOUSEMOVE', 'NOTHING', x=C['mouse'][0], y=C['mouse'][1])
    tap('W')


@step
def s_w_check():
    check(f"the W key picks the Move tool with the kit manipulator {tool_id()}",
          tool_id() == ('builtin.move', mod('ui.manipulator').GROUP))


# 1) centre and plane handles (and the axes), every component kind
for kind in ('VERT', 'EDGE', 'LOOP', 'FACE'):
    k = kind.lower()
    case(f'{k}_centre', f"{kind}: centre handle", kind, lambda: handle_point('CENTER'))
    level = kind in ('EDGE', 'LOOP')      # a middle-row edge / loop: a horizontal handle slides it nowhere
    case(f'{k}_plane', f"{kind}: XY plane handle", kind, lambda: handle_point('PLANE', 'XY'), stays=level)
    case(f'{k}_x', f"{kind}: X arrow", kind, lambda: handle_point('AXIS', 'X'), stays=level)
    case(f'{k}_z', f"{kind}: Z arrow", kind, lambda: handle_point('AXIS', 'Z'))
    # 2) middle-drag anywhere, no handle picked
    case(f'{k}_mmb', f"{kind}: Ctrl+Shift+middle-drag away from the manipulator", kind, empty_point,
         button='MIDDLEMOUSE')


def click_x():
    """A plain click on the X arrow: it stays the active handle."""
    p = handle_point('AXIS', 'X')
    ev('MOUSEMOVE', 'NOTHING', x=int(p.x), y=int(p.y))
    ev('MOUSEMOVE', 'NOTHING', x=int(p.x) + 1, y=int(p.y))
    ev('LEFTMOUSE', 'PRESS', x=int(p.x) + 1, y=int(p.y))
    ev('LEFTMOUSE', 'RELEASE', x=int(p.x) + 1, y=int(p.y))


def click_x_check():
    C['active'] = dict(mod('operators.manip').HANDLES).get('TRANSLATE')
    C['after_click'] = coords()


# 2) ... with the X arrow picked first
for kind in ('VERT', 'EDGE', 'LOOP', 'FACE'):
    k = kind.lower()
    case(f'{k}_mmb_axis', f"{kind}: X arrow picked, then Ctrl+Shift+middle-drag away from the manipulator", kind,
         empty_point, button='MIDDLEMOUSE', before=(click_x, click_x_check), stays=kind in ('EDGE', 'LOOP'))


@step
def s_active_check():
    check(f"a click on the X arrow makes it the active handle ({C.get('active')})",
          C.get('active') is not None and tuple(C['active'].get('constraint_axis', ())) == (True, False, False))


# 3) Ctrl+Shift+left-drag away from the manipulator: a box that adds to the selection, nothing moves
@step
def s_box_select():
    select('VERT')


def box_steps():
    def s_box_hover():
        _area, region = view3d()
        a = screen(Vector((0, 0, 0)))
        C['ba'] = Vector((region.x + 20, region.y + region.height - 40))
        C['bb'] = a + (a - C['ba']) * 0.6
        ev('MOUSEMOVE', 'NOTHING', x=int(C['ba'].x), y=int(C['ba'].y))

    def s_box_press():
        ev('LEFT_CTRL', 'PRESS', ctrl=True)
        ev('LEFT_SHIFT', 'PRESS', ctrl=True, shift=True)
        ev('LEFTMOUSE', 'PRESS', x=int(C['ba'].x), y=int(C['ba'].y), **ON)

    def s_box_move():
        for f in (0.1, 0.3, 0.6):
            q = C['ba'] + (C['bb'] - C['ba']) * f
            ev('MOUSEMOVE', 'NOTHING', x=int(q.x), y=int(q.y), **ON)
        C['box'] = running(SLIDES)
        C['box_all'] = [op.bl_idname for op in win().modal_operators]
        ev('MOUSEMOVE', 'NOTHING', x=int(C['bb'].x), y=int(C['bb'].y), **ON)

    def s_box_release():
        ev('LEFTMOUSE', 'RELEASE', x=int(C['bb'].x), y=int(C['bb'].y), **ON)
        ev('LEFT_SHIFT', 'RELEASE', ctrl=True)
        ev('LEFT_CTRL', 'RELEASE')

    def s_box_check():
        n, _ok = slid_on_edges()
        now = sum(1 for v in bm().verts if v.select)
        check(f"Ctrl+Shift+left-drag away from the manipulator runs no slide ({C.get('box')}; modal "
              f"{C.get('box_all')})", not C.get('box'))
        check(f"... moves nothing ({n} vertices moved)", n == 0)
        check(f"... and adds to the selection like Maya ({C['selected']} -> {now} vertices)", now > C['selected'])
    for f in (s_box_hover, s_box_press, s_box_move, s_box_release, s_box_check):
        step(f)


box_steps()


# 5) other ways to the Move tool
def toolbar_move():
    with override():
        bpy.ops.wm.tool_set_by_id(name='builtin.select_box')
        bpy.ops.wm.tool_set_by_id(name='builtin.move')     # what the toolbar button runs
    C['tool'] = tool_id()


def q_then_w():
    ev('MOUSEMOVE', 'NOTHING', x=C['mouse'][0], y=C['mouse'][1])
    tap('Q')
    tap('W')


def blender_gizmo():
    """The Move tool set up with Blender's own gizmo group (as a tool from another session could be)."""
    with override():
        tool = bpy.context.workspace.tools.from_space_view3d_mode('EDIT_MESH')
        mod('ui.manipulator_tools').resetup(tool, 'EDIT_MESH', widget="VIEW3D_GGT_xform_gizmo")
    C['stale_tool'] = tool_id()
    C['t0'] = time.time()


def blender_gizmo_wait():
    view3d()[0].tag_redraw()


def blender_gizmo_check():
    C['fixed'] = tool_id()


case('toolbar', "Move tool from the toolbar: edge, Z arrow", 'EDGE', lambda: handle_point('AXIS', 'Z'),
     before=(toolbar_move,))
case('qw', "Q then W: edge, Z arrow", 'EDGE', lambda: handle_point('AXIS', 'Z'), before=(q_then_w,))
case('stale', "Move tool that carried Blender's gizmo: edge, Z arrow", 'EDGE', lambda: handle_point('AXIS', 'Z'),
     before=(blender_gizmo, blender_gizmo_wait, blender_gizmo_wait, blender_gizmo_check))


@step
def s_tool_checks():
    g = mod('ui.manipulator').GROUP
    check(f"the toolbar's Move button sets the kit manipulator {C.get('tool')}", C.get('tool') == ('builtin.move', g))
    check(f"the Move tool did carry Blender's gizmo before {C.get('stale_tool')}",
          C.get('stale_tool') == ('builtin.move', 'VIEW3D_GGT_xform_gizmo'))
    check(f"a Move tool carrying Blender's gizmo {C.get('stale_tool')} gets the kit manipulator back {C.get('fixed')}",
          C.get('fixed') == ('builtin.move', g))


run()
