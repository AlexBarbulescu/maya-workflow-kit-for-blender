"""Hypergraph: Hierarchy window (ui/hypergraph.py, ui/hypergraph_layout.py): tree layout, view maths, Maya
selection rules, MMB-drop parenting, menu wiring and keymap items."""

from importlib import import_module

import bpy

import kit

hl = import_module(kit.MODULE + ".ui.hypergraph_layout")
hg = import_module(kit.MODULE + ".ui.hypergraph")
marked_window = import_module(kit.MODULE + ".ui.marked_window")
menu_map = import_module(kit.MODULE + ".ui.menu_map")
notices = import_module(kit.MODULE + ".ui.notices")
panel_menu_data = import_module(kit.MODULE + ".ui.panel_menu_data")


# --- pure layout ------------------------------------------------------------------------------------------------

def test_layout_parent_centred_over_children():
    nodes = [("g", None), ("a", "g"), ("b", "g"), ("c", None), ("a1", "a")]
    pos = hl.layout(nodes)
    pitch_x, pitch_y = hl.NODE_W + hl.GAP_X, hl.NODE_H + hl.GAP_Y
    assert pos["a1"] == (0.0, 2 * pitch_y)
    assert pos["a"] == (0.0, pitch_y)            # a parent with one child stands over it
    assert pos["b"] == (pitch_x, pitch_y)
    assert pos["g"] == (pitch_x / 2, 0.0)        # centred over a and b
    assert pos["c"] == (2 * pitch_x, 0.0)        # the next root to the right of the whole first tree


def test_collapsed_hides_subtree():
    nodes = [("g", None), ("a", "g"), ("b", "g"), ("a1", "a")]
    pos = hl.layout(nodes, collapsed={"g"})
    assert set(pos) == {"g"}
    assert hl.hidden_children(nodes, {"g", "b"}) == {"g"}     # b has no children: no mark
    pos = hl.layout(nodes, collapsed={"a"})
    assert "a1" not in pos and {"g", "a", "b"} <= set(pos)


def test_layout_survives_unknown_parent_and_cycles():
    pos = hl.layout([("x", "missing"), ("y", "y")])
    assert set(pos) == {"x", "y"}
    assert pos["x"][1] == pos["y"][1] == 0.0


def test_view_roundtrip_frame_and_zoom():
    v = hl.View(scale=1.25)
    v.frame((0.0, 0.0, 400.0, 100.0), 800, 600, top=30)
    for g in ((0.0, 0.0), (400.0, 100.0), (123.0, 45.0)):
        r = v.to_region(*g)
        back = v.to_graph(*r)
        assert abs(back[0] - g[0]) < 1e-6 and abs(back[1] - g[1]) < 1e-6
    x0, y0 = v.to_region(0.0, 0.0)
    x1, y1 = v.to_region(400.0, 100.0)
    assert 0 < x0 < x1 < 800 and 0 < y1 < y0 < 570         # inside, below the strip, y flips
    assert abs((x0 + x1) / 2 - 400) < 1e-6
    before = v.to_graph(300, 200)
    v.zoom_at(1.7, 300, 200)
    after = v.to_graph(300, 200)
    assert abs(before[0] - after[0]) < 1e-6 and abs(before[1] - after[1]) < 1e-6
    z = v.zoom
    v.zoom_at(1e6, 0, 0)
    assert v.zoom == hl.ZOOM_MAX and z < hl.ZOOM_MAX


def test_hit_and_box():
    v = hl.View()
    cents = {"a": (0.0, 0.0), "b": (200.0, 0.0)}
    v.ox, v.oy = 100.0, 300.0
    assert hl.hit(v, cents, 100, 300) == "a"
    assert hl.hit(v, cents, 300, 300) == "b"
    assert hl.hit(v, cents, 200, 300) is None
    assert hl.in_box(v, cents, (90, 290), (110, 310)) == ["a"]
    assert sorted(hl.in_box(v, cents, (0, 0), (400, 400))) == ["a", "b"]


