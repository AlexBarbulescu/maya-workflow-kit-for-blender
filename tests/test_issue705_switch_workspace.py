"""#705: the switch to Maya opens the Maya workspace shown when Maya mode was left (Maya Classic the first time), and
the switch's clean-up never removes a Status Line / Shelf mask a screen still shows (the rows would turn into plain
Image Editors). The GUI round trips: tests/gui/gui_issue705_uv_window_switch.py."""

from importlib import import_module

import bpy

import kit

switch_layout = import_module(kit.MODULE + ".switch_layout")
preferences = import_module(kit.MODULE + ".preferences")
workspaces = import_module(kit.MODULE + ".ui.workspaces")


def test_remembered_workspace():
    prefs = preferences.get()
    prefs.maya_workspace = ""
    assert switch_layout.remembered_workspace() == switch_layout.TEMPLATE_WORKSPACE, "Maya Classic the first time"
    prefs.maya_workspace = "UV Editing"
    assert switch_layout.remembered_workspace() == "UV Editing"
    prefs.maya_workspace = "Not A Workspace"
    assert switch_layout.remembered_workspace() == switch_layout.TEMPLATE_WORKSPACE
    assert set(workspaces.IN_TEMPLATE) >= {"General", "UV Editing"}
    prefs.maya_workspace = ""


def test_remember_needs_a_maya_workspace():
    prefs = preferences.get()
    prefs.maya_workspace = "UV Editing"
    window = bpy.context.window_manager.windows[0] if bpy.context.window_manager.windows else None
    switch_layout.remember_workspace(window)     # a Blender workspace (or no window): nothing changes
    assert prefs.maya_workspace == "UV Editing"
    prefs.maya_workspace = ""


def _image_space():
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'IMAGE_EDITOR':
                return area.spaces.active
    raise kit.Skip("no Image Editor in the factory screens")


def test_clean_up_keeps_masks_in_use():
    space = _image_space()
    used = bpy.data.masks.new(".AllsetStrip")
    spare = bpy.data.masks.new(".AllsetShelf")
    space.mask = used
    try:
        switch_layout._delete_workspace(None, "no such workspace", [used.name, spare.name])
        assert ".AllsetStrip" in bpy.data.masks, "a mask an Image Editor still shows stays"
        assert ".AllsetShelf" not in bpy.data.masks, "a mask nothing shows goes (the file is as before)"
    finally:
        space.mask = None
        for name in (".AllsetStrip", ".AllsetShelf"):
            if name in bpy.data.masks:
                bpy.data.masks.remove(bpy.data.masks[name])
