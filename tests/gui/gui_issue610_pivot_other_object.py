"""#610: with D held, a click on a vertex, edge or face of ANOTHER (unselected) object snaps the selected object's
pivot there (object mode) or the component pivot (component mode); the pre-selection highlight shows that component;
the selection never changes. The picked frame: X = the surface normal, Y = along the edge."""
import math
import os
import sys
from importlib import import_module

import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, run, screenshot, setup, step, view3d, win

C = {}
OUT = os.environ.get("ALLSET_GUI_OUT", "")


def mod(name):
    return import_module(MODULE + '.' + name)


def override():
    area, region = view3d()
    return bpy.context.temp_override(window=win(), area=area, region=region)


def screen(point):
    area, region = view3d()
    xy = location_3d_to_region_2d(region, area.spaces.active.region_3d, Vector(point))
    return region.x + round(xy.x), region.y + round(xy.y)


def hover(point):
    x, y = screen(point)
    ev('MOUSEMOVE', 'NOTHING', x=x - 2, y=y)
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
    return x, y


def click(point, shift=False, ctrl=False):
    x, y = hover(point)
    ev('LEFTMOUSE', 'PRESS', x=x, y=y, shift=shift, ctrl=ctrl)
    ev('LEFTMOUSE', 'RELEASE', x=x, y=y, shift=shift, ctrl=ctrl)


def picked_at(point):
    area, region = view3d()
    x, y = screen(point)
    with override():
        target = mod('operators.preselect').pick(bpy.context, region, area.spaces.active.region_3d,
                                                  (x - region.x, y - region.y))
    if target is None:
        return None
    ob = next(o for o in bpy.context.view_layer.objects if o.as_pointer() == target[0])
    return ob.name, target[1], target[2]


def cube():
    return bpy.data.objects['Cube']


def other():
    return bpy.data.objects['Other']


def pivot_frame():
    with override():
        return mod('operators.pivot').axes_for(cube())


def near(a, b, eps=1e-4):
    return (Vector(a) - Vector(b)).length < eps


def world_cube():
    return [cube().matrix_world @ v.co for v in cube().data.vertices]


def reset_object_pivot():
    with override():
        bpy.ops.allset.reset_pivot('EXEC_DEFAULT', True)      # its own undo step, like a menu click


# an 8-sided cylinder lying along world Y; its -Y cap faces the default view
CAP = Vector((1.0, -5.0, 0.0))


@step
def s_setup():
    setup()
    for ob in list(bpy.context.view_layer.objects):
        if ob.name != 'Cube':
            ob.hide_set(True)
    with override():
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=2.0, depth=2.0, location=(1.0, -4.0, 0.0),
                                            rotation=(math.pi / 2, 0.0, 0.0))
    bpy.context.active_object.name = 'Other'
    for ob in bpy.context.view_layer.objects:
        ob.select_set(ob.name == 'Cube')
    bpy.context.view_layer.objects.active = cube()
    with override():
        bpy.ops.wm.tool_set_by_id(name='builtin.move')
    rv3d = view3d()[0].spaces.active.region_3d
    rv3d.view_location = (0.5, -2.5, 0.0)
    rv3d.view_distance = 13.0
    C['world'] = world_cube()
    # Blender's cylinder: the -Y cap is the face whose normal is -Y
    me = other().data
    mw = other().matrix_world
    cap = next(p for p in me.polygons if (mw.to_3x3() @ p.normal).normalized().dot(Vector((0, -1, 0))) > 0.99)
    C['cap_centre'] = mw @ cap.center
    first = cap.loop_indices[0]
    a, b = me.loops[first].vertex_index, me.loops[first + 1].vertex_index
    C['cap_first_edge'] = (mw.to_3x3() @ (me.vertices[b].co - me.vertices[a].co)).normalized()
    # the cap vertex nearest the view, and the cap edge after it
    eye = rv3d.view_matrix.inverted().translation
    vs = [mw @ me.vertices[i].co for i in cap.vertices]
    k = min(range(len(vs)), key=lambda i: (vs[i] - eye).length)
    C['vtx'] = vs[k]
    C['edge_mid'] = (vs[k] + vs[(k + 1) % len(vs)]) / 2
    ev('D', 'PRESS', x=screen(CAP)[0], y=screen(CAP)[1])


@step
def s_hover_other():
    check('D held: object pivot edit on', bpy.context.tool_settings.use_transform_data_origin)
    p = C["cap_centre"] + Vector((0.5, 0.0, 0.6))
    C['cap_click'] = p
    hover(p)
    got = picked_at(p)
    check('D held: the pre-selection finds the other object\'s face (%s)' % (got,),
          got is not None and got[0] == 'Other' and got[1] == 'FACE')
    if OUT:
        screenshot(os.path.join(OUT, 'issue610_hover.png'))


