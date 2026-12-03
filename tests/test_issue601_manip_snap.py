"""#601: the snapping the kit's Move manipulator drag does itself (operators/manip_move.py), pure parts.

Which scene snapping the drag takes over (held keys / Status Line buttons, Ctrl inverting them), where an edge line
meets the handle's axis or plane (C), the grid levels of an axis-aligned orthographic view and the rounding of a
move in whole steps along a turned handle frame (J / X). The real drags: tests/gui/gui_issue601_axis_line.py."""

import math
from importlib import import_module
from types import SimpleNamespace

from mathutils import Matrix, Vector

import kit

mm = import_module(kit.MODULE + ".operators.manip_move")


def close(a, b, tol=1e-6):
    return (Vector(a) - Vector(b)).length <= tol


def _ts(use_snap=False, elements=('INCREMENT',), translate=True, align=False):
    return SimpleNamespace(use_snap=use_snap, snap_elements=set(elements), use_snap_translate=translate,
                           use_snap_align_rotation=align)


def test_snap_kinds():
    assert mm.snap_kinds(_ts()) == set()
    assert mm.snap_kinds(_ts(True, ('VERTEX',))) == {"point"}
    assert mm.snap_kinds(_ts(True, ('EDGE', 'GRID'))) == {"curve", "grid"}
    # Ctrl inverts the scene snapping, as in Blender's move
    assert mm.snap_kinds(_ts(False, ('INCREMENT',)), ctrl=True) == {"step"}
    assert mm.snap_kinds(_ts(True, ('VERTEX',)), ctrl=True) == set()
    # snapping off for moves: Ctrl gives step snapping
    assert mm.snap_kinds(_ts(True, ('VERTEX',), translate=False)) == set()
    assert mm.snap_kinds(_ts(False, ('VERTEX',), translate=False), ctrl=True) == {"step"}
    # kinds and options only Blender's move has: its own move
    assert mm.snap_kinds(_ts(True, ('FACE_PROJECT',))) is None
    assert mm.snap_kinds(_ts(True, ('VERTEX', 'EDGE_MIDPOINT'))) is None
    assert mm.snap_kinds(_ts(True, ('VERTEX',), align=True)) is None


def test_edge_meets_axis_and_plane():
    c = Vector((1, 2, 3))
    # a vertical edge line at x = 5, y = 4 meets the X axis through c at x = 5
    assert close(mm.axis_meets_line(c, Vector((1, 0, 0)), Vector((5, 4, 0)), Vector((0, 0, 1))), (4, 0, 0))
    assert mm.axis_meets_line(c, Vector((1, 0, 0)), Vector((5, 4, 0)), Vector((2, 0, 0))) is None
    # the line through (5, 4, 0) along (0, 1, 1) crosses the plane z = 3 at (5, 7, 3)
    assert close(mm.line_meets_plane(c, Vector((0, 0, 1)), Vector((5, 4, 0)), Vector((0, 1, 1))), (4, 5, 0))
    assert mm.line_meets_plane(c, Vector((0, 0, 1)), Vector((5, 4, 0)), Vector((1, 0, 0))) is None


def test_ortho_grid_levels():
    def view(width, zoom, system='METRIC', scale=0.01, grid=1.0, sub=10):
        scene = SimpleNamespace(unit_settings=SimpleNamespace(system=system, scale_length=scale))
        space = SimpleNamespace(overlay=SimpleNamespace(grid_scale=grid, grid_subdivisions=sub))
        rv3d = SimpleNamespace(window_matrix=Matrix(((zoom, 0, 0, 0), (0, zoom, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))))
        return scene, space, SimpleNamespace(width=width), rv3d
    # metric, cm scene: the levels are 1 mm, 1 cm, 10 cm, 1 m ... in scene lengths (0.1, 1, 10, 100 ...)
    # 1000 px wide, 100 scene units across (zoom 0.02): the first level over 12 / (1000 * 0.02) = 0.6 -> 1 cm
    assert abs(mm.view_grid_step(*view(1000, 0.02)) - 1.0) < 1e-9
    # zoomed in ten times: the 1 mm level; zoomed out ten times: the 10 cm level
    assert abs(mm.view_grid_step(*view(1000, 0.2)) - 0.1) < 1e-9
    assert abs(mm.view_grid_step(*view(1000, 0.002)) - 10.0) < 1e-9
    # no unit system: grid / subdivisions^3 upwards
    assert abs(mm.view_grid_step(*view(1000, 0.2, system='NONE', scale=1.0)) - 0.1) < 1e-9
    # zoomed out past every level: the largest one
    assert abs(mm.view_grid_step(*view(1000, 1e-9)) - 100000.0) < 1e-6


def test_step_and_grid_rounding_on_a_turned_frame():
    turn = Matrix.Rotation(math.radians(30), 3, 'Z')
    axis = turn.col[0]
    # 2.3 along the turned X axis -> 2 whole steps along it
    assert close(mm.step_offset(axis * 2.3, Vector(), turn, 1.0, False), axis * 2.0)
    # absolute: the move in whole steps, the pivot (0.4 along) put onto that grid as well: 0.4 + 2 - 0.4
    centre = turn @ Vector((0.4, 0.0, 0.0))
    got = mm.step_offset(axis * 2.3, centre, turn, 1.0, True, lambda v: axis * v.dot(axis))
    assert close(turn.inverted() @ (centre + got), (2.0, 0.0, 0.0))
    # grid (X): the pivot onto the world grid point nearest where it goes, kept on the axis
    got = mm.grid_offset(axis * 2.3, Vector(), 1.0, lambda v: axis * v.dot(axis))
    want = Vector((round(axis.x * 2.3), round(axis.y * 2.3), 0)).dot(axis) * axis
    assert close(got, want)
