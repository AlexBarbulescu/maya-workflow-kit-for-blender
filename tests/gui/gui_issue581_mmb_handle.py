"""#581: a middle press on a manipulator handle makes that handle the active one and drags along it, like Maya; a
middle press away from the manipulator still drags the last active handle.

Maya Workflow Kit layout, a cube in the perspective view, only middle-mouse drags after the first click:
- Move tool: click the X arrow, MMB drag on the Y arrow -> moves along Y only and Y is the active handle; MMB drag
  away from the manipulator -> moves along Y again.
- Scale tool: click the Y handle, MMB drag on the X handle -> scales X only.
- Rotate tool: click the Z ring, MMB drag on the X ring -> rotates about X only.
- A picked Channel Box channel keeps its MMB virtual slider over a handle and the active handle stays."""

import math
import os
import sys
from importlib import import_module

import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, run, step, setup, view3d, win, scale, load_maya_layout  # noqa: E402

C = {}
MOVES = 8


def mod(name):
    return import_module(f"{MODULE}.{name}")


def cube():
    return bpy.data.objects["pCube1"]


def redraw():
    for a in win().screen.areas:
        a.tag_redraw()


def override():
    area, region = view3d()
    return bpy.context.temp_override(window=win(), area=area, region=region)


def set_tool(name):
    with override():
        bpy.ops.wm.tool_set_by_id(name=name)
    redraw()


def screen(world):
    _area, region = view3d()
    p = location_3d_to_region_2d(region, region.data, world)
    return Vector((region.x + p.x, region.y + p.y))


def px_world(at):
    _area, region = view3d()
    depth = -(region.data.view_matrix @ at).z
    lens = view3d()[0].spaces.active.lens
    return depth * 72.0 / lens / max(region.width, region.height)


def arrow_px():
    m = mod("ui.manipulator")
    return m.ARROW_PX * bpy.context.preferences.view.gizmo_size / 75.0 * scale() * m.SIZE[0]


def along(axis, frac):
    c = cube().matrix_world.translation
    return screen(c + Vector(axis) * frac * arrow_px() * px_world(c))


def ring_point(normal_axis):
    """A screen point on the front half of the Rotate ring about ``normal_axis``, far from the other rings."""
    m = mod("ui.manipulator")
    c = cube().matrix_world.translation.copy()
    r = m.ROTATE_RING_R * arrow_px() * px_world(c)
    view_z = view3d()[1].data.view_rotation @ Vector((0, 0, 1))
    cs = screen(c)
    view_px = m.ROTATE_RING_R * m.VIEW_RING * arrow_px()

    def ring(axis):
        rot = Vector(axis).to_track_quat('Z', 'Y').to_matrix()
        pts = []
        for i in range(144):
            a = 2 * math.pi * i / 144
            w = c + rot @ Vector((math.cos(a), math.sin(a), 0)) * r
            if (w - c).dot(view_z) > 0.05 * r:
                pts.append(screen(w))
        return pts
    axes = {'X': (1, 0, 0), 'Y': (0, 1, 0), 'Z': (0, 0, 1)}
    others = [p for k, v in axes.items() if k != normal_axis for p in ring(v)]
    return max(ring(axes[normal_axis]),
               key=lambda p: min(min((p - q).length for q in others), abs((p - cs).length - view_px)))


def park():
    _area, region = view3d()
    ev('MOUSEMOVE', 'NOTHING', x=region.x + 40, y=region.y + 40)


def hover(p):
    ev('MOUSEMOVE', 'NOTHING', x=int(p.x), y=int(p.y))
    ev('MOUSEMOVE', 'NOTHING', x=int(p.x) + 1, y=int(p.y))
    ev('MOUSEMOVE', 'NOTHING', x=int(p.x), y=int(p.y))


def handle(kind):
    return mod("operators.manip").HANDLES.get(kind)


def state():
    ob = cube()
    return (ob.location.copy(), Vector(ob.rotation_euler), ob.scale.copy())


def delta(name):
    return tuple(a - b for a, b in zip(state(), C[name + "_before"]))


def r3(v):
    return tuple(round(x, 3) for x in v)


def click(name, where):
    def s_hover():
        C[name] = where()
        hover(C[name])

    def s_press():
        p = C[name]
        ev('LEFTMOUSE', 'PRESS', x=int(p.x), y=int(p.y))

    def s_release():
        p = C[name]
        ev('LEFTMOUSE', 'RELEASE', x=int(p.x), y=int(p.y))

    for s in (s_hover, s_press, s_release, lambda: None):
        step(s)


