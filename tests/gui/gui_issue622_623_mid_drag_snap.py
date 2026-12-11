"""#622 / #623: snap keys turned on and off during a Move drag, and no axis line in the middle drags.

Maya reads X / V on every update of a Move drag: a user presses V half-way, lets go, presses it again, and the
manipulator follows (onto a point, back to the mouse, onto a point again), whichever came first, the press of the
button or of the key. Nothing but the manipulator is drawn. Cases (pCube1 at the origin, pCube2 at x = 3 cm, the
drag ends on a pCube2 corner off the X axis), object mode and a selected vertex in component mode:
- LMB on the X arrow: V pressed, released and pressed again during the drag; V held before the press and released
  during it; X (grid) pressed during the drag;
- the middle drag along the active handle (X, and Y as in the report): the same V on / off / on, X during it;
- the middle drag with no active handle (the free move in the view plane) with V during it;
- Shift + middle drag (the axis closest to the drag direction) with V during it.
Each step checks that only the kit drag runs (Blender's move draws the long axis line) and whether the moved point
is on a pCube2 corner (snapped) or not (following the mouse)."""

import os
import sys
from importlib import import_module

import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d, region_2d_to_location_3d
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, run, step, setup, view3d, win, scale, load_maya_layout, screenshot  # noqa: E402

GUI_TIMEOUT = 480
C = {}
STEPS = 12
SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")


def mod(name):
    return import_module(f"{MODULE}.{name}")


def k():
    return mod("operators.units").maya_unit()


def redraw():
    for a in win().screen.areas:
        a.tag_redraw()


def screen(world):
    _area, region = view3d()
    p = location_3d_to_region_2d(region, region.data, world)
    return Vector((region.x + p.x, region.y + p.y))


def px_world(at):
    _area, region = view3d()
    p = location_3d_to_region_2d(region, region.data, at)
    w = region_2d_to_location_3d(region, region.data, p + Vector((1, 0)), at)
    return (w - at).length


def arrow_point(c, direction, frac):
    length = mod("ui.manipulator").ARROW_PX * bpy.context.preferences.view.gizmo_size / 75.0 * scale()
    return screen(c + Vector(direction) * length * frac * px_world(c))


def cubes():
    return bpy.data.objects["pCube1"], bpy.data.objects["pCube2"]


def in_3d(fn):
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        return fn()


def running():
    return [op.bl_idname for op in win().modal_operators]


def moving_point():
    a, _b = cubes()
    if a.mode == 'EDIT':
        a.update_from_editmode()
        v = next(v for v in a.data.vertices if v.select)
        return a.matrix_world @ v.co
    return a.matrix_world.translation.copy()


def corners():
    _a, b = cubes()
    return [b.matrix_world @ v.co for v in b.data.vertices]


def on_corner(p, axis_only):
    """p on a pCube2 corner: its x (an X axis move) or the whole point (a free move)."""
    if axis_only:
        return any(abs(p.x - c.x) < 1e-5 for c in corners())
    return any((p - c).length < 1e-5 for c in corners())


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_cubes():
    bpy.ops.allset.keymap_activate()
    in_3d(lambda: (bpy.ops.allset.create(kind='CUBE'), bpy.ops.allset.create(kind='CUBE')))
    _a, b = cubes()
    b.location = (3 * k(), 0, 0)
    in_3d(lambda: bpy.ops.wm.tool_set_by_id(name="builtin.move"))
    redraw()