def test_selection_rules():
    assert hl.select_rule(False, False) == 'REPLACE'
    assert hl.select_rule(True, False) == 'TOGGLE'
    assert hl.select_rule(False, True) == 'REMOVE'
    assert hl.select_rule(True, True) == 'ADD'
    cur = {"a", "b"}
    assert hl.apply_rule(cur, ["c"], 'REPLACE') == {"c"}
    assert hl.apply_rule(cur, ["b", "c"], 'TOGGLE') == {"a", "c"}
    assert hl.apply_rule(cur, ["b", "c"], 'REMOVE') == {"a"}
    assert hl.apply_rule(cur, ["c"], 'ADD') == {"a", "b", "c"}


def test_icons_differ_by_kind():
    kinds = ('GROUP', 'MESH', 'CURVE', 'SURFACE', 'JOINT', 'CAMERA', 'LIGHT', 'LOCATOR', 'LATTICE', 'DISTANCE',
             'OTHER')
    shapes = [repr(hl.icon_shapes(k)) for k in kinds]
    assert len(set(shapes)) == len(kinds)
    assert hl.node_kind('EMPTY') == 'GROUP' and hl.node_kind('EMPTY', True) == 'LOCATOR'
    assert hl.node_kind('EMPTY', False, True) == 'DISTANCE'
    assert hl.node_kind('ARMATURE') == 'JOINT'


def test_strip_rects():
    rects = hl.strip_rects([50, 70], top=100, height=20, x0=5, gap=4)
    assert rects == [(5, 80, 55, 100), (59, 80, 129, 100)]


# --- scene ------------------------------------------------------------------------------------------------------

def _scene():
    bpy.ops.wm.read_homefile(use_empty=True)
    sc = bpy.context.scene

    def ob(name, data=None, parent=None):
        o = bpy.data.objects.new(name, data)
        sc.collection.objects.link(o)
        if parent is not None:
            o.parent = parent
        return o
    g = ob("group1")
    g.location = (1.0, 2.0, 3.0)
    me = bpy.data.meshes.new("pCubeShape1")
    me.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)])
    cube = ob("pCube1", me, parent=g)
    other = ob("null1")
    bpy.context.view_layer.update()
    return g, cube, other


def test_graph_lists_scene_objects():
    g, cube, other = _scene()
    nodes, by = hg.graph(bpy.context.scene)
    assert set(by) == {g.session_uid, cube.session_uid, other.session_uid}
    assert dict(nodes)[cube.session_uid] == g.session_uid
    assert dict(nodes)[g.session_uid] is None


def test_select_from_graph():
    g, cube, other = _scene()
    _nodes, by = hg.graph(bpy.context.scene)
    ctx = bpy.context
    hg.select(ctx, by, [cube.session_uid], 'REPLACE', lead=cube.session_uid)
    assert cube.select_get() and not g.select_get() and ctx.view_layer.objects.active == cube
    hg.select(ctx, by, [g.session_uid], 'TOGGLE', lead=g.session_uid)
    assert cube.select_get() and g.select_get() and ctx.view_layer.objects.active == g
    hg.select(ctx, by, [cube.session_uid], 'REMOVE')
    assert not cube.select_get() and g.select_get()
    hg.select(ctx, by, [], 'REPLACE')
    assert not any(o.select_get() for o in ctx.scene.objects)


def test_mmb_drop_parents_and_unparents_keeping_world():
    g, cube, other = _scene()
    _nodes, by = hg.graph(bpy.context.scene)
    world = cube.matrix_world.copy()
    for o in bpy.context.scene.objects:
        o.select_set(False)
    n, msg = hg.drop(bpy.context, by, cube.session_uid, other.session_uid)
    bpy.context.view_layer.update()
    assert n == 1 and not msg and cube.parent == other
    assert (cube.matrix_world.translation - world.translation).length < 1e-6
    n, msg = hg.drop(bpy.context, by, cube.session_uid, None)       # empty space: to the world
    bpy.context.view_layer.update()
    assert n == 1 and cube.parent is None
    assert (cube.matrix_world.translation - world.translation).length < 1e-6
    # a parent can't go under its own child
    cube.parent = g
    bpy.context.view_layer.update()
    n, msg = hg.drop(bpy.context, by, g.session_uid, cube.session_uid)
    assert n == 0 and "own child" in msg and g.parent is None
    # a selected dragged node takes the whole selection along
    g.select_set(True)
    other.select_set(True)
    n, _msg = hg.drop(bpy.context, by, other.session_uid, cube.session_uid)
    assert other.parent == cube and g.parent is None        # g is cube's parent: skipped as a cycle


