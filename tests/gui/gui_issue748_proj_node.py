"""#748: UV > Planar in the Maya layout leaves polyPlanarProj1 in the Channel Box INPUTS with Maya's rows; a value
typed there projects again. Screenshot: gui_issue748_planar.png."""

import os
import sys
from importlib import import_module

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, load_maya_layout, run, screenshot, setup, step, view3d, win  # noqa: E402

GUI_TIMEOUT = 120
SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
C = {}


def override():
    area, region = view3d()
    return bpy.context.temp_override(window=win(), area=area, region=region)


def record():
    return import_module(MODULE + ".ui.in_view").cb_record(bpy.context, bpy.data.objects[C["ob"]])


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_box():
    bpy.ops.allset.keymap_activate()
    with override():
        bpy.ops.allset.create(kind='CUBE')
        ob = bpy.context.view_layer.objects.active
        if bpy.context.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
    ob.scale = (4.0, 1.0, 2.0)
    C["ob"] = ob.name


@step
def s_planar():
    with override():
        res = bpy.ops.allset.menu_item(item="UV/Planar")
    check("UV > Planar runs", res == {"FINISHED"})
    rec = record()
    check("Channel Box INPUTS: polyPlanarProj1", rec is not None and rec.name == "polyPlanarProj1")
    cbi = import_module(MODULE + ".ui.cb_inputs")
    ob = bpy.data.objects[C["ob"]]
    cbi.pick_node(ob, cbi.history_node(rec.name))       # its name clicked open, like Maya
    for area in win().screen.areas:
        area.tag_redraw()


@step
def s_rows():
    hist = bpy.context.window_manager.allset_history
    check("Projection Width row shows 2", abs(float(hist.projection_width_text) - 2.0) < 1e-6)
    if SHOTS:
        screenshot(os.path.join(SHOTS, "gui_issue748_planar.png"))
    hist.projection_width_text = "4"
    rec = record()
    check("typed Projection Width 4", rec is not None and abs(rec.params["projection_width"] - 4.0) < 1e-6)


run()
