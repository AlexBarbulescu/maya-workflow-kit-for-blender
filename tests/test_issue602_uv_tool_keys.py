"""#602: C and D over the UV Editor never switch it to the Cursor or Annotate tool (Maya's C / D are hold keys there),
so a drag keeps drawing a marquee; Q / W / E / R still pick the select / move / rotate / scale tools."""

import kit


def _tool_items(km_name, key):
    km = kit.maya_kc().keymaps[km_name]
    assert km is not None, km_name
    return [k for k in km.keymap_items if k.idname == "wm.tool_set_by_id" and k.type == key]


def test_c_and_d_switch_no_tool_in_the_uv_editor():
    for km_name in ("UV Editor", "Image"):
        for key in ("C", "D"):
            assert not _tool_items(km_name, key), (km_name, key)


def test_qwer_still_pick_the_uv_tools():
    want = {"Q": "builtin.select_box", "W": "builtin.move", "E": "builtin.rotate", "R": "builtin.scale"}
    for key, name in want.items():
        names = [k.properties.name for k in _tool_items("UV Editor", key)]
        assert name in names, (key, names)