def test_collapse_state_is_session_only():
    g, cube, other = _scene()
    hg.COLLAPSED.clear()
    hg.toggle_collapsed(g.session_uid)
    cents, _n, _b = hg.centres(bpy.context.scene)
    assert cube.session_uid not in cents and g.session_uid in cents
    hg.set_all_collapsed(bpy.context.scene, False)
    cents, _n, _b = hg.centres(bpy.context.scene)
    assert cube.session_uid in cents
    hg.set_all_collapsed(bpy.context.scene, True)
    assert hg.COLLAPSED == {g.session_uid}
    hg.COLLAPSED.clear()
    assert "allset_hg" not in " ".join(k for o in bpy.data.objects for k in o.keys())


def test_double_click_timing():
    hg._LAST_CLICK.update(key=None, time=0.0)
    ctx = bpy.context
    limit = ctx.preferences.inputs.mouse_double_click_time / 1000.0
    assert not hg.is_double_click(ctx, "a", now=10.0)
    assert hg.is_double_click(ctx, "a", now=10.0 + limit * 0.5)
    assert not hg.is_double_click(ctx, "a", now=10.0 + limit * 0.6)       # a third press starts over
    assert not hg.is_double_click(ctx, "b", now=10.0 + limit * 0.7)       # another node
    assert not hg.is_double_click(ctx, "b", now=10.0 + limit * 3)         # too slow


# --- wiring -----------------------------------------------------------------------------------------------------

def test_menus_open_the_hypergraph():
    assert menu_map.MAP["Windows/General Editors/Hypergraph: Hierarchy"][0] == "allset.hypergraph"
    assert "Windows/General Editors/Hypergraph: Hierarchy" not in notices.NOTICES
    assert not [k for k in notices.PANEL_MENU if k.endswith("Hypergraph Panel")]
    row = next(r for r in panel_menu_data.PANELS if len(r) > 1 and r[1] == "Hypergraph Panel")
    assert "allset.hypergraph" in row, row
    assert hasattr(bpy.ops.allset, "hypergraph")


def test_marked_kind_is_unique():
    flags = marked_window.KINDS[hg.KIND]
    others = [v for k, v in marked_window.KINDS.items() if k != hg.KIND]
    assert flags not in others


def test_keymap_items():
    km = kit.maya_kc().keymaps["View2D Buttons List"]
    ids = [(k.idname, k.type, k.value) for k in km.keymap_items]
    for want in (("allset.hg_click", 'LEFTMOUSE', 'PRESS'), ("allset.hg_mmb", 'MIDDLEMOUSE', 'PRESS'),
                 ("allset.hg_rmb", 'RIGHTMOUSE', 'PRESS'),
                 ("allset.hg_zoom", 'WHEELUPMOUSE', 'PRESS'), ("allset.hg_frame", 'F', 'PRESS'),
                 ("allset.hg_frame", 'A', 'PRESS')):
        assert want in ids, want


def test_operators_pass_outside_the_window():
    # no Hypergraph region in the context: every input item polls False (other Properties editors keep their keys)
    for name in ("hg_click", "hg_mmb", "hg_rmb", "hg_zoom", "hg_frame"):
        assert not getattr(bpy.ops.allset, name).poll(), name


def test_hidden_objects_are_picked_from_the_graph():
    """#608: a hidden object picked in the graph counts as selected (the Outliner's pick of a hidden object), so the
    show / hide keys and Delete act on it, and its node is drawn selected."""
    vis = import_module(kit.MODULE + ".operators.visibility")
    ots = import_module(kit.MODULE + ".ui.outliner_tree_select")
    g, cube, other = _scene()
    cube.hide_viewport = True                    # the kit's h hides through the visibility attribute
    ctx = bpy.context
    _nodes, by = hg.graph(ctx.scene)
    hg.select(ctx, by, [cube.session_uid], 'REPLACE', lead=cube.session_uid)
    sig = ots.visible_signature(ctx)
    assert ots.is_picked(cube, sig) and ctx.view_layer.objects.active == cube
    assert hg.node_state(ctx, cube.session_uid, cube)[0]
    hg.select(ctx, by, [other.session_uid], 'TOGGLE', lead=other.session_uid)       # Shift adds a visible one
    assert other.select_get() and ots.is_picked(cube, ots.visible_signature(ctx))
    hg.select(ctx, by, [cube.session_uid], 'TOGGLE')                               # Shift again drops the hidden
    assert not ots.is_picked(cube, ots.visible_signature(ctx)) and other.select_get()
    hg.select(ctx, by, [g.session_uid, cube.session_uid], 'REPLACE')               # a marquee over both
    assert g.select_get() and not other.select_get() and ots.is_picked(cube, ots.visible_signature(ctx))
    assert vis.KEPT in cube
    hg.select(ctx, by, [], 'REPLACE')
    assert not ots.is_picked(cube, ots.visible_signature(ctx))
    cube.hide_viewport = False


