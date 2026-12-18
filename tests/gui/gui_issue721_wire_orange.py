"""#721: with Wireframe on Shaded, a selected smooth-shaded cylinder with an inset, extruded and finely bevelled end
(close edge loops, faces seen at a slant, other objects around it) shows the lead green selection wire only: no edge,
or part of one, shows Blender's orange selected-object wire, from several views and with Smooth Wireframe."""
import math
import os
import sys
from importlib import import_module

import bpy
import numpy as np
from mathutils import Euler

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, setup, load_maya_layout, step, run, view3d, win, check, screenshot  # noqa: E402

C = {'shots': []}
OUT = os.path.join(os.environ.get('ALLSET_GUI_OUT') or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tmp'), 'issue721_wire')

# (view rotation euler, distance)
VIEWS = [((1.2, 0.0, 0.9), 3.2), ((1.45, 0.0, 1.35), 2.6), ((0.7, 0.0, 0.3), 4.0), ((1.0, 0.0, 2.0), 2.2)]


def override():
    a, r = view3d()
    return bpy.context.temp_override(window=win(), area=a, region=r)


@step
def prepare():
    setup()
    load_maya_layout()
    os.makedirs(OUT, exist_ok=True)


@step
def scene():
    with override():
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -1.5, -0.8))      # other objects around it
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0.5, 1.6, 0.4))
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.6, depth=2.0, rotation=(0, math.pi / 2, 0))
        cyl = bpy.context.object
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='DESELECT')
        bpy.ops.object.mode_set(mode='OBJECT')
        for f in cyl.data.polygons:
            f.select = f.normal.x > 0.9
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.inset(thickness=0.12)
        bpy.ops.mesh.inset(thickness=0.03)
        bpy.ops.mesh.extrude_region_shrink_fatten(TRANSFORM_OT_shrink_fatten={"value": 0.08})
        bpy.ops.mesh.inset(thickness=0.02)
        bpy.ops.object.mode_set(mode='OBJECT')
        mod = cyl.modifiers.new("Bevel", 'BEVEL')
        mod.width = 0.012
        mod.segments = 2
        mod.limit_method = 'ANGLE'
        bpy.ops.object.shade_smooth()
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        cyl.select_set(True)
        bpy.context.view_layer.objects.active = cyl
        a, _r = view3d()
        space = a.spaces.active
        space.region_3d.view_perspective = 'PERSP'
        space.region_3d.view_location = (0.9, 0, 0)
        space.overlay.show_wireframes = True          # Wireframe on Shaded
        C['name'] = cyl.name


def set_view(k):
    a, _r = view3d()
    rv3d = a.spaces.active.region_3d
    rot, dist = VIEWS[k]
    rv3d.view_rotation = Euler(rot).to_quaternion()
    rv3d.view_distance = dist
    a.tag_redraw()


def grab(name):
    path = os.path.join(OUT, name + '.png')
    screenshot(path)
    from bpy_extras.view3d_utils import location_3d_to_region_2d
    a, rg = view3d()
    ob = bpy.data.objects[C['name']]
    dot = location_3d_to_region_2d(rg, a.spaces.active.region_3d, ob.matrix_world.translation)
    C['shots'].append((path, (int(dot.x) + rg.x - a.x, int(dot.y) + rg.y - a.y)))


for _k in range(len(VIEWS)):
    def _set(k=_k):
        set_view(k)

    def _shot(k=_k):
        grab(f"v{k}")
    _set.__name__, _shot.__name__ = f"s_view{_k}", f"s_shot{_k}"
    step(_set)
    step(_shot)


@step
def smooth_on():
    with override():
        import_module(MODULE + ".ui.panel_menus").apply(bpy.context, "SELECTION_WIRE_AA")     # Smooth Wireframe
    set_view(1)


@step
def shot_smooth():
    grab('smooth')


@step
def check_colours():
    a, rg = view3d()
    x0, y0, w0, h0 = a.x, a.y, a.width, a.height
    ob = bpy.data.objects[C['name']]
    from bpy_extras.view3d_utils import location_3d_to_region_2d
    counts = []
    for p, (dx, dy) in C['shots']:
        img = bpy.data.images.load(p)
        w, h = img.size
        px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[..., :3]
        bpy.data.images.remove(img)
        px = px[y0:y0 + h0, x0:x0 + w0].copy()
        px[max(0, dy - 6):dy + 7, max(0, dx - 6):dx + 7] = 0.0     # the origin dot is orange in Blender too
        px[:30], px[-60:] = 0.0, 0.0                               # header, gizmo strip
        r, g, b = px[..., 0], px[..., 1], px[..., 2]
        orange = int(((r > .7) & (g > .25) & (g < .65) & (b < .3) & (r - g > .25)).sum())
        green = int(((g > .8) & (r < .5) & (b > .45) & (b < .8)).sum())
        counts.append((orange, green))
        ys, xs = np.nonzero((r > .7) & (g > .25) & (g < .65) & (b < .3) & (r - g > .25))
        print('ISSUE721 orange at', os.path.basename(p), list(zip(xs.tolist(), ys.tolist()))[:12])
    print('ISSUE721 wire counts', counts, ob.name, OUT)
    check(f"green lead wire in every view {counts}", all(gr > 200 for _o, gr in counts))
    check(f"no orange wire in any view {counts}", all(o < 15 for o, _g in counts))


run()
