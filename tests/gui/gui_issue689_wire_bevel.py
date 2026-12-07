"""#689: with Wireframe on Shaded on, a selected cube with a Bevel modifier shows one selection wire colour (the lead
green) over Blender's own wire: no edge, or part of an edge, shows Blender's orange selected-object wire."""
import os
import sys
import bpy
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, setup, load_maya_layout, step, run, view3d, win, check, screenshot  # noqa: E402

C = {'shots': []}
OUT = os.path.join(os.environ.get('ALLSET_GUI_OUT') or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tmp'), 'issue689_wire')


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
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
        cube = bpy.context.object
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.subdivide(number_cuts=1)
        bpy.ops.object.mode_set(mode='OBJECT')
        mod = cube.modifiers.new("Bevel", 'BEVEL')     # a Blender Bevel modifier (Blender Modifiers... window)
        mod.width = 0.06
        mod.segments = 2
        mod.limit_method = 'ANGLE'
        C['mods'] = [(m.type, m.name) for m in cube.modifiers]
        bpy.ops.mesh.primitive_cone_add(radius1=0.6, depth=1.2, location=(1.6, 0, 0))
        cone = bpy.context.object
        for o in bpy.context.view_layer.objects:
            o.select_set(True)
        bpy.ops.view3d.view_selected()
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        cube.select_set(True)
        bpy.context.view_layer.objects.active = cube
        a, r = view3d()
        space = a.spaces.active
        space.region_3d.view_perspective = 'PERSP'
        space.region_3d.view_distance *= 1.3
        space.overlay.show_wireframes = True          # Wireframe on Shaded
        C['cone'] = cone.name
        a.tag_redraw()


def grab(name):
    path = os.path.join(OUT, name + '.png')
    screenshot(path)
    C['shots'].append(path)


@step
def shot1():
    grab('a')


@step
def shot2():
    grab('b')


@step
def shot3():
    grab('c')


@step
def smooth_on():
    from importlib import import_module
    with override():
        import_module(MODULE + ".ui.panel_menus").apply(bpy.context, "SELECTION_WIRE_AA")     # Smooth Wireframe
    view3d()[0].tag_redraw()


@step
def shot4():
    grab('d')


@step
def check_colours():
    ob = bpy.context.view_layer.objects.active
    check(f"bevel modifier added: {C['mods']}", any(t == 'BEVEL' for t, _ in C['mods']))
    a, _r = view3d()
    check("Wireframe on Shaded on", a.spaces.active.overlay.show_wireframes)
    x0, y0, w0, h0 = a.x, a.y, a.width, a.height
    from bpy_extras.view3d_utils import location_3d_to_region_2d
    _a, rg = view3d()
    dot = location_3d_to_region_2d(rg, _a.spaces.active.region_3d, ob.matrix_world.translation)
    counts = []
    for p in C['shots']:
        img = bpy.data.images.load(p)
        w, h = img.size
        px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[..., :3]
        bpy.data.images.remove(img)
        px = px[y0:y0 + h0, x0:x0 + w0].copy()     # the view only (no Outliner text)
        dx, dy = int(dot.x) + rg.x - x0, int(dot.y) + rg.y - y0
        px[max(0, dy - 6):dy + 7, max(0, dx - 6):dx + 7] = 0.0     # the origin dot is orange in Blender too
        px[:30], px[-60:] = 0.0, 0.0                               # header, gizmo strip
        r, g, b = px[..., 0], px[..., 1], px[..., 2]
        orange = int(((r > .7) & (g > .25) & (g < .65) & (b < .3) & (r - g > .25)).sum())
        green = int(((g > .8) & (r < .5) & (b > .45) & (b < .8)).sum())
        counts.append((orange, green))
    print('ISSUE689 wire counts', counts, ob.name, OUT)
    check(f"green lead wire on every redraw {counts}", all(gr > 50 for _o, gr in counts))
    check(f"no orange wire on any redraw {counts}", all(o < 15 for o, _g in counts))


run()