@step
def s_click_face():
    gz = mod('operators.preselect').gizmo()
    target = getattr(gz, 'target', None)
    check('D held: the pre-selection highlight is on the other object\'s face (%s)' % (target,),
          target is not None and target[0] == other().as_pointer() and target[1] == 'FACE')
    click(C['cap_click'])


@step
def s_face():
    check('click on the other object\'s face: pivot on its centre (%s)' % (tuple(cube().matrix_world.translation),),
          near(cube().matrix_world.translation, C['cap_centre']))
    frame = pivot_frame()
    check('face frame: X = the face normal (%s)' % (tuple(frame.col[0]),), near(frame.col[0], (0, -1, 0), 1e-3))
    check('face frame: Y = the face\'s first edge', near(frame.col[1], C['cap_first_edge'], 1e-3))
    check('selection unchanged (only the Cube, active)',
          cube().select_get() and not other().select_get() and bpy.context.view_layer.objects.active == cube())
    check('geometry and channels unchanged', all(near(a, b) for a, b in zip(C['world'], world_cube()))
          and cube().location.length < 1e-6 and Vector(cube().rotation_euler).length < 1e-6)
    reset_object_pivot()


@step
def s_click_vertex():
    got = picked_at(C['vtx'])
    check('the other object\'s vertex is picked (%s)' % (got,), got is not None and got[:2] == ('Other', 'VERT'))
    click(C['vtx'])


@step
def s_vertex():
    check('click on the other object\'s vertex: pivot on it', near(cube().matrix_world.translation, C['vtx']))
    reset_object_pivot()


@step
def s_click_edge():
    got = picked_at(C['edge_mid'])
    check('the other object\'s edge is picked (%s)' % (got,), got is not None and got[:2] == ('Other', 'EDGE'))
    click(C['edge_mid'])


@step
def s_edge():
    check('click on the other object\'s edge: pivot on its midpoint', near(cube().matrix_world.translation, C['edge_mid']))
    reset_object_pivot()


@step
def s_shift_vertex():
    click(C['vtx'], shift=True)


@step
def s_shift():
    check('Shift+click: position only', near(cube().matrix_world.translation, C['vtx'])
          and near(pivot_frame().col[0], (1, 0, 0), 1e-4))
    reset_object_pivot()
    click(C['cap_click'], ctrl=True)


@step
def s_ctrl():
    check('Ctrl+click: orientation only', near(cube().matrix_world.translation, (0, 0, 0))
          and near(pivot_frame().col[0], (0, -1, 0), 1e-3))
    reset_object_pivot()
    # press on the cap and drag over the cylinder's side: the pivot slides over the surface under the mouse
    a = screen(C['cap_click'])
    b = screen(Vector((1.0, -3.5, 1.9)))         # on the side, between the two caps
    C['slide_path'] = []
    ev('MOUSEMOVE', 'NOTHING', x=a[0], y=a[1])
    ev('LEFTMOUSE', 'PRESS', x=a[0], y=a[1])
    for i in range(1, 13):
        ev('MOUSEMOVE', 'NOTHING', x=round(a[0] + (b[0] - a[0]) * i / 12), y=round(a[1] + (b[1] - a[1]) * i / 12))
    ev('LEFTMOUSE', 'RELEASE', x=b[0], y=b[1])


def on_cylinder(p):
    """On the 8-sided cylinder's surface: a cap plane, or between its side faces' planes and its vertices."""
    radial = math.hypot(p.x - 1.0, p.z)
    on_cap = abs(abs(p.y + 4.0) - 1.0) < 1e-4 and radial <= 2.0 + 1e-4
    on_side = -5.0 - 1e-4 <= p.y <= -3.0 + 1e-4 and 2.0 * math.cos(math.pi / 8) - 1e-4 <= radial <= 2.0 + 1e-4
    return on_cap or on_side


@step
def s_slid():
    p = cube().matrix_world.translation.copy()
    check('drag: the pivot slid off the cap onto the side (%s)' % (tuple(round(v, 3) for v in p),),
          on_cylinder(p) and p.y > -4.9)
    x = pivot_frame().col[0]
    check('drag: X follows the side\'s normal (%s)' % (tuple(round(v, 3) for v in x),),
          abs(x.y) < 1e-3 and x.z > 0.5)
    check('drag: selection unchanged', cube().select_get() and not other().select_get())
    C['slid'] = p
    ev('Z', 'PRESS', ctrl=True)
    ev('Z', 'RELEASE', ctrl=True)


