"""#599: a shelf button made from a Windows menu item that opens an editor (Graph Editor, Hypershade, UV Editor,
Dope Sheet, Node Editor) runs from the shelf when that editor is not open yet, like the menu item. Items of an
editor's own menu bar still run in that editor."""

from importlib import import_module

import bpy

import kit

shelf = import_module(kit.MODULE + ".ui.shelf")
shelf_run = import_module(kit.MODULE + ".ui.shelf_run")
menu_map = import_module(kit.MODULE + ".ui.menu_map")

OPENERS = (
    "Windows/Animation Editors/Graph Editor",
    "Windows/Rendering Editors/Hypershade",
    "Windows/Modeling Editors/UV Editor",
    "Windows/Animation Editors/Dope Sheet",
    "Windows/Node Editor",
    "UV/UV Editor",
)


def test_openers_are_menu_items():
    for path in OPENERS:
        assert path in menu_map.MAP, path


def test_openers_need_no_open_editor():
    for path in OPENERS:
        space, mode, ob = shelf_run._infer_shelf_requirements("maya_menu", path, menu_path=path)
        assert space == "VIEW_3D" and mode == "ANY" and ob == "ANY", (path, space)


def test_editor_menu_bar_items_keep_their_editor():
    want = {"Graph Editor/Keys/Bake Channel": "GRAPH_EDITOR", "Hypershade/Create/Image Plane": "NODE_EDITOR",
            "UV Editor/Image/Display Image": "IMAGE_EDITOR", "Dope Sheet/Edit/Cut": "DOPESHEET_EDITOR"}
    for path, space in want.items():
        assert shelf_run._infer_shelf_requirements("maya_menu", path, menu_path=path)[0] == space, path


def test_shelf_button_runs_the_opener_without_that_editor():
    win = bpy.context.window_manager.windows[0]
    assert not any(a.type in ('GRAPH_EDITOR', 'NODE_EDITOR') for a in win.screen.areas)
    custom = shelf.user_shelf("Custom")
    saved = list(custom["buttons"])
    ran = []
    orig = shelf_run.ALLSET_OT_shelf_button._run_menu
    shelf_run.ALLSET_OT_shelf_button._run_menu = lambda self, context, b: ran.append(b["menu"]) or {'FINISHED'}
    try:
        for path in OPENERS[:2]:
            custom["buttons"][:] = [{"label": path.rsplit("/", 1)[-1], "icon": 'SCRIPT', "script": "", "menu": path}]
            with bpy.context.temp_override(window=win, screen=win.screen):
                assert bpy.ops.allset.shelf_button(shelf="USER:Custom", index=0) == {'FINISHED'}, path
        assert ran == list(OPENERS[:2]), ran
    finally:
        shelf_run.ALLSET_OT_shelf_button._run_menu = orig
        custom["buttons"][:] = saved
