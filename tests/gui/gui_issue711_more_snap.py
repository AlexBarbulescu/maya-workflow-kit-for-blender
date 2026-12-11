"""#711 around the extrude manipulator, like Maya: the polyMirror arrow snaps like a Move drag (grid on: the mirror
plane on a world grid line); the Smart Extrude move arrow snaps too (grid: the cap on a grid line, point: the cap at
the height of the vertex nearest the mouse); the Universal Manipulator's centre arrows ignore the grid snap; and the
extrude manipulator's arrow does not step by the Move Tool's own Step Snap (only while J is held)."""

import os
import sys
from importlib import import_module

import bmesh
import bpy
from bpy_extras import view3d_utils
from mathutils import Euler, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, run, setup, step, view3d, win  # noqa: E402

C = {}
TARGET_Z = 3.3      # the top of the target cube: a point snap target off the grid


def mod(name):
    return import_module(MODULE + name)


def v3d_ctx():
    area, region = view3d()
    return bpy.context.temp_override(window=win(), area=area, region=region, space_data=area.spaces.active)


def redraw():
    for a in win().screen.areas:
        a.tag_redraw()


def to_window(co):
    area, region = view3d()
    p = view3d_utils.location_3d_to_region_2d(region, area.spaces.active.region_3d, co)
    return region.x + round(p.x), region.y + round(p.y)


def snapping(on, elements=('GRID',)):
    ts = bpy.context.scene.tool_settings
    ts.use_snap = on
    ts.snap_elements = set(elements)
    ts.use_snap_translate = True
    redraw()


def off_grid(v):
    return abs(v - round(v)) > 1e-3


def on_grid(v):
    return abs(v - round(v)) < 1e-4


