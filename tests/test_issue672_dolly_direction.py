"""#672: an Alt+RMB dolly zooms in with a drag right or down and out with a drag left or up, like Maya, so a
diagonal drag down-right zooms in and a drag up-right does nothing. The 3D View, the camera / orthographic width
dolly and the UV / Image Editor share the rule."""

from importlib import import_module

import kit

view = import_module(kit.MODULE + ".operators.view")


def test_3d_dolly_directions():
    d = view.dolly_distance
    assert d(10.0, 120, 0) < 10.0, "right = in"
    assert d(10.0, 0, -120) < 10.0, "down = in"
    assert d(10.0, -120, 0) > 10.0, "left = out"
    assert d(10.0, 0, 120) > 10.0, "up = out"
    assert d(10.0, 120, -120) < d(10.0, 120, 0), "down-right zooms in more than right alone"
    assert abs(d(10.0, 120, 120) - 10.0) < 1e-9, "up-right cancels"
    assert abs(d(10.0, -120, -120) - 10.0) < 1e-9, "down-left cancels"
    assert abs(d(10.0, 0, -120) - d(10.0, 120, 0)) < 1e-9, "down and right are the same step"


def test_3d_dolly_invert_reverses_both_axes():
    d = view.dolly_distance
    assert d(10.0, 120, 0, invert=True) > 10.0 and d(10.0, 0, -120, invert=True) > 10.0
    assert d(10.0, 0, 120, invert=True) < 10.0
    assert abs(d(10.0, 120, 120, invert=True) - 10.0) < 1e-9


def test_2d_dolly_agrees_with_3d():
    f2 = view.dolly_2d_factor
    d = view.dolly_distance
    for dx, dy in ((120, 0), (0, -120), (-120, 0), (0, 120), (90, -30), (40, 70)):
        assert abs(f2(dx, dy) - 1.0 / d(1.0, dx, dy)) < 1e-9, (dx, dy)
        assert abs(view.dolly_zoom_factor(dx, dy) - f2(dx, dy)) < 1e-9, (dx, dy)
