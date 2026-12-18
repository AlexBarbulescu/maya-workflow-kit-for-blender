"""A right-click on a Reference Editor row: Maya's File / Reference / Proxy / View submenus (the menu bar's menus,
without Help) on top of Blender's button menu, and the row becomes the selected reference. Other buttons get nothing.
GUI: tests/gui/gui_step209_reference_editor.py."""

from importlib import import_module
from types import SimpleNamespace

import bpy

import kit

re_ = import_module(kit.MODULE + ".ui.reference_editor")
menu_sets = import_module(kit.MODULE + ".ui.menu_sets")


class Recorder:
    def __init__(self):
        self.log = []

    def menu(self, idname, text=""):
        self.log.append(("menu", idname, text))

    def separator(self, *a, **k):
        self.log.append(("sep", "", "-"))

    def __getattr__(self, name):
        return lambda *a, **k: self.log.append((name, "", ""))


def _context(identifier, reference=""):
    op = SimpleNamespace(bl_rna=SimpleNamespace(identifier=identifier), reference=reference)
    return SimpleNamespace(button_operator=op, window_manager=bpy.context.window_manager)


def test_row_menu_lists_maya_submenus():
    rec = Recorder()
    wm = bpy.context.window_manager
    wm.allset_ref_current = "prop1"
    re_.draw_button_menu(SimpleNamespace(layout=rec), _context("ALLSET_OT_reference_pick", "prop1"))
    assert [t for _k, _i, t in rec.log] == ["File", "-", "Reference", "-", "Proxy", "-", "View", "-"], rec.log
    ids = [i for k, i, _t in rec.log if k == "menu"]
    assert ids == [menu_sets.editor_menu_idname("Reference Editor", i) for i in range(4)], ids
    assert all(hasattr(bpy.types, i) for i in ids)


def test_row_becomes_the_selected_reference():
    wm = bpy.context.window_manager
    wm.allset_ref_current = "prop"
    assert re_.menu_row(_context("ALLSET_OT_reference_pick", "prop1")) == "prop1"
    re_._pick("prop1")          # what the menu's timer runs
    assert wm.allset_ref_current == "prop1"
    wm.allset_ref_current = ""


def test_other_buttons_get_nothing():
    rec = Recorder()
    re_.draw_button_menu(SimpleNamespace(layout=rec), _context("ALLSET_OT_reference_cmd"))
    assert rec.log == []
    rec = Recorder()
    re_.draw_button_menu(SimpleNamespace(layout=rec), SimpleNamespace(window_manager=bpy.context.window_manager))
    assert rec.log == []
