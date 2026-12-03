"""#612: C (snap to curves, held) and D (pivot, held) never switch the tool to Cursor / Annotate in any mode or
editor, like Maya (the UV Editor: #602). GUI: tests/gui/gui_issue612_mode_tool_keys.py."""

import kit


def test_c_and_d_switch_to_no_cursor_or_annotate_tool():
    found = []
    for km in kit.maya_kc().keymaps:
        for k in km.keymap_items:
            if (k.active and k.idname == "wm.tool_set_by_id" and k.type in {"C", "D"}
                    and not (k.shift or k.ctrl or k.alt or k.oskey)):
                found.append((km.name, k.type, k.properties.name))
    assert not found, found
