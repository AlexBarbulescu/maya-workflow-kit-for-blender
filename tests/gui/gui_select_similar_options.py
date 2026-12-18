"""In a real UI: Select > Similar ❒ opens Maya's Select Similar Options window (Similarity Tolerance 0.0010);
Enter = Select with that value; a plain menu click then uses the saved value. Screenshot (ALLSET_GUI_SHOTS)."""

import os
import sys
from importlib import import_module

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, run, step, setup, screenshot, view3d, win  # noqa: E402

SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
PATH = "Select/Similar"
C = {}


def key(k):
    ev(k, 'PRESS')
    ev(k, 'RELEASE')


def _pick_left_face():
    ob = bpy.data.objects[C["ob"]]
    bm = bmesh.from_edit_mesh(ob.data)
    for el in (*bm.faces, *bm.edges, *bm.verts):
        el.select_set(False)
    min(bm.faces, key=lambda f: f.calc_center_median().x).select_set(True)
    bmesh.update_edit_mesh(ob.data)


def _selected():
    return sum(f.select for f in bmesh.from_edit_mesh(bpy.data.objects[C["ob"]].data).faces)


@step
def s_setup():
    setup()
    key('ESC')                                   # the factory splash eats events until ESC


@step
def s_scene():
    a, r = view3d()
    C["mid"] = (a.x + a.width // 2, a.y + a.height // 2)
    import_module(f"{MODULE}.operators.option_windows").store("select_similar", None)
    with bpy.context.temp_override(window=win(), area=a, region=r):
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=4, y_subdivisions=1, size=2.0)
        ob = bpy.context.view_layer.objects.active
    for v in ob.data.vertices:                   # the right column a little wider
        if v.co.x > 0.9:
            v.co.x += 0.002
    with bpy.context.temp_override(window=win(), area=a, region=r):
        bpy.ops.object.mode_set(mode='EDIT')
    bpy.context.scene.tool_settings.mesh_select_mode = (False, False, True)
    C["ob"] = ob.name
    _pick_left_face()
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
        screenshot(os.path.join(SHOTS, "gui_select_similar_options.png"))
    key('RET')                                   # Select with the window's value


@step
def s_done():
    n = _selected()
    check(f"Select with 0.001 leaves out the wider faces ({n})", n == 3)
    ow = import_module(f"{MODULE}.operators.option_windows")
    ow.store("select_similar", {"tolerance": 0.1})
    _pick_left_face()
    a, r = view3d()
    with bpy.context.temp_override(window=win(), area=a, region=r):
        bpy.ops.allset.menu_item(item=PATH)
    n = _selected()
    check(f"a plain menu click uses the saved tolerance: every face ({n})", n == 4)
    ow.store("select_similar", None)


run()
