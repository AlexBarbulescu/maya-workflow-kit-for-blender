"""In a real UI: Select > Contiguous Edges ❒ opens Maya's Select Contiguous Edges Options window (Maximum 2D angle 30,
Maximum 3D angle 90, Limit number of edges selected off, Edges either side 10 greyed); Enter = Select with those
values; a plain menu click then uses the saved values. Screenshot (ALLSET_GUI_SHOTS) for the step doc."""

import os
import sys
from importlib import import_module

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, run, step, setup, screenshot, view3d, win  # noqa: E402

SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
PATH = "Select/Contiguous Edges"
C = {}


def key(k):
    ev(k, 'PRESS')
    ev(k, 'RELEASE')


def _pick_middle_row_edge():
    ob = bpy.data.objects[C["ob"]]
    bm = bmesh.from_edit_mesh(ob.data)
    for el in (*bm.faces, *bm.edges, *bm.verts):
        el.select_set(False)
    # an edge in the middle of the plane's middle row (the row runs along X at y = 0)
    e = min(bm.edges, key=lambda e: abs(sum(v.co.y for v in e.verts)) + abs(sum(v.co.x for v in e.verts) - 1.0)
            + abs(e.verts[0].co.y - e.verts[1].co.y) * 10)
    e.select_set(True)
    bmesh.update_edit_mesh(ob.data)


def _selected():
    return sum(e.select for e in bmesh.from_edit_mesh(bpy.data.objects[C["ob"]].data).edges)


@step
def s_setup():
    setup()
    key('ESC')                                   # the factory splash eats events until ESC


@step
def s_scene():
    a, r = view3d()
    C["mid"] = (a.x + a.width // 2, a.y + a.height // 2)
    import_module(f"{MODULE}.operators.option_windows").store("contiguous_edges", None)
    with bpy.context.temp_override(window=win(), area=a, region=r):
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=20, y_subdivisions=2, size=2.0)
        ob = bpy.context.view_layer.objects.active
        ob.scale = (10.0, 1.0, 1.0)
        bpy.ops.object.transform_apply(scale=True)
        bpy.ops.object.mode_set(mode='EDIT')
    bpy.context.scene.tool_settings.mesh_select_mode = (False, True, False)
    C["ob"] = ob.name
    _pick_middle_row_edge()
    check("option box = a Maya window",
          import_module(f"{MODULE}.ui.menu_sets").option_kind(PATH) == "window")
    ev('MOUSEMOVE', 'NOTHING', x=C["mid"][0], y=C["mid"][1])
    with bpy.context.temp_override(window=win()):
        res = bpy.ops.allset.menu_option_box('INVOKE_DEFAULT', item=PATH)
    check(f"option box opens ({res})", res in ({'FINISHED'}, {'RUNNING_MODAL'}))


@step
def s_away():
    ev('MOUSEMOVE', 'NOTHING', x=C["mid"][0] + 200, y=C["mid"][1] - 10)


@step
def s_shot():
    if SHOTS:
        screenshot(os.path.join(SHOTS, "gui_contiguous_options.png"))
    key('RET')                                   # Select with the window's values


@step
def s_done():
    n = _selected()
    check(f"Select with the defaults takes the whole middle row ({n})", n == 20)
    ow = import_module(f"{MODULE}.operators.option_windows")
    ow.store("contiguous_edges", {"max_2d": 30.0, "max_3d": 90.0, "limit": True, "either_side": 2})
    _pick_middle_row_edge()
    a, r = view3d()
    with bpy.context.temp_override(window=win(), area=a, region=r):
        bpy.ops.allset.menu_item(item=PATH)
    n = _selected()
    check(f"a plain menu click uses the saved values: 2 edges either side ({n})", n == 5)
    ow.store("contiguous_edges", None)


run()