def case(name, button='LEFTMOUSE', handle='X', component=False, keys=None, before=None, shift=False,
         want=None, axis_only=True, final=None, whole_cm=False):
    """One drag of pCube1 (or its vertex 0) from the X arrow (LMB) or anywhere (MMB) to a pCube2 corner.

    ``handle``: the active handle for a middle drag ('X', 'Y' or None = no active handle). ``keys``: {move index:
    [(key, value)]} sent before that mouse move; ``before``: a key pressed before the button. ``want``: {move index:
    True (on a corner) / False (off every corner)} checked after that move. ``final``: the same for the end."""
    keys = keys or {}
    want = want or {}

    def prepare():
        a, _b = cubes()
        if bpy.context.mode != 'OBJECT':
            in_3d(lambda: bpy.ops.object.mode_set(mode='OBJECT'))
        a.location = (0, 0, 0)
        a.data.vertices[0].co = (-0.5 * k(), -0.5 * k(), -0.5 * k())
        for o in bpy.context.view_layer.objects:
            o.select_set(o is a)
        bpy.context.view_layer.objects.active = a
        if component:
            for i, v in enumerate(a.data.vertices):
                v.select = i == 0
            in_3d(lambda: bpy.ops.object.mode_set(mode='EDIT'))
            bpy.context.scene.tool_settings.mesh_select_mode = (True, False, False)
        ts = bpy.context.scene.tool_settings
        ts.use_snap = False
        ts.snap_elements = {'INCREMENT'}
        manip = mod("operators.manip")
        if handle is None:
            manip.reset_handle('TRANSLATE')
        else:
            manip.HANDLES['TRANSLATE'] = {"constraint_axis": tuple(a == handle for a in 'XYZ'),
                                          "orient_type": 'GLOBAL'}
        bpy.context.view_layer.update()
        redraw()

    def aim():
        _area, region = view3d()
        eye = region.data.view_matrix.inverted().translation
        C["start"] = s = moving_point()
        C["target"] = min(corners(), key=lambda p: (p - eye).length)
        C["p"] = arrow_point(s, (1, 0, 0), 0.75) if button == 'LEFTMOUSE' else arrow_point(s, (1, 0, 0), 2.0)
        C["to"] = screen(C["target"])
        if handle == 'Y' and button == 'MIDDLEMOUSE':
            C["to"] = C["p"] + Vector((0, 120))
        ev('MOUSEMOVE', 'NOTHING', x=int(C["p"].x), y=int(C["p"].y))
        ev('MOUSEMOVE', 'NOTHING', x=int(C["p"].x) + 1, y=int(C["p"].y))

    def press():
        x, y = int(C["p"].x), int(C["p"].y)
        if before:
            ev(before, 'PRESS', x=x, y=y)
        if shift:
            ev('LEFT_SHIFT', 'PRESS', x=x, y=y, shift=True)
        ev(button, 'PRESS', x=x, y=y, shift=shift)

    def mover(i):
        def move():
            q = C["p"] + (C["to"] - C["p"]) * (i / STEPS)
            if shift and i == 3:
                ev('LEFT_SHIFT', 'RELEASE', x=int(q.x), y=int(q.y))
            for key, value in keys.get(i, ()):
                ev(key, value, x=int(q.x), y=int(q.y))
            ev('MOUSEMOVE', 'NOTHING', x=int(q.x), y=int(q.y))
        return move

    def past_threshold(i):
        """Whether move ``i`` is past Blender's drag threshold from the press point (as many pixels as the
        window gives the drag: on a small window the first moves can still be inside it)."""
        if i < 2:
            return False
        q = C["p"] + (C["to"] - C["p"]) * (i / STEPS)
        limit = bpy.context.preferences.inputs.drag_threshold_mouse * bpy.context.preferences.system.ui_scale
        return max(abs(int(q.x) - int(C["p"].x)), abs(int(q.y) - int(C["p"].y))) > limit

    def look(i):
        def check_step():
            ops = running()
            if i == 6 and SHOTS:
                screenshot(os.path.join(SHOTS, f"gui_issue622_{name}.png"))
            if past_threshold(i):       # (a drag starts once the mouse is past the drag threshold)
                check(f"{name} @{i}: the kit drag runs, Blender's move (its axis line) does not ({ops})",
                      "ALLSET_OT_manip_move" in ops and not any(o.startswith("TRANSFORM_OT_") for o in ops))
            if i in want:
                p = moving_point()
                check(f"{name} @{i}: {'on' if want[i] else 'off'} a pCube2 corner "
                      f"({tuple(round(v / k(), 4) for v in p)} cm)", on_corner(p, axis_only) == want[i])
        return check_step

    def release():
        ev(button, 'RELEASE', x=int(C["to"].x), y=int(C["to"].y))
        for key in ('V', 'X', 'F7'):
            if key in _held():
                ev(key, 'RELEASE', x=int(C["to"].x), y=int(C["to"].y))

    def done():
        p = moving_point()
        s = C["start"]
        check(f"{name}: the drag moved it ({tuple(round(v / k(), 4) for v in p)} cm)", (p - s).length > 0.01 * k())
        if final is not None:
            check(f"{name}: ends {'on' if final else 'off'} a pCube2 corner", on_corner(p, axis_only) == final)
        if whole_cm:        # X: onto a grid point along the X axis
            check(f"{name}: x ends on a whole cm grid point ({round(p.x / k(), 4)} cm)",
                  abs(p.x / k() - round(p.x / k())) < 1e-4)
        if axis_only and handle != 'Y':
            check(f"{name}: along X only", abs(p.y - s.y) < 1e-6 and abs(p.z - s.z) < 1e-6)
        if handle == 'Y' and button == 'MIDDLEMOUSE':
            check(f"{name}: along Y only", abs(p.x - s.x) < 1e-6 and abs(p.z - s.z) < 1e-6)
        check(f"{name}: snapping off after the keys are released", not bpy.context.scene.tool_settings.use_snap)

    fns = [prepare, aim, press]
    for i in range(1, STEPS + 1):
        fns.append(mover(i))
        fns.append(look(i))
    fns += [release, done]
    for fn in fns:
        step(fn)


