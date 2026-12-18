"""#737: Shift ends Blender's tumble / track only for an Alt+LMB / Alt+MMB drag (there it starts the one-axis drag). A
drag of Blender's navigation gizmo (Viewport Navigation = Blender Navigation Gizmo) goes on when Shift is pressed in
the middle of it, and the view keeps following the mouse; an Alt+LMB tumble afterwards still takes the one-axis
Shift."""

import os
import sys
from importlib import import_module

import bpy
from mathutils import Euler, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, load_maya_layout, run, setup, step, win  # noqa: E402

C = {}


def view():
    return import_module(MODULE + ".ui.status_line").main_view3d(win().screen)


def rv3d():
    return view()[1].data


def running(idname):
    return any(o.bl_idname == idname for o in win().modal_operators)


def gizmo_center():
    """Window position of the rotate ball of Blender's navigation gizmo: top right of the view region, inside the
    regions that overlap it."""
    area, region = view()
    xmax, ymax = region.width, region.height
    for r in area.regions:
        if r.type == 'UI' and r.width > 1 and r.x + r.width >= region.x + region.width and r.x > region.x:
            xmax = min(xmax, r.x - region.x)
        if r.type in {'HEADER', 'TOOL_HEADER'} and r.height > 1 and r.y >= region.y + region.height - r.height:
            ymax = min(ymax, r.y - region.y)
    prefs = bpy.context.preferences
    offset = prefs.view.gizmo_size_navigate_v3d * 0.52 * 1.2 * prefs.system.ui_scale
    return int(region.x + xmax - offset), int(region.y + ymax - offset)


def at(dx, dy):
    x, y = C["g"]
    return x + dx, y + dy


def e(type, value, dx, dy, alt=False, shift=False):
    def fn():
        x, y = at(dx, dy)
        ev(type, value, x=x, y=y, alt=alt, shift=shift)
    return fn


def mv(dx, dy, alt=False, shift=False):
    return e('MOUSEMOVE', 'NOTHING', dx, dy, alt, shift)


def keep(name):
    def fn():
        C[name] = rv3d().view_rotation.copy()
    return fn


def turned(name):
    return rv3d().view_rotation.rotation_difference(C[name]).angle


def idle():
    pass


def start_view():
    r = rv3d()
    r.view_perspective = 'PERSP'
    r.view_rotation = Euler((1.1, 0.0, 0.8)).to_quaternion()
    r.view_location = Vector((0.0, 0.0, 0.0))


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_prefs():
    bpy.ops.allset.keymap_activate()
    prefs = import_module(MODULE + ".preferences").get()
    check("Snap Tumble to Axis Views is off", prefs.tumble_snap is False)
    prefs.view_navigation = 'BLENDER'
    check("Blender's navigation gizmo is on in the view", view()[0].spaces.active.show_gizmo_navigate)
    start_view()
    for a in win().screen.areas:
        a.tag_redraw()


@step
def s_where():
    C["g"] = gizmo_center()
    print("GUI gizmo centre", C["g"], flush=True)


# --- A: drag the gizmo's rotate ball, Shift in the middle, the drag goes on -----------------------------------------
for _f in (mv(4, -6), idle, e('LEFTMOUSE', 'PRESS', 4, -6), mv(12, -6), mv(22, -4), mv(32, -2)):
    step(_f)


@step
def s_gizmo_drag():
    check("dragging the navigation gizmo tumbles (Blender's rotate)", running('VIEW3D_OT_rotate'))
    check("no kit watcher for this drag", not running('ALLSET_OT_nav_shift_watch'))
    keep("before")()


step(e('LEFT_SHIFT', 'PRESS', 32, -2, shift=True))


@step
def s_shift_down():
    check("Shift during the gizmo drag: Blender's tumble goes on", running('VIEW3D_OT_rotate'))
    check("and the kit's one-axis tumble does not start", not running('ALLSET_OT_view_axis_lock'))
    keep("shift")()


for _f in (mv(42, 6, shift=True), mv(52, 14, shift=True), mv(62, 22, shift=True)):
    step(_f)


@step
def s_follows():
    a = turned("shift")
    check(f"the view keeps following the mouse after Shift ({a:.4f} rad)", a > 0.02)
    check("still the gizmo's tumble", running('VIEW3D_OT_rotate'))


for _f in (e('LEFT_SHIFT', 'RELEASE', 62, 22), mv(70, 26), e('LEFTMOUSE', 'RELEASE', 70, 26), idle, idle):
    step(_f)


@step
def s_a_done():
    check("nothing left running after the gizmo drag",
          not running('VIEW3D_OT_rotate') and not running('ALLSET_OT_view_axis_lock'))
    start_view()


# --- B: an Alt+LMB tumble afterwards: Shift still starts the one-axis tumble -----------------------------------------
def vat(fx, fy):
    _a, r = view()
    return int(r.x + r.width * fx), int(r.y + r.height * fy)


def ve(type, value, fx, fy, alt=True, shift=False):
    def fn():
        x, y = vat(fx, fy)
        ev(type, value, x=x, y=y, alt=alt, shift=shift)
    return fn


for _f in (ve('MOUSEMOVE', 'NOTHING', 0.40, 0.50), ve('LEFT_ALT', 'PRESS', 0.40, 0.50),
           ve('LEFTMOUSE', 'PRESS', 0.40, 0.50), ve('MOUSEMOVE', 'NOTHING', 0.43, 0.50),
           ve('MOUSEMOVE', 'NOTHING', 0.46, 0.52)):
    step(_f)


@step
def s_b_free():
    check("Alt+LMB tumbles", running('VIEW3D_OT_rotate'))


step(ve('LEFT_SHIFT', 'PRESS', 0.46, 0.52, shift=True))


@step
def s_b_shift():
    check("Shift mid Alt+LMB tumble: the one-axis tumble runs", running('ALLSET_OT_view_axis_lock'))
    check("and Blender's tumble ended", not running('VIEW3D_OT_rotate'))


for _f in (ve('LEFT_SHIFT', 'RELEASE', 0.46, 0.52), ve('LEFTMOUSE', 'RELEASE', 0.46, 0.52),
           ve('LEFT_ALT', 'RELEASE', 0.46, 0.52, alt=False), idle, idle):
    step(_f)


@step
def s_b_done():
    check("nothing left running", not running('VIEW3D_OT_rotate') and not running('ALLSET_OT_view_axis_lock')
          and not running('ALLSET_OT_nav_shift_watch'))
    items = [k for name in ("View3D Rotate Modal", "View3D Move Modal")
             for km in [bpy.context.window_manager.keyconfigs.active.keymaps.get(name)] if km
             for k in km.keymap_items
             if k.propvalue == 'CONFIRM' and k.type in {'LEFT_SHIFT', 'RIGHT_SHIFT'} and k.value == 'PRESS']
    check(f"the kit's Shift CONFIRM items are there ({len(items)}) and off again", len(items) == 4
          and not any(k.active for k in items))


run()
