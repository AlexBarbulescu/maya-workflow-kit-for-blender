"""FBX carries each joint's Radius as its skeleton Size (a Size of 100 is Radius 3): an exported rig writes
the kit Radius, an imported rig gets the file's Radius, and a joint without its own Size takes the file template's.
"""

import os
from importlib import import_module

import bpy
from mathutils import Vector

import kit

fbx_rig = import_module(kit.MODULE + ".operators.fbx_rig")
joint_frames = import_module(kit.MODULE + ".operators.joint_frames")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tmp", "test_fbx_joint_radius")
RADII = {"hip": 3.0, "knee": 0.7, "ankle": 1.5}


def _clear():
    if bpy.context.active_object is not None and bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    for arm in list(bpy.data.armatures):
        bpy.data.armatures.remove(arm)


def _rig():
    _clear()
    scene = bpy.context.scene
    scene.unit_settings.system, scene.unit_settings.length_unit = 'METRIC', 'CENTIMETERS'
    arm = bpy.data.armatures.new("skeleton1")
    rig = bpy.data.objects.new("skeleton1", arm)
    scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    prev = None
    for i, name in enumerate(RADII):
        eb = arm.edit_bones.new(name)
        eb.head = Vector((0.0, 0.0, 0.5 - 0.2 * i))
        eb.tail = eb.head + Vector((0.0, 0.0, -0.2))
        if prev is not None:
            eb.parent, eb.use_connect = prev, True
        prev = eb
    bpy.ops.object.mode_set(mode='OBJECT')
    for name, r in RADII.items():
        arm.bones[name][joint_frames.RADIUS] = r
    return rig


def _export(name):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name)
    res = bpy.ops.allset.file_export_all('EXEC_DEFAULT', filepath=path, export_type='FBX')
    assert res == {'FINISHED'}, res
    return path


def _import(path):
    _clear()
    res = bpy.ops.allset.file_import('EXEC_DEFAULT', filepath=path)
    assert res == {'FINISHED'}, res
    arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    assert len(arms) == 1, [o.name for o in arms]
    return arms[0]


def test_export_writes_each_radius_as_size():
    if fbx_rig.modules() is None:
        raise kit.Skip("Blender's FBX add-on is not available")
    _rig()
    path = _export("radius.fbx")
    tree, _v = fbx_rig.load(path)
    radii = fbx_rig.limb_radii(fbx_rig.Index(tree))
    for name, r in RADII.items():
        assert abs(radii[name] - r) < 1e-6, (name, radii.get(name), r)


def test_import_gives_the_file_radius():
    if fbx_rig.modules() is None:
        raise kit.Skip("Blender's FBX add-on is not available")
    _rig()
    path = _export("radius_in.fbx")
    rig = _import(path)
    for name, r in RADII.items():
        got = rig.data.bones[name].get(joint_frames.RADIUS)
        assert got is not None and abs(got - r) < 1e-6, (name, got, r)


def test_joint_without_size_takes_the_template():
    if fbx_rig.modules() is None:
        raise kit.Skip("Blender's FBX add-on is not available")
    _rig()
    path = _export("radius_template.fbx")
    tree, version = fbx_rig.load(path)
    index = fbx_rig.Index(tree)
    attrs = fbx_rig.limb_attributes(index)
    for uid, attr in attrs.items():           # "knee" drops its own Size: the template's applies
        if fbx_rig.name_of(index.models[uid]) == "knee":
            p70 = attr.first(b"Properties70")
            p70.elems = [e for e in p70.elems if not (e.props and e.props[0] == b"Size")]
    fbx_rig.save(path, tree, version)
    tree, _v = fbx_rig.load(path)
    template = fbx_rig._template_size(tree)
    rig = _import(path)
    got = rig.data.bones["knee"][joint_frames.RADIUS]
    assert abs(got - template / fbx_rig.SIZE_PER_RADIUS) < 1e-6, (got, template)
    assert abs(rig.data.bones["hip"][joint_frames.RADIUS] - 3.0) < 1e-6


def test_size_100_is_radius_3():
    assert abs(100.0 / fbx_rig.SIZE_PER_RADIUS - 3.0) < 1e-12
