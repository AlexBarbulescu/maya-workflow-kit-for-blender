"""#718: Blender's grid step (what grid snapping lands on) follows the Maya grid's finest lines, like Maya: Grid lines
every / Subdivisions (1 cm by default), also after Grid Options, the Preferences' Linear unit or the scene's unit
system changed them."""

from importlib import import_module

import bpy

import kit

units = import_module(kit.MODULE + ".operators.units")
grid = import_module(kit.MODULE + ".ui.maya_grid")
ow = import_module(kit.MODULE + ".operators.option_windows")
owd = import_module(kit.MODULE + ".operators.option_windows_display")


def _views():
    return [s for sc in bpy.data.screens for a in sc.areas for s in a.spaces if s.type == 'VIEW_3D']


def _setup():
    ow.store("grid_options", None)
    us = bpy.context.scene.unit_settings
    us.system, us.length_unit, us.scale_length = 'METRIC', 'CENTIMETERS', 0.01     # the Maya layout's units
    for space in _views():
        grid.set_grid(space, True)
    units.sync_grid()


def _step_bu(space):
    """Blender's finest perspective grid step in BU: ``grid_scale`` metres (feet in an imperial scene) over the
    unit scale, ``grid_scale`` BU without units (``grid_scale_unit`` is only updated when the view draws)."""
    us = bpy.context.scene.unit_settings
    if us.system == 'NONE':
        return space.overlay.grid_scale
    per = 0.3048 if us.system == 'IMPERIAL' else 1.0
    return space.overlay.grid_scale * per / (us.scale_length or 1.0)


def _check(want_cm, tag):
    want = want_cm * units.cm_unit()
    for space in _views():
        got = _step_bu(space)
        assert abs(got - want) < 1e-6 * max(1.0, want), (tag, got, want, space.overlay.grid_scale)


def test_default_is_one_centimetre():
    _setup()
    assert all(abs(s.overlay.grid_scale - 0.01) < 1e-9 for s in _views())
    _check(1.0, "default")


def test_grid_options_change_the_step():
    _setup()
    w = ow.find_path("Display/Grid")
    values = {**w.defaults(), "spacing": 10.0, "divisions": 2}
    try:
        ow.store(w.key, values)
        assert ow.run(w, bpy.context, values) == {'FINISHED'}
        _check(5.0, "lines every 10, 2 subdivisions")
    finally:
        ow.store("grid_options", None)
        units.sync_grid()
    _check(1.0, "back to the defaults")


def test_preferences_linear_unit_grows_the_step():
    _setup()
    try:
        bpy.context.scene.unit_settings.length_unit = 'METERS'
        owd.keep_grid_numbers('CENTIMETERS', 'METERS')      # what the Preferences window's Save does
        # lines every 5 m, 5 subdivisions: a 1 m step, the same as the drawn grid
        _check(100.0, "metres")
    finally:
        ow.store("grid_options", None)
        bpy.context.scene.unit_settings.length_unit = 'CENTIMETERS'
        units.sync_grid()


def test_unit_system_change():
    _setup()
    us = bpy.context.scene.unit_settings
    try:
        for system in ('NONE', 'IMPERIAL', 'METRIC'):
            us.system = system
            units._on_unit_change()          # msgbus calls it on the next event-loop pass in a GUI Blender
            _check(1.0, system)
    finally:
        us.system, us.length_unit, us.scale_length = 'METRIC', 'CENTIMETERS', 0.01
        units.sync_grid()


def test_blender_views_are_left_alone():
    _setup()
    space = _views()[0]
    grid.set_grid(space, False)
    space.overlay.show_floor = True
    space.overlay.grid_scale = 1.0
    ow.store("grid_options", {**ow.find_path("Display/Grid").defaults(), "spacing": 10.0, "divisions": 2})
    try:
        units.sync_grid()
        assert space.overlay.grid_scale == 1.0
    finally:
        ow.store("grid_options", None)
