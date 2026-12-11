"""Issue #695 (Discussion #598): in Maya mode D held + click picks the pivot. Blender's D + click / drag annotation items
(keymap "Grease Pencil", checked before "3D View" in a region) would take the click first with a real keyboard,
which reports the held D as the click's key modifier; Maya mode has none of them. The rest of that keymap and the
Annotate tool keep working."""

from importlib import import_module

import bpy

import kit

keymap = import_module(kit.MODULE + ".keymap")


def _items(data, name):
    return next((km[2]["items"] for km in data if km[0] == name), [])


def test_maya_keymap_has_no_d_annotate():
    data = keymap.generate_data()
    left = [it for km in data for it in km[2]["items"]
            if it[0] == "gpencil.annotate" and it[1].get("key_modifier") == "D"]
    assert not left, left


def test_annotate_tool_keys_stay():
    data = keymap.generate_data()
    assert any(it[0] == "gpencil.annotate" for it in _items(data, "Generic Tool: Annotate"))


def test_live_keyconfig_runs_no_d_annotate():
    if not keymap.is_applied():
        raise kit.Skip("Maya keys not applied in this session")
    found = []
    for kc in (bpy.context.window_manager.keyconfigs.addon, bpy.context.window_manager.keyconfigs.active):
        km = kc.keymaps.get("Grease Pencil")
        if km is None:
            continue
        for kmi in km.keymap_items:
            if kmi.active and kmi.idname == "gpencil.annotate" and kmi.key_modifier == 'D':
                found.append((kc.name, kmi.type))
    assert not found, found
