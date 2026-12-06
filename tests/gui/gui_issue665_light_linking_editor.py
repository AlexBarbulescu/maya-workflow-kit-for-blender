"""#665 in a real UI: Lighting/Shading > Light Linking Editor > Light-Centric opens the Light Linking Editor window
(lights left, objects right, nothing highlighted); a click on a light highlights it and the objects it lights; a
click on a highlighted object unlinks it (EEVEE and Cycles), a second click links it again, Ctrl+Z takes the click
back; Object-Centric swaps the lists. Shots with ``--shots``."""

import os
import sys
from importlib import import_module

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, load_maya_layout, px, run, setup, step, win  # noqa: E402

GUI_TIMEOUT = 200
SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
C = {}
KIND = "LIGHT_LINKING"
# points read off a shot at UI scale 1.25, px from the window region's top left
LEFT_ROW = (150, 140)           # first left row; rows are ROW_PX apart
RIGHT_ROW = (450, 140)
ROW_PX = 25


def mod(name):
    return import_module(MODULE + name)


def shot(name, window=None):
    if SHOTS:
        with bpy.context.temp_override(window=window or win()):
            bpy.ops.screen.screenshot(filepath=os.path.join(SHOTS, name))


def redraw():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            a.tag_redraw()


def again(fn, cond, limit=40):
    C.setdefault(fn.__name__, 0)
    if not cond() and C[fn.__name__] < limit:
        C[fn.__name__] += 1
        import sim
        sim._steps.insert(0, fn)
        redraw()
        return True
    return False


def ed_area():
    mw = mod(".ui.marked_window")
    w = mw.find_window(bpy.context, KIND)
    if w is None:
        return None, None, None
    area = next(a for a in w.screen.areas if mw.kind_of(a) == KIND)
    return w, area, next(r for r in area.regions if r.type == 'WINDOW')


def at(x, y_from_top):
    _w, _area, region = ed_area()
    return region.x + px(x), region.y + region.height - px(y_from_top)


def mev(type, value, x, y, **kw):
    C["w"].event_simulate(type=type, value=value, x=int(x), y=int(y), **kw)


def hover(point):
    mev('MOUSEMOVE', 'NOTHING', *point)


def click(point, **kw):
    mev('MOUSEMOVE', 'NOTHING', *point)
    mev('LEFTMOUSE', 'PRESS', *point, **kw)
    mev('LEFTMOUSE', 'RELEASE', *point, **kw)


def reached(light_name, ob_name):
    lls = mod(".operators.light_link_select")
    return lls.reaches(bpy.data.objects[light_name], bpy.data.objects[ob_name])


def run_menu(path):
    area = max((a for a in win().screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)
    region = next(r for r in area.regions if r.type == 'WINDOW')
    with bpy.context.temp_override(window=win(), area=area, region=region):
        return bpy.ops.allset.menu_item(item=path)


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_scene():
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE'
    area = max((a for a in win().screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)
    region = next(r for r in area.regions if r.type == 'WINDOW')
    with bpy.context.temp_override(window=win(), area=area, region=region):
        for kind in ('CUBE', 'SPHERE', 'POINT_LIGHT', 'SPOT_LIGHT'):
            bpy.ops.allset.create(kind=kind)
    lle = mod(".ui.light_linking_editor")
    C["lights"] = [o.name for o in lle.lights(sc)]
    C["objects"] = [o.name for o in lle.objects(sc)]
    C["open"] = run_menu("Lighting/Shading/Light Linking Editor/Light-Centric")


@step
def s_open():
    if again(s_open, lambda: ed_area()[0] is not None):
        return
    w, area, _region = ed_area()
    C["w"] = w
    wm = bpy.context.window_manager
    check(f"Light-Centric opens the Light Linking Editor window ({C['open']})", w is not None)
    check("one marked area, no Blender header, Light centric mode, nothing highlighted",
          w is not None and len(w.screen.areas) == 1 and not area.spaces.active.show_region_header
          and wm.allset_lle_mode == 'LIGHT' and not mod(".ui.light_linking_editor").highlighted(wm))


@step
def s_shot_open():
    shot("light_linking_editor_open.png", C["w"])
    spot = C["lights"].index(next(n for n in C["lights"] if n.startswith("spot")))
    click(at(LEFT_ROW[0], LEFT_ROW[1] + spot * ROW_PX))


@step
def s_light_picked():
    lle = mod(".ui.light_linking_editor")
    wm = bpy.context.window_manager
    spot = next(n for n in C["lights"] if n.startswith("spot"))
    C["spot"] = spot
    check(f"a click on {spot} highlights it ({lle.highlighted(wm)})", lle.highlighted(wm) == [spot])
    shot("light_linking_editor_light.png", C["w"])
    C["cube"] = C["objects"][0]
    hover(at(RIGHT_ROW[0], RIGHT_ROW[1]))     # the button under the mouse takes the next click


@step
def s_click_cube():
    click(at(RIGHT_ROW[0], RIGHT_ROW[1]))


@step
def s_unlinked():
    check(f"a click on the highlighted {C['cube']} unlinks it from {C['spot']}", not reached(C["spot"], C["cube"]))
    other = next(n for n in C["lights"] if n != C["spot"])
    check("the other light still lights it", reached(other, C["cube"]))
    shot("light_linking_editor_unlinked.png", C["w"])
    click(at(RIGHT_ROW[0], RIGHT_ROW[1]))


@step
def s_linked_again():
    check("a second click links it again", reached(C["spot"], C["cube"]))
    click(at(RIGHT_ROW[0], RIGHT_ROW[1]))


@step
def s_undo():
    check("unlinked once more", not reached(C["spot"], C["cube"]))
    p = at(RIGHT_ROW[0], RIGHT_ROW[1] + 150)
    mev('MOUSEMOVE', 'NOTHING', *p)
    mev('Z', 'PRESS', *p, ctrl=True)
    mev('Z', 'RELEASE', *p, ctrl=True)


@step
def s_undone():
    check("Ctrl+Z takes the click back", reached(C["spot"], C["cube"]))
    run_menu("Windows/Relationship Editors/Light Linking/Object-Centric")


@step
def s_object_centric():
    lle = mod(".ui.light_linking_editor")
    wm = bpy.context.window_manager
    check("Object-Centric: the same window in Object centric mode, objects on the left",
          ed_area()[0] is not None and wm.allset_lle_mode == 'OBJECT' and lle.sides(wm) == ('OBJECT', 'LIGHT'))
    shot("light_linking_editor_object_centric.png", ed_area()[0])


run()
