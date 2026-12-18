"""#742: a Maya menu item runs its command with its saved options on a plain click; only its option box opens the
options window. Shift+RMB / Ctrl+RMB marking menus are opened with Shift / Ctrl held: the key held to open the menu
doesn't open an item's option box (Layout UV, Unfold, Optimize ... in the UV Editor's Shift+RMB menu), and an item
with an option box (menus, marking menus) doesn't open a dialog of its own on a plain click."""

import inspect
from importlib import import_module

import bmesh
import bpy

import kit

modal = import_module(kit.MODULE + ".marking.modal")
menus = import_module(kit.MODULE + ".marking.menus")
keystate = import_module(kit.MODULE + ".operators.keystate")
menu_map = import_module(kit.MODULE + ".ui.menu_map")
menu_tree = import_module(kit.MODULE + ".ui.menu_tree")
menu_sets = import_module(kit.MODULE + ".ui.menu_sets")
option_windows = import_module(kit.MODULE + ".operators.option_windows")

DIALOGS = ("invoke_props_dialog", "invoke_popup", "invoke_props_popup", "invoke_confirm")
# Simulation (Blender's own): the item opens Blender's Mantaflow resolution field
OWN_DIALOG = {"Fluids/Edit Fluid Resolution"}


def _op_class(idname):
    mod, name = idname.split(".")
    return getattr(bpy.types, f"{mod.upper()}_OT_{name}", None)


def _opens_dialog_on_plain_invoke(idname):
    """The operator's invoke opens a dialog without being asked for its option box."""
    cls = _op_class(idname)
    invoke = getattr(cls, "invoke", None) if cls is not None else None
    if invoke is None:
        return False
    try:
        src = inspect.getsource(invoke)
    except (OSError, TypeError):
        return False
    return any(d in src for d in DIALOGS) and "option_box" not in src


def _plain_click_target(path):
    """The operator a plain click of Maya menu item ``path`` invokes, or None (saved option values, a menu, a prop)."""
    window = option_windows.find_path(path)
    if window is not None and window.click_saved:
        return None
    s = menu_map.spec(path)
    if s is None or s[0] not in ("op", "v3d"):
        return None
    return s[1]


def _walk(sub, out):
    entries = list(sub.radial.values()) + [e for e in sub.items if e != menus.DIVIDER]
    for label, action in entries:
        if isinstance(action, menus.Sub):
            _walk(action, out)
        else:
            out.append((label, action, label in sub.options))


def _marking_entries():
    out = []
    for m in menus.FACTORY.values():
        _walk(m, out)
    return out


def _is_item(action):
    return isinstance(action, tuple) and len(action) == 2 and action[0] == "item"


def test_boxed_items_open_no_dialog_on_a_plain_click():
    bad = []
    for path in sorted(menu_tree.OPTION_BOXES - OWN_DIALOG):
        if path in menu_map.MAP:
            target = _plain_click_target(path)
            if target and _opens_dialog_on_plain_invoke(target):
                bad.append((path, target))
    for label, action, boxed in _marking_entries():
        if not boxed or _is_item(action):
            continue
        try:
            kind, target, _props = menu_map.normalize(action)
        except (TypeError, ValueError, IndexError, KeyError):
            continue
        if kind in ("op", "v3d") and _opens_dialog_on_plain_invoke(target):
            bad.append((label, target))
    assert not bad, bad


def _spy_option_box(calls):
    orig = menu_sets.ALLSET_OT_menu_option_box.execute

    def execute(self, context):
        calls.append(self.item)
        return {'FINISHED'}
    menu_sets.ALLSET_OT_menu_option_box.execute = execute
    return orig


def test_held_shift_or_ctrl_opens_no_option_box_from_a_marking_menu():
    paths = sorted({a[1] for _l, a, _b in _marking_entries()
                    if _is_item(a) and a[1] in menu_tree.OPTION_BOXES and a[1] in menu_map.MAP})
    for want in ("UV Editor/Modify/Layout", "UV Editor/Modify/Unfold", "UV Editor/Modify/Optimize"):
        assert want in paths, (want, paths)
    calls, ran = [], []
    orig_box, orig_down, orig_run = _spy_option_box(calls), keystate.is_down, modal.run_action
    modal.run_action = lambda context, action, option=False, path=None: ran.append(path) or {'FINISHED'}
    try:
        for key in ("LEFT_SHIFT", "LEFT_CTRL"):
            keystate.is_down = lambda t, key=key: t == key
            # a Shift / Ctrl+click in a Maya menu still opens the box
            bpy.ops.allset.menu_item(item=paths[0])
            assert calls == [paths[0]], (key, calls)
            del calls[:]
            for path in paths:
                try:
                    modal._run_action(bpy.context, ("item", path), False, None)
                except RuntimeError:
                    pass        # a Maya warning for this selection: still no option box
            assert calls == [], (key, calls)
    finally:
        keystate.is_down, modal.run_action = orig_down, orig_run
        menu_sets.ALLSET_OT_menu_option_box.execute = orig_box
    assert ran, "no item ran its command"


def _uv_cube():
    bpy.ops.mesh.primitive_cube_add()
    ob = bpy.context.active_object
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    return ob


def _uvs(ob):
    bm = bmesh.from_edit_mesh(ob.data)
    uv = bm.loops.layers.uv.verify()
    return [tuple(round(c, 5) for c in loop[uv].uv) for f in bm.faces for loop in f.loops]


def test_shift_held_layout_uv_runs_layout():
    ob = _uv_cube()
    before = _uvs(ob)
    calls = []
    orig_box, orig_down = _spy_option_box(calls), keystate.is_down
    keystate.is_down = lambda t: t == "LEFT_SHIFT"
    try:
        res = modal.run_action(bpy.context, menus._uve("Modify/Layout"))
        after = _uvs(ob)
    finally:
        keystate.is_down = orig_down
        menu_sets.ALLSET_OT_menu_option_box.execute = orig_box
        bpy.ops.object.mode_set(mode='OBJECT')
    assert calls == [], calls
    assert res == {'FINISHED'}, res
    assert after != before, "Layout did not run"
