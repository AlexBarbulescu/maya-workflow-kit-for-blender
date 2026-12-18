"""Outliner menus in Maya 2026's order: Show > Objects shows only the checked types (several = all of them; Clear
Below / Show All = every type), Show Selected Type(s), the set rows leave while a type filter is on, Display (DAG
Objects Only, Shapes, Sort Order) and the right-click menu. Rows: tests/test_outliner_tree.py."""

from importlib import import_module
from types import SimpleNamespace

import bpy

import kit

maya_outliner = import_module(kit.MODULE + ".ui.maya_outliner")
outliner_tree = import_module(kit.MODULE + ".ui.outliner_tree")
rows_mod = import_module(kit.MODULE + ".ui.outliner_tree_rows")
tree_edit = import_module(kit.MODULE + ".ui.outliner_tree_edit")


class Recorder:
    """A stand-in UILayout: (kind, text) of every item, separators included."""

    def __init__(self, log=None):
        self.log = [] if log is None else log

    def __getattr__(self, name):
        if name in ("row", "column", "split", "box"):
            return lambda *a, **k: Recorder(self.log)
        if name == "separator":
            return lambda *a, **k: self.log.append(("sep", "-", ""))
        if name in ("menu", "operator", "prop", "label"):
            def add(*args, **kw):
                text = kw.get("text", args[0] if args and name != "prop" else "")
                if name == "menu" and "text" not in kw:
                    text = getattr(bpy.types, args[0]).bl_label
                self.log.append((name, text, kw.get("icon", "")))
                return SimpleNamespace()
            return add
        return lambda *a, **k: None

    def texts(self):
        return [t for _k, t, _i in self.log]


def _outliner():
    area = next(a for a in bpy.data.screens["Layout"].areas if a.type == 'OUTLINER')
    return area, area.spaces.active


def _draw(menu_cls, area, sp):
    rec = Recorder()
    with bpy.context.temp_override(area=area, space_data=sp):
        menu_cls.draw(SimpleNamespace(layout=rec), bpy.context)
    return rec


def _shown(sp):
    return maya_outliner.shown_types(sp)


def test_show_objects_shows_only_checked_types():
    area, sp = _outliner()
    maya_outliner.set_shown_types(sp, set())
    try:
        with bpy.context.temp_override(area=area, space_data=sp):
            assert not maya_outliner.filtering(sp)
            bpy.ops.allset.outliner_show_type(item="Joints")
            assert _shown(sp) == {'ARMATURE'}, _shown(sp)
            assert maya_outliner.show_checked(sp, "Joints")
            assert not maya_outliner.show_checked(sp, "Cameras")
            bpy.ops.allset.outliner_show_type(item="Geometry")          # a second check adds its types
            assert _shown(sp) == {'ARMATURE', 'MESH', 'OTHERS'}, _shown(sp)
            bpy.ops.allset.outliner_show_type(item="Joints")            # unchecking takes them out
            assert _shown(sp) == {'MESH', 'OTHERS'}, _shown(sp)
            bpy.ops.allset.outliner_show_type(item="Geometry")          # nothing checked = every type
            assert not maya_outliner.filtering(sp)
            bpy.ops.allset.outliner_show_type(item="Lights")
            bpy.ops.allset.outliner_tree_show_all()                     # Show All / Clear Below
            assert not maya_outliner.filtering(sp)
    finally:
        maya_outliner.set_shown_types(sp, set())


def test_show_selected_types():
    area, sp = _outliner()
    scene = bpy.context.scene
    me = bpy.data.meshes.new("oshow_me")
    cube = bpy.data.objects.new("oshow_cube", me)
    loc = bpy.data.objects.new("oshow_loc", None)
    for ob in (cube, loc):
        scene.collection.objects.link(ob)
    try:
        for ob in bpy.context.view_layer.objects:
            ob.select_set(False)
        cube.select_set(True)
        loc.select_set(True)
        with bpy.context.temp_override(area=area, space_data=sp):
            assert bpy.ops.allset.outliner_show_selected_types() == {'FINISHED'}
        assert _shown(sp) == {'MESH', 'EMPTY'}, _shown(sp)
        cube.select_set(False)
        loc.select_set(False)
        with bpy.context.temp_override(area=area, space_data=sp):
            assert bpy.ops.allset.outliner_show_selected_types() == {'CANCELLED'}
    finally:
        maya_outliner.set_shown_types(sp, set())
        bpy.data.objects.remove(cube)
        bpy.data.objects.remove(loc)
        bpy.data.meshes.remove(me)


