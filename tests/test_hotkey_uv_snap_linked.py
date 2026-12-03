"""Hotkey Editor: a new key for Snap to Grid / Point (press) and the step snap moves the UV Editor's X / V / J holds
too (one Maya command snaps in the viewport and in the UV Editor); Restore brings both back."""

from importlib import import_module

import bpy

import kit
from rt60_dump import populate


def m(name):
    return import_module(f"{kit.MODULE}.{name}")


def _setup():
    populate()
    keymap = m("keymap")
    keymap.deactivate()
    keymap.activate()
    bpy.context.window_manager.keyconfigs.update()


def _uv_key(name):
    km = bpy.context.window_manager.keyconfigs.user.keymaps["UV Editor"]
    return [(k.type, k.ctrl, k.shift, k.alt) for k in km.keymap_items
            if k.idname == "allset.hold" and getattr(k.properties, "name", "") == name and k.active]


def test_new_key_moves_the_uv_editor_hold_too():
    _setup()
    he = m("ui.hotkey_editor")
    for command, uv, key in (("SnapToGridPress", "uv_grid", 'X'), ("SnapToPointPress", "uv_point", 'V'),
                             ("MoveRotateScaleToolToggleSnapMode", "uv_step", 'J')):
        row = next(r for r in he.rows() if r["command"] == command and r["event"].get("type") == key
                   and not any(r["event"].get(mm) for mm in ("ctrl", "shift", "alt")))
        assert (key, False, False, False) in _uv_key(uv), (command, _uv_key(uv))
        names = {n for n, *_ in he._row_pairs(bpy.context, row)}
        assert "UV Editor" in names and "3D View" in names, (command, names)
        ok, _taken = he.assign(bpy.context, row, {"type": 'F7', "ctrl": True})
        assert ok, command
        assert ('F7', True, False, False) in _uv_key(uv), (command, _uv_key(uv))
        assert he.restore(bpy.context, row), command
        assert (key, False, False, False) in _uv_key(uv), (command, _uv_key(uv))
