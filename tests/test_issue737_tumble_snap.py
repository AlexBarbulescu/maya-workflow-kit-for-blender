"""#737: the add-on preference "Snap Tumble to Axis Views" (off unless turned on) puts Blender's view snapping on
Shift while the Alt+LMB tumble runs ("View3D Rotate Modal" AXIS_SNAP items on Left / Right Shift); Alt stays
without snapping (#288), Alt+Shift+LMB stays the one-axis tumble, and a view the tumble snapped to an axis view is
not held still by the ortho tumble lock.

Background Blender leaves the default keyconfig empty, so it is filled from Blender's keymap data first."""

from importlib import import_module

import bpy
from mathutils import Quaternion

import kit
from rt60_dump import populate

AUTO_ENABLE = False


def m(name):
    return import_module(f"{kit.MODULE}.{name}")


def snap_items():
    km = bpy.context.window_manager.keyconfigs.active.keymaps.get("View3D Rotate Modal")
    return sorted((kmi.propvalue, kmi.type, kmi.value) for kmi in km.keymap_items
                  if kmi.active and kmi.propvalue.startswith("AXIS_SNAP"))


SHIFT_SNAP = sorted([("AXIS_SNAP_ENABLE", "LEFT_SHIFT", "PRESS"), ("AXIS_SNAP_DISABLE", "LEFT_SHIFT", "RELEASE"),
                     ("AXIS_SNAP_ENABLE", "RIGHT_SHIFT", "PRESS"), ("AXIS_SNAP_DISABLE", "RIGHT_SHIFT", "RELEASE")])


def test_preference_puts_snap_on_shift():
    populate()
    kit.enable()
    prefs = m("preferences").get()
    try:
        assert prefs.tumble_snap is False
        assert snap_items() == [], snap_items()
        prefs.tumble_snap = True
        assert snap_items() == SHIFT_SNAP, snap_items()
        # Alt+LMB stays the kit's tumble, Alt+Shift+LMB the one-axis tumble
        km = bpy.context.window_manager.keyconfigs.addon.keymaps["3D View"]
        idn = {(k.idname, k.alt, k.shift) for k in km.keymap_items if k.type == 'LEFTMOUSE' and k.value == 'PRESS'}
        assert ("allset.tumble", True, False) in idn, idn
        assert ("allset.view_axis_lock", True, True) in idn, idn
        # Maya mode off: Blender's own Alt snap again, no Shift items left behind
        sw = m("switch")
        sw.set_mode(False)
        left = snap_items()
        assert all(t in {"LEFT_ALT", "RIGHT_ALT"} for _p, t, _v in left) and left, left
        sw.set_mode(True, layout=False)
        assert snap_items() == SHIFT_SNAP, snap_items()
        prefs.tumble_snap = False
        assert snap_items() == [], snap_items()
    finally:
        prefs.tumble_snap = False
        kit.disable()
    km = bpy.context.window_manager.keyconfigs.active.keymaps.get("View3D Rotate Modal")
    assert not any(k.type.endswith("SHIFT") and k.propvalue.startswith("AXIS_SNAP") for k in km.keymap_items)


class FakeView:
    def __init__(self, ptr, rot, ortho=True, side=True):
        self.ptr, self.view_rotation = ptr, rot
        self.view_perspective = 'ORTHO' if ortho else 'PERSP'
        self.is_orthographic_side_view = side

    def as_pointer(self):
        return self.ptr


def test_snapped_view_still_tumbles():
    kit.enable()
    try:
        nav = m("operators.view_nav")
        front = Quaternion((0.7071, 0.7071, 0.0, 0.0))
        v = FakeView(1234, front)
        assert nav.tumble_locked(v, True)                  # a top / front / side view is locked
        assert not nav.tumble_locked(v, False)
        nav._SNAPPED[1234] = tuple(front)                 # the tumble snapped it there
        assert not nav.tumble_locked(v, True)
        other = FakeView(5678, front)
        assert nav.tumble_locked(other, True)              # another view is not
        v.view_rotation = Quaternion((1.0, 0.0, 0.0, 0.0))     # the view went elsewhere (top)
        assert nav.tumble_locked(v, True) and 1234 not in nav._SNAPPED
        v.view_rotation = front                            # back at front some other way: locked again
        assert nav.tumble_locked(v, True)
    finally:
        kit.disable()


def shift_confirms(name, active=None):
    """The Shift CONFIRM items of a modal map; ``active``: only those switched on (True) / off (False)."""
    km = bpy.context.window_manager.keyconfigs.active.keymaps.get(name)
    return sorted((kmi.type, kmi.value) for kmi in km.keymap_items
                  if kmi.propvalue == "CONFIRM" and kmi.type.endswith("SHIFT")
                  and (active is None or kmi.active == active))


SHIFT_PRESS = [("LEFT_SHIFT", "PRESS"), ("RIGHT_SHIFT", "PRESS")]


def test_shift_mid_drag_ends_blender_tumble_and_track():
    """Maya keeps the rest of an Alt+LMB tumble / Alt+MMB track on one axis when Shift goes down in the middle of
    it: Blender's tumble / track end on Shift (the kit's one-axis drag carries on from there). With the snap
    preference on, Shift snaps the tumble instead; the track keeps the one-axis Shift."""
    populate()
    kit.enable()
    prefs = m("preferences").get()
    try:
        assert shift_confirms("View3D Rotate Modal") == SHIFT_PRESS, shift_confirms("View3D Rotate Modal")
        assert shift_confirms("View3D Move Modal") == SHIFT_PRESS, shift_confirms("View3D Move Modal")
        # on only while the kit's Alt+LMB / Alt+MMB drag watcher runs: a navigation gizmo drag goes on with Shift
        for name in ("View3D Rotate Modal", "View3D Move Modal"):
            assert shift_confirms(name, active=True) == [], (name, shift_confirms(name, active=True))
        m("keymap").nav_shift_confirm(True)
        for name in ("View3D Rotate Modal", "View3D Move Modal"):
            assert shift_confirms(name, active=True) == SHIFT_PRESS, (name, shift_confirms(name, active=True))
        m("keymap").nav_shift_confirm(False)
        assert shift_confirms("View3D Rotate Modal", active=False) == SHIFT_PRESS
        prefs.tumble_snap = True
        assert shift_confirms("View3D Rotate Modal") == [], shift_confirms("View3D Rotate Modal")
        assert shift_confirms("View3D Move Modal") == SHIFT_PRESS
        prefs.tumble_snap = False
        assert shift_confirms("View3D Rotate Modal") == SHIFT_PRESS
        assert "allset.nav_shift_watch" in {c.bl_idname for c in m("operators.view").classes}
    finally:
        prefs.tumble_snap = False
        kit.disable()
    for name in ("View3D Rotate Modal", "View3D Move Modal"):
        assert shift_confirms(name) == [], (name, shift_confirms(name))
