"""Channel Box menus in Maya's layout: Channels > Copy / Paste Selected Attribute Values (paste sets the copied
attributes on every selected object, whatever channels are selected then), Edit > Settings / Channel Names and the Show
menu rows.
"""

import types
from importlib import import_module

import bpy

import kit

cb = import_module(kit.MODULE + ".ui.channel_box")
preferences = import_module(kit.MODULE + ".preferences")


def _clear():
    if bpy.context.active_object is not None and bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    us = bpy.context.scene.unit_settings
    us.system, us.length_unit, us.scale_length = 'METRIC', 'METERS', 1.0
    cb.set_selected_channels([])


def _cubes(n):
    _clear()
    out = []
    for _ in range(n):
        bpy.ops.mesh.primitive_cube_add()
        out.append(bpy.context.active_object)
    return out


def _select(obs, lead):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = lead


def _rows(menu_cls):
    log = []

    class Rec:
        def __getattr__(self, name):
            def call(*a, **kw):
                if name == "separator":
                    log.append("-")
                elif name in ("operator", "label", "menu", "prop", "prop_enum"):
                    text = kw.get("text")
                    if text is None and name == "operator":
                        mod, op = a[0].split(".")
                        text = getattr(getattr(bpy.ops, mod), op).get_rna_type().name
                    if text is None and name == "prop_enum":
                        text = a[0].bl_rna.properties[a[1]].enum_items[a[2]].name
                    if text is None and name == "prop":
                        text = a[0].bl_rna.properties[a[1]].name
                    if text is None and name == "menu":
                        text = getattr(bpy.types, a[0]).bl_label
                    log.append(text)
                return types.SimpleNamespace() if name in ("operator", "prop", "prop_enum") else Rec()
            return call

    menu_cls.draw(types.SimpleNamespace(layout=Rec()), bpy.context)
    return log


def test_copy_paste_attribute_values_go_by_name_to_every_selected_object():
    a, b, c = _cubes(3)
    a.location = (1, 2, 3)
    a.rotation_euler = (0.1, 0.2, 0.3)
    _select([a], a)
    cb.set_selected_channels(["tx", "ry"])
    assert bpy.ops.allset.cb_copy_attr_values() == {'FINISHED'}
    _select([b, c], b)
    cb.set_selected_channels(["tz"])           # the channels selected now don't matter
    assert bpy.ops.allset.cb_paste_attr_values() == {'FINISHED'}
    for o in (b, c):
        assert abs(o.location.x - 1) < 1e-6 and abs(o.rotation_euler.y - 0.2) < 1e-6, (o.name, o.location[:],
                                                                                       o.rotation_euler[:])
        assert abs(o.location.y) < 1e-6 and abs(o.location.z) < 1e-6, "only the copied channels change"


def test_copy_needs_selected_channels():
    (a,) = _cubes(1)
    _select([a], a)
    cb.set_selected_channels([])
    assert not bpy.ops.allset.cb_copy_attr_values.poll()


def test_channels_rows():
    _cubes(1)
    rows = _rows(cb.ALLSET_MT_cb_channels)
    i = rows.index("Delete Selected")
    assert rows[i:i + 7] == ["Delete Selected", "-", "Copy Selected Attribute Values",
                             "Paste Selected Attribute Values", "-", "Duplicate Values", "Freeze"], rows
    assert "Show All Channels" not in rows


def test_edit_rows():
    _cubes(1)
    rows = _rows(cb.ALLSET_MT_cb_edit)
    i = rows.index("Delete Attributes")
    assert rows[i + 1:i + 5] == ["Publish to Asset", "Unpublish from Asset", "Lock Unpublished Attributes",
                                 "Unlock Unpublished Attributes"], rows
    assert "Channel Control" in rows
    assert rows[-3:] == ["Settings", "-", "Channel Names"], rows


def test_settings_rows_and_reset():
    rows = _rows(cb.ALLSET_MT_cb_settings)
    assert rows[:13] == ["Slowest", "Slow", "Medium", "Fast", "-", "Hyperbolic", "-", "Show Namespace", "-",
                         "No Manipulators", "Invisible Manipulators", "Standard Manipulators", "-"], rows
    assert rows[13:15] == ["Change Precision...", "Reset to Default"], rows
    prefs = preferences.get(bpy.context)
    prefs.cb_speed, prefs.cb_hyperbolic, prefs.cb_manipulators = 'FAST', True, 'NONE'
    assert bpy.ops.allset.cb_settings_reset() == {'FINISHED'}
    assert (prefs.cb_speed, prefs.cb_hyperbolic, prefs.cb_manipulators) == ('MEDIUM', False, 'STANDARD')


def test_show_rows():
    rows = _rows(cb.ALLSET_MT_cb_show)
    assert rows == ["Assets", "Attributes", "-", "Invert Shown", "Show All", "-", "Show Selected Type(s)",
                    "Select Attributes...", "Create Entry...", "Delete Entry..."], rows
