"""Rotate manipulator ring drags run as the kit's own drag (operators/manip_rotate.py): no long line along the axis.

Blender's rotate draws a line through the pivot along the rotation axis (and a dashed line to the cursor) while it
runs; Maya draws only the manipulator. Cases (pCube1 at the origin, Rotate tool):
- the kit ring drag turns the selection by the same angle as Blender's rotate along the same mouse path (Z and X
  axis, object mode and the vertices in component mode);
- an LMB drag on a ring and the middle drag with an active ring: the kit drag runs, Blender's rotate does not, and
  only that axis turns; one undo takes the drag back;
- J pressed during the drag steps the angle; J held before the press and released during the drag stops stepping."""

import math
import os
import sys
from importlib import import_module

import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import (MODULE, check, ev, px, run, step, setup, view3d, win, window_pixels, load_maya_layout,  # noqa: E402
                 screenshot)

GUI_TIMEOUT = 300
SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
C = {}
STEPS = 8


def mod(name):
    return import_module(f"{MODULE}.{name}")


def in_3d(fn):
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        return fn()


def screen(world):
    _area, region = view3d()
    p = location_3d_to_region_2d(region, region.data, world)
    return Vector((region.x + p.x, region.y + p.y))


def running():
    return [op.bl_idname for op in win().modal_operators]


def cube():
    return bpy.data.objects["pCube1"]


def ts():
    return bpy.context.scene.tool_settings


def turned():
    """pCube1's turn: its rotation (object mode) or the turn of its vertices (component mode), as XYZ Euler."""
    ob = cube()
    if ob.mode == 'EDIT':
        ob.update_from_editmode()
        v0 = ob.data.vertices[0].co.copy()
        v1 = ob.data.vertices[6].co.copy()
        a = C["v0"], C["v6"]
        from mathutils import Matrix
        # the rotation that takes the two corner vectors to where they are now
        m0 = Matrix((a[0], a[1], a[0].cross(a[1]))).transposed()
        m1 = Matrix((v0, v1, v0.cross(v1))).transposed()
        return (m1 @ m0.inverted()).to_euler()
    return ob.rotation_euler.copy()


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_cube():
    bpy.ops.allset.keymap_activate()
    in_3d(lambda: bpy.ops.allset.create(kind='CUBE'))
    in_3d(lambda: bpy.ops.wm.tool_set_by_id(name="builtin.rotate"))
    rv3d = in_3d(lambda: bpy.context.region_data)
    C["view"] = (rv3d.view_perspective, rv3d.view_matrix.copy())
    C["v0"] = cube().data.vertices[0].co.copy()
    C["v6"] = cube().data.vertices[6].co.copy()


def reset(component=False, below=False):
    def fn():
        rv3d = in_3d(lambda: bpy.context.region_data)
        rv3d.view_perspective, rv3d.view_matrix = C["view"]
        if below:       # the Z axis points away from the viewer: the mouse turn counts the other way round
            in_3d(lambda: bpy.ops.view3d.view_axis(type='BOTTOM'))
        ob = cube()
        if bpy.context.mode != 'OBJECT':
            in_3d(lambda: bpy.ops.object.mode_set(mode='OBJECT'))
        ob.rotation_euler = (0, 0, 0)
        ob.data.vertices[0].co = C["v0"]
        ob.data.vertices[6].co = C["v6"]
        for v in ob.data.vertices:
            v.select = True
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        if component:
            in_3d(lambda: bpy.ops.object.mode_set(mode='EDIT'))
        slots = bpy.context.scene.transform_orientation_slots
        slots[mod("ui.manipulator_frame").SLOT['ROTATE']].type = 'GLOBAL'
        s = ts()
        s.use_snap = False
        s.snap_elements = {'INCREMENT'}
        bpy.context.view_layer.update()
        in_3d(lambda: bpy.ops.ed.undo_push(message="rotate case"))
        for a in win().screen.areas:
            a.tag_redraw()
    return fn


