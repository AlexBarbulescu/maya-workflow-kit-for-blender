"""The kit's Move / Rotate / Scale manipulator drags put the selection back before each preview step
(operators/manip_scale.py save_state / restore): an object's channels come back as they were, Rotate Z 200 stays
200 (not -160) and Rotate X 370 stays 370, in every rotation mode."""

import math
from importlib import import_module

import bpy

import kit

ms = import_module(kit.MODULE + ".operators.manip_scale")


def _object():
    ob = bpy.data.objects.new("state_probe", None)
    bpy.context.scene.collection.objects.link(ob)
    for o in bpy.context.view_layer.objects:
        o.select_set(o is ob)
    bpy.context.view_layer.objects.active = ob
    return ob


def test_euler_channels_come_back_as_they_were():
    ob = _object()
    ob.rotation_euler = (math.radians(370), math.radians(45), math.radians(200))
    ob.location = (1, 2, 3)
    ob.scale = (2, -1, 0.5)
    state = ms.save_state(bpy.context)
    ob.rotation_euler = (0, 0, 0)
    ob.location = (0, 0, 0)
    ob.scale = (1, 1, 1)
    ms.restore(state)
    got = [round(math.degrees(v), 4) for v in ob.rotation_euler]
    assert got == [370.0, 45.0, 200.0], got
    assert tuple(ob.location) == (1, 2, 3) and tuple(ob.scale) == (2, -1, 0.5)
    bpy.data.objects.remove(ob)


def test_quaternion_and_axis_angle():
    ob = _object()
    ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = (-1, 0, 0, 0)          # the same turn as (1, 0, 0, 0), kept as it is
    state = ms.save_state(bpy.context)
    ob.rotation_quaternion = (1, 0, 0, 0)
    ms.restore(state)
    assert tuple(ob.rotation_quaternion) == (-1, 0, 0, 0)
    ob.rotation_mode = 'AXIS_ANGLE'
    ob.rotation_axis_angle = (math.radians(400), 0, 0, 1)
    state = ms.save_state(bpy.context)
    ob.rotation_axis_angle = (0, 0, 1, 0)
    ms.restore(state)
    assert abs(ob.rotation_axis_angle[0] - math.radians(400)) < 1e-6
    bpy.data.objects.remove(ob)
