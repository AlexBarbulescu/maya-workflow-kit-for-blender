"""#616: Ctrl+H on a kit skeleton in Object Mode hides its root joint (and so the joints below it), not the object,
like Maya hides the root joint: its joints stay pickable in the Hypergraph, and Show Selected, Show Last Hidden,
Show All, h, Hide Unselected, the Outliner eye and the Channel Box Visibility work on that joint. GUI (keys, undo):
tests/gui/gui_issue616_skeleton_hide.py."""

from importlib import import_module

import bpy
from mathutils import Vector

import kit

joints = import_module(kit.MODULE + ".operators.joints")
jv = import_module(kit.MODULE + ".operators.joint_visibility")
hg = import_module(kit.MODULE + ".ui.hypergraph")
lj = import_module(kit.MODULE + ".ui.layer_joints")


def _scene():
    bpy.ops.wm.read_homefile(use_empty=True)
    ctx = bpy.context
    me = bpy.data.meshes.new("pCubeShape1")
    me.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)])
    cube = bpy.data.objects.new("pCube1", me)
    ctx.scene.collection.objects.link(cube)
    arm = joints.new_skeleton(ctx)
    names, parent = [], None
    for z in (0.0, 1.0, 2.0):
        parent = joints.add_joint(arm, Vector((0, 0, z)), parent, length=0.5)
        names.append(parent)
    joints.finish(ctx, arm, names)
    if ctx.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    assert jv.is_kit_skeleton(arm)
    return arm, names, cube


def _pick(*obs):
    ctx = bpy.context
    if ctx.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for o in ctx.view_layer.objects:
        o.select_set(o in obs)
    ctx.view_layer.objects.active = obs[-1] if obs else None


def _hidden(arm):
    """Joints hidden in the views: their own Visibility off, or below a joint whose Visibility is off."""
    bpy.context.view_layer.update()
    return sorted(n for n, v in lj.state(arm).items() if v == lj.HIDDEN)


def _vis(action):
    assert bpy.ops.allset.visibility(action=action) == {'FINISHED'}


def test_ctrl_h_hides_the_root_joint_not_the_object():
    arm, n, cube = _scene()
    _pick(arm)
    _vis('HIDE')
    assert not arm.hide_viewport and arm.visible_get()
    assert _hidden(arm) == sorted(n)
    assert jv.roots_hidden(arm)
    assert arm.pose.bones[n[0]].hide and not arm.pose.bones[n[1]].hide      # only the root's own Visibility
    assert not arm.select_get()                       # Maya: the hidden joint leaves the selection
    _vis('SHOW_LAST')
    assert _hidden(arm) == [] and not arm.hide_viewport
    _pick(arm)
    _vis('HIDE')
    _pick(cube)
    _vis('SHOW_ALL')
    assert _hidden(arm) == []


def test_shift_h_and_h_bring_the_root_joint_back():
    arm, n, cube = _scene()
    _pick(arm)
    _vis('HIDE')
    _pick(arm)                                        # picked again (Outliner / Hypergraph row of the skeleton)
    _vis('SHOW_SELECTED')
    assert _hidden(arm) == []
    _pick(arm)
    _vis('TOGGLE')                                    # h: hidden, still selected (Maya)
    assert _hidden(arm) == sorted(n) and arm.select_get()
    _vis('TOGGLE')
    assert _hidden(arm) == [] and arm.select_get()


def test_hide_unselected_hides_the_skeleton_root():
    arm, n, cube = _scene()
    _pick(cube)
    _vis('HIDE_UNSELECTED')
    assert _hidden(arm) == sorted(n) and not arm.hide_viewport and cube.visible_get()
    _vis('SHOW_LAST')
    assert _hidden(arm) == []
    _pick(arm)
    _vis('HIDE_UNSELECTED')
    assert cube.hide_viewport and _hidden(arm) == []


def test_tnt_alt_h_hides_armature_object_and_preserves_root_visibility():
    arm, names, cube = _scene()
    _pick(cube)
    assert bpy.ops.allset.visibility(action='HIDE_UNSELECTED', objects_only=True) == {'FINISHED'}
    assert arm.hide_viewport and not arm.pose.bones[names[0]].hide
    _vis('SHOW_LAST')
    assert not arm.hide_viewport and not arm.pose.bones[names[0]].hide


