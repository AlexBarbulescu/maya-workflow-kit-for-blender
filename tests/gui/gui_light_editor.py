"""Light Editor in a real UI: Windows > Rendering Editors > Light Editor opens the kit window with one row per
light; a click on Isolate turns the other lights off, a second click brings them back, a click on Enable turns a
light off, Ctrl+Z takes the click back. Shots with ``--shots``."""

import os
import sys
from importlib import import_module

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, load_maya_layout, px, run, setup, step, win  # noqa: E402

GUI_TIMEOUT = 200
SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
C = {}
KIND = "LIGHT_EDITOR"
# points read off a shot at UI scale 1.25, px from the window region's top left (first row; rows ROW_PX apart)
ENABLE = (298, 59)
ISOLATE = (360, 59)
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


def run_menu(path):
    area = max((a for a in win().screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)
    region = next(r for r in area.regions if r.type == 'WINDOW')
    with bpy.context.temp_override(window=win(), area=area, region=region):
        return bpy.ops.allset.menu_item(item=path)


def enabled():
    le = mod(".ui.light_editor")
    return [le.is_enabled(bpy.data.objects[n]) for n in C["lights"]]


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_scene():
    sc = bpy.context.scene
    area = max((a for a in win().screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)
    region = next(r for r in area.regions if r.type == 'WINDOW')
    with bpy.context.temp_override(window=win(), area=area, region=region):
        for kind in ('CUBE', 'POINT_LIGHT', 'SPOT_LIGHT', 'AREA_LIGHT'):
            bpy.ops.allset.create(kind=kind)
        bpy.ops.ed.undo_push(message="lights")       # Ctrl+Z below takes back only the Enable click
    C["lights"] = [o.name for o in mod(".ui.light_editor").lights(sc)]
    C["open"] = run_menu("Windows/Rendering Editors/Light Editor")


@step
def s_open():
    if again(s_open, lambda: ed_area()[0] is not None):
        return
    w, area, _region = ed_area()
    C["w"] = w
    C["lights"] = [o.name for o in mod(".ui.light_editor").lights(bpy.context.scene)]   # table order
    check(f"Windows > Rendering Editors > Light Editor opens the Light Editor window ({C['open']}, {C['lights']})",
          w is not None and len(w.screen.areas) == 1 and not area.spaces.active.show_region_header)
    check(f"every light starts enabled ({enabled()})", enabled() == [True, True, True])


@step
def s_shot_open():
    shot("light_editor_open.png", C["w"])
    hover(at(ISOLATE[0], ISOLATE[1]))


@step
def s_click_isolate():
    click(at(ISOLATE[0], ISOLATE[1]))


@step
def s_isolated():
    le = mod(".ui.light_editor")
    first = bpy.data.objects[C["lights"][0]]
    check(f"Isolate on the first light: only it stays on ({enabled()})",
          enabled() == [True, False, False] and le.is_isolated(first))
    shot("light_editor_isolated.png", C["w"])
    click(at(ISOLATE[0], ISOLATE[1]))


@step
def s_unisolated():
    check(f"a second click brings every light back ({enabled()})", enabled() == [True, True, True])
    hover(at(ENABLE[0], ENABLE[1] + ROW_PX))      # the button under the mouse is active before the click


@step
def s_click_enable():
    click(at(ENABLE[0], ENABLE[1] + ROW_PX))


@step
def s_disabled():
    check(f"Enable on the second light turns it off ({enabled()})", enabled() == [True, False, True])
    p = at(ENABLE[0], ENABLE[1] + 200)
    mev('MOUSEMOVE', 'NOTHING', *p)
    mev('Z', 'PRESS', *p, ctrl=True)
    mev('Z', 'RELEASE', *p, ctrl=True)


@step
def s_undone():
    check(f"Ctrl+Z takes the click back ({enabled()})", enabled() == [True, True, True])


run()
