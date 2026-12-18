"""#634: the UV Editor manipulator drag (operators/uv_manip_drag.py) takes X / V / J whenever they are pressed or
released during the drag. Here: the keys it reads as UV snap holds (X / V / J, or the Hotkey Editor's key), which
snapping it does itself, the grid step of Blender's UV grid snapping, the UV aspect of an image, and the middle drag
of the UV Move / Rotate / Scale tools being this drag. The real drags: tests/gui/gui_issue634_uv_mid_drag_snap.py."""

from importlib import import_module
from types import SimpleNamespace

import bpy

import kit
from rt60_dump import populate

d = import_module(kit.MODULE + ".operators.uv_manip_drag")
mm = import_module(kit.MODULE + ".operators.manip_move")


def _ev(key, **mods):
    return SimpleNamespace(type=key, **{m: bool(mods.get(m)) for m in mm.MODIFIERS})


def _setup():
    populate()
    keymap = import_module(kit.MODULE + ".keymap")
    keymap.deactivate()
    keymap.activate()
    bpy.context.window_manager.keyconfigs.update()


def test_default_keys():
    _setup()
    items = d.hold_items(bpy.context)
    assert mm.hold_for(items, _ev('X')) == "uv_grid"
    assert mm.hold_for(items, _ev('V')) == "uv_point"
    assert mm.hold_for(items, _ev('J')) == "uv_step"
    assert mm.hold_for(items, _ev('C')) is None, "C snaps to curves only in the 3D View"
    assert mm.hold_for(items, _ev('V', ctrl=True)) is None
    assert mm.hold_for(items, _ev('V', ctrl=True), release=True) == "uv_point"


def test_fallback_without_keymap():
    items = d.hold_items(SimpleNamespace(window_manager=SimpleNamespace(keyconfigs=SimpleNamespace(user=None))))
    assert mm.hold_for(items, _ev('X')) == "uv_grid"
    assert mm.hold_for(items, _ev('J')) == "uv_step"


def test_rebound_key():
    _setup()
    km = bpy.context.window_manager.keyconfigs.user.keymaps["UV Editor"]
    moved = [it for it in km.keymap_items if it.idname == "allset.hold"
             and getattr(it.properties, "name", "") == "uv_grid"]
    assert moved, "no X snap hold in the UV Editor keymap"
    old = [(it.type, it.ctrl) for it in moved]
    try:
        for it in moved:
            it.type, it.ctrl = 'F7', 1
        items = d.hold_items(bpy.context)
        assert mm.hold_for(items, _ev('F7', ctrl=True)) == "uv_grid"
        assert mm.hold_for(items, _ev('X')) is None
    finally:
        for it, (t, c) in zip(moved, old):
            it.type, it.ctrl = t, c


def _ts(**kw):
    base = dict(use_snap_translate=True, use_snap_rotate=True, use_snap_scale=True, use_snap_uv=False,
                snap_uv_element={'INCREMENT'}, snap_target='CLOSEST')
    base.update(kw)
    return SimpleNamespace(**base)


def test_snap_kinds():
    ts = _ts(use_snap_uv=True, snap_uv_element={'GRID', 'VERTEX'})
    assert d.snap_kinds(ts, 'TRANSLATE') == {"grid", "point"}
    assert d.snap_kinds(ts, 'TRANSLATE', ctrl=True) == set(), "Ctrl inverts the snapping"
    assert d.snap_kinds(_ts(snap_uv_element={'INCREMENT'}), 'ROTATE', ctrl=True) == {"step"}
    assert d.snap_kinds(_ts(use_snap_uv=True, use_snap_scale=False), 'RESIZE') == set()
    # the drag snaps a move to the grid / points / steps itself, a rotation or a scale in steps only
    assert d.kit_snaps(ts, 'TRANSLATE', {"grid", "point"})
    assert d.kit_snaps(_ts(snap_target='ACTIVE'), 'TRANSLATE', {"grid"}), "X: the manipulator on the grid (#740)"
    assert not d.kit_snaps(_ts(snap_target='ACTIVE'), 'TRANSLATE', {"point"})
    assert d.kit_snaps(ts, 'ROTATE', {"step"}) and not d.kit_snaps(ts, 'ROTATE', {"grid"})
    assert d.kit_snaps(ts, 'RESIZE', set()) and not d.kit_snaps(ts, 'RESIZE', {"point"})


def test_grid_steps():
    # Blender's dynamic UV grid: eighths of eighths; snapping takes the finest level whose lines are clearly drawn
    steps = [8.0 ** (i - 8) for i in range(8)]
    assert d.level_step(steps, 1.0 / 1000 * 256 / 64) == 1.0 / 64, "1000 pixels across the 0-1 UV square"
    assert d.level_step(steps, 1.0 / 400 * 256 / 64) == 1.0 / 8
    assert d.level_step(steps, 1.0 / 100 * 256 / 64) == 1.0 / 8
    assert d.level_step(steps, 1.0) == steps[0], "the fallback"
    ed = SimpleNamespace(grid_shape_source='FIXED', custom_grid_subdivisions=(10, 4))
    sx, sy = d.grid_levels(SimpleNamespace(uv_editor=ed, image=None))
    assert sx[0] == 0.1 and sy[0] == 0.25
    ed = SimpleNamespace(grid_shape_source='PIXEL', custom_grid_subdivisions=(1, 1))
    sx, sy = d.grid_levels(SimpleNamespace(uv_editor=ed, image=None))
    assert sx[0] == 1.0 / 256, "no image: Blender's 256-pixel stand-in"


def test_uv_aspect():
    assert d.uv_aspect(SimpleNamespace(image=None)) == (1.0, 1.0)
    img = bpy.data.images.new("aspect634", 512, 256)
    try:
        assert d.uv_aspect(SimpleNamespace(image=img)) == (2.0, 1.0)
    finally:
        bpy.data.images.remove(img)


def test_middle_drag_is_the_kit_drag():
    kc = kit.maya_kc()
    for tool, kind in (("Move", 'TRANSLATE'), ("Rotate", 'ROTATE'), ("Scale", 'RESIZE')):
        km = kc.keymaps["Image Editor Tool: Uv, " + tool]
        mmb = [it for it in km.keymap_items if it.type == 'MIDDLEMOUSE' and it.value == 'PRESS' and not it.shift]
        assert [it.idname for it in mmb] == ["allset.uv_manip_drag"], (tool, [it.idname for it in mmb])
        assert mmb[0].properties.kind == kind and mmb[0].properties.button == 'MIDDLEMOUSE'


def test_shift_middle_drag_picks_u_or_v():
    kc = kit.maya_kc()
    for tool, kind in (("Move", 'TRANSLATE'), ("Scale", 'RESIZE')):
        km = kc.keymaps["Image Editor Tool: Uv, " + tool]
        mmb = [it for it in km.keymap_items if it.type == 'MIDDLEMOUSE' and it.value == 'PRESS' and it.shift
               and not it.ctrl]
        assert [it.idname for it in mmb] == ["allset.uv_manip_drag"], (tool, [it.idname for it in mmb])
        assert mmb[0].properties.kind == kind and mmb[0].properties.handle == 'AUTO'
