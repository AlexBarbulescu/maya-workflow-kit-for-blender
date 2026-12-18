"""#737: with "Snap Tumble to Axis Views" on, Shift pressed during an Alt+LMB tumble snaps the persp view to the
nearest axis view (Blender's view snapping); the snapped view is not held still by the ortho tumble lock, so the next
Alt+LMB drag tumbles out of it. With the preference off, Shift during the tumble does not snap: it keeps the
tumble on one axis (Maya)."""

import os
import sys
from importlib import import_module

import bpy
from mathutils import Euler

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, load_maya_layout, run, setup, step, win  # noqa: E402

C = {}


def view():
    return import_module(MODULE + ".ui.status_line").main_view3d(win().screen)


def at(fx, fy=0.5):
    _a, r = view()
    return int(r.x + r.width * fx), int(r.y + r.height * fy)


def move(f, alt=True):
    def fn():
        x, y = at(f)
        ev('MOUSEMOVE', 'NOTHING', x=x, y=y, alt=alt)
    return fn


def key(type, value, alt, f=0.5):
    def fn():
        x, y = at(f)
        ev(type, value, x=x, y=y, alt=alt)
    return fn


def idle():
    pass


def rotating():
    return any(o.bl_idname == 'VIEW3D_OT_rotate' for o in win().modal_operators)


def prefs():
    return import_module(MODULE + ".preferences").get()


def near_front():
    rv3d = view()[1].data
    rv3d.view_perspective = 'PERSP'
    # a few degrees off Blender's front view: close enough for an axis snap
    rv3d.view_rotation = Euler((1.50, 0.0, 0.08)).to_quaternion()


def shift(value):
    def fn():
        x, y = at(0.456)
        ev('LEFT_SHIFT', value, x=x, y=y, alt=True, shift=value == 'PRESS')
    return fn


def tumble_with_shift():
    """Alt+LMB drag, Shift pressed and moved while dragging, then everything let go."""
    # small moves: Blender snaps only to an axis view within a few degrees of the view
    return (move(0.45), key('LEFT_ALT', 'PRESS', True, 0.45), key('LEFTMOUSE', 'PRESS', True, 0.45),
            move(0.452), move(0.454), shift('PRESS'), move(0.455), move(0.456), move(0.456))


def let_go():
    return (key('LEFTMOUSE', 'RELEASE', True, 0.456), shift('RELEASE'), key('LEFT_ALT', 'RELEASE', False, 0.456),
            move(0.456, False), idle, idle)


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_off():
    bpy.ops.allset.keymap_activate()
    check("the preference is off unless turned on", prefs().tumble_snap is False)
    near_front()


for _f in tumble_with_shift():
    step(_f)


@step
def s_off_no_snap():
    rv3d = view()[1].data
    check("preference off: Shift mid-tumble is Maya's one-axis tumble",
          any(o.bl_idname == 'ALLSET_OT_view_axis_lock' for o in win().modal_operators))
    check(f"preference off: Shift mid-tumble does not snap ({rv3d.view_perspective}, "
          f"side={rv3d.is_orthographic_side_view})",
          rv3d.view_perspective == 'PERSP' and not rv3d.is_orthographic_side_view)


for _f in let_go():
    step(_f)


@step
def s_on():
    prefs().tumble_snap = True
    check("the preference adds the Shift snap to the rotate modal map",
          any(k.type == 'LEFT_SHIFT' and k.propvalue == 'AXIS_SNAP_ENABLE' and k.active for k in
              bpy.context.window_manager.keyconfigs.active.keymaps["View3D Rotate Modal"].keymap_items))
    near_front()


for _f in tumble_with_shift():
    step(_f)


@step
def s_snapped():
    rv3d = view()[1].data
    check("Alt+LMB starts a tumble", rotating())
    check(f"Shift mid-tumble snaps to an axis view (side={rv3d.is_orthographic_side_view})",
          rv3d.is_orthographic_side_view)
    C["auto_persp"] = bpy.context.preferences.inputs.use_auto_perspective


for _f in let_go():
    step(_f)


@step
def s_after_snap():
    rv3d = view()[1].data
    check(f"the snapped view stays an axis view ({rv3d.view_perspective}, auto perspective {C['auto_persp']})",
          rv3d.is_orthographic_side_view)
    check(f"the ortho tumble lock is on ({prefs().lock_ortho_tumble})", prefs().lock_ortho_tumble)
    C["rot"] = rv3d.view_rotation.copy()


for _f in (move(0.4), key('LEFT_ALT', 'PRESS', True, 0.4), key('LEFTMOUSE', 'PRESS', True, 0.4),
           move(0.44), move(0.48), move(0.55)):
    step(_f)


@step
def s_again():
    check("Alt+LMB tumbles out of the snapped view", rotating())


for _f in (key('LEFTMOUSE', 'RELEASE', True, 0.55), key('LEFT_ALT', 'RELEASE', False, 0.55), idle):
    step(_f)


@step
def s_turned():
    rv3d = view()[1].data
    rot = rv3d.view_rotation
    check("the tumble turned the view", max(abs(a - b) for a, b in zip(rot, C["rot"])) > 1e-3)
    check(f"and it is no longer an axis view ({rv3d.view_perspective})", not rv3d.is_orthographic_side_view)


@step
def s_front_locked():
    # a front view reached another way (View > Front) stays locked like Maya's front camera
    rv3d = view()[1].data
    area, region = view()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.view3d.view_axis(type='FRONT')
    rv3d.view_perspective = 'ORTHO'
    C["rot2"] = rv3d.view_rotation.copy()


for _f in (move(0.4), key('LEFT_ALT', 'PRESS', True, 0.4), key('LEFTMOUSE', 'PRESS', True, 0.4),
           move(0.44), move(0.48), move(0.55)):
    step(_f)


@step
def s_front_still():
    check("in a front view reached from the menu, Alt+LMB does not tumble", not rotating())


for _f in (key('LEFTMOUSE', 'RELEASE', True, 0.55), key('LEFT_ALT', 'RELEASE', False, 0.55), idle):
    step(_f)


@step
def s_done():
    rv3d = view()[1].data
    check("the front view did not turn", max(abs(a - b) for a, b in zip(rv3d.view_rotation, C["rot2"])) < 1e-5)
    prefs().tumble_snap = False


run()
