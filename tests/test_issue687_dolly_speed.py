"""Alt+RMB dolly speed follows the view's width like Maya (#687): a drag across the same part of a small or a large
view is the same zoom. Perspective: distance x exp(-2 s); orthographic view or camera: width x (1 - s), with
s = (right - up) drag / view width."""

import math
from importlib import import_module
from types import SimpleNamespace

import bpy

import kit

view = import_module(kit.MODULE + ".operators.view")
view_nav = import_module(kit.MODULE + ".operators.view_nav")


def test_perspective_rule():
    d = view.dolly_distance
    assert abs(d(20.0, 120, 0, width=1175) - 20.0 * math.exp(-240 / 1175)) < 1e-9
    assert abs(d(20.0, 0, -120, width=1175) - d(20.0, 120, 0, width=1175)) < 1e-12, "down = right"
    assert abs(d(20.0, 120, 120, width=1175) - 20.0) < 1e-12, "right and up cancel"
    assert abs(d(20.0, -120, 0, width=1175) - 20.0 * math.exp(240 / 1175)) < 1e-9, "left = out"
    # the same part of the view zooms the same in a wide and a narrow view
    assert abs(d(20.0, 240, 0, width=2000) - d(20.0, 120, 0, width=1000)) < 1e-12
    assert abs(d(20.0, 120, 0, width=1175, invert=True) - d(20.0, -120, 0, width=1175)) < 1e-12


def test_orthographic_rule():
    d = view.dolly_distance
    assert abs(d(30.0, 120, 0, width=1175, ortho=True) - 30.0 * (1 - 120 / 1175)) < 1e-9
    assert abs(d(30.0, -120, 0, width=1175, ortho=True) - 30.0 * (1 + 120 / 1175)) < 1e-9
    low = d(30.0, 5000, 0, width=1000, ortho=True)
    assert 0.0 < low <= 30.0 * view_nav.DOLLY_MIN_FACTOR + 1e-12, "the width never reaches 0 or turns over"


def test_without_width_keeps_fixed_speed():
    d = view.dolly_distance
    assert abs(d(10.0, view_nav.DOLLY_PX_PER_DOUBLING, 0) - 5.0) < 1e-9


def _run_modal(ortho):
    win = bpy.context.window_manager.windows[0]
    area = max(win.screen.areas, key=lambda a: a.width * a.height)
    old_type = area.ui_type
    try:
        area.ui_type = 'VIEW_3D'
        region = next(r for r in area.regions if r.type == 'WINDOW')
        rv3d = area.spaces.active.region_3d
        rv3d.view_perspective = 'ORTHO' if ortho else 'PERSP'
        rv3d.view_distance = 10.0

        class Event:
            def __init__(self, type_, value, x, y):
                self.type, self.value, self.mouse_x, self.mouse_y = type_, value, x, y

        op = SimpleNamespace(_last=(100, 100), _drag=[0, 0], _d0=10.0, _button='RIGHTMOUSE', _camera=None,
                             _width=region.width, _ortho=ortho)
        with bpy.context.temp_override(window=win, area=area, region=region, space_data=area.spaces.active):
            for x in range(110, 200, 10):       # nine 10 px steps = one 90 px drag
                view.ALLSET_OT_dolly.modal(op, bpy.context, Event('MOUSEMOVE', 'NOTHING', x, 100))
        return rv3d.view_distance, region.width
    finally:
        area.ui_type = old_type


def test_modal_uses_view_width():
    got, w = _run_modal(False)
    assert abs(got - 10.0 * math.exp(-2 * 90 / w)) < 1e-6, (got, w)
    got, w = _run_modal(True)
    assert abs(got - 10.0 * (1 - 90 / w)) < 1e-6, (got, w)