@step
def s_slide_undo():
    check('one Ctrl+Z undoes the whole slide (%s)' % (tuple(cube().matrix_world.translation),),
          near(cube().matrix_world.translation, (0, 0, 0)) and near(pivot_frame().col[0], (1, 0, 0), 1e-4))
    # grab the Z arrow where the orientation rings cross it: the arrow moves the pivot, the rings don't turn it
    area, region = view3d()
    rv3d = area.spaces.active.region_3d
    manipulator = mod('ui.manipulator')
    scale = bpy.context.preferences.system.ui_scale
    length_px = manipulator.ARROW_PX * bpy.context.preferences.view.gizmo_size / 75.0 * scale * manipulator.SIZE[0]
    c = location_3d_to_region_2d(region, rv3d, Vector((0, 0, 0)))
    t = location_3d_to_region_2d(region, rv3d, Vector((0, 0, 0.5)))
    d = (t - c).normalized()
    at = c + d * length_px * manipulator.PIVOT_RING_R
    x, y = region.x + round(at.x), region.y + round(at.y)
    ev('MOUSEMOVE', 'NOTHING', x=x - 1, y=y)
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
    ev('LEFTMOUSE', 'PRESS', x=x, y=y)
    for i in range(1, 9):
        ev('MOUSEMOVE', 'NOTHING', x=round(x + d.x * 5 * i), y=round(y + d.y * 5 * i))
    ev('LEFTMOUSE', 'RELEASE')


@step
def s_arrow_grab():
    p = cube().matrix_world.translation
    frame = pivot_frame()
    check('Z arrow grabbed at the rings: the pivot moved up Z (%s)' % (tuple(round(v, 3) for v in p),),
          p.z > 0.05 and abs(p.x) < 1e-4 and abs(p.y) < 1e-4)
    check('... and its orientation did not turn (%s)' % (tuple(round(v, 3) for v in frame.col[0]),),
          near(frame.col[0], (1, 0, 0), 1e-4) and near(frame.col[2], (0, 0, 1), 1e-4))
    reset_object_pivot()
    # the same slide with Esc half-way: Maya goes on sliding until the button is let go
    a = screen(C['cap_click'])
    b = screen(Vector((1.0, -3.5, 1.9)))
    ev('MOUSEMOVE', 'NOTHING', x=a[0], y=a[1])
    ev('LEFTMOUSE', 'PRESS', x=a[0], y=a[1])
    for i in range(1, 13):
        if i == 6:
            ev('ESC', 'PRESS')
            ev('ESC', 'RELEASE')
        ev('MOUSEMOVE', 'NOTHING', x=round(a[0] + (b[0] - a[0]) * i / 12), y=round(a[1] + (b[1] - a[1]) * i / 12))
    ev('LEFTMOUSE', 'RELEASE', x=b[0], y=b[1])


@step
def s_esc_slide():
    p = cube().matrix_world.translation.copy()
    check('Esc during the slide: the pivot slid on to where the button was let go (%s, without Esc %s)'
          % (tuple(round(v, 3) for v in p), tuple(round(v, 3) for v in C['slid'])), near(p, C['slid'], 1e-3))
    check('Esc during the slide: still editing the pivot', bpy.context.tool_settings.use_transform_data_origin)
    reset_object_pivot()
    ev('D', 'RELEASE')


@step
def s_released():
    check('D released: pivot edit off', not bpy.context.tool_settings.use_transform_data_origin)
    check('the other object never moved', near(other().matrix_world.translation, (1, -4, 0)))
    # component mode: the face pivot snaps to the other object too
    with override():
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.wm.tool_set_by_id(name='builtin.move')
    x, y = screen(CAP)
    ev('D', 'PRESS', x=x, y=y)


@step
def s_component_hover():
    hold = mod('operators.hold')
    check('component D held: pivot edit on', hold.COMPONENT.on)
    got = picked_at(C['cap_click'])
    check('component mode: the other object\'s face is picked (%s)' % (got,),
          got is not None and got[:2] == ('Other', 'FACE'))
    click(C['cap_click'])


@step
def s_component_click():
    cursor = bpy.context.scene.cursor
    check('component pivot on the other object\'s face centre (%s)' % (tuple(cursor.location),),
          near(cursor.location, C['cap_centre']))
    check('component pivot X = the face normal', near(cursor.matrix.to_3x3().col[0], (0, -1, 0), 1e-3))
    check('still editing the Cube only', bpy.context.edit_object == cube() and other().mode == 'OBJECT')
    ev('D', 'RELEASE')


@step
def s_done():
    with override():
        bpy.ops.object.mode_set(mode='OBJECT')


run()
