"""The kit's Rotate ring drag (operators/manip_rotate.py), pure parts: the mouse turn around the pivot with Blender's
rotate sign, which way an axis faces the viewer, the step rounding and which scene snapping the drag does itself.
The real drags: tests/gui/gui_rotate_ring_drag.py."""

import math
from importlib import import_module
from types import SimpleNamespace

from mathutils import Matrix, Vector

import kit

mr = import_module(kit.MODULE + ".operators.manip_rotate")


def test_sweep():
    c = (100.0, 100.0)
    # a quarter turn counter-clockwise on screen (y up) counts negative, as Blender's rotate counts it
    assert abs(mr.sweep((200, 100), (100, 200), c) + math.pi / 2) < 1e-9
    assert abs(mr.sweep((100, 200), (200, 100), c) - math.pi / 2) < 1e-9
    assert mr.sweep((100, 100), (200, 100), c) is None
    assert abs(mr.sweep((150, 100), (300, 100), c)) < 1e-9


def test_facing():
    persp = SimpleNamespace(view_matrix=Matrix.Translation((0, 0, -10)), is_perspective=True)
    assert mr.facing(persp, Vector(), Vector((0, 0, 1)))       # the eye is at +Z
    assert not mr.facing(persp, Vector(), Vector((0, 0, -1)))
    ortho = SimpleNamespace(view_matrix=Matrix.Rotation(math.pi / 2, 4, 'X'), is_perspective=False)
    view_z = ortho.view_matrix.inverted().col[2].to_3d()
    assert mr.facing(ortho, Vector(), view_z)
    assert not mr.facing(ortho, Vector(), -view_z)


def test_step_angle():
    s = math.radians(15)
    assert abs(mr.step_angle(math.radians(22), s) - math.radians(15)) < 1e-9
    assert abs(mr.step_angle(math.radians(23), s) - math.radians(30)) < 1e-9
    assert abs(mr.step_angle(math.radians(-8), s) - math.radians(-15)) < 1e-9
    assert mr.step_angle(0.3, 0.0) == 0.3


def _ts(use_snap=False, elements=('INCREMENT',), rotate=True, align=False):
    return SimpleNamespace(use_snap=use_snap, snap_elements=set(elements), use_snap_rotate=rotate,
                           use_snap_align_rotation=align)


def test_snap_kinds():
    assert mr.snap_kinds(_ts()) == set()
    assert mr.snap_kinds(_ts(True)) == {"step"}
    assert mr.snap_kinds(_ts(True), ctrl=True) == set()
    assert mr.snap_kinds(_ts(False), ctrl=True) == {"step"}
    # snapping off for rotations: J / the Status Line don't step it, Ctrl does
    assert mr.snap_kinds(_ts(True, rotate=False)) == set()
    assert mr.snap_kinds(_ts(False, rotate=False), ctrl=True) == {"step"}
    # a point snap turns Blender's rotate towards the point: the drag leaves it to Blender's rotate
    assert mr.snap_kinds(_ts(True, ('VERTEX',))) == {"point"}
    assert mr.snap_kinds(_ts(True, ('FACE_PROJECT',))) is None
    assert mr.snap_kinds(_ts(True, align=True)) is None
