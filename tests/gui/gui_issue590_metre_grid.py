"""Issue #590: with the linear unit set to metres (or inches) the Maya grid keeps its size, like Maya: X-hold snapping
still lands on whole centimetres, the grid is drawn 12 cm wide and the startup persp camera keeps its clipping. A new
Create cube follows the unit (1 m)."""

import json
import os
import sys
from importlib import import_module

import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, load_maya_layout, run, setup, step, win  # noqa: E402

C = {}


def mod(name):
    return import_module(MODULE + name)


def area3d():
    return max((a for a in win().screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)


def region3d():
    return next(r for r in area3d().regions if r.type == 'WINDOW')


def persp_clip():
    ob = next((o for o in mod(".operators.startup_cameras").cameras(bpy.context.scene)
               if o.get(mod(".operators.startup_cameras").MARK) == "persp"), None)
    return (ob.data.clip_start, ob.data.clip_end) if ob is not None else None


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_start():
    bpy.ops.allset.keymap_activate()
    C["clip0"] = persp_clip()
    C["space_clip0"] = (area3d().spaces.active.clip_start, area3d().spaces.active.clip_end)


def add_unit(system, unit, label, cube_size):
    @step
    def set_unit():
        us = bpy.context.scene.unit_settings
        us.system, us.length_unit = system, unit
        for ob in [o for o in bpy.data.objects if o.type == 'MESH']:
            bpy.data.objects.remove(ob)
        area, region = area3d(), region3d()
        with bpy.context.temp_override(window=win(), area=area, region=region):
            bpy.ops.allset.create(kind='CUBE')
            bpy.ops.wm.tool_set_by_id(name="builtin.move")
        ob = bpy.context.view_layer.objects.active
        C["ob"] = ob.name
        ob.location = (0.0, 0.0, 0.0)
        # keep the cube's arrow on screen: the view looks at a few centimetres around the origin
        rv3d = region.data
        rv3d.view_location = (0.0, 0.0, 0.0)
        rv3d.view_distance = 0.6
        for a in win().screen.areas:
            a.tag_redraw()

    @step
    def check_unit():
        ob = bpy.data.objects[C["ob"]]
        size = ob.dimensions.x
        check(f"{label}: a Create cube follows the unit ({size:.4f} BU, want {cube_size})", abs(size - cube_size) < 1e-6)
        units = mod(".operators.units")
        ov = area3d().spaces.active.overlay
        ov.grid_scale = units.grid_scale()          # what the layout sets (switch_layout) for this unit
        want = 0.01 / 0.3048 if system == 'IMPERIAL' else 0.01
        check(f"{label}: grid scale gives a 1 cm step ({ov.grid_scale})", abs(ov.grid_scale - want) < 1e-6)
        grid = mod(".ui.maya_grid")
        corner = grid.corners("FLOOR", units.cm_unit())[2]
        check(f"{label}: the grid is 12 cm wide ({corner})", abs(corner[0] - 0.12) < 1e-9)
        check(f"{label}: the persp camera keeps its clipping ({persp_clip()} vs {C['clip0']})",
              persp_clip() == C["clip0"])
        sp = area3d().spaces.active
        check(f"{label}: the view keeps its clipping", (sp.clip_start, sp.clip_end) == C["space_clip0"])

    @step
    def hover():
        ob = bpy.data.objects[C["ob"]]
        region = region3d()
        o = location_3d_to_region_2d(region, region.data, ob.location)
        a = location_3d_to_region_2d(region, region.data, ob.location + Vector((0.01, 0, 0)))
        d = (a - o).normalized()
        size = bpy.context.preferences.view.gizmo_size * bpy.context.preferences.system.ui_scale
        p = o + d * size * 0.75
        C["g"] = (int(region.x + p.x), int(region.y + p.y), d)
        x, y, _ = C["g"]
        ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
        ev('MOUSEMOVE', 'NOTHING', x=x + 1, y=y)

    @step
    def drag():
        x, y, d = C["g"]
        ev('X', 'PRESS', x=x, y=y)
        ev('LEFTMOUSE', 'PRESS', x=x, y=y)
        for i in range(1, 11):
            ev('MOUSEMOVE', 'NOTHING', x=int(x + d.x * 110 * i / 10), y=int(y + d.y * 110 * i / 10))
        ev('LEFTMOUSE', 'RELEASE', x=int(x + d.x * 110), y=int(y + d.y * 110))
        ev('X', 'RELEASE', x=int(x + d.x * 110), y=int(y + d.y * 110))

    @step
    def snapped():
        ob = bpy.data.objects[C["ob"]]
        n = ob.location.x / 0.01                       # in centimetres
        check(f"{label}: X snap lands on a whole centimetre, not 0 (x = {n:.4f} cm)",
              abs(n - round(n)) < 1e-3 and round(n) >= 1 and abs(ob.location.y) < 1e-6)


add_unit('METRIC', 'METERS', "metre scene", 1.0)


# Grid Options as a floating window in the metre scene: the lengths read in metres (0.12 / 0.05), and Apply with a
# length typed in metres keeps it in centimetres (the grid is drawn 30 cm wide)
@step
def s_editor_open():
    mod(".operators.option_windows").store("grid_options", None)
    with bpy.context.temp_override(window=win()):
        res = bpy.ops.allset.option_editor_open(key="grid_options", values=json.dumps(
            mod(".operators.option_windows").current("grid_options")))
    check(f"Grid Options opens as a floating window ({res})", res == {'FINISHED'})


step(lambda: None)


@step
def s_editor_values():
    editor = mod(".ui.option_editor")
    holder = editor.owner(bpy.context.window_manager, "grid_options")
    check(f"metre scene: Grid Options reads 0.12 / 0.05 ({holder.size:.4f} / {holder.spacing:.4f})",
          abs(holder.size - 0.12) < 1e-6 and abs(holder.spacing - 0.05) < 1e-6)
    holder.size = 0.3
    w = editor.find(bpy.context, "grid_options")
    check("the floating window is there", w is not None)
    C["editor"] = w


@step
def s_editor_apply():
    w = C["editor"]
    with bpy.context.temp_override(window=w, area=w.screen.areas[0]):
        res = bpy.ops.allset.option_editor_action(action='APPLY')
    check(f"Grid Options Apply ran ({res})", 'FINISHED' in res)


@step
def s_editor_applied():
    s = mod(".ui.maya_grid").settings()
    check(f"the typed 0.3 m is kept as 30 cm ({s['size']})", abs(s["size"] - 30.0) < 1e-4)
    w = C["editor"]
    with bpy.context.temp_override(window=w, area=w.screen.areas[0]):
        bpy.ops.allset.option_editor_action(action='RESET')
    holder = mod(".ui.option_editor").owner(bpy.context.window_manager, "grid_options")
    check(f"Reset Settings reads 0.12 again ({holder.size:.4f})", abs(holder.size - 0.12) < 1e-6)
    with bpy.context.temp_override(window=w, area=w.screen.areas[0]):
        bpy.ops.allset.option_editor_action(action='CLOSE')
    mod(".operators.option_windows").store("grid_options", None)


step(lambda: None)
add_unit('METRIC', 'MILLIMETERS', "millimetre scene", 0.001)
add_unit('IMPERIAL', 'INCHES', "inch scene", 0.0254)
add_unit('METRIC', 'CENTIMETERS', "centimetre scene", 0.01)

run()
