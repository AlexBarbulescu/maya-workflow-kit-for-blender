"""#670 in a real UI: Ctrl+Shift+drag on a Move handle slides a picked edge loop along the side edges under the
scene and key conditions a modeller often has on: soft selection, symmetry, snapping, Preserve UVs, X-ray, a rotated
and scaled object, other manipulator orientations and pivots, Shift pressed before Ctrl, the right-hand Ctrl and
Shift keys, and a second mesh in edit mode with it."""
import os
import sys
from importlib import import_module

import bmesh
import bpy
from mathutils import Quaternion, Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import check, ev, modal_names, run, setup, step, tap, view3d, win, MODULE, SLIDE_OPS  # noqa: E402

C = {}
SLIDES = SLIDE_OPS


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


def on_an_edge(co):
    """A middle-loop vertex slid along a side edge keeps x and y at +-1 and stays in the cube."""
    return all(abs(abs(c) - 1.0) < 1e-4 for c in co[:2]) and abs(co[2]) <= 1.0 + 1e-4


def running(names):
    return [name for name in modal_names() if name in names]


def reset():
    with override():
        b = bm()
        b.verts.ensure_lookup_table()
        for v, co in zip(b.verts, C['start']):
            v.co = co
        b.normal_update()
        bmesh.update_edit_mesh(cube().data)
    view3d()[0].tag_redraw()


def mid_loop(e):
    return all(abs(v.co.z) < 1e-4 for v in e.verts)


def screen(world):
    _area, region = view3d()
    p = location_3d_to_region_2d(region, region.data, world)
    return Vector((region.x + p.x, region.y + p.y))


def handle_point(role, data=None):
    """Window point on a Move manipulator handle of the current selection."""
    gz = next(g for g, r, d in C['group'].handles if r == role and (data is None or d == data))
    at = mod('ui.manipulator').PLANE_AT
    local = {'AXIS': Vector((0, 0, 0.6)), 'PLANE': Vector((at, at, 0)), 'CENTER': Vector()}[role]
    return screen(gz.matrix_world @ local)


def hover_loop_edge():
    """Mouse on the middle-loop edge nearest the viewer."""
    region = view3d()[1]
    eye = region.data.view_matrix.inverted().translation
    mw = cube().matrix_world
    edges = [e for e in bm().edges if mid_loop(e)]
    e = min(edges, key=lambda e: (mw @ ((e.verts[0].co + e.verts[1].co) / 2) - eye).length)
    p = screen(mw @ ((e.verts[0].co + e.verts[1].co) / 2))
    ev('MOUSEMOVE', 'NOTHING', x=int(p.x), y=int(p.y))


def pick_loop():
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        C['pick'] = bpy.ops.allset.loop_pick('INVOKE_DEFAULT', between=False)


KEYS = {
    'ctrl_shift': (('LEFT_CTRL', {"ctrl": True}), ('LEFT_SHIFT', {"ctrl": True, "shift": True})),
    'shift_ctrl': (('LEFT_SHIFT', {"shift": True}), ('LEFT_CTRL', {"ctrl": True, "shift": True})),
    'right': (('RIGHT_CTRL', {"ctrl": True}), ('RIGHT_SHIFT', {"ctrl": True, "shift": True})),
}


