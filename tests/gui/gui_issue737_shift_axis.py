"""#737: Maya keeps an Alt+LMB tumble / Alt+MMB track on one axis while Shift is held, also when Shift goes down in
the middle of the drag (the axis is the direction the mouse moves after that), and letting go of Shift tumbles /
tracks freely again; the same for an Alt+Shift drag whose Shift is let go. Snap Tumble to Axis Views is off."""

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


def at(fx, fy):
    _a, r = view()
    return int(r.x + r.width * fx), int(r.y + r.height * fy)


def e(type, value, fx, fy, alt=True, shift=False):
    def fn():
        x, y = at(fx, fy)
        ev(type, value, x=x, y=y, alt=alt, shift=shift)
    return fn


def mv(fx, fy, alt=True, shift=False):
    return e('MOUSEMOVE', 'NOTHING', fx, fy, alt, shift)


def running(idname):
    return any(o.bl_idname == idname for o in win().modal_operators)


def euler():
    return rv3d().view_rotation.to_euler()


def keep(name):
    def fn():
        C[name] = (euler(), rv3d().view_location.copy(), rv3d().view_rotation.copy())
    return fn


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
    start_view()


# --- A: Alt+LMB free tumble, Shift in the middle, vertical moves, Shift let go, horizontal moves ----------------------
for _f in (mv(0.40, 0.50), e('LEFT_ALT', 'PRESS', 0.40, 0.50), e('LEFTMOUSE', 'PRESS', 0.40, 0.50),
           mv(0.43, 0.50), mv(0.46, 0.52)):
    step(_f)


@step
def s_free():
    check("Alt+LMB tumbles (Blender's free tumble)", running('VIEW3D_OT_rotate'))


step(e('LEFT_SHIFT', 'PRESS', 0.46, 0.52, shift=True))


@step
def s_shift_down():
    check("Shift mid-tumble: the one-axis tumble runs", running('ALLSET_OT_view_axis_lock'))
    check("and Blender's tumble ended", not running('VIEW3D_OT_rotate'))
    keep("shift")()


for _f in (mv(0.461, 0.56, shift=True), mv(0.462, 0.60, shift=True), mv(0.463, 0.66, shift=True)):
    step(_f)


@step
def s_one_axis():
    a, b = C["shift"][0], euler()
    check(f"the vertical drag after Shift tilts the view ({a.x:.4f} -> {b.x:.4f})", abs(b.x - a.x) > 0.02)
    check(f"and does not turn it around ({a.z:.5f} -> {b.z:.5f})", abs(b.z - a.z) < 1e-4)


step(e('LEFT_SHIFT', 'RELEASE', 0.463, 0.66))


@step
def s_shift_up():
    check("Shift let go: the free tumble again", running('VIEW3D_OT_rotate'))
    check("the one-axis tumble ended", not running('ALLSET_OT_view_axis_lock'))
    keep("free")()


for _f in (mv(0.48, 0.66), mv(0.52, 0.67), mv(0.56, 0.68)):
    step(_f)


@step
def s_free_again():
    a, b = C["free"][0], euler()
    check(f"the horizontal drag turns the view again ({a.z:.4f} -> {b.z:.4f})", abs(b.z - a.z) > 0.02)


for _f in (e('LEFTMOUSE', 'RELEASE', 0.56, 0.68), e('LEFT_ALT', 'RELEASE', 0.56, 0.68, alt=False), idle, idle):
    step(_f)


@step
def s_a_done():
    check("nothing left running after the drag",
          not running('VIEW3D_OT_rotate') and not running('ALLSET_OT_view_axis_lock'))
    start_view()


# --- B: Alt+Shift+LMB (one axis from the start), Shift let go = free -----------------------------------------------
for _f in (mv(0.40, 0.50), e('LEFT_ALT', 'PRESS', 0.40, 0.50), e('LEFT_SHIFT', 'PRESS', 0.40, 0.50, shift=True),
           e('LEFTMOUSE', 'PRESS', 0.40, 0.50, shift=True), mv(0.44, 0.501, shift=True), mv(0.48, 0.52, shift=True)):
    step(_f)


@step
def s_b_locked():
    check("Alt+Shift+LMB: the one-axis tumble", running('ALLSET_OT_view_axis_lock'))
    keep("b")()


step(e('LEFT_SHIFT', 'RELEASE', 0.48, 0.52))


@step
def s_b_free():
    check("Shift let go during an Alt+Shift drag: the free tumble", running('VIEW3D_OT_rotate'))


for _f in (mv(0.48, 0.56), mv(0.48, 0.62), e('LEFTMOUSE', 'RELEASE', 0.48, 0.62),
           e('LEFT_ALT', 'RELEASE', 0.48, 0.62, alt=False), idle, idle):
    step(_f)


@step
def s_b_done():
    a, b = C["b"][0], euler()
    check(f"the drag after Shift went up tilted the view freely ({a.x:.4f} -> {b.x:.4f})", abs(b.x - a.x) > 0.02)
    check("nothing left running", not running('VIEW3D_OT_rotate') and not running('ALLSET_OT_view_axis_lock'))
    start_view()


# --- C: Alt+MMB track, Shift in the middle: the rest of the drag stays on one axis ----------------------------------
for _f in (mv(0.40, 0.50), e('LEFT_ALT', 'PRESS', 0.40, 0.50), e('MIDDLEMOUSE', 'PRESS', 0.40, 0.50),
           mv(0.42, 0.52), mv(0.44, 0.54)):
    step(_f)


@step
def s_c_free():
    check("Alt+MMB tracks (Blender's track)", running('VIEW3D_OT_move'))


step(e('LEFT_SHIFT', 'PRESS', 0.44, 0.54, shift=True))


@step
def s_c_shift():
    check("Shift mid-track: the one-axis track runs", running('ALLSET_OT_view_axis_lock'))
    check("and Blender's track ended", not running('VIEW3D_OT_move'))
    keep("c")()


for _f in (mv(0.48, 0.545, shift=True), mv(0.52, 0.55, shift=True), mv(0.56, 0.555, shift=True)):
    step(_f)


@step
def s_c_axis():
    _e, loc0, rot = C["c"]
    d = rv3d().view_location - loc0
    right, up = rot @ Vector((1, 0, 0)), rot @ Vector((0, 1, 0))
    check(f"the horizontal drag after Shift tracks sideways ({d.dot(right):.4f})", abs(d.dot(right)) > 1e-3)
    check(f"and not up or down ({d.dot(up):.6f})", abs(d.dot(up)) < 1e-5)


for _f in (e('LEFT_SHIFT', 'RELEASE', 0.56, 0.555), e('MIDDLEMOUSE', 'RELEASE', 0.56, 0.555),
           e('LEFT_ALT', 'RELEASE', 0.56, 0.555, alt=False), idle, idle):
    step(_f)


@step
def s_c_done():
    check("nothing left running after the track",
          not running('VIEW3D_OT_move') and not running('ALLSET_OT_view_axis_lock'))


run()
