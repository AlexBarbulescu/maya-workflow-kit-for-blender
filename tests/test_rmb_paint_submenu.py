"""RMB over a mesh > Paint, like Maya: Paint Select, 3D Paint, then one submenu per paint type (sorted by name) with a
``<node>-<attribute>`` row per paintable attribute: the shape's vertex colours, the skin's paintWeights, the blend
shape's paintTargetWeights / weights and every weighted deformer's weights.
"""

from importlib import import_module

import bpy

import kit

mm = import_module(kit.MODULE + ".marking.menus")
rmb_nodes = import_module(kit.MODULE + ".marking.rmb_nodes")


def _fresh():
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    bpy.ops.mesh.primitive_cube_add()
    return bpy.context.active_object


def _paint(ob):
    menu = mm.with_nodes(mm.RMB_MESH, rmb_nodes.nodes(ob))
    return dict(e for e in menu.items if e != mm.DIVIDER)["Paint"]


def _tree(sub):
    return [(label, [r[0] for r in action.items] if isinstance(action, mm.Sub) else action[1]["kind"])
            for label, action in sub.items]


def test_plain_mesh():
    ob = _fresh()
    tree = _tree(_paint(ob))
    shape = ob.data.name
    assert tree == [("Paint Select", 'SELECT'), ("3D Paint", 'TEXTURE'),
                    ("mesh", [f"{shape}-vertexColorRGB", f"{shape}-vertexFaceColorRGB"])], tree


def test_static_rows_without_object():
    paint = dict(e for e in mm.RMB_MESH.items if e != mm.DIVIDER)["Paint"]
    assert [e[0] for e in paint.items] == ["Paint Select", "3D Paint"]
    assert not mm.is_unavailable(paint)


def test_skin_blend_shape_and_deformer_rows_sorted():
    ob = _fresh()
    arm = bpy.data.objects.new("rig", bpy.data.armatures.new("rig"))
    bpy.context.scene.collection.objects.link(arm)
    ob.modifiers.new("Armature", 'ARMATURE').object = arm
    ob.modifiers.new("deltaMush1", 'CORRECTIVE_SMOOTH')
    ob.shape_key_add(name="Basis")
    ob.shape_key_add(name="target1")
    key_name = ob.data.shape_keys.name
    tree = dict(_tree(_paint(ob)))
    labels = list(tree)
    assert labels == ["Paint Select", "3D Paint", "blendShape", "deltaMush", "mesh", "skinCluster"], labels
    assert tree["blendShape"] == [f"{key_name}-paintTargetWeights", f"{key_name}-weights"], tree
    assert tree["deltaMush"] == ["deltaMush1-weights"], tree
    assert tree["skinCluster"] == ["skinCluster1-paintWeights"], tree


def test_rows_run():
    ob = _fresh()
    md = ob.modifiers.new("deltaMush1", 'CORRECTIVE_SMOOTH')
    paint = _paint(ob)
    rows = {label: action for label, action in paint.items}
    sub = dict(rows["deltaMush"].items)
    op, props = sub["deltaMush1-weights"]
    assert op == "allset.mm_paint"
    # a deformer without a weight group gets one with start weight 1 (like Maya), then Weight Paint on it
    assert bpy.ops.allset.mm_paint(**props) == {'FINISHED'}
    assert bpy.context.mode == 'PAINT_WEIGHT'
    assert md.vertex_group and md.vertex_group in ob.vertex_groups
    vg = ob.vertex_groups[md.vertex_group]
    assert ob.vertex_groups.active_index == vg.index
    assert all(abs(vg.weight(v.index) - 1.0) < 1e-6 for v in ob.data.vertices)
    color = dict(rows["mesh"].items)[f"{ob.data.name}-vertexColorRGB"][1]
    assert bpy.ops.allset.mm_paint(**color) == {'FINISHED'} and bpy.context.mode == 'PAINT_VERTEX'
    assert bpy.ops.allset.mm_paint(**rows["3D Paint"][1]) == {'FINISHED'} and bpy.context.mode == 'PAINT_TEXTURE'
    assert bpy.ops.allset.mm_paint(**rows["Paint Select"][1]) == {'FINISHED'} and bpy.context.mode == 'EDIT_MESH'


def test_blend_shape_weights_run():
    ob = _fresh()
    ob.shape_key_add(name="Basis")
    ob.shape_key_add(name="target1")
    rows = dict(_paint(ob).items)
    props = dict(rows["blendShape"].items)[f"{ob.data.shape_keys.name}-weights"][1]
    assert bpy.ops.allset.mm_paint(**props) == {'FINISHED'}
    assert bpy.context.mode == 'PAINT_WEIGHT'
    assert ob.vertex_groups.active.name == ob.data.shape_keys.name