def test_objects_hidden_in_the_view_layer_are_picked_too():
    """#608: an object hidden with Blender's own hide (the view layer's eye, ``hide_set``) is picked from the graph
    like one hidden through its visibility attribute: its node is drawn selected and Delete finds it."""
    ots = import_module(kit.MODULE + ".ui.outliner_tree_select")
    g, cube, other = _scene()
    ctx = bpy.context
    cube.hide_set(True)
    try:
        assert not cube.visible_get() and not cube.hide_viewport
        _nodes, by = hg.graph(ctx.scene)
        hg.select(ctx, by, [cube.session_uid], 'REPLACE', lead=cube.session_uid)
        sig = ots.visible_signature(ctx)
        assert ots.is_picked(cube, sig) and ctx.view_layer.objects.active == cube
        assert hg.node_state(ctx, cube.session_uid, cube)[0]
        assert cube in ots.picked_unselectable(ctx)
        hg.select(ctx, by, [other.session_uid], 'TOGGLE', lead=other.session_uid)
        assert other.select_get() and ots.is_picked(cube, ots.visible_signature(ctx))
        hg.select(ctx, by, [cube.session_uid], 'TOGGLE')
        assert not ots.is_picked(cube, ots.visible_signature(ctx)) and other.select_get()
        hg.select(ctx, by, [], 'REPLACE')
        assert not ots.is_picked(cube, ots.visible_signature(ctx))
    finally:
        cube.hide_set(False)


def test_hotkeys_over_the_graph_find_the_3d_view_item():
    """#607: a key over the graph runs the 3D View's object keymap item (Ctrl+H hide, P / Shift+P, F8 / F9), user
    keys included; keys whose command follows the mouse in a view stay out."""
    import types
    ev = lambda t, **m: types.SimpleNamespace(type=t, value='PRESS', is_repeat=False, shift=m.get("shift", False),  # noqa: E731
                                             ctrl=m.get("ctrl", False), alt=m.get("alt", False), oskey=False)
    ctx = bpy.context
    if ctx.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    want = {("H", "ctrl"): ("allset.visibility", "HIDE"), ("P", ""): ("allset.parent", None),
            ("P", "shift"): ("allset.unparent", None), ("F8", ""): ("allset.toggle_sel_mode", None),
            ("F9", ""): ("allset.component_mode", None)}
    for (key, mod), (idname, action) in want.items():
        kmi = hg.forward_item(ctx, ev(key, **({mod: True} if mod else {})))
        assert kmi is not None and kmi.idname == idname, (key, mod, kmi and kmi.idname)
        if action:
            assert kmi.properties.action == action
    assert hg.forward_item(ctx, ev("D")) is None          # a hold key (pivot): needs the pointer in a view
    assert hg.forward_item(ctx, ev("F8", ctrl=True, alt=True, shift=True)) is None
    km = kit.maya_kc().keymaps["View2D Buttons List"]
    keys = [k for k in km.keymap_items if k.idname == "allset.hg_key"]
    assert {k.type for k in keys} >= {"H", "P", "F8", "F9"} and all(k.any for k in keys)
    first = [k.idname for k in km.keymap_items]
    assert first.index("allset.hg_frame") < first.index("allset.hg_key")      # F / A frame the graph first
    assert not bpy.ops.allset.hg_key.poll()


