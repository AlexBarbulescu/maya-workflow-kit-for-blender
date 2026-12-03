"""The UV Toolkit's Pivot puts the UV Editor's 2D cursor on the picked point of the selected UVs, and the UV Editor's
Rotate turns them about that point, with the UV Editor's Pixel Coordinates off (Blender's 0 - 1 UVs) and on."""

import math
import os
import sys
from importlib import import_module

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, load_maya_layout, run, setup, step  # noqa: E402

C = {}


def mod(name):
    return import_module(MODULE + name)


def uv_window():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == 'IMAGE_EDITOR' and a.ui_type == 'UV':
                return w, a, next(r for r in a.regions if r.type == 'WINDOW')
    return None, None, None


def in_uv(fn):
    w, a, r = uv_window()
    with bpy.context.temp_override(window=w, area=a, region=r):
        return fn()


def bm():
    return bmesh.from_edit_mesh(bpy.data.objects[C["grid"]].data)


def picked_uvs():
    b = bm()
    lay = b.loops.layers.uv.active
    return [Vector(l[lay].uv) for f in b.faces if f.select for l in f.loops]


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_grid():
    from sim import view3d
    area, r = view3d()
    with bpy.context.temp_override(window=bpy.context.window_manager.windows[0], area=area, region=r):
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=4, y_subdivisions=4, size=2.0)
        C["grid"] = bpy.context.active_object.name
        bpy.ops.object.mode_set(mode='EDIT')
    mod(".switch").append_workspace(bpy.context.window_manager.windows[0], "UV Editing")


@step
def s_wait_ws():
    pass


def case(pixels):
    @step
    def s_case():
        _w, a, _r = uv_window()
        space = a.spaces.active
        space.uv_editor.show_pixel_coords = pixels
        ts = bpy.context.scene.tool_settings
        ts.use_uv_select_sync = True
        ts.mesh_select_mode = (False, False, True)
        b = bm()
        for el in (*b.verts, *b.edges, *b.faces):
            el.select = False
        b.faces.ensure_lookup_table()
        b.faces[5].select = True
        b.select_flush_mode()
        bmesh.update_edit_mesh(bpy.data.objects[C["grid"]].data)
        before = picked_uvs()
        lo = Vector((min(p.x for p in before), min(p.y for p in before)))
        in_uv(lambda: bpy.ops.allset.uv_pivot(position='BOTTOM_LEFT'))
        tag = "pixel coordinates" if pixels else "0 - 1 coordinates"
        got = Vector(mod(".operators.uv_transform").cursor_uv(space))
        check(f"{tag}: the Pivot is on the selection's corner ({tuple(got)} vs {tuple(lo)})", (got - lo).length < 1e-5)
        check(f"{tag}: the Pivot Point is the 2D cursor", space.pivot_point == 'CURSOR')
        in_uv(lambda: bpy.ops.transform.rotate(value=math.radians(30), orient_axis='Z'))
        after = picked_uvs()
        moved = max((p - q).length for p, q in zip(after, before))
        kept = max(abs((p - lo).length - (q - lo).length) for p, q in zip(after, before))
        check(f"{tag}: Rotate turns the UVs ({moved:.4f}) about the Pivot (distance change {kept:.7f})",
              0.0 < moved < 1.0 and kept < 1e-5)
        in_uv(lambda: bpy.ops.transform.rotate(value=math.radians(-30), orient_axis='Z'))
        space.pivot_point = 'BOUNDING_BOX_CENTER'


case(False)
case(True)


run()
