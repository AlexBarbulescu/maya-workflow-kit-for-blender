"""Attribute Editor menus in Maya's layout: List > Pin Tab (the opposite of following the selection; Load Selected
Attributes and the node-type submenus are greyed until it is on), the List submenus, the Show menu rows and the
Presets button's "Save <node type> Preset..." row.
"""

import types
from importlib import import_module

import bpy

import kit

ae = import_module(kit.MODULE + ".ui.attribute_editor")


def _cube():
    if bpy.context.active_object is not None and bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    assert bpy.ops.allset.create(kind='CUBE') == {'FINISHED'}
    return bpy.context.active_object


def _rows(menu_cls):
    """[(text, enabled)] of a menu's rows; '-' for a divider."""
    log = []

    class Rec:
        def __init__(self, enabled=True):
            self.__dict__["enabled"] = enabled

        def __setattr__(self, name, value):
            self.__dict__[name] = value

        def __getattr__(self, name):
            def call(*a, **kw):
                on = self.__dict__["enabled"]
                if name == "separator":
                    log.append(("-", on))
                    return Rec(on)
                if name in ("row", "column"):
                    return Rec(on)
                text = kw.get("text")
                if text is None and name == "operator":
                    mod, op = a[0].split(".")
                    text = getattr(getattr(bpy.ops, mod), op).get_rna_type().name
                if text is None and name == "prop":
                    text = a[0].bl_rna.properties[a[1]].name
                if text is None and name == "menu":
                    text = getattr(bpy.types, a[0]).bl_label
                if name == "operator" and a[0] == "allset.menu_unavailable":
                    on = False                     # greyed: shows the notice only
                log.append((text, on))
                return types.SimpleNamespace()
            return call

    menu_cls.draw(types.SimpleNamespace(layout=Rec()), bpy.context)
    return log


def _texts(rows):
    return [t for t, _on in rows]


def test_pin_tab_is_the_opposite_of_following_the_selection():
    _cube()
    wm = bpy.context.window_manager
    wm.allset_ae_auto_load = True
    assert wm.allset_ae_pin is False
    wm.allset_ae_pin = True
    assert wm.allset_ae_auto_load is False
    wm.allset_ae_pin = False
    assert wm.allset_ae_auto_load is True


def test_list_rows_and_greying():
    _cube()
    wm = bpy.context.window_manager
    wm.allset_ae_auto_load = True
    rows = _rows(ae.ALLSET_MT_ae_list)
    assert _texts(rows) == ["Pin Tab", "Load Selected Attributes", "Selected Items", "-", "Dynamics", "Kinematics",
                            "Deformers", "Lights", "Shading"], rows
    state = dict(rows)
    assert state["Pin Tab"] and not state["Load Selected Attributes"] and not state["Dynamics"]
    wm.allset_ae_pin = True
    state = dict(_rows(ae.ALLSET_MT_ae_list))
    assert state["Load Selected Attributes"] and state["Deformers"]
    wm.allset_ae_pin = False
    names = {m.bl_label: m for m in ae.LIST_TYPE_MENUS}
    assert _texts(_rows(names["Kinematics"])) == ["Joints", "Handles", "IK Systems", "IK Solvers"]
    assert _texts(_rows(names["Shading"])) == ["Shading Groups", "-", "All Textures", "2D Textures", "3D Textures",
                                               "Environment Textures"]
    assert len(_rows(names["Dynamics"])) == 20
    for m in ae.LIST_TYPE_MENUS:
        assert m.is_registered


def test_show_rows():
    _cube()
    got = _texts(_rows(ae.ALLSET_MT_ae_show))
    assert got == ["By Node Type", "-", "Add New Filter Type...", "Add Filter Types for Selected",
                   "Add Filter Types for Related", "-", "Remove Filter Type", "-", "Save Show Preset",
                   "Load Show Preset", "-", "Set Current View", "Set Global View", "Show default if no global view",
                   "Show View Labels", "Show Notes", "-", "Show Color Managed Pots"], got


def test_presets_name_the_node_type_of_the_tab():
    ob = _cube()
    ae.set_tab(bpy.context, "S")
    assert _texts(_rows(ae.ALLSET_MT_ae_presets)) == ["Save mesh Preset...", "Edit Presets..."]
    ae.set_tab(bpy.context, "T")
    assert _texts(_rows(ae.ALLSET_MT_ae_presets))[0] == "Save transform Preset..."
    assert ob is not None