def rebind(key):
    """The V snap hold on another key (what the Hotkey Editor does), or back on V."""
    def fn():
        km = bpy.context.window_manager.keyconfigs.user.keymaps["3D View"]
        for it in km.keymap_items:
            if it.idname == "allset.hold" and getattr(it.properties, "name", "") == "point" and not it.shift:
                it.type = key
        redraw()
    return fn


def _held():
    import sim
    return set(sim._down)


ON_OFF_ON = {3: [('V', 'PRESS')], 6: [('V', 'RELEASE')], 9: [('V', 'PRESS')]}
ON_OFF_ON_WANT = {2: False, 4: True, 5: True, 7: False, 8: False, 10: True, 12: True}

for comp in (False, True):
    sfx = "_vertex" if comp else ""
    case("lmb_v_on_off_on" + sfx, component=comp, keys=ON_OFF_ON, want=ON_OFF_ON_WANT, final=True)
    case("lmb_v_before_off_mid" + sfx, component=comp, before='V', keys={6: [('V', 'RELEASE')]},
         want={4: True, 7: False, 9: False}, final=False)
    case("lmb_x_during" + sfx, component=comp, keys={4: [('X', 'PRESS')]}, final=False, whole_cm=True)
    case("mmb_x_v_on_off_on" + sfx, button='MIDDLEMOUSE', component=comp, keys=ON_OFF_ON, want=ON_OFF_ON_WANT,
         final=True)
    case("mmb_x_grid_during" + sfx, button='MIDDLEMOUSE', component=comp, keys={4: [('X', 'PRESS')]},
         whole_cm=True)
    case("mmb_y" + sfx, button='MIDDLEMOUSE', handle='Y', component=comp)
    case("mmb_free_v_during" + sfx, button='MIDDLEMOUSE', handle=None, component=comp, axis_only=False,
         keys={4: [('V', 'PRESS')]}, want={2: False, 5: True}, final=True)
    case("shift_mmb_v_during" + sfx, button='MIDDLEMOUSE', handle=None, component=comp, shift=True,
         keys={4: [('V', 'PRESS')]}, want={5: True}, final=True)

# the V snap hold on another key: that key works during the drag the same way
step(rebind('F7'))
case("lmb_rebound_on_off_on", keys={3: [('F7', 'PRESS')], 6: [('F7', 'RELEASE')], 9: [('F7', 'PRESS')]},
     want=ON_OFF_ON_WANT, final=True)
step(rebind('V'))

run()