def test_set_rows_leave_under_a_type_filter():
    scene = bpy.context.scene
    every = rows_mod.tail_rows(scene, rows_mod.default_options())
    assert [r.ob for r in every][:2] == list(rows_mod.DEFAULT_SETS), every
    assert rows_mod.tail_rows(scene, rows_mod.default_options(types=frozenset({'ARMATURE'}))) == []


def test_show_menu_order():
    area, sp = _outliner()
    rec = _draw(maya_outliner.ALLSET_MT_outliner_show, area, sp)
    assert rec.texts() == ["Objects", "Attributes", "-", "Invert Shown", "Show All", "-", "Show Selected Type(s)",
                           "Select Attributes...", "Create Entry...", "Delete Entry...", "-", "Show Auxiliary Nodes",
                           "Auxiliary Nodes..."], rec.texts()
    maya_outliner.set_shown_types(sp, {'ARMATURE'})
    try:
        rec = _draw(maya_outliner.ALLSET_MT_outliner_show_objects, area, sp)
    finally:
        maya_outliner.set_shown_types(sp, set())
    texts = rec.texts()
    assert texts[:4] == ["Clear Below", "-", "Asset", "Geometry"], texts
    assert texts[texts.index("Lights") - 1] == "Sets" and texts[-3:] == ["-", "Groups / Locators", "Grease Pencil"]
    icons = {t: i for _k, t, i in rec.log}
    assert icons["Joints"] == 'CHECKBOX_HLT' and icons["Geometry"] == 'CHECKBOX_DEHLT', icons
    greyed = [t for k, t, _i in rec.log if k == "operator" and t in ("Asset", "IkHandles", "Sets")]
    assert len(greyed) == 3


def test_display_menu_order():
    area, sp = _outliner()
    rec = _draw(maya_outliner.ALLSET_MT_outliner_display, area, sp)
    texts = rec.texts()
    assert texts[:3] == ["DAG Objects Only", "Shapes", "Assigned Materials"], texts
    i = texts.index("Sort Order")
    assert texts[i - 2:i + 4] == ["Advanced Asset Contents", "Channel Names", "Sort Order", "-", "Attribute Order",
                                  "-"], texts
    assert texts[-1] == "Blender Collections" and "Children (DAG Hierarchy)" in texts


def test_sort_order_radio():
    area, sp = _outliner()
    alpha = outliner_tree.sort_alpha(sp)
    try:
        with bpy.context.temp_override(area=area, space_data=sp):
            bpy.ops.allset.outliner_sort_order(alphabetical=True)
            assert outliner_tree.sort_alpha(sp)
            rec = _draw(maya_outliner.ALLSET_MT_outliner_sort_order, area, sp)
            assert [(t, i) for _k, t, i in rec.log] == [("Scene Hierarchy", 'RADIOBUT_OFF'),
                                                         ("Alphabetical Within Type", 'RADIOBUT_ON')], rec.log
            bpy.ops.allset.outliner_sort_order(alphabetical=False)
            assert not outliner_tree.sort_alpha(sp)
    finally:
        outliner_tree.set_sort_alpha(sp, alpha)


def test_right_click_menu_order():
    area, sp = _outliner()
    rec = _draw(tree_edit.ALLSET_MT_outliner_tree, area, sp)
    assert rec.texts() == ["Show DAG Objects Only", "Shapes", "-", "Reveal Selected", "Hide In Outliner", "-",
                           "Reference", "Scene Assembly", "Sets", "Asset", "-", "Display", "Show", "-",
                           "Render Setup"], rec.texts()
    rec = _draw(tree_edit.ALLSET_MT_outliner_tree_sets, area, sp)
    assert rec.texts() == ["Create Set", "Create Partition", "Create Quick Select Set...", "-",
                           "Add Selection to Set", "Remove Selection from Set"], rec.texts()
    rec = _draw(tree_edit.ALLSET_MT_outliner_tree_display, area, sp)
    assert rec.texts()[0] == "Assigned Materials", rec.texts()