def z_ring_below(pivot):
    """The window y of the blue Z ring straight below the pivot, read from a screenshot (the ring's size on screen
    depends on the UI scale and the view), else None."""
    a = window_pixels(rgb=True)
    x = int(pivot.x)
    for y in range(int(pivot.y) - 3, max(0, int(pivot.y) - 300), -1):
        r, g, b = a[y, x]
        if b > 150 and r < 100 and g < 100:
            return y - 1     # inside the ring's stroke
    return None


def path(start, delta):
    """Mouse points from the pivot: ``start`` = px at effective scale 1.25, or "Z_RING" (on the blue Z ring straight
    below the pivot)."""
    pivot = screen(Vector())
    if start == "Z_RING":
        y = z_ring_below(pivot)
        p0 = Vector((pivot.x, pivot.y - px(60) if y is None else y))
    else:
        p0 = pivot + Vector((px(start[0]), px(start[1])))
    return [p0 + Vector(delta) * (i / STEPS) for i in range(STEPS + 1)]


def compare(name, axis, start, delta, component=False, below=False):
    """The same mouse path: Blender's rotate, then the kit drag (both invoked at the path start)."""
    i = 'XYZ'.index(axis)
    cons = tuple(k == i for k in range(3))
    for who in ("blender", "kit"):
        def aim(who=who):
            reset(component, below)()
            pts = C["pts"] = path(start, delta)
            ev('MOUSEMOVE', 'NOTHING', x=int(pts[0].x), y=int(pts[0].y))

        def start_op(who=who):
            if who == "blender":
                in_3d(lambda: bpy.ops.transform.rotate('INVOKE_DEFAULT', orient_axis=axis, constraint_axis=cons,
                                                       orient_type='GLOBAL', release_confirm=False))
            else:
                in_3d(lambda: bpy.ops.allset.manip_rotate('INVOKE_DEFAULT', orient_axis=axis, constraint_axis=cons,
                                                          orient_type='GLOBAL', orient_matrix_type='GLOBAL'))

        def mover(k):
            def mv():
                q = C["pts"][k]
                ev('MOUSEMOVE', 'NOTHING', x=int(q.x), y=int(q.y))
            return mv

        def confirm(who=who):
            q = C["pts"][-1]
            if who == "blender":
                ev('LEFTMOUSE', 'PRESS', x=int(q.x), y=int(q.y))
            ev('LEFTMOUSE', 'RELEASE', x=int(q.x), y=int(q.y))

        def keep(who=who):
            C[f"{name}_{who}"] = e = turned()
            print("GUI angle", name, who, tuple(round(math.degrees(v), 4) for v in e), flush=True)

        for fn in (aim, start_op, *[mover(k) for k in range(1, STEPS + 1)], confirm, keep):
            step(fn)

    def same():
        b, k = C[f"{name}_blender"], C[f"{name}_kit"]
        check(f"{name}: the kit drag turns it as Blender's rotate does ({tuple(round(math.degrees(v), 3) for v in k)}"
              f" vs {tuple(round(math.degrees(v), 3) for v in b)} deg)",
              all(abs(x - y) < 1e-4 for x, y in zip(b, k)) and abs(b[i]) > math.radians(5))
    step(same)


