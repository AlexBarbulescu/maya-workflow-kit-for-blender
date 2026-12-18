"""#727: other add-ons' 3D View sidebar tabs as shelf buttons, the way a Maya plug-in's tools start from a shelf.
- Shelf menu > Add-on Tabs lists the sidebar tabs only other add-ons use (not Blender's Item / Tool / View, not the
  kit's) and adds a button for one to the shelf shown.
- Preference "Add-on Tabs on the Custom Shelf" (off unless turned on): a button on the Custom shelf for each such tab
  not added before; a button deleted from the shelf is not added again.
- The button (``allset.sidebar_tab``) shows the tab in the 3D View sidebar; again on the shown tab hides the sidebar.
A small sample add-on panel is registered inside the test. Kit: ui/shelf_addon_tabs.py, preferences.shelf_addon_tabs,
ui/shelf_header.ALLSET_MT_shelf_settings, ui/maya_prefs_data."""

from importlib import import_module

import bpy

import kit

tabs = import_module(kit.MODULE + ".ui.shelf_addon_tabs")
store = import_module(kit.MODULE + ".ui.shelf_store")
prefs_data = import_module(kit.MODULE + ".ui.maya_prefs_data")


class SAMPLE_PT_rig(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "SampleRig"
    bl_label = "Sample Rig"

    def draw(self, context):
        self.layout.label(text="rig")


class SAMPLE_PT_in_tool(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Tool"
    bl_label = "Sample in Blender's Tool tab"

    def draw(self, context):
        pass


SAMPLE_PT_rig.__module__ = SAMPLE_PT_in_tool.__module__ = "sample_addon"


def _prefs():
    return bpy.context.preferences.addons[kit.MODULE].preferences


def _custom():
    return store.user_data()["shelves"][0]["buttons"]


def _reset():
    data = store.user_data()
    data["shelves"][0]["buttons"][:] = [b for b in _custom() if "sidebar_tab" not in b.get("script", "")]
    data.pop(tabs.SEEN_KEY, None)
    store.save_user()


def setup():
    for cls in (SAMPLE_PT_rig, SAMPLE_PT_in_tool):
        if not cls.is_registered:
            bpy.utils.register_class(cls)


def test_addon_tabs_lists_only_other_addons_tabs():
    setup()
    found = tabs.addon_tabs()
    assert "SampleRig" in found, found
    for name in ("Item", "Tool", "View", "Channel Box"):
        assert name not in found, (name, found)
    assert not any(t in {"Item", "Tool", "View"} for t in found), found


def test_menu_adds_a_button_to_the_shelf_shown():
    setup()
    _reset()
    store.set_current(bpy.context, store.USER_PREFIX + "Custom")
    assert bpy.ops.allset.shelf_add_addon_tab(category="SampleRig") == {'FINISHED'}
    rec = [b for b in _custom() if b["label"] == "SampleRig"]
    assert len(rec) == 1 and "allset.sidebar_tab(category='SampleRig')" in rec[0]["script"], rec
    # already there: not added twice
    assert bpy.ops.allset.shelf_add_addon_tab(category="SampleRig") == {'CANCELLED'}
    assert len([b for b in _custom() if b["label"] == "SampleRig"]) == 1
    # saved to shelves.json
    store.reload_user()
    assert any(b["label"] == "SampleRig" for b in _custom())
    _reset()


def test_shelf_menu_has_the_submenu():
    hdr = import_module(kit.MODULE + ".ui.shelf_header")
    seen = []

    class L:
        def __getattr__(self, name):
            def f(*a, **k):
                seen.append((name, a, k))
                return self
            return f
    hdr.ALLSET_MT_shelf_settings.draw(type("M", (), {"layout": L()})(), bpy.context)
    assert ("menu", ("ALLSET_MT_shelf_addon_tabs",), {"icon": 'PLUGIN'}) in seen, seen


def test_preference_adds_new_tabs_once():
    setup()
    _reset()
    p = _prefs()
    try:
        assert p.shelf_addon_tabs is False
        assert tabs.auto_add() == []                      # off: nothing
        p.shelf_addon_tabs = True                         # turning it on adds them
        assert [b["label"] for b in _custom()].count("SampleRig") == 1, _custom()
        assert tabs.auto_add() == []                      # nothing new
        # the user deletes the button: it is not added again
        _custom()[:] = [b for b in _custom() if b["label"] != "SampleRig"]
        store.save_user()
        assert tabs.auto_add() == []
        assert not any(b["label"] == "SampleRig" for b in _custom())
    finally:
        p.shelf_addon_tabs = False
        _reset()


def test_button_shows_and_hides_the_tab():
    setup()
    status = import_module(kit.MODULE + ".ui.status_line_buttons")
    win = bpy.context.window_manager.windows[0]
    area, _r = status.main_view3d(win.screen)
    assert area is not None
    space = area.spaces.active
    space.show_region_ui = False
    with bpy.context.temp_override(window=win):
        assert bpy.ops.allset.sidebar_tab(category="SampleRig") == {'FINISHED'}
    assert space.show_region_ui is True
    region = next(r for r in area.regions if r.type == 'UI')
    try:
        region.active_panel_category = "SampleRig"     # what the timer does once the sidebar has drawn its tabs
    except (TypeError, AttributeError, RuntimeError):
        raise kit.Skip("background: the sidebar draws no tabs") from None
    with bpy.context.temp_override(window=win):
        bpy.ops.allset.sidebar_tab(category="SampleRig")
    assert space.show_region_ui is False


def test_preferences_window_row():
    rows = [r for _key, _section, r in prefs_data.rows("pref")]
    assert ("pref", "shelf_addon_tabs", "Shelf: add-on sidebar tabs on the Custom shelf") in rows, rows


def test_cleanup():
    for cls in (SAMPLE_PT_rig, SAMPLE_PT_in_tool):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
    assert "SampleRig" not in tabs.addon_tabs()
