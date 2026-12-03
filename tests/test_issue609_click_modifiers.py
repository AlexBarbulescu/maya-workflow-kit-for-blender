"""#609: where the OS key state is unknown (macOS, Linux), Ctrl+Shift+click on a Maya menu item adds it to the shelf
and Shift / Ctrl+click opens its option box, from the modifiers of the click itself; where the OS knows the keys
(Windows) its key state still decides."""

import types
from importlib import import_module

import kit

keystate = import_module(kit.MODULE + ".operators.keystate")
ops = import_module(kit.MODULE + ".ui.menu_item_ops")
box = import_module(kit.MODULE + ".ui.menu_option_box")


def _with_keys(is_down, fn):
    old = keystate.is_down
    keystate.is_down = is_down
    try:
        return fn()
    finally:
        keystate.is_down = old


def test_unknown_key_state_uses_the_click():
    unknown = lambda _k: None      # noqa: E731
    ops.CLICK.update(ctrl=False, shift=False)
    assert not _with_keys(unknown, ops.ctrl_shift_held)
    assert not _with_keys(unknown, box.modifier_held)
    ops.CLICK.update(ctrl=True, shift=True)
    try:
        assert _with_keys(unknown, ops.ctrl_shift_held)
        assert _with_keys(unknown, box.modifier_held)
        ops.CLICK.update(ctrl=False)
        assert not _with_keys(unknown, ops.ctrl_shift_held)
        assert _with_keys(unknown, box.modifier_held)       # Shift alone: the option box
    finally:
        ops.CLICK.update(ctrl=False, shift=False)


def test_known_key_state_wins():
    held = {"LEFT_SHIFT", "LEFT_CTRL"}
    ops.CLICK.update(ctrl=False, shift=False)
    assert _with_keys(lambda k: k in held, ops.ctrl_shift_held)
    ops.CLICK.update(ctrl=True, shift=True)
    try:
        assert not _with_keys(lambda _k: False, ops.ctrl_shift_held)
        assert not _with_keys(lambda _k: False, box.modifier_held)
    finally:
        ops.CLICK.update(ctrl=False, shift=False)


def test_invoke_keeps_the_click_while_the_item_runs():
    seen = {}

    class Fake(ops.ClickModifiers):
        def execute(self, context):
            seen["held"] = _with_keys(lambda _k: None, ops.ctrl_shift_held)
            return {'FINISHED'}

    assert Fake().invoke(None, types.SimpleNamespace(ctrl=True, shift=True)) == {'FINISHED'}
    assert seen["held"] is True
    assert ops.CLICK == {"ctrl": False, "shift": False}        # cleared after the run
    for cls in (ops.ALLSET_OT_menu_item, ops.ALLSET_OT_menu_run, ops.ALLSET_OT_menu_tool):
        assert issubclass(cls, ops.ClickModifiers), cls
