"""#731 in a real UI: with Preferences > Display > Polygons > Backface culling on, a new Maya scene starts with
Backface Culling on in its 3D View, and the four view made from it has it in all four panels. Display > Polygons >
Backface Culling run in one panel of the four view turns it off in all four, and the panels the single view keeps
for later have it off too when the four view comes back."""

import os
import sys
from importlib import import_module

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, _steps, check, load_maya_layout, run, setup, step, win  # noqa: E402

SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
C = {}


def fv():
    return import_module(MODULE + ".ui.four_view")


def prefs():
    return bpy.context.preferences.addons[MODULE].preferences


def culling():
    return {a.spaces.active.shading.show_backface_culling for a in win().screen.areas if a.type == 'VIEW_3D'}


def biggest_view():
    return max((a for a in win().screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)


def in_area(area):
    region = next(r for r in area.regions if r.type == 'WINDOW')
    return bpy.context.temp_override(window=win(), screen=win().screen, area=area, region=region)


def wait(fn, n=3):
    k = C.setdefault("w_" + fn.__name__, 0)
    if k < n:
        C["w_" + fn.__name__] = k + 1
        _steps.insert(0, fn)
        return True
    return False


@step
def s_setup():
    setup()
    prefs().polygon_backface_culling = True
    load_maya_layout()


@step
def s_new_scene():
    if wait(s_new_scene):
        return                              # the layout's timers settle over the first ticks
    check(f"a new Maya scene starts with Backface Culling on in its 3D Views ({culling()})", culling() == {True})
    with in_area(biggest_view()):
        C["four"] = fv().set_layout(bpy.context, win(), True, biggest_view())


@step
def s_four():
    if wait(s_four):
        return
    roles = fv().roles(win().screen)
    on = {r: a.spaces.active.shading.show_backface_culling for r, a in roles.items()}
    check(f"the four view made from it has Backface Culling in all four panels ({on})",
          len(on) == 4 and set(on.values()) == {True})
    top = roles.get("top")
    if top is not None:
        with in_area(top):
            C["menu"] = bpy.ops.allset.menu_item(item="Display/Polygons/Backface Culling")


@step
def s_toggled():
    roles = fv().roles(win().screen)
    on = {r: a.spaces.active.shading.show_backface_culling for r, a in roles.items()}
    check(f"Display > Polygons > Backface Culling in the top panel turns it off in all four ({C.get('menu')}, {on})",
          C.get("menu") == {'FINISHED'} and set(on.values()) == {False})
    persp = roles.get("persp")
    if persp is not None:
        persp.spaces.active.shading.show_backface_culling = False
        with in_area(persp):
            fv().set_layout(bpy.context, win(), False, persp)


@step
def s_single():
    if wait(s_single, 2):
        return
    with in_area(biggest_view()):
        bpy.ops.allset.menu_item(item="Display/Polygons/Backface Culling")       # on again, in the single view
    check(f"the single view has it on ({culling()})", culling() == {True})
    with in_area(biggest_view()):
        fv().set_layout(bpy.context, win(), True, biggest_view())


@step
def s_back():
    if wait(s_back):
        return
    roles = fv().roles(win().screen)
    on = {r: a.spaces.active.shading.show_backface_culling for r, a in roles.items()}
    check(f"the four view comes back with it on in all four panels, the kept ones too ({on})",
          len(on) == 4 and set(on.values()) == {True})
    if SHOTS:
        with bpy.context.temp_override(window=win()):
            bpy.ops.screen.screenshot(filepath=os.path.join(SHOTS, "gui_issue731_four_view.png"))
    prefs().property_unset("polygon_backface_culling")


run()
