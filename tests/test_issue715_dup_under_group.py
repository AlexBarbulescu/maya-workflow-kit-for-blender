"""#715: a copy of a mesh under a group (or locator) that is away from the origin, turned or scaled stays where the
original is, like Maya Duplicate; the copy keeps the original's parent."""

import math

import bpy


def _scene():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    grp = bpy.data.objects.new("group1", None)
    bpy.context.scene.collection.objects.link(grp)
    grp.location = (3.0, -2.0, 1.5)
    grp.rotation_euler = (0.3, math.radians(40), 0.2)
    grp.scale = (2.0, 1.0, 0.5)
    me = bpy.data.meshes.new("m")
    me.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)])
    ob = bpy.data.objects.new("pCube1", me)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = (1.0, 2.0, 0.5)
    bpy.context.view_layer.update()
    return grp, ob


def _parent_like_kit(grp, ob):
    """Parent the way the kit's P key / Outliner drop does (keep world placement)."""
    ob.parent = grp
    ob.matrix_parent_inverse = grp.matrix_world.inverted()
    bpy.context.view_layer.update()


def _check(op, label):
    grp, ob = _scene()
    _parent_like_kit(grp, ob)
    before = ob.matrix_world.copy()
    for o in bpy.context.view_layer.objects:
        o.select_set(o is ob)
    bpy.context.view_layer.objects.active = ob
    op()
    bpy.context.view_layer.update()
    new = bpy.context.view_layer.objects.active
    assert new is not ob, f"{label}: no copy"
    assert new.parent is grp, f"{label}: copy parent {new.parent}"
    d = max(abs(a - b) for ra, rb in zip(new.matrix_world, before) for a, b in zip(ra, rb))
    assert d < 1e-5, f"{label}: copy moved by {d}\n{new.matrix_world}\n{before}"


def test_duplicate():
    _check(lambda: bpy.ops.allset.duplicate(), "Duplicate")


def test_duplicate_special():
    _check(lambda: bpy.ops.allset.duplicate_special(), "Duplicate Special")


def _check_group(op, label, inverse):
    grp, ob = _scene()
    ob.parent = grp
    ob.matrix_parent_inverse = grp.matrix_world.inverted() if inverse else ob.matrix_parent_inverse
    bpy.context.view_layer.update()
    before = ob.matrix_world.copy()
    for o in bpy.context.view_layer.objects:
        o.select_set(o is grp)
    bpy.context.view_layer.objects.active = grp
    op()
    bpy.context.view_layer.update()
    new_grp = bpy.context.view_layer.objects.active
    assert new_grp is not grp, f"{label}: no copy"
    kids = list(new_grp.children)
    assert len(kids) == 1, f"{label}: {len(kids)} children"
    d = max(abs(a - b) for ra, rb in zip(kids[0].matrix_world, before) for a, b in zip(ra, rb))
    assert d < 1e-5, f"{label}: child copy moved by {d}\n{kids[0].matrix_world}\n{before}"


def test_duplicate_group_with_child():
    for inverse in (True, False):
        _check_group(lambda: bpy.ops.allset.duplicate(), f"Duplicate inverse={inverse}", inverse)


def test_duplicate_special_group_with_child():
    for inverse in (True, False):
        _check_group(lambda: bpy.ops.allset.duplicate_special(), f"Duplicate Special inverse={inverse}", inverse)


def test_duplicate_with_transform_group_with_child():
    for inverse in (True, False):
        _check_group(lambda: bpy.ops.allset.duplicate_with_transform(), f"Shift+D inverse={inverse}", inverse)