def test_tool_keys_copy_and_space_over_the_graph():
    """#615: Q / W / E / R / Ctrl+T over the graph pick their tool, Ctrl+C copies the selection, Space opens the
    hotbox, like with the pointer over Maya's Hypergraph; the tools' hold menus and the view's own keys stay out."""
    import types

    def ev(t, **m):
        return types.SimpleNamespace(type=t, value='PRESS', is_repeat=False, shift=m.get("shift", False),
                                     ctrl=m.get("ctrl", False), alt=m.get("alt", False), oskey=False)
    ctx = bpy.context
    if ctx.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for key, binding in (("Q", "tool_select"), ("W", "tool_move"), ("E", "tool_rotate"), ("R", "tool_scale")):
        kmi = hg.forward_item(ctx, ev(key))
        assert kmi is not None and kmi.idname == "allset.tap_hold" and kmi.properties.binding == binding, (
            key, kmi and kmi.idname)
    kmi = hg.forward_item(ctx, ev("C", ctrl=True))
    assert kmi is not None and kmi.idname == "view3d.copybuffer", kmi and kmi.idname
    kmi = hg.forward_item(ctx, ev("T", ctrl=True))           # Ctrl+T: the Universal Manipulator's tool
    assert kmi is not None and kmi.idname == "wm.tool_set_by_id", kmi and kmi.idname
    for key, mods in (("FOUR", {}), ("ONE", {"ctrl": True}), ("X", {}), ("LEFT_BRACKET", {})):
        kmi = hg.forward_item(ctx, ev(key, **mods))       # view display / isolate / snap hold / view history
        assert kmi is None, (key, kmi.idname)
    km = kit.maya_kc().keymaps["View2D Buttons List"]
    assert any(k.idname == "allset.hg_key" and k.type == "SPACE" for k in km.keymap_items)



def test_graph_zoom_follows_the_invert_zoom_settings():
    """#619: Alt+RMB / Alt+LMB+MMB drag zoom follows Invert Zoom Direction and the wheel follows Invert Wheel Zoom
    Direction in the Hypergraph, like the kit's other views (right / up drag and wheel up zoom in by default)."""
    ctx = bpy.context
    inputs = ctx.preferences.inputs
    old = inputs.invert_mouse_zoom, inputs.invert_zoom_wheel
    try:
        inputs.invert_mouse_zoom = inputs.invert_zoom_wheel = False
        assert hg.dolly_factor(ctx, 40) > 1.0 > hg.dolly_factor(ctx, -40)
        assert hg.wheel_factor(ctx, True) > 1.0 > hg.wheel_factor(ctx, False)
        # a gentle zoom in to the right, a faster zoom out to the left (Maya's Hypergraph dolly)
        assert 1.1 < hg.dolly_factor(ctx, 120) < 1.25 and 0.6 < hg.dolly_factor(ctx, -120) < 0.8
        inputs.invert_mouse_zoom = inputs.invert_zoom_wheel = True
        assert hg.dolly_factor(ctx, 40) < 1.0 < hg.dolly_factor(ctx, -40)
        assert hg.wheel_factor(ctx, True) < 1.0 < hg.wheel_factor(ctx, False)
    finally:
        inputs.invert_mouse_zoom, inputs.invert_zoom_wheel = old


def test_mmb_drop_moves_hidden_picks_and_picks_an_unselected_node():
    """#620: a selected node dragged onto another takes the whole selection with it, hidden picks too (whichever of
    them is dragged); an unselected node goes alone and becomes the selection, like Maya's Hypergraph."""
    ots = import_module(kit.MODULE + ".ui.outliner_tree_select")
    ctx = bpy.context
    for dragged in ("visible", "hidden"):
        g, cube, other = _scene()
        cube.parent = None
        cube.hide_viewport = True
        ctx.view_layer.update()
        _nodes, by = hg.graph(ctx.scene)
        hg.select(ctx, by, [other.session_uid, cube.session_uid], 'REPLACE')
        src = other if dragged == "visible" else cube
        n, _msg = hg.drop(ctx, by, src.session_uid, g.session_uid)
        assert n == 2 and other.parent == g and cube.parent == g, (dragged, other.parent, cube.parent)
        cube.hide_viewport = False
    g, cube, other = _scene()
    _nodes, by = hg.graph(ctx.scene)
    hg.select(ctx, by, [cube.session_uid], 'REPLACE')
    n, _msg = hg.drop(ctx, by, other.session_uid, g.session_uid)          # other is not selected
    assert n == 1 and other.parent == g and cube.parent == g
    assert other.select_get() and not cube.select_get() and ctx.view_layer.objects.active == other
    assert not ots.picked_unselectable(ctx)
