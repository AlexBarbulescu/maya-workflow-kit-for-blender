"""#731: Backface Culling the Maya way.
- Display > Polygons > Backface Culling (and the other Display > Polygons check items, Reset Display) set every 3D
  View, not only the one the menu reads: Maya keeps polygon display on the meshes, so every panel shows it. The four
  view's panels kept for later get it too.
- Preferences > Display > Polygons > Backface culling (a kit setting, off by default): a new Maya scene (Blender start
  in the Maya layout, File > New Scene, Ctrl+N) starts with Backface Culling on in every 3D View.
Kit: ui/menu_item_ops.set_prop, operators/poly_display.set_all / new_scene_display, ui/four_view.set_kept,
first_start.new_maya_scene, preferences.polygon_backface_culling, ui/maya_prefs_data."""

import json
from importlib import import_module

import bpy

import kit

first_start = import_module(kit.MODULE + ".first_start")
four_view = import_module(kit.MODULE + ".ui.four_view")
poly_display = import_module(kit.MODULE + ".operators.poly_display")
prefs_data = import_module(kit.MODULE + ".ui.maya_prefs_data")
status_line = import_module(kit.MODULE + ".ui.status_line")

ITEM = "Display/Polygons/Backface Culling"


def _prefs():
    return bpy.context.preferences.addons[kit.MODULE].preferences


def _spaces():
    return [s for sc in bpy.data.screens for a in sc.areas for s in a.spaces if s.type == 'VIEW_3D']


def _culling():
    return {s.shading.show_backface_culling for s in _spaces()}


def test_menu_item_sets_every_3d_view():
    assert len(_spaces()) > 1, "the factory file has 3D Views in several workspaces"
    for s in _spaces():
        s.shading.show_backface_culling = False
    status_line.view3d_space(bpy.context).shading.show_backface_culling = False
    assert bpy.ops.allset.menu_item(item=ITEM) == {'FINISHED'}
    assert _culling() == {True}, _culling()
    assert bpy.ops.allset.menu_item(item=ITEM) == {'FINISHED'}
    assert _culling() == {False}, _culling()


def test_other_check_items_set_every_3d_view():
    bpy.ops.allset.menu_item(item="Display/Polygons/Standard Edges")
    assert {s.overlay.show_edge_sharp for s in _spaces()} == {False}
    bpy.ops.allset.menu_item(item="Display/Polygons/Soft/Hard Edges")
    assert {s.overlay.show_edge_sharp for s in _spaces()} == {True}


def test_kept_four_view_panels_get_it():
    screen = bpy.context.screen
    old = screen.get(four_view.PROP)
    try:
        panes = {r: {"ui_type": "VIEW_3D", "shading": {"show_backface_culling": False, "type": 'SOLID'},
                     "overlay": {"show_edge_sharp": True}} for r in four_view.ROLES}
        panes["side"] = {"ui_type": "GRAPH_EDITOR"}            # a panel showing another editor: left alone
        screen[four_view.PROP] = json.dumps({"on": False, "panes": panes})
        for s in _spaces():
            s.shading.show_backface_culling = False
        bpy.ops.allset.menu_item(item=ITEM)
        kept = four_view.state(screen)["panes"]
        assert all(kept[r]["shading"]["show_backface_culling"] is True for r in ("top", "persp", "front")), kept
        assert kept["side"] == {"ui_type": "GRAPH_EDITOR"}, kept["side"]
        assert kept["top"]["shading"]["type"] == 'SOLID'
    finally:
        if old is None:
            del screen[four_view.PROP]
        else:
            screen[four_view.PROP] = old
        for s in _spaces():
            s.shading.show_backface_culling = False


def test_reset_display_turns_it_off_everywhere():
    for s in _spaces():
        s.shading.show_backface_culling = True
    assert bpy.ops.allset.menu_item(item="Display/Polygons/Reset Display") == {'FINISHED'}
    assert _culling() == {False}, _culling()


def test_preference_off_by_default_new_scene_unchanged():
    p = _prefs()
    p.property_unset("polygon_backface_culling")
    assert p.polygon_backface_culling is False
    first_start.new_maya_scene()
    assert _culling() == {False}, _culling()


def test_preference_on_new_scene_starts_culled():
    p = _prefs()
    try:
        p.polygon_backface_culling = True
        first_start.new_maya_scene()
        assert _culling() == {True}, _culling()
        for screen in bpy.data.screens:
            for rec in (four_view.state(screen).get("panes") or {}).values():
                if isinstance(rec.get("shading"), dict):
                    assert rec["shading"]["show_backface_culling"] is True, (screen.name, rec["shading"])
    finally:
        p.property_unset("polygon_backface_culling")
        first_start.new_maya_scene()


def test_blender_new_file_is_left_alone():
    p = _prefs()
    try:
        p.polygon_backface_culling = True
        bpy.ops.wm.read_homefile()
        assert _culling() == {False}, _culling()
    finally:
        p.property_unset("polygon_backface_culling")


def test_preferences_window_row():
    rows = [r for key, section, r in prefs_data.rows("pref") if section == "Polygons"]
    assert ("pref", "polygon_backface_culling", "Backface culling") in rows, rows
    page = next(pg for pg in prefs_data.PAGES if pg[0] == "POLYGONS")
    assert page[4][0][1][0] == ("pref", "polygon_backface_culling", "Backface culling"), page[4][0][1]


def test_drawn_check_box_and_marking_menu_set_every_3d_view():
    # the menu's check box is allset.menu_set_value (ui/menu_item_draw.draw_prop); the marking menu's
    # "Backface Culling on / off for All Polys" run the same operator
    menus = import_module(kit.MODULE + ".marking.menus")
    assert menus._culling(True) == ("allset.menu_set_value",
                                    {"target": "view3d.shading.show_backface_culling", "value": "True"})
    for s in _spaces():
        s.shading.show_backface_culling = False
    assert bpy.ops.allset.menu_set_value(target="view3d.shading.show_backface_culling", value="True") == {'FINISHED'}
    assert _culling() == {True}, _culling()
    assert bpy.ops.allset.menu_set_value(target="view3d.shading.show_backface_culling", value="False") == {'FINISHED'}
    assert _culling() == {False}, _culling()
