"""#721: the shaded display mode (5) shows a kit material's metal: setting its Metallic / Roughness (the Attribute
Editor's Base section) changes the Solid picture of the object, without switching to 7."""
import os
import sys
from importlib import import_module

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, setup, load_maya_layout, step, run, view3d, win, check, screenshot  # noqa: E402

C = {'shots': {}}
OUT = os.path.join(os.environ.get('ALLSET_GUI_OUT') or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tmp'), 'issue721_metal')


def override():
    a, r = view3d()
    return bpy.context.temp_override(window=win(), area=a, region=r)


def bsdf():
    mat = bpy.data.materials[C['mat']]
    return next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


@step
def prepare():
    setup()
    load_maya_layout()
    os.makedirs(OUT, exist_ok=True)


@step
def scene():
    material = import_module(MODULE + ".operators.material")
    with override():
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1.0)
        ob = bpy.context.object
        bpy.ops.object.shade_smooth()
        mat = material.new_material()
        ob.data.materials.clear()
        ob.data.materials.append(mat)
        C['mat'] = mat.name
        bpy.ops.view3d.view_selected()
        bpy.ops.allset.display_mode(mode='SHADED')
        ob.select_set(False)
    a, _r = view3d()
    shading = a.spaces.active.shading
    C['shading'] = (shading.type, shading.color_type, shading.light)
    a.tag_redraw()


def grab(name):
    path = os.path.join(OUT, name + '.png')
    screenshot(path)
    C['shots'][name] = path


@step
def shot_plain():
    grab('plain')
    b = bsdf()
    b.inputs["Metallic"].default_value = 1.0          # = AE Metallic / Roughness
    b.inputs["Roughness"].default_value = 0.1
    bpy.context.view_layer.update()
    view3d()[0].tag_redraw()


@step
def shot_metal():
    grab('metal')


def view_pixels(path):
    a, _r = view3d()
    img = bpy.data.images.load(path)
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[..., :3]
    bpy.data.images.remove(img)
    return px[a.y + 40:a.y + a.height - 60, a.x:a.x + a.width]


@step
def check_shine():
    mat = bpy.data.materials[C['mat']]
    check(f"display mode 5 = Solid, Material colour, lit {C['shading']}",
          C['shading'][0] == 'SOLID' and C['shading'][1] == 'MATERIAL' and C['shading'][2] != 'FLAT')
    check(f"display metal / roughness follow the material ({mat.metallic:.2f}, {mat.roughness:.2f})",
          abs(mat.metallic - 1.0) < 1e-4 and abs(mat.roughness - 0.1) < 1e-4)
    a, b = view_pixels(C['shots']['plain']), view_pixels(C['shots']['metal'])
    diff = np.abs(a - b).max(axis=2)
    changed = int((diff > 0.08).sum())
    print('ISSUE721 metal changed px', changed, diff.max())
    check(f"the shaded picture changes with the metal ({changed} px changed)", changed > 2000)


run()
