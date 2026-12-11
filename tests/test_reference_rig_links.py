"""Referenced rigs keep their kit links (#667): an IK handle with a Pole Vector locator and a foot joint with an
orient constraint from the handle work the same in a scene that references the rig as in the rig's own file, right
after Create Reference, after the scene is saved and opened again, and after Reload; Remove Reference takes the
hidden constraint helpers with it."""

import os
from importlib import import_module
from pathlib import Path

import bpy
from mathutils import Vector

import kit

project = import_module(kit.MODULE + ".operators.project")
refs = import_module(kit.MODULE + ".operators.references")
ik_handle = import_module(kit.MODULE + ".operators.ik_handle")
ik_rp = import_module(kit.MODULE + ".operators.ik_rp")
constrain_multi = import_module(kit.MODULE + ".operators.constrain_multi")

TMP = Path(__file__).resolve().parents[1] / "tmp" / os.environ.get("ALLSET_SANDBOX", "test_env") / "ref_rig_links"
RIG, SHOT = TMP / "leg_rig.blend", TMP / "shot.blend"
NS = "hero"


def _make_rig():
    """A leg: hip -> knee -> ankle -> foot, an RP IK handle hip..ankle whose pole follows a locator under the
    handle, and the foot oriented by the handle (kept offset)."""
    TMP.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_homefile(use_empty=True)
    ctx = bpy.context
    arm = bpy.data.objects.new("legRig", bpy.data.armatures.new("legRig"))
    ctx.scene.collection.objects.link(arm)
    ctx.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.data.edit_bones
    pts = [("hip", (0, 0, 10), (0, 0.4, 5)), ("knee", (0, 0.4, 5), (0, 0, 1)), ("ankle", (0, 0, 1), (0, -1.5, 0)),
           ("foot", (0, -1.5, 0), (0, -2.5, 0))]
    prev = None
    for name, head, tail in pts:
        b = eb.new(name)
        b.head, b.tail = head, tail
        if prev is not None:
            b.parent = prev
            b.use_connect = True
        prev = b
    bpy.ops.object.mode_set(mode='OBJECT')
    handle = ik_handle.create_ik(ctx, arm, ("hip", 'HEAD'), ("ankle", 'HEAD'), "RP")
    assert handle is not None and ik_rp.HELPER in handle.keys()
    handle.name = "legIK"
    loc = bpy.data.objects.new("kneeLoc", None)
    ctx.scene.collection.objects.link(loc)
    loc.parent = handle
    loc.location = (0, 5, 4)
    ctx.view_layer.update()
    ik_rp.set_pole_object(handle, loc)
    constrain_multi.build(ctx, arm.pose.bones["foot"], [(handle, "")], 'COPY_ROTATION', maintain_offset=True)
    guard = bpy.data.objects.new("kneeGuard", None)         # an object parent-constrained to the handle
    ctx.scene.collection.objects.link(guard)
    guard.location = (0, 1, 5)
    ctx.view_layer.update()
    constrain_multi.build(ctx, guard, [(handle, "")], 'CHILD_OF', maintain_offset=True)
    _settle()
    bpy.ops.wm.save_as_mainfile(filepath=str(RIG))


def _settle():
    # the pole helper moves after an evaluation: a few rounds settle the chain
    for _ in range(8):
        bpy.context.view_layer.update()


def _rig_objects(prefix):
    obs = bpy.context.scene.objects
    return obs[prefix + "legRig"], obs[prefix + "legIK"], obs[prefix + "kneeLoc"]


def _pose_after_edit(prefix):
    """Turn and move the handle, move the pole locator; returns (foot rotation, knee, pole helper, guard) in
    world."""
    arm, handle, loc = _rig_objects(prefix)
    handle.rotation_euler = (0.0, 0.3, 0.8)
    handle.location += Vector((0.5, 0.0, 0.5))
    loc.location = (3, 4, 4)
    _settle()
    helper = handle[ik_rp.HELPER]
    foot = (arm.matrix_world @ arm.pose.bones["foot"].matrix).to_quaternion()
    knee = arm.matrix_world @ arm.pose.bones["knee"].head
    guard = bpy.context.scene.objects[prefix + "kneeGuard"].matrix_world.copy()
    return foot, knee, helper.matrix_world.translation.copy(), guard


def _same(a, b, what):
    fa, ka, pa, ga = a
    fb, kb, pb, gb = b
    assert fa.rotation_difference(fb).angle < 1e-3, (what, "foot", fa, fb)
    assert (ka - kb).length < 1e-3, (what, "knee", ka, kb)         # a 10 unit leg
    assert (pa - pb).length < 1e-3, (what, "pole", pa, pb)
    assert max(abs(x - y) for ra, rb in zip(ga, gb) for x, y in zip(ra, rb)) < 1e-3, (what, "parent", ga, gb)


def _links_are_local(prefix):
    arm, handle, loc = _rig_objects(prefix)
    assert handle.get(ik_rp.HELPER).library is None, "the pole helper is the reference's own"
    assert handle.get(ik_rp.POLE_OBJECT) == loc, handle.get(ik_rp.POLE_OBJECT)
    con = next(c for c in arm.pose.bones["foot"].constraints if c.type == 'COPY_ROTATION')
    assert con.target is not None and con.target.library is None, con.target
    assert con.target.get(constrain_multi.H_OWNER) == arm


def _expected():
    _make_rig()
    want = _pose_after_edit("")
    bpy.ops.wm.read_homefile(use_empty=True)
    return want


def test_referenced_rig_follows_its_controls():
    want = _expected()
    assert bpy.ops.allset.create_reference(filepath=str(RIG), namespace=NS) == {'FINISHED'}
    _settle()
    _links_are_local(NS + ":")
    _same(want, _pose_after_edit(NS + ":"), "just referenced")


def test_after_save_and_open():
    want = _expected()
    assert bpy.ops.allset.create_reference(filepath=str(RIG), namespace=NS) == {'FINISHED'}
    bpy.ops.wm.save_as_mainfile(filepath=str(SHOT))
    bpy.ops.wm.open_mainfile(filepath=str(SHOT))
    _settle()
    _links_are_local(NS + ":")
    _same(want, _pose_after_edit(NS + ":"), "opened again")


def test_after_reload_and_remove():
    want = _expected()
    assert bpy.ops.allset.create_reference(filepath=str(RIG), namespace=NS) == {'FINISHED'}
    ref = refs.find(NS)
    refs.reload(ref)
    _settle()
    _links_are_local(NS + ":")
    _same(want, _pose_after_edit(NS + ":"), "reloaded")
    helpers = [o.name for o in project.helper_objects(ref)]
    assert helpers and all(n.startswith(NS + ":") for n in helpers), helpers
    refs.remove(ref)
    left = [o.name for o in bpy.data.objects if o.library is None]
    assert not left, left
    assert not [c.name for c in bpy.data.collections if c.library is None], "the helpers' collection goes too"
