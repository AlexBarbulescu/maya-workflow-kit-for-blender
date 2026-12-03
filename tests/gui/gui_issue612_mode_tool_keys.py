"""In a real UI: the Maya keys C (snap to curves, held) and D (pivot, held) never switch the 3D View's tool to the
Cursor or Annotate tool, in curve edit mode and in the paint modes too (there a following drag would draw an
annotation or move the 3D cursor instead of selecting or painting)."""

import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import check, ev, run, setup, step, view3d, win  # noqa: E402

C = {}
CASES = (("curve", 'EDIT_CURVE', ("D",)), ("mesh", 'PAINT_WEIGHT', ("C", "D")), ("mesh", 'PAINT_VERTEX', ("D",)),
         ("mesh", 'PAINT_TEXTURE', ("D",)))
MODE_SET = {'EDIT_CURVE': 'EDIT', 'PAINT_WEIGHT': 'WEIGHT_PAINT', 'PAINT_VERTEX': 'VERTEX_PAINT',
            'PAINT_TEXTURE': 'TEXTURE_PAINT'}


def override():
    area, region = view3d()
    return bpy.context.temp_override(window=win(), area=area, region=region)


def centre():
    _area, r = view3d()
    return r.x + r.width // 2, r.y + r.height // 2


def tool(mode):
    with override():
        t = bpy.context.workspace.tools.from_space_view3d_mode(mode, create=False)
    return t.idname if t else ""


@step
def s_setup():
    setup()
    with override():
        if bpy.context.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        for ob in list(bpy.data.objects):
            ob.select_set(False)
        bpy.ops.curve.primitive_bezier_curve_add()
        C["curve"] = bpy.context.active_object.name
        bpy.ops.object.select_all(action='DESELECT')
        bpy.ops.mesh.primitive_plane_add(location=(3, 0, 0))
        C["mesh"] = bpy.context.active_object.name


def mode_case(obj, mode, keys):
    @step
    def s_enter():
        with override():
            if bpy.context.mode != 'OBJECT':
                bpy.ops.object.mode_set(mode='OBJECT')
            bpy.ops.object.select_all(action='DESELECT')
            ob = bpy.data.objects[C[obj]]
            ob.select_set(True)
            bpy.context.view_layer.objects.active = ob
            bpy.ops.object.mode_set(mode=MODE_SET[mode])
        C["mode"] = bpy.context.mode
        C["tool0"] = tool(mode)
        x, y = centre()
        ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
        for k in keys:
            ev(k, 'PRESS', x=x, y=y)
            ev(k, 'RELEASE', x=x, y=y)

    @step
    def s_check():
        after = tool(mode)
        check(f"{mode} ({C['mode']}): {' / '.join(keys)} keep the tool ({C['tool0']!r} -> {after!r})",
              C["mode"] == mode and after == C["tool0"] and after not in ("builtin.annotate", "builtin.cursor"))


for _case in CASES:
    mode_case(*_case)


run()
