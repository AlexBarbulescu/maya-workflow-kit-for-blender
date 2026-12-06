"""Light Editor window: one row per light with Enable, Isolate, Color, Intensity, Exposure and a greyed Samples
column; Isolate follows Maya's rule (the first isolate keeps every light's Enable, the last one off brings it back)."""

from importlib import import_module

import bpy

import kit

le = import_module(kit.MODULE + ".ui.light_editor")
mw = import_module(kit.MODULE + ".ui.marked_window")


def _scene(n=3):
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    obs = []
    for i in range(n):
        data = bpy.data.lights.new(f"l{i}", 'POINT')
        ob = bpy.data.objects.new(f"light{i}", data)
        bpy.context.scene.collection.objects.link(ob)
        obs.append(ob)
    return obs


def _enabled(obs):
    return [le.is_enabled(o) for o in obs]


def test_registered_and_marked():
    assert le.KIND in mw.KINDS and mw.KINDS[le.KIND] == le.MARK
    others = [m for k, m in mw.KINDS.items() if k != le.KIND]
    assert le.MARK not in others, "own tab-flag pair"
    for idname in ("light_editor", "le_pick", "le_enable", "le_isolate"):
        getattr(bpy.ops.allset, idname).get_rna_type()
    assert le.COLUMNS == ("Name", "Enable", "Isolate", "Color", "Intensity", "Exposure", "Samples")


def test_enable_is_viewport_and_render():
    a, = _scene(1)
    le.set_enabled(a, False)
    assert a.hide_viewport and a.hide_render and not le.is_enabled(a)
    le.set_enabled(a, True)
    assert not a.hide_viewport and not a.hide_render and le.is_enabled(a)
    a.hide_render = True
    assert not le.is_enabled(a), "either flag off = disabled"


def test_isolate_rule():
    sc = bpy.context.scene
    a, b, c = _scene(3)
    le.set_enabled(c, False)                       # c starts off
    le.set_isolate(sc, a, True)
    assert _enabled((a, b, c)) == [True, False, False]
    le.set_isolate(sc, b, True)                    # a second isolate turns its light on, keeps a
    assert _enabled((a, b, c)) == [True, True, False]
    le.set_isolate(sc, a, False)                   # b still isolated: a goes off
    assert _enabled((a, b, c)) == [False, True, False]
    le.set_isolate(sc, b, False)                   # last one: every light as before the first isolate
    assert _enabled((a, b, c)) == [True, True, False]
    for ob in (a, b, c):
        assert le.P_ISOLATE not in ob and le.P_WAS not in ob, "nothing left on the lights"


def test_isolate_a_disabled_light_turns_it_on_then_back_off():
    sc = bpy.context.scene
    a, b = _scene(2)
    le.set_enabled(a, False)
    le.set_isolate(sc, a, True)
    assert _enabled((a, b)) == [True, False]
    le.set_isolate(sc, a, False)
    assert _enabled((a, b)) == [False, True]


def test_isolate_state_lives_on_the_lights_while_on():
    sc = bpy.context.scene
    a, b = _scene(2)
    le.set_isolate(sc, a, True)
    assert a.get(le.P_ISOLATE) and a.get(le.P_WAS) is not None and b.get(le.P_WAS) is not None
    assert le.any_isolated(sc)


def test_operators_toggle_and_push_undo():
    for cls in (le.ALLSET_OT_le_enable, le.ALLSET_OT_le_isolate, le.ALLSET_OT_le_pick):
        assert 'UNDO' in cls.bl_options, cls
    a, b = _scene(2)
    assert bpy.ops.allset.le_enable(name=a.name) == {'FINISHED'}
    assert not le.is_enabled(a)
    assert bpy.ops.allset.le_enable(name=a.name) == {'FINISHED'}
    assert bpy.ops.allset.le_isolate(name=b.name) == {'FINISHED'}
    assert _enabled((a, b)) == [False, True] and le.is_isolated(b)
    assert bpy.ops.allset.le_isolate(name=b.name) == {'FINISHED'}
    assert _enabled((a, b)) == [True, True]
    assert bpy.ops.allset.le_enable(name="nope") == {'CANCELLED'}


def test_pick_selects_and_extends():
    a, b = _scene(2)
    bpy.ops.allset.le_pick(name=a.name)
    assert a.select_get() and not b.select_get() and bpy.context.view_layer.objects.active == a
    bpy.ops.allset.le_pick(name=b.name, extend=True)
    assert a.select_get() and b.select_get()
    bpy.ops.allset.le_pick(name=a.name, extend=True)
    assert not a.select_get() and b.select_get()
    bpy.ops.allset.le_pick(name=a.name)
    assert a.select_get() and not b.select_get()


def test_table_draws():
    """draw() under a dummy layout recorder: one row per light, its values as Blender properties."""
    _scene(2)
    calls = []

    class Rec:
        def __init__(self):
            self.enabled = True

        def __getattr__(self, name):
            def f(*args, **kw):
                calls.append((name, args, kw))
                if name in ("row", "column", "box", "split"):
                    return Rec()
                return type("Op", (), {})()
            return f

    le.draw(Rec(), bpy.context)
    props = [c[1][1] for c in calls if c[0] == "prop"]
    assert props == ["color", "energy", "exposure"] * 2, props
    ops = [c[1][0] for c in calls if c[0] == "operator"]
    assert ops.count("allset.le_isolate") == 2 and ops.count("allset.le_enable") == 2
