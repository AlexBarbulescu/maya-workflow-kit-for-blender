"""Issue #671: a Space tap over the Time Slider changes no layout, like Maya (the Time Slider is no panel there), and
neither does one over the Shelf, the Status Line, the Tool Box or the right dock; the main view still goes to the four
view. A Time Slider that was maximized another way comes back with a Space tap. Holding Space over it still opens the
hotbox. A tap changes the layout outside the hotbox's event handler (going back from a maximized pane there made
Blender walk the freed screen). Real Space key events."""

import os
import sys
import time

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim  # noqa: E402
from sim import MODULE, check, load_maya_layout, run, setup, step, win  # noqa: E402

C = {}


def redraw():
    for a in win().screen.areas:
        a.tag_redraw()


def count():
    return len(win().screen.areas)


def timeline():
    return next((a for a in win().screen.areas if a.ui_type == 'TIMELINE'), None)


def biggest():
    return max(win().screen.areas, key=lambda a: a.width * a.height)


def space_over(get):
    """Space tap with the mouse over the area ``get()`` returns (move in one tick, key in the next), then two
    redraw ticks."""
    def move():
        area = get()
        reg = next(r for r in area.regions if r.type == 'WINDOW')
        C["xy"] = (reg.x + reg.width // 2, reg.y + reg.height // 2)
        sim.ev('MOUSEMOVE', 'NOTHING', x=C["xy"][0], y=C["xy"][1])

    def key():
        x, y = C["xy"]
        sim.ev('MOUSEMOVE', 'NOTHING', x=x + 1, y=y)
        sim.ev('SPACE', 'PRESS', x=x, y=y)
        sim.ev('SPACE', 'RELEASE', x=x, y=y)
    step(move)
    step(key)
    step(redraw)
    step(redraw)


@step
def s_setup():
    setup()
    load_maya_layout()
    from importlib import import_module
    modal = import_module(f"{MODULE}.marking.modal")
    orig = modal.pane_tap
    C["inside"] = []

    def recording(context):
        import inspect
        C["inside"].append(any(f.function in ("modal", "_release") for f in inspect.stack()))
        return orig(context)
    modal.pane_tap = recording


for _i in range(5):
    step(redraw)


@step
def s_start():
    C["n0"] = count()
    C["screen"] = win().screen.name
    check(f"Maya layout has a Time Slider ({C['n0']} areas)", timeline() is not None)


space_over(timeline)


@step
def s_tap_timeline():
    screen = win().screen
    check(f"Space tap over the Time Slider: layout unchanged ({screen.name}, {count()} areas)",
          screen.name == C["screen"] and not screen.show_fullscreen and count() == C["n0"])


def restore():
    """Put the layout back after a failed check, so the next area is checked on its own."""
    screen = win().screen
    if screen.show_fullscreen or screen.name.endswith("-nonnormal"):
        area = screen.areas[0]
        reg = next(r for r in area.regions if r.type == 'WINDOW')
        with bpy.context.temp_override(window=win(), screen=screen, area=area, region=reg):
            bpy.ops.screen.back_to_previous()
    redraw()


step(restore)
step(redraw)


def chrome(name):
    def get():
        screen = win().screen
        from importlib import import_module
        ui = MODULE + ".ui."
        if name == "shelf":
            return import_module(ui + "shelf_strip").shelf_row_area(screen)
        if name == "status":
            return import_module(ui + "shelf_strip").strip_area(screen)
        if name == "toolbox":
            col = import_module(ui + "toolbox_column")
            return next(a for a in screen.areas if a.type == 'VIEW_3D' and col.is_toolbox(a.spaces.active))
        return next(a for a in screen.areas if a.type == 'PROPERTIES'
                    and import_module(ui + "maya_dock").role(a) is not None)
    return get


for _name in ("shelf", "status", "toolbox", "dock"):
    space_over(chrome(_name))

    def _check(name=_name):
        screen = win().screen
        check(f"Space tap over the {name}: layout unchanged ({screen.name}, {count()} areas)",
              screen.name == C["screen"] and not screen.show_fullscreen and count() == C["n0"])
    step(_check)
    step(restore)
    step(redraw)


@step
def s_maximize():
    area = timeline()
    reg = next(r for r in area.regions if r.type == 'WINDOW')
    with bpy.context.temp_override(window=win(), area=area, region=reg):
        bpy.ops.screen.screen_full_area()          # maximized another way (Ctrl+Space)
    redraw()


step(redraw)
step(redraw)


@step
def s_maximized():
    check(f"Time Slider maximized ({win().screen.name})", win().screen.show_fullscreen)


space_over(biggest)
step(redraw)


@step
def s_restored():
    screen = win().screen
    check(f"Space tap in the maximized Time Slider: back to the layout, no crash ({screen.name}, {count()})",
          screen.name == C["screen"] and not screen.show_fullscreen and count() == C["n0"])
    check(f"every tap ran outside the hotbox's event handler ({C['inside']})",
          bool(C["inside"]) and not any(C["inside"]))


def hold_press():
    area = timeline()
    reg = next(r for r in area.regions if r.type == 'WINDOW')
    C["xy"] = (reg.x + reg.width // 2, reg.y + reg.height // 2)
    sim.ev('MOUSEMOVE', 'NOTHING', x=C["xy"][0], y=C["xy"][1])


step(hold_press)


@step
def s_hold_key():
    x, y = C["xy"]
    sim.ev('MOUSEMOVE', 'NOTHING', x=x + 1, y=y)
    sim.ev('SPACE', 'PRESS', x=x, y=y)
    C["t"] = time.monotonic()


for _i in range(20):
    step(redraw)


@step
def s_hotbox_open():
    from importlib import import_module
    draw = import_module(f"{MODULE}.marking.draw")
    check("holding Space over the Time Slider shows the hotbox", bool(draw.ACTIVE.get("hotbox")))
    x, y = C["xy"]
    sim.ev('SPACE', 'RELEASE', x=x, y=y)


for _i in range(4):
    step(redraw)


@step
def s_after_hold():
    screen = win().screen
    check(f"releasing a held Space changes no layout ({screen.name}, {count()})",
          screen.name == C["screen"] and not screen.show_fullscreen and count() == C["n0"])


space_over(lambda: next(a for a in win().screen.areas if a.type == 'VIEW_3D' and a.width > 300))


@step
def s_main_view():
    from importlib import import_module
    check(f"Space tap over the main view still makes the four view ({count()} areas)",
          import_module(MODULE + ".ui.four_view").is_four(win().screen) and count() == C["n0"] + 3)


run()
