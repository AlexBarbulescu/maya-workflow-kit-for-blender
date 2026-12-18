"""#734: the Hotkey Editor's Search by Hotkey finds a key the way Maya's does: the key with at least the typed
modifiers ("Shift+R" finds Shift+R and Ctrl+Shift+R, "R" every R hotkey); modifiers alone ("Shift", "Ctrl+Alt",
"Shift+" while typing) find every hotkey that uses them; the kit's current key of a row counts as well."""

from importlib import import_module

import bpy

import kit


def m(name):
    return import_module(f"{kit.MODULE}.{name}")


def _keys(found, mod):
    return [r for r in found if r["event"] is not None and not r["event"].get(mod)]


def test_key_with_more_modifiers():
    hr = m("keymap.hotkey_rows")
    rows = hr.build_rows()
    names = lambda found: {r["command"] for r in found}   # noqa: E731
    shift_r = names(hr.search(rows, "Shift+R", by="HOTKEY"))
    assert {"SetKeyScale", "InsertKeyScale"} <= shift_r, shift_r
    assert "CreateReference" not in shift_r, shift_r       # Ctrl+R has no Shift
    r = names(hr.search(rows, "r", by="HOTKEY"))
    assert {"SetKeyScale", "InsertKeyScale", "CreateReference"} <= r, r
    assert names(hr.search(rows, "Ctrl+Shift+R", by="HOTKEY")) >= {"InsertKeyScale"}
    assert "SetKeyScale" not in names(hr.search(rows, "Ctrl+Shift+R", by="HOTKEY"))
    assert names(hr.search(rows, "F8", by="HOTKEY")) == {"SelectToggleMode"}


def test_modifiers_alone():
    hr = m("keymap.hotkey_rows")
    rows = hr.build_rows()
    for text in ("Shift", "shift", "Shift+", " shift + "):
        found = hr.search(rows, text, by="HOTKEY")
        assert len(found) > 30, (text, len(found))
        assert not _keys(found, "shift"), (text, [r["maya_key"] for r in _keys(found, "shift")][:5])
    every_shift = [r for r in rows if r["event"] is not None and r["event"].get("shift")]
    assert len(hr.search(rows, "Shift", by="HOTKEY")) == len(every_shift)
    both = hr.search(rows, "ctrl+shift", by="HOTKEY")
    assert both and not _keys(both, "ctrl") and not _keys(both, "shift")
    assert len(both) < len(every_shift)
    assert hr.search(rows, "Alt", by="HOTKEY") and not _keys(hr.search(rows, "Alt", by="HOTKEY"), "alt")
    assert hr.parse_modifiers("Shift") == {"shift": True}
    assert hr.parse_modifiers("Ctrl+Shift+") == {"ctrl": True, "shift": True}
    assert hr.parse_modifiers("Shift+R") is None and hr.parse_modifiers("ctrl++") is None
    assert hr.parse_modifiers("+") is None and hr.parse_modifiers("Sh") is None
    # "ctrl++" is still Ctrl and the + key
    assert hr.parse_hotkey("ctrl++")["ctrl"]


def test_kit_key_counts():
    """A row whose kit key the user changed is found by its kit key's modifiers too."""
    hr = m("keymap.hotkey_rows")
    rows = hr.build_rows()
    row = next(r for r in rows if r["command"] == "SelectToggleMode")
    assert not hr.matches(row, "Ctrl", "HOTKEY")
    assert hr.matches(row, "Ctrl", "HOTKEY", live_events=[{"type": "F6", "ctrl": True}])
    assert hr.matches(row, "F6", "HOTKEY", live_events=[{"type": "F6", "ctrl": True}])
    assert not hr.matches(row, "Shift+F6", "HOTKEY", live_events=[{"type": "F6", "ctrl": True}])


def test_window_list():
    """The window's list follows: Search by Hotkey "Shift" lists every Shift hotkey."""
    from rt60_dump import populate
    populate()
    keymap = m("keymap")
    keymap.deactivate()
    keymap.activate()
    bpy.context.window_manager.keyconfigs.update()
    wm = bpy.context.window_manager
    he = m("ui.hotkey_editor")
    wm.allset_hk_category = "ALL"
    wm.allset_hk_by = "HOTKEY"
    wm.allset_hk_search = "Shift"
    shown = list(wm.allset_hk_rows)
    every_shift = [r for r in he.rows() if r["event"] is not None and r["event"].get("shift")]
    assert len(shown) >= len(every_shift) > 30, (len(shown), len(every_shift))
    no_shift = [(r.command, r.maya_key, r.kit_key) for r in shown if "Shift" not in r.maya_key + r.kit_key
                and he.row_of(r.index)["event"] is not None and not he.row_of(r.index)["event"].get("shift")]
    assert not no_shift, no_shift[:5]
    wm.allset_hk_search = "Shift+R"
    assert {"SetKeyScale", "InsertKeyScale"} <= {r.command for r in wm.allset_hk_rows}
    wm.allset_hk_search = ""
    wm.allset_hk_by = "NAME"
    he.refresh(bpy.context)