def test_hidden_joints_are_picked_from_the_hypergraph_and_shown_with_shift_h():
    arm, n, cube = _scene()
    _pick(arm)
    _vis('HIDE')
    ctx = bpy.context
    nodes, by = hg.graph(ctx.scene)
    k1 = ('B', arm.session_uid, n[1])
    hg.select(ctx, by, [k1], 'REPLACE', lead=k1)
    assert arm.mode == 'POSE' and arm.pose.bones[n[1]].select
    k0 = ('B', arm.session_uid, n[0])
    hg.select(ctx, by, [k0], 'REPLACE', lead=k0)      # the hidden root joint itself
    assert arm.pose.bones[n[0]].select
    _vis('SHOW_SELECTED')                             # Maya shows the picked hidden joint
    assert _hidden(arm) == []


def test_outliner_eye_and_channel_box_visibility_of_the_root_joint():
    ote = import_module(kit.MODULE + ".ui.outliner_tree_edit")
    cbv = import_module(kit.MODULE + ".ui.cb_values")
    import types
    arm, n, cube = _scene()
    _pick(arm)
    _vis('HIDE')
    row = types.SimpleNamespace(kind='JOINT', ob=arm.name, sub=n[0], top=True)
    assert ote.column_on(row, 'EYE') is False
    assert ote.set_column(bpy.context, row, 'EYE', True)
    assert _hidden(arm) == [], _hidden(arm)           # the joints below come back with it
    _pick(arm)
    _vis('HIDE')
    root, child = arm.pose.bones[n[0]], arm.pose.bones[n[1]]
    key = "v"                                         # the Visibility channel
    assert cbv.get_value(root, key) is False and cbv.get_value(child, key) is True    # own Visibility, like Maya
    cbv.set_value(root, key, True)
    assert _hidden(arm) == []
    cbv.set_value(root, key, False)
    assert _hidden(arm) == sorted(n)



def test_delete_hidden_joints_picked_in_the_graph():
    """Delete over the graph with a hidden joint picked there deletes it and the joints below it (Maya)."""
    ote = import_module(kit.MODULE + ".ui.outliner_tree_edit")
    arm, n, cube = _scene()
    _pick(arm)
    _vis('HIDE')
    ctx = bpy.context
    nodes, by = hg.graph(ctx.scene)
    k1 = ('B', arm.session_uid, n[1])
    hg.select(ctx, by, [k1], 'REPLACE', lead=k1)
    assert ote.selected_items(ctx) == [(arm, n[1])]
    assert ote.delete_selected(ctx) == 2
    assert [b.name for b in arm.data.bones] == [n[0]]


def test_select_all_and_invert_leave_a_hidden_skeleton_out():
    """Select All / Invert Selection skip a skeleton whose root joint is hidden (Maya); Select All by Type > Joints
    still picks it (Maya picks hidden joints there). Select Hierarchy and the marquee: the GUI test."""
    menu_map = import_module(kit.MODULE + ".ui.menu_map")
    arm, n, cube = _scene()
    _pick(arm)
    _vis('HIDE')
    assert bpy.ops.allset.select_all(action='SELECT') == {'FINISHED'}
    assert cube.select_get() and not arm.select_get()
    _pick(cube)
    bpy.ops.allset.select_all(action='INVERT')
    assert not cube.select_get() and not arm.select_get()
    _pick()
    bpy.ops.object.select_by_type(type='ARMATURE')               # Select All by Type > Joints
    assert arm.select_get()
    assert menu_map.MAP["Select/All"][0] == menu_map.MAP["Select/Inverse"][0] == "allset.select_all"
    km = kit.maya_kc().keymaps["Object Mode"]
    for key, action in (("A", 'SELECT'), ("I", 'INVERT')):
        items = [k for k in km.keymap_items if k.type == key and k.ctrl and k.shift and not k.alt]
        assert items and items[0].idname == "allset.select_all" and items[0].properties.action == action, key
