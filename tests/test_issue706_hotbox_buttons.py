"""Hotbox zone menus per mouse button (#706), like Maya's Marking Menu Editor > Use marking menu in: Hotbox.

A custom marking menu can be given a hotbox zone and the mouse buttons (left / middle / right) whose click in that zone
opens it; a zone button that no custom menu has opens the zone's own menu. Each zone button opens one menu: giving it
to a second menu takes it from the first. The setting is saved with the menus and drawn in the editor."""

import os
import types
from importlib import import_module

import bpy

import kit


def m(name):
    return import_module(f"{kit.MODULE}.{name}")


def _reset():
    um = m("marking.user_menus")
    um._data.clear()
    m("marking").apply_user_menus()
    path = um.store_path()
    if os.path.isfile(path):
        os.remove(path)


class _Rec:
    """A layout that records the operator buttons a draw() puts in it (text, pressed state, properties)."""

    def __init__(self):
        self.ops = []

    def operator(self, idname, text="", depress=False, **kw):
        props = types.SimpleNamespace()
        self.ops.append((idname, text, depress, props))
        return props

    def __getattr__(self, name):
        return lambda *a, **k: self


def test_zone_buttons_pick_the_menu():
    um = m("marking.user_menus")
    _reset()
    try:
        a = um.new_custom("Mine A")
        b = um.new_custom("Mine B")
        assert um.document()["custom"][a]["hotbox"] is None
        # nothing set: every button of every zone opens the zone's own menu
        for zone in um.HOTBOX_ZONES:
            for button in ('LEFTMOUSE', 'MIDDLEMOUSE', 'RIGHTMOUSE'):
                assert um.hotbox_menu(zone, button) is None
        assert um.set_hotbox(a, "C", [2, 3]) == []
        assert um.hotbox_menu("C", 'MIDDLEMOUSE') == a and um.hotbox_menu("C", 'RIGHTMOUSE') == a
        assert um.hotbox_menu("C", 'LEFTMOUSE') is None and um.hotbox_menu("N", 'MIDDLEMOUSE') is None
        # the middle button moves to B; A keeps the right one
        assert um.set_hotbox(b, "C", [2]) == [a]
        assert um.hotbox_menu("C", 2) == b and um.hotbox_menu("C", 3) == a
        assert um.document()["custom"][a]["hotbox"] == {"zone": "C", "buttons": [3]}
        # another zone takes nothing from the centre
        assert um.set_hotbox(a, "N", [1, 2]) == []
        assert um.hotbox_menu("N", 1) == a and um.hotbox_menu("C", 2) == b and um.hotbox_menu("C", 3) is None
        # out of the hotbox
        um.set_hotbox(a, None, [])
        assert um.document()["custom"][a]["hotbox"] is None and um.hotbox_menu("N", 1) is None
        # kit menus are not given a zone here (they open from their own place)
        assert um.set_hotbox("RMB_MESH", "C", [1]) == [] and um.hotbox_menu("C", 1) is None
        # saved and read back; bad values dropped
        um.set_hotbox(a, "W", [3, 1])
        um.save()
        um._data.clear()
        um.load()
        assert um.document()["custom"][a]["hotbox"] == {"zone": "W", "buttons": [1, 3]}
        doc = um.normalized({"custom": {"CUSTOM_X": {"label": "X", "hotbox": {"zone": "Q", "buttons": [1]}},
                                        "CUSTOM_Y": {"label": "Y", "hotbox": {"zone": "S", "buttons": [2, 7, "x"]}}}})
        assert doc["custom"]["CUSTOM_X"]["hotbox"] is None
        assert doc["custom"]["CUSTOM_Y"]["hotbox"] == {"zone": "S", "buttons": [2]}
    finally:
        _reset()


def test_editor_sets_zone_and_buttons():
    um, me = m("marking.user_menus"), m("marking.menu_editor")
    _reset()
    wm = bpy.context.window_manager
    try:
        assert bpy.ops.allset.mme_menu(action="NEW", label="Hotbox Middle") == {'FINISHED'}
        name = wm.allset_mme_menu
        assert um.is_custom(name)
        assert bpy.ops.allset.mme_hotbox(zone="E") == {'FINISHED'}
        assert um.document()["custom"][name]["hotbox"] == {"zone": "E", "buttons": []}
        assert um.hotbox_menu("E", 1) is None                       # a zone alone opens nothing yet
        assert bpy.ops.allset.mme_hotbox(button=2) == {'FINISHED'}
        assert um.hotbox_menu("E", 'MIDDLEMOUSE') == name
        assert "East zone, Middle" in wm.allset_mme_message
        assert bpy.ops.allset.mme_hotbox(zone="C") == {'FINISHED'}  # the zone changes, the buttons stay
        assert um.hotbox_menu("C", 2) == name and um.hotbox_menu("E", 2) is None
        # saved at once
        um._data.clear()
        um.load()
        assert um.hotbox_menu("C", 2) == name
        # drawn: Center and Middle pressed, the others not
        rec = _Rec()
        me._draw_hotbox_row(rec, name)
        pressed = {text for idname, text, depress, _p in rec.ops if idname == "allset.mme_hotbox" and depress}
        assert pressed == {"Center", "Middle"}, pressed
        assert {text for idname, text, _d, _p in rec.ops if idname == "allset.mme_hotbox"} == {
            "North", "South", "East", "West", "Center", "Left", "Middle", "Right"}
        # the menu list tells where it opens
        items = me.menu_items(None, bpy.context)
        assert any(i and i[0] == name and "hotbox Center zone, Middle" in i[2] for i in items)
        # toggled off: back to the zone's own menu
        assert bpy.ops.allset.mme_hotbox(button=2) == {'FINISHED'}
        assert um.hotbox_menu("C", 2) is None and "not in the hotbox" in wm.allset_mme_message
        # kit menus have no hotbox row
        wm.allset_mme_menu = "RMB_MESH"
        assert bpy.ops.allset.mme_hotbox(button=1) == {'CANCELLED'}
    finally:
        _reset()