def case(prefix, what, apply=None, restore=None, keys='ctrl_shift', start=lambda: handle_point('AXIS', 'Z'),
         delta=Vector((0, -40))):
    """Set the condition, pick the middle loop, Ctrl+Shift+drag from ``start()``, check that the edge slide ran and
    the 4 loop vertices slid along the side edges, put the condition back."""
    on = {"ctrl": True, "shift": True}

    def s_select():
        reset()
        if apply:
            with override():
                apply()
        with override():
            bpy.ops.mesh.select_all(action='DESELECT')
        hover_loop_edge()
    def s_pick():
        pick_loop()
        b = bm()
        C['loop'] = sorted({v.index for e in b.edges if e.select for v in e.verts})
        C['before'] = coords()

    def s_hover():
        C['a'] = start()
        ev('MOUSEMOVE', 'NOTHING', x=int(C['a'].x), y=int(C['a'].y))
        ev('MOUSEMOVE', 'NOTHING', x=int(C['a'].x) + 1, y=int(C['a'].y))

    def s_press():
        for key, mods in KEYS[keys]:
            ev(key, 'PRESS', **mods)
        ev('LEFTMOUSE', 'PRESS', x=int(C['a'].x) + 1, y=int(C['a'].y), **on)

    def s_move():
        for f in (0.25, 0.5):
            q = C['a'] + delta * f
            ev('MOUSEMOVE', 'NOTHING', x=int(q.x), y=int(q.y), **on)
        C[prefix] = running(SLIDES)
        C[prefix + '_all'] = modal_names()
        for f in (0.75, 1.0):
            q = C['a'] + delta * f
            ev('MOUSEMOVE', 'NOTHING', x=int(q.x), y=int(q.y), **on)

    def s_release():
        q = C['a'] + delta
        ev('LEFTMOUSE', 'RELEASE', x=int(q.x), y=int(q.y), **on)
        (k1, _m1), (k2, _m2) = KEYS[keys]
        ev(k2, 'RELEASE', **({"ctrl": True} if k2.endswith('SHIFT') else {"shift": True}))
        ev(k1, 'RELEASE')

    def s_check():
        after = coords()
        loop = [after[i] for i in C['loop']]
        moved = [i for i in C['loop'] if (after[i] - C['before'][i]).length > 1e-3]
        ran = C.get(prefix) or ()
        check(f"{what}: the double-click picked the 4-edge loop ({C.get('pick')}, {len(C['loop'])} vertices)",
              len(C['loop']) == 4)
        check(f"{what}: Ctrl+Shift+drag runs the edge slide ({ran}; modal {C.get(prefix + '_all')})",
              bool(ran))
        check(f"{what}: the 4 loop vertices slid along the side edges "
              f"({[tuple(round(c, 3) for c in co) for co in loop]})",
              len(moved) == 4 and all(on_an_edge(co) for co in loop))
        if restore:
            with override():
                restore()

    for f in (s_select, s_pick, s_hover, s_press, s_move, s_release, s_check):
        f.__name__ = f"s_{prefix}_{f.__name__[2:]}"
        step(f)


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
        bpy.ops.mesh.select_mode(type='EDGE')
        bpy.ops.mesh.select_all(action='DESELECT')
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
    tool = bpy.context.workspace.tools.from_space_view3d_mode('EDIT_MESH')
    check(f"the W key picks the Move tool ({tool.idname if tool else None})",
          tool is not None and tool.idname == 'builtin.move')


def ts():
    return bpy.context.scene.tool_settings


def setter(target, name, value):
    def f():
        setattr(target(), name, value)
    return f


case('plain', "no extra condition")
case('soft', "soft selection on", setter(ts, 'use_proportional_edit', True), setter(ts, 'use_proportional_edit', False))
case('sym', "symmetry X on", setter(lambda: cube().data, 'use_mirror_x', True),
     setter(lambda: cube().data, 'use_mirror_x', False))
case('snap_grid', "snapping on (increment)", setter(ts, 'use_snap', True), setter(ts, 'use_snap', False))


def snap_vertex():
    ts().use_snap = True
    ts().snap_elements = {'VERTEX'}


case('snap_vertex', "snapping on (vertex)", snap_vertex, setter(ts, 'use_snap', False))
case('uvs', "Preserve UVs on", setter(ts, 'use_transform_correct_face_attributes', True),
     setter(ts, 'use_transform_correct_face_attributes', False))
case('xray', "X-ray on", setter(lambda: view3d()[0].spaces.active.shading, 'show_xray', True),
     setter(lambda: view3d()[0].spaces.active.shading, 'show_xray', False))
case('pivot_cursor', "pivot = 3D cursor", setter(ts, 'transform_pivot_point', 'CURSOR'),
     setter(ts, 'transform_pivot_point', 'MEDIAN_POINT'))
case('pivot_individual', "pivot = individual origins", setter(ts, 'transform_pivot_point', 'INDIVIDUAL_ORIGINS'),
     setter(ts, 'transform_pivot_point', 'MEDIAN_POINT'))


def orient(kind):
    def f():
        bpy.context.scene.transform_orientation_slots[0].type = kind
    return f


case('orient_local', "manipulator orientation Local", orient('LOCAL'), orient('GLOBAL'))
case('orient_normal', "manipulator orientation Normal", orient('NORMAL'), orient('GLOBAL'))
case('shift_first', "Shift pressed before Ctrl", keys='shift_ctrl')
case('right_keys', "right-hand Ctrl and Shift", keys='right')


def xform_on():
    cube().rotation_euler = (0.3, 0.2, 0.5)
    cube().scale = (1.5, 1.0, 0.7)


def xform_off():
    cube().rotation_euler = (0, 0, 0)
    cube().scale = (1, 1, 1)


case('xform', "rotated and non-uniformly scaled object", xform_on, xform_off)


def second_on():
    bpy.ops.object.mode_set(mode='OBJECT')
    me = bpy.data.meshes.new("Other")
    b = bmesh.new()
    bmesh.ops.create_cube(b, size=1.0)
    b.to_mesh(me)
    other = bpy.data.objects.new("Other", me)
    other.location = (4, 0, 0)
    bpy.context.scene.collection.objects.link(other)
    other.select_set(True)
    cube().select_set(True)
    bpy.context.view_layer.objects.active = cube()
    bpy.ops.object.mode_set(mode='EDIT')


case('multi', "a second mesh in edit mode too", second_on)


run()