def drag(name, points, want, before=None, after=None):
    """Steps: ``before``; hover / press at ``points()[0]``; eight moves to ``points()[1]``; release; ``want()``
    returns (ok, text); ``after`` cleans up."""
    G = {}

    @step
    def s_before():
        if before:
            before()
        redraw()

    @step
    def s_hover():
        G["a"], G["b"] = points()
        ev('MOUSEMOVE', 'NOTHING', x=G["a"][0] - 3, y=G["a"][1])
        ev('MOUSEMOVE', 'NOTHING', x=G["a"][0], y=G["a"][1])
        redraw()

    @step
    def s_press():
        ev('LEFTMOUSE', 'PRESS', x=G["a"][0], y=G["a"][1])

    @step
    def s_moves():
        (x, y), (x1, y1) = G["a"], G["b"]
        for i in range(1, 9):
            ev('MOUSEMOVE', 'NOTHING', x=x + (x1 - x) * i // 8, y=y + (y1 - y) * i // 8)

    @step
    def s_release():
        ev('LEFTMOUSE', 'RELEASE', x=G["b"][0], y=G["b"][1])

    @step
    def s_check():
        ok, text = want()
        check(f"{name} ({text})", ok)
        ev('MOUSEMOVE', 'NOTHING', x=C["x"] - 300, y=C["y"] - 200)
        snapping(False)
        if after:
            after()
        redraw()


def select_only(ob):
    for o in bpy.context.view_layer.objects:
        o.select_set(o is ob)
    bpy.context.view_layer.objects.active = ob


def top_face_only(ob):
    bm = bmesh.from_edit_mesh(ob.data)
    for f in bm.faces:
        f.select_set(False)
    max(bm.faces, key=lambda f: f.calc_center_median().z).select_set(True)
    bm.select_flush_mode()
    bmesh.update_edit_mesh(ob.data)


@step
def s_setup():
    C["x"], C["y"] = setup()
    bpy.context.scene.unit_settings.system = 'NONE'
    area, _region = view3d()
    rv3d = area.spaces.active.region_3d
    rv3d.view_perspective = 'PERSP'
    rv3d.view_rotation = Euler((1.22, 0, 0.52)).to_quaternion()
    rv3d.view_location = (1.0, 0, 1.6)
    rv3d.view_distance = 11.0
    with v3d_ctx():
        bpy.ops.mesh.primitive_cube_add(size=0.4, location=(2.4, 0.0, TARGET_Z - 0.2))
    bpy.context.active_object.name = "Target"
    for name, at in (("MirrorCube", (0.0, -3.0, 0.0)), ("UMCube", (0.0, 3.0, 0.0))):
        with v3d_ctx():
            bpy.ops.mesh.primitive_cube_add(size=2.0, location=at)
        bpy.context.active_object.name = name
    select_only(bpy.data.objects["Cube"])
    with v3d_ctx():
        bpy.ops.ed.undo_push(message="#711 scene")
    snapping(False)
    ev('MOUSEMOVE', 'NOTHING', x=C["x"] - 300, y=C["y"] - 200)
    redraw()


# --- polyMirror arrow ------------------------------------------------------------------------------------------

def mirror_points():
    area, region = view3d()
    rv3d = area.spaces.active.region_3d
    with v3d_ctx():
        o, r = mod(".ui.in_view").record(bpy.context)
        centre, _axes, arrow = r.spec.rings(o, r)
    C["mirror_c0"] = centre.copy()
    c2 = view3d_utils.location_3d_to_region_2d(region, rv3d, centre)
    a2 = view3d_utils.location_3d_to_region_2d(region, rv3d, centre + arrow * 0.05)
    d = (a2 - c2).normalized()
    p = c2                  # the centre square drags along the arrow
    q = p + d * 37
    return (region.x + round(p.x), region.y + round(p.y)), (region.x + round(q.x), region.y + round(q.y))


def mirror_centre():
    with v3d_ctx():
        o, r = mod(".ui.in_view").record(bpy.context)
        return r.spec.rings(o, r)[0]


@step
def s_mirror():
    select_only(bpy.data.objects["MirrorCube"])
    with v3d_ctx():
        C["mirror"] = bpy.ops.allset.mirror('INVOKE_DEFAULT', True)
    redraw()


@step
def s_mirror_shown():
    check(f"Mesh > Mirror made polyMirror1 ({C['mirror']})", 'FINISHED' in C["mirror"])


def mirror_want(grid):
    def want():
        c = mirror_centre()
        moved = (c - C["mirror_c0"]).length > 1e-3
        # the cube spans x -1 .. 1: the plane lands on its +X face, the cut takes the whole mesh away (#712: no error)
        ok = moved and (on_grid(c.x) if grid else off_grid(c.x))
        return ok, f"plane centre x {c.x:.4f}, from {C['mirror_c0'].x:.4f}"
    return want


drag("polyMirror arrow, plain drag: the mirror plane follows the mouse", mirror_points, mirror_want(False))
drag("polyMirror arrow, grid snap on: the mirror plane on a world grid line", mirror_points, mirror_want(True),
     before=lambda: snapping(True))


# --- Smart Extrude move arrow --------------------------------------------------------------------------------

def spy(group_cls, key):
    original = group_cls.draw_prepare

    def draw_prepare(self, context):
        C[key] = self
        original(self, context)
    group_cls.draw_prepare = draw_prepare


def cap_top():
    ob = bpy.context.edit_object
    bm = bmesh.from_edit_mesh(ob.data)
    return max((ob.matrix_world @ v.co).z for v in bm.verts if v.select)


@step
def s_smart_setup():
    spy(mod(".ui.smart_extrude").ALLSET_GGT_smart_extrude, "smart")
    ob = bpy.data.objects["Cube"]
    select_only(ob)
    with v3d_ctx():
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_mode(type='FACE')
        top_face_only(ob)
        bpy.ops.allset.smart_extrude(translation=(0, 0, 0.6))
        bpy.ops.wm.tool_set_by_id(name=mod(".operators.smart_extrude").TOOL)
        bpy.ops.ed.undo_push(message="#711 smart")
    redraw()


def smart_points(to=None):
    def points():
        gz = next(g for g, k, a in C["smart"].handles if (k, a) == ('TRANSLATE', 'Z'))
        area, region = view3d()
        rv3d = area.spaces.active.region_3d
        p = view3d_utils.location_3d_to_region_2d(region, rv3d, gz.matrix_world @ Vector((0, 0, 0.75)))
        a = (region.x + round(p.x), region.y + round(p.y))
        if to is not None:
            return a, to_window(to)
        tip = view3d_utils.location_3d_to_region_2d(region, rv3d, gz.matrix_world @ Vector((0, 0, 1.0)))
        d = (tip - p).normalized()
        return a, (a[0] + round(d.x * 53), a[1] + round(d.y * 53))
    return points


def smart_want(test, text):
    def want():
        z = cap_top()
        return test(z), f"{text}: cap top {z:.4f}"
    return want


drag("Smart Extrude move arrow, plain drag: the cap follows the mouse", smart_points(),
     smart_want(lambda z: z > 1.7 and off_grid(z), "off the grid"))
drag("Smart Extrude move arrow, grid snap on: the cap on a world grid line", smart_points(),
     smart_want(lambda z: z > 1.7 and on_grid(z), "on the grid"), before=lambda: snapping(True))
drag("Smart Extrude move arrow, point snap on: the cap at the target vertex height", smart_points(
     Vector((2.25, 0.15, TARGET_Z))), smart_want(lambda z: abs(z - TARGET_Z) < 1e-4, f"want {TARGET_Z}"),
     before=lambda: snapping(True, ('VERTEX',)))


@step
def s_smart_end():
    with v3d_ctx():
        bpy.ops.wm.tool_set_by_id(name="builtin.select_box")
        bpy.ops.object.mode_set(mode='OBJECT')
    select_only(bpy.data.objects["UMCube"])
    redraw()


# --- Universal Manipulator centre arrow -------------------------------------------------------------------------

@step
def s_um_setup():
    spy(mod(".ui.universal_manip").ALLSET_GGT_universal_manip, "um")
    with v3d_ctx():
        bpy.ops.wm.tool_set_by_id(name=mod(".operators.universal_manip").TOOL)
    redraw()


def um_points():
    gz = C["um"].arrows[2]
    area, region = view3d()
    rv3d = area.spaces.active.region_3d
    mw = gz.matrix_world
    p = view3d_utils.location_3d_to_region_2d(region, rv3d, mw @ Vector((0, 0, 0.7)))
    q = view3d_utils.location_3d_to_region_2d(region, rv3d, mw @ Vector((0, 0, 1.0)))
    d = (q - p).normalized()
    a = (region.x + round(p.x), region.y + round(p.y))
    return a, (a[0] + round(d.x * 47), a[1] + round(d.y * 47))


def um_want():
    z = bpy.data.objects["UMCube"].location.z
    return z > 0.05 and off_grid(z), f"location z {z:.4f}, off the grid"


drag("Universal Manipulator centre arrow, grid snap on: the move ignores the grid", um_points, um_want,
     before=lambda: snapping(True))


# --- extrude manipulator: the Move Tool's Step Snap is not the manipulator's ---------------------------------

@step
def s_ext_setup():
    ob = bpy.data.objects["Cube"]
    select_only(ob)
    with v3d_ctx():
        bpy.ops.wm.tool_set_by_id(name="builtin.select_box")
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_mode(type='FACE')
        top_face_only(ob)
    ev('E', 'PRESS', ctrl=True)
    ev('E', 'RELEASE', ctrl=True)


def ext_points():
    area, region = view3d()
    in_view = mod(".ui.in_view")
    with v3d_ctx():
        ob, r = in_view.record(bpy.context)
        c, axes, _k = in_view.manip_frame(ob, r)
        upx = in_view.unit_px(bpy.context)
    rv3d = area.spaces.active.region_3d
    p0 = view3d_utils.location_3d_to_region_2d(region, rv3d, c)
    w = view3d_utils.region_2d_to_location_3d(region, rv3d, p0 + Vector((1, 0)), c) - c
    p = view3d_utils.location_3d_to_region_2d(region, rv3d, c + axes.col[2] * upx * w.length * 0.5)
    d = (p - p0).normalized()
    a = (region.x + round(p.x), region.y + round(p.y))
    return a, (a[0] + round(d.x * 61), a[1] + round(d.y * 61))


def ext_want():
    r = mod(".operators.extrude").active(bpy.context)[1]
    v = r.params["local_translate_z"] if r is not None else 0.0
    return v > 0.05 and off_grid(v), f"Local Translate Z {v:.4f}, not in whole steps"


drag("extrude arrow with the Move Tool's Step Snap on: no steps without J", ext_points, ext_want,
     before=lambda: snapping(True, ('INCREMENT',)))


@step
def s_end():
    snapping(False)


run()
