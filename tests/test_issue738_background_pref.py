"""#738: the viewport background stays between scenes, like Maya's.
- Preferences > Display > View > Background (a kit setting, Grey unless changed): a new Maya scene (Blender start in
  the Maya layout, File > New Scene, Ctrl+N) starts every 3D View with it (Grey leaves the scene as it is).
- Alt+B (Cycle Background Color) sets the setting as well, so the next new scene starts with the background cycled to.
- Blender's own File > New is left alone.
Kit: preferences.viewport_background, operators/key_batch3.cycle_background / new_scene_background,
first_start.new_maya_scene, ui/maya_prefs_data."""

from importlib import import_module

import bpy

import kit

first_start = import_module(kit.MODULE + ".first_start")
key_batch3 = import_module(kit.MODULE + ".operators.key_batch3")
prefs_data = import_module(kit.MODULE + ".ui.maya_prefs_data")


def _prefs():
    return bpy.context.preferences.addons[kit.MODULE].preferences


def _states():
    return {key_batch3.background_state(space.shading) for _area, space in key_batch3.view_spaces()}


def test_default_grey_new_scene_unchanged():
    p = _prefs()
    p.property_unset("viewport_background")
    assert p.viewport_background == "GREY"
    first_start.new_maya_scene()
    states = _states()
    assert states and states <= {"GREY", key_batch3.FLAT}, states


def test_preference_gradient_new_scene():
    p = _prefs()
    try:
        for state in ("GRADIENT", "BLACK", "LIGHT"):
            p.viewport_background = state
            first_start.new_maya_scene()
            assert _states() == {state}, (state, _states())
    finally:
        p.property_unset("viewport_background")
        first_start.new_maya_scene()


def test_alt_b_sets_the_preference():
    p = _prefs()
    try:
        p.property_unset("viewport_background")
        first_start.new_maya_scene()
        shading = next(space.shading for _area, space in key_batch3.view_spaces())
        seen = []
        for _i in range(4):
            seen.append(key_batch3.cycle_background(shading))
            assert p.viewport_background == seen[-1], (seen, p.viewport_background)
        assert seen == ["LIGHT", "GRADIENT", "BLACK", "GREY"], seen
        key_batch3.cycle_background(shading)
        key_batch3.cycle_background(shading)            # gradient
        assert p.viewport_background == "GRADIENT"
        first_start.new_maya_scene()                    # the next scene starts with it, like Maya's next session
        assert _states() == {"GRADIENT"}, _states()
    finally:
        p.property_unset("viewport_background")
        first_start.new_maya_scene()


def test_blender_new_file_is_left_alone():
    p = _prefs()
    try:
        p.viewport_background = "BLACK"
        bpy.ops.wm.read_homefile()
        assert "BLACK" not in _states(), _states()
    finally:
        p.property_unset("viewport_background")


def test_preferences_window_row():
    rows = [r for key, section, r in prefs_data.rows("pref") if section == "View"]
    assert ("pref", "viewport_background", "Background (new scenes, Alt+B)") in rows, rows
