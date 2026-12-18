"""Your own saved layouts (ui/user_layouts.py): kept in the extension's user folder, found by Panels > Saved Layouts
(four_view.saved_plan), put on a Tool Box quick layout button from its right-click menu, which lists Maya's saved
layouts, yours and Save Current Layout...; a broken or missing file reads as none."""

import json
import os
from importlib import import_module
from types import SimpleNamespace

import kit

ul = import_module(kit.MODULE + ".ui.user_layouts")
fv = import_module(kit.MODULE + ".ui.four_view")

ENTRY = {"config": "bottom3", "panes": [["persp", "VIEW_3D"], ["top", "DOPESHEET"], ["side", "OUTLINER"]],
         "split": [0.4, 0.25]}


def _clean():
    if os.path.isfile(ul.path()):
        os.remove(ul.path())


class _Layout:
    """Records what a menu draws."""

    def __init__(self):
        self.rows, self.operator_context = [], None

    def operator(self, idname, text="", **_kw):
        props = SimpleNamespace()
        self.rows.append((idname, text, props))
        return props

    def separator(self):
        self.rows.append(("-", "", None))

    def menu(self, idname, **_kw):
        self.rows.append((idname, "", None))


def test_save_plan_delete():
    _clean()
    assert ul.layouts() == {} and ul.button_layout(0) == "Single Perspective View"
    ul.save("Anim", ENTRY)
    assert ul.names() == ["Anim"]
    cfg, order, types, split = fv.saved_plan("Anim")
    assert cfg == "bottom3" and order[:3] == ["persp", "top", "side"] and types["top"] == "DOPESHEET"
    assert split == [0.4, 0.25]
    ul.set_button(1, "Anim")
    assert ul.button_layout(1) == "Anim" and ul.button_layout(0) == "Single Perspective View"
    ul.set_button(0, "Persp/Graph")             # Maya's own saved layouts go on buttons too
    assert ul.button_layout(0) == "Persp/Graph"
    assert ul.delete("Anim") and fv.saved_plan("Anim") is None
    assert ul.button_layout(1) == "Four View"   # back to its Maya layout
    _clean()


def test_bad_file():
    _clean()
    os.makedirs(os.path.dirname(ul.path()), exist_ok=True)
    with open(ul.path(), "w", encoding="utf-8") as fh:
        fh.write("{not json")
    assert ul.layouts() == {} and ul.button_layout(2) == "Front/Persp"
    with open(ul.path(), "w", encoding="utf-8") as fh:
        json.dump({"layouts": {"x": {"config": "quad", "panes": [["persp", "VIEW_3D"]]}}, "buttons": {"0": "x"}}, fh)
    assert ul.layouts() == {} and ul.button_layout(0) == "Single Perspective View"     # wrong pane count
    _clean()


def test_button_menu():
    _clean()
    ul.save("Anim", ENTRY)
    ul.set_button(2, "Anim")
    lay = _Layout()
    op = SimpleNamespace(bl_rna=SimpleNamespace(identifier="ALLSET_OT_quick_layout"), slot=2)
    ul.draw_button_menu(SimpleNamespace(layout=lay), SimpleNamespace(button_operator=op))
    sets = [(t, p.slot, p.name) for i, t, p in lay.rows if i == "allset.quick_layout_set"]
    assert ("Four View", 2, "Four View") in sets and ("Anim", 2, "Anim") in sets
    assert not any(t.startswith("Stereo") for t, _s, _n in sets)      # greyed in Maya's menu: not offered
    save = [p for i, _t, p in lay.rows if i == "allset.save_layout"]
    assert len(save) == 1 and save[0].slot == 2
    other = _Layout()      # any other button: Blender's menu only
    ul.draw_button_menu(SimpleNamespace(layout=other), SimpleNamespace(
        button_operator=SimpleNamespace(bl_rna=SimpleNamespace(identifier="ALLSET_OT_quick_layout"), slot=-1)))
    assert other.rows == []
    menu = _Layout()
    ul.draw_saved_menu_extra(menu)
    ids = [i for i, _t, _p in menu.rows]
    assert "allset.saved_layout" in ids and "allset.save_layout" in ids and "ALLSET_MT_delete_saved_layout" in ids
    _clean()
