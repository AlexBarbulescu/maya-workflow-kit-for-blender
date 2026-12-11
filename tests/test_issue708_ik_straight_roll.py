"""#708: a straight chain of 3 bones (4 joints) with an IK handle, like Maya's RP solver: it stays straight and turns
only at the start joint. Moved along the chain it doesn't turn at all (no roll about itself, so the skin bound to it
doesn't twist); moved to the side, the plane the chain had with its default pole vector turns onto pole vector x handle
direction. Chains along each axis and a slanted one. A bent chain moved straight down toward its start bends and
reaches the handle."""

from importlib import import_module

from mathutils import Vector

import kit

import test_issue385_ik_chain as t385

STRAIGHT = {
    "z": [(0, 0, -1), (0, 0, -1 / 3), (0, 0, 1 / 3), (0, 0, 1)],
    "x": [(-1, 0, 0), (-1 / 3, 0, 0), (1 / 3, 0, 0), (1, 0, 0)],
    "y": [(0, -1, 0), (0, -1 / 3, 0), (0, 1 / 3, 0), (0, 1, 0)],
    "slanted": [(-0.6, -0.3, -0.5), (-0.2, -0.1, -1 / 6), (0.2, 0.1, 1 / 6), (0.6, 0.3, 0.5)],
}


def _goals(pts):
    a, b = Vector(pts[0]), Vector(pts[-1])
    side = (b - a).orthogonal().normalized()
    return [a + (b - a) * 0.9, a + (b - a) * 0.4, b + side * 0.7, a + side * 1.5 + Vector((0.2, 0.3, 0.1))]


def test_straight_chain_turns_without_rolling():
    ik_rp = import_module(kit.MODULE + ".operators.ik_rp")
    for name, pts in STRAIGHT.items():
        cyl, arm, handle, names = t385.build(pts)
        root = arm.pose.bones[names[0]]
        rest = (arm.matrix_world @ root.bone.matrix_local).to_3x3().normalized()
        d = Vector(pts[-1]) - Vector(pts[0])
        pv = ik_rp.pole_vector(handle)
        plane = rest.inverted() @ pv.cross(d).normalized()    # the chain plane's normal, in the start joint's axes
        for i, goal in enumerate(_goals(pts)):
            t385.move_handle(handle, goal)
            got = (arm.matrix_world @ root.matrix).to_3x3().normalized()
            assert max(t385.bends(t385.joint_points(arm))) < 1e-3, (name, tuple(goal))
            if i < 2:       # along the chain: the start joint as it was
                err = max(abs(a - b) for ra, rb in zip(got, rest) for a, b in zip(ra, rb))
            else:
                want = pv.cross(goal - Vector(pts[0])).normalized()
                err = ((got @ plane) - want).length
            assert err < 1e-4, (name, i, tuple(goal), err)


def test_bent_chain_moved_straight_down_bends_and_reaches():
    _cyl, arm, handle, _names = t385.build(t385.CHAINS["clicked"])
    end = Vector(t385.CHAINS["clicked"][-1])
    for z in (0.5, 0.0, -0.4):
        goal = Vector((end.x, end.y, z))
        t385.move_handle(handle, goal)
        pts = t385.joint_points(arm)
        assert (pts[-1] - goal).length < 1e-4, (z, tuple(pts[-1]))
        assert min(t385.bends(pts)) > 20.0, (z, t385.bends(pts))
