"""#627: a menu opened as a popup at the pointer (every Maya menu of the Space hotbox) runs its items without an
event. Where the OS key state is unknown (macOS, Linux), Ctrl / Shift then come from Blender's latest event state
(``option_click.latest_modifiers``): Ctrl+Shift+click adds the item to the shelf, Shift / Ctrl+click opens its option
box, and Ctrl / Shift+click on a character set in Select Character Set Node adds it to the picked nodes."""

from importlib import import_module

import bpy

import kit

keystate = import_module(kit.MODULE + ".operators.keystate")
ops = import_module(kit.MODULE + ".ui.menu_item_ops")
box = import_module(kit.MODULE + ".ui.menu_option_box")
oc = import_module(kit.MODULE + ".ui.option_click")
shelf = import_module(kit.MODULE + ".ui.shelf")
cs = import_module(kit.MODULE + ".operators.character_sets")


class _Patched:
    """OS key state unknown; Blender's latest event carries ``mods``."""

    def __init__(self, **mods):
        self.mods = mods

    def __enter__(self):
        self.old = keystate.is_down, getattr(oc, "latest_modifiers", None)
        keystate.is_down = lambda _k: None
        oc.latest_modifiers = lambda: dict(self.mods)
        ops.CLICK.update(ctrl=False, shift=False)      # no invoke ran: the item was started with EXEC
        return self

    def __exit__(self, *_exc):
        keystate.is_down = self.old[0]
        if self.old[1] is None:
            del oc.latest_modifiers
        else:
            oc.latest_modifiers = self.old[1]


def test_popup_item_reads_the_latest_event():
    with _Patched(ctrl=True, shift=True):
        assert ops.ctrl_shift_held()
        assert box.modifier_held()
    with _Patched(shift=True):
        assert not ops.ctrl_shift_held()
        assert box.modifier_held()                     # Shift alone: the option box
    with _Patched(ctrl=True):
        assert box.modifier_held()
    with _Patched():
        assert not ops.ctrl_shift_held()
        assert not box.modifier_held()


def test_known_key_state_still_wins():
    old = keystate.is_down, getattr(oc, "latest_modifiers", None)
    keystate.is_down = lambda _k: False
    oc.latest_modifiers = lambda: {"ctrl": True, "shift": True}
    try:
        assert not ops.ctrl_shift_held()
        assert not box.modifier_held()
    finally:
        keystate.is_down = old[0]
        if old[1] is None:
            del oc.latest_modifiers
        else:
            oc.latest_modifiers = old[1]


def test_ctrl_shift_click_in_a_popup_adds_to_the_shelf():
    added = []
    real_add = shelf.add_menu_item

    def add(context, path, shelf_id=None):
        added.append(path)
        return "Animation", "Animation", {"label": "Grid"}
    shelf.add_menu_item = add
    grid = bpy.context.scene.allset_grid if hasattr(bpy.context.scene, "allset_grid") else None
    try:
        with _Patched(ctrl=True, shift=True):
            assert bpy.ops.allset.menu_item('EXEC_DEFAULT', item="Display/Grid", clicked=True) == {'FINISHED'}
    finally:
        shelf.add_menu_item = real_add
    assert added == ["Display/Grid"], added
    if grid is not None:
        assert bpy.context.scene.allset_grid == grid       # the item itself did not run


def test_latest_modifiers_without_a_window():
    # headless: no window, no event state -> nothing held (never an error)
    assert oc.latest_modifiers() == {}


def _characters():
    sc = bpy.context.scene
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    while sc.keying_sets:
        cs.remove_character(sc, sc.keying_sets[0])
    bpy.context.window_manager.allset_character_nodes = ""
    for name in ("pCube1", "pCube2"):
        ob = bpy.data.objects.new(name, bpy.data.meshes.new(name + "Shape"))
        sc.collection.objects.link(ob)
    for name in ("pCube1", "pCube2"):
        for ob in sc.objects:
            ob.select_set(ob.name == name)
        bpy.context.view_layer.objects.active = sc.objects[name]
        bpy.ops.allset.character_create('EXEC_DEFAULT', True)
    return [ks.bl_label for ks in sc.keying_sets]


def test_character_set_node_ctrl_click_adds():
    names = _characters()
    assert len(names) == 2, names
    bpy.ops.allset.character_select('EXEC_DEFAULT', True, name=names[0], node=True)
    with _Patched(ctrl=True):
        bpy.ops.allset.character_select('EXEC_DEFAULT', True, name=names[1], node=True)
    assert [ks.bl_label for ks in cs.picked(bpy.context)] == names
    with _Patched():
        bpy.ops.allset.character_select('EXEC_DEFAULT', True, name=names[0], node=True)
    assert [ks.bl_label for ks in cs.picked(bpy.context)] == names[:1]
