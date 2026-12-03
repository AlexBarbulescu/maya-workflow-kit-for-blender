"""Object mode with the Select tool: D / Insert have no pivot edit (like Maya and like component mode), so D held + a
click on another object selects it."""
import os
import sys

import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import check, ev, run, setup, step, tap, view3d, win

C = {}


def override():
    area, region = view3d()
    return bpy.context.temp_override(window=win(), area=area, region=region)


def screen(point):
    area, region = view3d()
    xy = location_3d_to_region_2d(region, area.spaces.active.region_3d, Vector(point))
    return region.x + round(xy.x), region.y + round(xy.y)


@step
def s_setup():
    setup()
    for ob in list(bpy.context.view_layer.objects):
        if ob.name != 'Cube':
            ob.hide_set(True)
    with override():
        bpy.ops.mesh.primitive_uv_sphere_add(location=(0.0, -4.0, 0.0))
    bpy.context.active_object.name = 'Other'
    cube = bpy.data.objects['Cube']
    for ob in bpy.context.view_layer.objects:
        ob.select_set(ob == cube)
    bpy.context.view_layer.objects.active = cube
    with override():
        bpy.ops.wm.tool_set_by_id(name='builtin.select_box')
    rv3d = view3d()[0].spaces.active.region_3d
    rv3d.view_location = (0.0, -2.0, 0.0)
    rv3d.view_distance = 13.0
    x, y = screen((0.0, -4.0, 0.0))
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
    ev('D', 'PRESS', x=x, y=y)


@step
def s_held():
    check('Select tool + D held: no pivot edit', not bpy.context.tool_settings.use_transform_data_origin)
    x, y = screen((0.0, -4.0, 0.0))
    ev('LEFTMOUSE', 'PRESS', x=x, y=y)
    ev('LEFTMOUSE', 'RELEASE', x=x, y=y)


@step
def s_clicked():
    ev('D', 'RELEASE')
    cube, other = bpy.data.objects['Cube'], bpy.data.objects['Other']
    check('the click selects the other object', other.select_get() and not cube.select_get())
    check('the cube\'s pivot did not move', cube.matrix_world.translation.length < 1e-6)
    x, y = screen((3.0, 3.0, 0.0))
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
    tap('INSERT')


@step
def s_insert():
    check('Select tool + Insert: no pivot edit', not bpy.context.tool_settings.use_transform_data_origin)
    with override():
        bpy.ops.wm.tool_set_by_id(name='builtin.move')
    tap('INSERT')


@step
def s_move_insert():
    check('Move tool + Insert: pivot edit on', bpy.context.tool_settings.use_transform_data_origin)
    tap('INSERT')


@step
def s_off():
    check('Insert again: off', not bpy.context.tool_settings.use_transform_data_origin)


run()
