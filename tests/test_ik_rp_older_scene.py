"""A 3-bone RP chain saved with the pieces earlier kit versions used to solve it (a hidden helper empty and a Copy
Rotation per bone, the IK influence driven to Ik Blend x (1 - kit)): the first update removes them, the IK constraint
gets its plain Ik Blend driver back and Blender's IK moves the chain to the handle."""

from importlib import import_module

import bpy
from mathutils import Vector

import kit

import test_issue385_ik_chain as t385


def _old_pieces(arm, handle, names):
    ik_rp = import_module(kit.MODULE + ".operators.ik_rp")
    handle[ik_rp.MULTI] = 1
    con = next(c for pb in arm.pose.bones for c in pb.constraints if c.type == 'IK')
    fc = con.driver_add("influence")
    var = fc.driver.variables.new()
    var.name = "kit"
    var.targets[0].id_type = 'OBJECT'
    var.targets[0].id = handle
    var.targets[0].data_path = f'["{ik_rp.MULTI}"]'
    fc.driver.expression = "ikBlend * (1 - kit)"
    for name in names[:-1]:
        helper = bpy.data.objects.new(f"{handle.name}_{name}Rot", None)
        helper.use_fake_user = True
        helper[ik_rp.ROT_OWNER] = f"{handle.name}\t{name}"
        rot = arm.pose.bones[name].constraints.new('COPY_ROTATION')
        rot.target = helper
        rfc = rot.driver_add("influence")
        rfc.driver.expression = "0"
    return con


def test_older_pieces_go_and_blender_ik_solves():
    ik_rp = import_module(kit.MODULE + ".operators.ik_rp")
    _cyl, arm, handle, names = t385.build(t385.CHAINS["clicked"])
    con = _old_pieces(arm, handle, names)
    goal = Vector(t385.CHAINS["clicked"][-1]) + Vector((0.0, 0.0, -0.4))
    t385.move_handle(handle, goal)
    assert ik_rp.MULTI not in handle.keys()
    assert not any(ik_rp.ROT_OWNER in o.keys() for o in bpy.data.objects)
    assert not any(c.type == 'COPY_ROTATION' for pb in arm.pose.bones for c in pb.constraints)
    paths = [d.data_path for d in arm.animation_data.drivers]
    assert not any("constraints" in p and con.name not in p for p in paths), paths
    fc = arm.animation_data.drivers.find(con.path_from_id("influence"))
    assert fc.driver.expression in ("ikBlend", "ikBlend * (1 - hold)"), fc.driver.expression
    assert "kit" not in {v.name for v in fc.driver.variables}
    assert abs(con.influence - 1.0) < 1e-9
    assert (t385.joint_points(arm)[-1] - goal).length < 1e-3
