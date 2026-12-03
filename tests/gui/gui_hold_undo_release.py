"""Ctrl+Z while a Maya hold key is down (D pivot edit, X grid snap): releasing the key still ends the hold, though the
undo gave the scene new memory."""
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import check, ev, run, setup, step, view3d, win

C = {}


def override():
    area, region = view3d()
    return bpy.context.temp_override(window=win(), area=area, region=region)


def ts():
    return bpy.context.scene.tool_settings


def centre():
    area, region = view3d()
    return region.x + region.width // 2 + 120, region.y + region.height // 2 - 90


def an_undo_step():
    with override():
        bpy.ops.transform.translate('EXEC_DEFAULT', True, value=(0.25, 0.0, 0.0))


def ctrl_z():
    ev('Z', 'PRESS', ctrl=True)
    ev('Z', 'RELEASE', ctrl=True)


@step
def s_setup():
    setup()
    cube = bpy.data.objects['Cube']
    for ob in bpy.context.view_layer.objects:
        ob.select_set(ob == cube)
    bpy.context.view_layer.objects.active = cube
    with override():
        bpy.ops.wm.tool_set_by_id(name='builtin.move')
    an_undo_step()
    x, y = centre()
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
    ev('D', 'PRESS', x=x, y=y)


@step
def s_d_held():
    check('D held: pivot edit on', ts().use_transform_data_origin)
    an_undo_step()
    ctrl_z()


@step
def s_d_undone():
    ev('D', 'RELEASE')


@step
def s_d_released():
    check('Ctrl+Z during the D hold, then D released: pivot edit off', not ts().use_transform_data_origin)
    C['before'] = snap_state()
    ev('X', 'PRESS')


def snap_state():
    t = ts()
    return (t.use_snap, tuple(sorted(t.snap_elements)))


def hold_steps(key):
    @step
    def held():
        C['before'] = C.get('before', snap_state())
        check(key + ' held: snapping on', ts().use_snap)
        an_undo_step()
        ctrl_z()

    @step
    def undone():
        ev(key, 'RELEASE')

    @step
    def released():
        check('Ctrl+Z during the ' + key + ' hold, then ' + key + ' released: snapping back as before (%s)'
              % (snap_state(),), snap_state() == C['before'])
        nxt = {'X': 'C', 'C': 'V', 'V': 'J'}.get(key)
        if nxt:
            ev(nxt, 'PRESS')


for _key in ('X', 'C', 'V', 'J'):
    hold_steps(_key)


run()
