"""#730: Maya's F8 (Select > Object/Component) with the mouse over the UV Editor too.

- The UV Editor's keymap (Edit Mode) and the Image Editor's keymap (every mode) carry F8 for the kit's
  Object/Component toggle, first in both, only over the UV Editor (other Image Editors pass the key on).
- A key the user gives Object/Component in the Hotkey Editor moves those items too, so the user's key works over
  the UV Editor like F8.
Background Blender leaves the default keyconfig empty, so it is filled from Blender's keymap data first."""

from importlib import import_module

import bpy

import kit
from rt60_dump import populate


def m(name):
    return import_module(f"{kit.MODULE}.{name}")


def _he():
    return m("ui.hotkey_editor")


def _kcs():
    return bpy.context.window_manager.keyconfigs


def _setup():
    populate()
    keymap = m("keymap")
    keymap.deactivate()
    keymap.activate()
    _kcs().update()
    _he().restore_all(bpy.context)


def _items(km_name, keyconfig="addon"):
    km = getattr(_kcs(), keyconfig).keymaps.get(km_name)
    return [k for k in (km.keymap_items if km is not None else ()) if k.idname == "allset.toggle_sel_mode"]


def test_f8_items_over_the_uv_editor():
    _setup()
    for name in ("UV Editor", "Image"):
        items = _items(name)
        assert [(k.type, k.value, k.ctrl, k.alt, k.shift) for k in items] == [("F8", "PRESS", 0, 0, 0)], \
            (name, [(k.type, k.value) for k in items])
        assert items[0].properties.editor_only, name
    assert "allset.toggle_sel_mode" in m("keymap.maya_patches").PASS_THROUGH_FIRST
    # in front of the editor's own keys (run order = the user keymap's order): the UV Editor's A (select all) and
    # the Image Editor's A (frame all) come after it
    for name, own in (("UV Editor", "uv.select_all"), ("Image", "image.view_all")):
        ids = [k.idname for k in _kcs().user.keymaps[name].keymap_items if k.active]
        assert own in ids and ids.index("allset.toggle_sel_mode") < ids.index(own), (name, ids[:12])


def test_a_new_key_moves_to_the_uv_editor():
    _setup()
    he, ctx = _he(), bpy.context
    row = next(r for r in he.rows() if r["command"] == "SelectToggleMode")
    assert [km.name for km, _k in he.row_items(ctx, row)] == ["Object Non-modal", "UV Editor", "Image"], \
        [km.name for km, _k in he.row_items(ctx, row)]
    ok, _taken = he.assign(ctx, row, {"type": "A", "ctrl": True, "alt": True, "shift": True})
    assert ok
    for name in ("Object Non-modal", "UV Editor", "Image"):
        live = [(k.type, k.ctrl, k.alt, k.shift) for k in _items(name, "user") if k.active]
        assert live == [("A", 1, 1, 1)], (name, live)
    assert he.restore(ctx, row)
    for name in ("Object Non-modal", "UV Editor", "Image"):
        live = [(k.type, k.ctrl) for k in _items(name, "user") if k.active]
        assert live == [("F8", 0)], (name, live)


def test_the_command_toggles_without_a_3d_view():
    # background Blender: no area at all, like a key over an editor that is not the 3D View (a background invoke
    # runs execute, so the pass-on outside the UV Editor is checked by the GUI test)
    bpy.ops.mesh.primitive_cube_add()
    assert bpy.context.mode == 'OBJECT'
    assert bpy.ops.allset.toggle_sel_mode(editor_only=True) == {'FINISHED'}
    assert bpy.context.mode == 'EDIT_MESH'
    assert bpy.ops.allset.toggle_sel_mode() == {'FINISHED'}
    assert bpy.context.mode == 'OBJECT'