def mmb(name, where=None, dx=80, dy=-70):
    """Steps: MMB press on ``where()`` (a handle; None = far from the manipulator), moves, release."""
    def s_hover():
        C[name + "_before"] = state()
        if where is None:
            c = screen(cube().matrix_world.translation)
            p = Vector((c.x - 250, c.y + 150))
        else:
            p = where()
        C[name + "_at"] = (int(p.x), int(p.y))
        hover(p)

    def s_press():
        x, y = C[name + "_at"]
        ev('MIDDLEMOUSE', 'PRESS', x=x, y=y)

    def s_move():
        x, y = C[name + "_at"]
        for i in range(1, MOVES + 1):
            ev('MOUSEMOVE', 'NOTHING', x=x + dx * i // MOVES, y=y + dy * i // MOVES)

    def s_release():
        x, y = C[name + "_at"]
        ev('MIDDLEMOUSE', 'RELEASE', x=x + dx, y=y + dy)

    for s in (s_hover, s_press, s_move, s_release, lambda: None):
        step(s)


def axes_of(h):
    return tuple(h["constraint_axis"]) if h else None


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_scene():
    bpy.ops.allset.keymap_activate()
    with override():
        bpy.ops.allset.create(kind='CUBE')
    ob = cube()
    for o in bpy.context.view_layer.objects:
        o.select_set(o is ob)
    bpy.context.view_layer.objects.active = ob
    view3d()[1].data.view_distance /= 4.0
    set_tool("builtin.move")
    mod("operators.manip").HANDLES.clear()


@step
def s_redraw():
    redraw()
    park()


# --- Move ----------------------------------------------------------------------------------------------------------

click("Move X arrow", lambda: along((1, 0, 0), 0.7))


@step
def s_x_active():
    check(f"a click on the X arrow makes it active ({handle('TRANSLATE')})",
          axes_of(handle('TRANSLATE')) == (True, False, False))
    park()


mmb("move_on_y", lambda: along((0, 1, 0), 0.7), dx=60, dy=60)


@step
def s_move_on_y():
    d = delta("move_on_y")[0]
    check(f"MMB drag on the Y arrow moves along Y only ({r3(d)})",
          abs(d.y) > 0.005 and abs(d.x) < 1e-6 and abs(d.z) < 1e-6)
    check(f"... and Y is now the active handle ({handle('TRANSLATE')})",
          axes_of(handle('TRANSLATE')) == (False, True, False))
    park()


mmb("move_away", None, dx=60, dy=60)


@step
def s_move_away():
    d = delta("move_away")[0]
    check(f"MMB drag away from the manipulator then moves along Y ({r3(d)})",
          abs(d.y) > 0.005 and abs(d.x) < 1e-6 and abs(d.z) < 1e-6)
    park()


mmb("move_centre", lambda: screen(cube().matrix_world.translation))


@step
def s_move_centre():
    d = delta("move_centre")[0]
    check(f"MMB drag on the centre moves freely and frees the active handle ({r3(d)}, {handle('TRANSLATE')})",
          'TRANSLATE' in mod("operators.manip").HANDLES and handle('TRANSLATE') is None
          and sum(abs(v) > 1e-4 for v in d) >= 2)
    set_tool("builtin.scale")
    park()


@step
def s_scale_redraw():
    redraw()


# --- Scale ---------------------------------------------------------------------------------------------------------

click("Scale Y handle", lambda: along((0, 1, 0), mod("ui.manipulator").CUBE_AT))
mmb("scale_on_x", lambda: along((1, 0, 0), mod("ui.manipulator").CUBE_AT), dx=90, dy=0)


@step
def s_scale_on_x():
    d = delta("scale_on_x")[2]
    check(f"MMB drag on the X handle scales X only ({r3(d)})",
          abs(d.x) > 0.01 and abs(d.y) < 1e-5 and abs(d.z) < 1e-5)
    check(f"... and X is now the active handle ({handle('RESIZE')})",
          axes_of(handle('RESIZE')) == (True, False, False))
    set_tool("builtin.rotate")
    park()


@step
def s_rotate_redraw():
    redraw()


# --- Rotate --------------------------------------------------------------------------------------------------------

click("Rotate Z ring", lambda: ring_point('Z'))
mmb("rotate_on_x", lambda: ring_point('X'))


@step
def s_rotate_on_x():
    d = delta("rotate_on_x")[1]
    check(f"MMB drag on the X ring rotates about X only ({r3(d)})",
          abs(d.x) > 0.05 and abs(d.y) < 1e-4 and abs(d.z) < 1e-4)
    h = handle('ROTATE')
    check(f"... and the X ring is now the active handle ({h})",
          axes_of(h) == (True, False, False) and h.get("orient_axis") == 'X')
    set_tool("builtin.move")
    park()


@step
def s_channel():
    redraw()
    mod("operators.manip").HANDLES['TRANSLATE'] = {"constraint_axis": (True, False, False), "orient_type": 'GLOBAL'}
    with override():
        mod("ui.cb_selection").set_selected_channels(["tz"])
    park()


mmb("channel_on_y", lambda: along((0, 1, 0), 0.7), dx=60, dy=0)


@step
def s_channel_on_y():
    d = delta("channel_on_y")[0]
    check(f"with Translate Z picked in the Channel Box the middle drag changes it ({r3(d)})",
          abs(d.z) > 1e-4 and abs(d.x) < 1e-6 and abs(d.y) < 1e-6)
    check(f"... and the active handle stays X ({handle('TRANSLATE')})",
          axes_of(handle('TRANSLATE')) == (True, False, False))
    with override():
        mod("ui.cb_selection").set_selected_channels([])


run()