def drag(name, button, start, delta, axis, handle=None, keys=None, before=None, check_step=None,
         component=False):
    """A drag in the 3D View: LMB from a ring, or a middle drag (``handle``: the active Rotate ring)."""
    keys = keys or {}
    i = 'XYZ'.index(axis)

    def aim():
        reset(component)()
        manip = mod("operators.manip")
        if handle:
            manip.HANDLES['ROTATE'] = {"constraint_axis": tuple(k == i for k in range(3)), "orient_type": 'GLOBAL',
                                       "orient_axis": axis}
        else:
            manip.reset_handle('ROTATE')
        _area, region = view3d()
        ev('MOUSEMOVE', 'NOTHING', x=region.x + 10, y=region.y + 10)    # off the manipulator while it is read

    def locate():
        """A tick after the reset: the manipulator is drawn where the case starts."""
        pts = C["pts"] = path(start, delta)
        ev('MOUSEMOVE', 'NOTHING', x=int(pts[0].x), y=int(pts[0].y))
        ev('MOUSEMOVE', 'NOTHING', x=int(pts[0].x) + 1, y=int(pts[0].y))

    def press():
        p = C["pts"][0]
        if before:
            ev(before, 'PRESS', x=int(p.x), y=int(p.y))
        ev(button, 'PRESS', x=int(p.x), y=int(p.y))

    def mover(k):
        def mv():
            q = C["pts"][k]
            for key, value in keys.get(k, ()):
                ev(key, value, x=int(q.x), y=int(q.y))
            ev('MOUSEMOVE', 'NOTHING', x=int(q.x), y=int(q.y))
        return mv

    def middle():
        ops = running()
        if SHOTS:
            screenshot(os.path.join(SHOTS, f"gui_rotate_{name}.png"))
        check(f"{name}: the kit drag runs, Blender's rotate (its axis line) does not ({ops})",
              "ALLSET_OT_manip_rotate" in ops and not any(o.startswith("TRANSFORM_OT_") for o in ops))

    def release():
        q = C["pts"][-1]
        ev(button, 'RELEASE', x=int(q.x), y=int(q.y))
        import sim
        for key in ('J',):
            if key in sim._down:
                ev(key, 'RELEASE', x=int(q.x), y=int(q.y))

    def done():
        e = turned()
        others = [abs(e[k]) for k in range(3) if k != i]
        check(f"{name}: turned about {axis} only ({tuple(round(math.degrees(v), 3) for v in e)} deg)",
              abs(e[i]) > math.radians(1) and max(others) < 1e-4)
        if check_step is not None:
            step_deg = math.degrees(ts().snap_angle_increment_3d)
            on = abs(math.degrees(e[i]) / step_deg - round(math.degrees(e[i]) / step_deg)) < 1e-3
            check(f"{name}: {'on' if check_step else 'off'} whole {round(step_deg, 3)} deg steps "
                  f"({round(math.degrees(e[i]), 4)})", on == check_step)
        check(f"{name}: snapping off after J is released", not ts().use_snap)
        ops = bpy.context.window_manager.operators
        check(f"{name}: one Rotate registered ({ops[-1].bl_idname if len(ops) else None})",
              len(ops) and ops[-1].bl_idname == "TRANSFORM_OT_rotate")
        in_3d(lambda: bpy.ops.ed.undo())
        e = turned()
        check(f"{name}: one undo takes it back ({tuple(round(math.degrees(v), 3) for v in e)})",
              max(abs(v) for v in e) < 1e-4)

    for fn in (aim, locate, press, *[mover(k) for k in range(1, STEPS + 1)], middle, release, done):
        step(fn)


compare("cmp_z", 'Z', (0, -90), (110, 60))
compare("cmp_x", 'X', (0, -90), (110, 60))
compare("cmp_z_vertex", 'Z', (0, -90), (110, 60), component=True)
compare("cmp_z_below", 'Z', (0, -90), (110, 60), below=True)
# an LMB drag on the Z ring (just below the pivot on screen)
drag("lmb_z_ring", 'LEFTMOUSE', "Z_RING", (80, 40), 'Z')
drag("lmb_z_ring_vertex", 'LEFTMOUSE', "Z_RING", (80, 40), 'Z', component=True)
drag("lmb_z_ring_j_during", 'LEFTMOUSE', "Z_RING", (80, 40), 'Z', keys={3: [('J', 'PRESS')]}, check_step=True)
drag("lmb_z_ring_j_before_off", 'LEFTMOUSE', "Z_RING", (83, 47), 'Z', before='J', keys={4: [('J', 'RELEASE')]},
     check_step=False)
drag("mmb_x_active", 'MIDDLEMOUSE', (40, -220), (120, 30), 'X', handle=True)
drag("mmb_x_active_j_during", 'MIDDLEMOUSE', (40, -220), (120, 30), 'X', handle=True, keys={3: [('J', 'PRESS')]},
     check_step=True)


run()
