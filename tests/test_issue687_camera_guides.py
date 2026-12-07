"""#687: Blender's camera frame and passepartout show in a view that looks through a camera only while the camera
displays its Film Gate, Resolution Gate or a safe frame (Maya draws no frame otherwise)."""

from importlib import import_module
from types import SimpleNamespace

import bpy

import kit

overscan = import_module(kit.MODULE + ".operators.camera_overscan")
menus = import_module(kit.MODULE + ".ui.panel_menus")


def _space():
    return SimpleNamespace(overlay=SimpleNamespace(show_camera_guides=True, show_camera_passepartout=True))


def test_no_gate_hides_the_frame():
    cam = bpy.data.objects.new("c687", bpy.data.cameras.new("c687"))
    cam.data.show_sensor = cam.data.show_safe_areas = False
    space = _space()
    overscan.sync_guides(space, cam)
    assert not space.overlay.show_camera_guides and not space.overlay.show_camera_passepartout


def test_each_gate_shows_the_frame():
    for name in ("sensor", "res", "safe"):
        data = bpy.data.cameras.new("g687")
        data.show_sensor = name == "sensor"
        data.show_safe_areas = name == "safe"
        data[menus.RES_GATE] = name == "res"
        space = _space()
        space.overlay.show_camera_guides = space.overlay.show_camera_passepartout = False
        overscan.sync_guides(space, bpy.data.objects.new("g687", data))
        assert space.overlay.show_camera_guides and space.overlay.show_camera_passepartout, name
