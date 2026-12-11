"""#674: the UV Editor grid runs from -10 to 10 over the whole view, like Maya: faint 0.1 lines while they are far
enough apart, dark whole-tile lines, blue axes with the first half unit red (U) / green (V), and the values along the
axes with a step that follows the zoom."""

from importlib import import_module

import bpy
import numpy as np

import kit

grid = import_module(kit.MODULE + ".ui.uv_grid")


def test_values_stay_inside_the_grid():
    assert list(grid.values(-0.25, 0.31, 0.1)) == [-0.2, -0.1, 0.0, 0.1, 0.2, 0.3]
    v = grid.values(-50.0, 50.0, 1.0)
    assert v[0] == -10.0 and v[-1] == 10.0 and len(v) == 21
    assert len(grid.values(11.0, 20.0, 1.0)) == 0
    f = grid.fine_values(0.0, 1.0)
    assert len(f) == 9 and 0.0 not in f and 1.0 not in f


def test_lines_on_whole_pixels():
    """A 1 px grid line covers one pixel row (centred on it), a 2 px axis line two (between them), at any zoom."""
    pts = np.array([[10.3, 4.0], [10.3, 90.7], [0.0, 55.5]])
    assert grid.snap_px(pts, 1.0).tolist() == [[10.5, 4.5], [10.5, 90.5], [0.5, 55.5]]
    assert grid.snap_px(pts, 2.0).tolist() == [[10.0, 4.0], [10.0, 91.0], [0.0, 56.0]]
    assert grid.snap_px(pts, 1.25).tolist() == grid.snap_px(pts, 1.0).tolist(), "1.25 px draws like 1 px"


def test_segments_zoomed_in_and_out():
    near = grid.segments((-0.5, -0.5, 1.5, 1.5), np.array([400.0, 400.0]))
    assert len(near["fine"]) == 2 * 19                 # 0.1 lines between the whole ones, both directions
    assert len(near["whole"]) == 2 * 1                 # u = 1 and v = 1 (0 is the axis)
    assert len(near["axis"]) == 2
    assert np.allclose(near["u"], [((0.0, 0.0), (0.5, 0.0))]) and np.allclose(near["v"], [((0.0, 0.0), (0.0, 0.5))])
    # zoomed out: 0.1 lines would be 3 px apart -> left out; whole lines stop at -10 / 10
    far = grid.segments((-30.0, -30.0, 30.0, 30.0), np.array([30.0, 30.0]))
    assert len(far["fine"]) == 0
    assert len(far["whole"]) == 2 * 20
    assert far["whole"][:, :, 0].min() == -10.0 and far["whole"][:, :, 1].max() == 10.0
    # the origin outside the view: no axes, no red / green part
    away = grid.segments((2.0, 2.0, 3.0, 3.0), np.array([500.0, 500.0]))
    assert len(away["axis"]) == 0 and len(away["u"]) == 0 and len(away["v"]) == 0 and len(away["whole"]) == 4
    # the view entirely outside the grid
    out = grid.segments((20.0, 20.0, 30.0, 30.0), np.array([100.0, 100.0]))
    assert all(len(s) == 0 for s in out.values())


def test_label_step_follows_the_zoom():
    widest = 20.0
    assert grid.label_step(400.0, widest) == 0.1
    assert grid.label_step(100.0, widest) == 0.5
    assert grid.label_step(40.0, widest) == 1.0
    assert grid.label_step(8.0, widest) == 5.0
    assert grid.label_step(1.0, widest) == 10.0
    assert grid.label_text(0.5, 0.1) == "0.5" and grid.label_text(-0.0, 0.1) == "0.0"
    assert grid.label_text(-3.0, 1.0) == "-3" and grid.label_text(10.0, 5.0) == "10"


def test_draw_handler_registered_before_the_distortion_fill():
    assert len(grid._handle) == 1
    ui = import_module(kit.MODULE + ".ui")
    names = [m.__name__.rsplit(".", 1)[-1] for m in ui._modules]
    assert names.index("uv_grid") < names.index("uv_distortion") < names.index("uv_display")
