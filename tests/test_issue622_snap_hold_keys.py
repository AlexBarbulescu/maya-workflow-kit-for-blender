"""#622: the keys the kit's Move manipulator drag reads as snap holds (operators/manip_move.py hold_items / hold_for).

X / C / V / J by default (Shift too, Ctrl / Alt / Cmd not), and the key the Hotkey Editor gives a snap hold instead;
a release matches the key whatever modifiers are down. The real drags: tests/gui/gui_issue622_623_mid_drag_snap.py."""

from importlib import import_module
from types import SimpleNamespace

import bpy

import kit
from rt60_dump import populate

mm = import_module(kit.MODULE + ".operators.manip_move")


def _ev(key, **mods):
    return SimpleNamespace(type=key, **{m: bool(mods.get(m)) for m in mm.MODIFIERS})


def _setup():
    populate()
    keymap = import_module(kit.MODULE + ".keymap")
    keymap.deactivate()
    keymap.activate()
    bpy.context.window_manager.keyconfigs.update()


def test_default_keys():
    _setup()
    items = mm.hold_items(bpy.context)
    assert mm.hold_for(items, _ev('V')) == "point"
    assert mm.hold_for(items, _ev('X')) == "grid"
    assert mm.hold_for(items, _ev('C')) == "curve"
    assert mm.hold_for(items, _ev('J')) == "step"
    assert mm.hold_for(items, _ev('X', shift=True)) == "grid"
    assert mm.hold_for(items, _ev('V', ctrl=True)) is None
    assert mm.hold_for(items, _ev('V', alt=True)) is None
    assert mm.hold_for(items, _ev('B')) is None
    # a release ends the hold whatever is held with it
    assert mm.hold_for(items, _ev('V', ctrl=True), release=True) == "point"


def test_fallback_without_keymap():
    items = mm.hold_items(SimpleNamespace(window_manager=SimpleNamespace(
        keyconfigs=SimpleNamespace(user=None))))
    assert mm.hold_for(items, _ev('V')) == "point"
    assert mm.hold_for(items, _ev('J', shift=True)) == "step"
    assert mm.hold_for(items, _ev('V', ctrl=True)) is None


def test_rebound_key():
    _setup()
    km = bpy.context.window_manager.keyconfigs.user.keymaps["3D View"]
    moved = [it for it in km.keymap_items if it.idname == "allset.hold"
             and getattr(it.properties, "name", "") == "point"]
    assert moved, "no V snap hold in the 3D View keymap"
    old = [(it.type, it.ctrl) for it in moved]
    try:
        for it in moved:
            it.type, it.ctrl = 'F7', 1
        items = mm.hold_items(bpy.context)
        assert mm.hold_for(items, _ev('F7', ctrl=True)) == "point"
        assert mm.hold_for(items, _ev('F7')) is None
        assert mm.hold_for(items, _ev('V')) is None
    finally:
        for it, (t, c) in zip(moved, old):
            it.type, it.ctrl = t, c
