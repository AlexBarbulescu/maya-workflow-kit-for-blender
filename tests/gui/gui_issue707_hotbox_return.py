"""#707 / #706: the Space hotbox after one of its menus closes, and its zone menus per mouse button.

1. Space held, a click on the Edit menu name opens its dropdown over the hotbox, which stays drawn under it; the
   dropdown closes (Esc) with Space still held: the hotbox is still there, like Maya, without pressing Space again. Releasing Space then hides it and toggles no pane.
2. Space released while the dropdown is open: closing the dropdown leaves no hotbox.
3. A click outside the dropdown (Space held) closes it and the hotbox is back.
4. A zone's marking menu: a custom menu set to the centre zone's middle button opens on a middle click there, the
   left button still opens the zone's own menu; the hotbox stays drawn under them and is still up after each closes
   with Space held.
Screenshot: gui_issue707_back.png (the hotbox back after the Edit dropdown closed)."""

import os
import sys
from importlib import import_module

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim  # noqa: E402
from sim import MODULE, check, ev, run, screenshot, setup, step, view3d  # noqa: E402

GUI_TIMEOUT = 240
SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
C = {"taps": 0, "opened": []}


def mod(name):
    return import_module(MODULE + name)


def active():
    return dict(C["draw"].ACTIVE)


def wait(n):
    for _ in range(n):
        step(lambda: None)


def label_point(name):
    hb = C["draw"].ACTIVE.get("hotbox")
    _a, r = view3d()
    rect = next(rc for rc, key, label in hb.labels if label == name)
    return r.x + int((rect[0] + rect[2]) / 2), r.y + int((rect[1] + rect[3]) / 2)


@step
def s_setup():
    C["x"], C["y"] = setup()
    bpy.ops.allset.keymap_activate()
    bpy.context.preferences.view.show_tooltips = False
    C["draw"] = mod(".marking.draw")
    modal = mod(".marking.modal")
    orig = modal.pane_tap

    def counting(context):
        C["taps"] += 1
        return orig(context)
    modal.pane_tap = counting
    open_orig = modal.open_menu

    def opening(name, button, origin=None):
        C["opened"].append((name, button))
        return open_orig(name, button, origin)
    modal.open_menu = opening
    C["restore"] = (modal, orig, open_orig)
    um = mod(".marking.user_menus")
    C["um_backup"] = um.store_path(), (open(um.store_path(), encoding="utf-8").read()
                                       if os.path.isfile(um.store_path()) else None)
    name = um.new_custom("Middle Views", from_menu="HB_CENTER")
    um.set_hotbox(name, "C", [2])
    mod(".marking").apply_user_menus()
    C["custom"] = name


def dropdown_round(tag, release_space_first=False, close="ESC"):
    @step
    def a():
        ev('MOUSEMOVE', 'NOTHING', x=C["x"], y=C["y"])
        ev('SPACE', 'PRESS')
        C["t0"] = C["taps"]

    wait(2)

    @step
    def b():
        C["xy"] = label_point("Edit")
        ev('MOUSEMOVE', 'NOTHING', x=C["xy"][0], y=C["xy"][1])

    wait(1)

    @step
    def c():
        ev('LEFTMOUSE', 'PRESS', x=C["xy"][0], y=C["xy"][1])

    wait(2)

    @step
    def d():
        ev('LEFTMOUSE', 'RELEASE', x=C["xy"][0], y=C["xy"][1])

    wait(3)

    @step
    def e():
        C[tag + "_open"] = "hotbox" in active()
        if release_space_first:
            ev('SPACE', 'RELEASE')

    wait(2)

    @step
    def f():
        if close == "ESC":
            sim.tap('ESC')
        else:       # a click far from the dropdown
            _a, r = view3d()
            ev('LEFTMOUSE', 'PRESS', x=r.x + 20, y=r.y + 20)
            ev('LEFTMOUSE', 'RELEASE', x=r.x + 20, y=r.y + 20)
        ev('MOUSEMOVE', 'NOTHING', x=C["x"] + 3, y=C["y"])

    wait(4)

    @step
    def g():
        C[tag + "_back"] = "hotbox" in active()
        if tag == "esc":
            if SHOTS:
                screenshot(os.path.join(SHOTS, "gui_issue707_back.png"))
        if not release_space_first:
            ev('SPACE', 'RELEASE')

    wait(8)

    @step
    def h():
        C[tag + "_gone"] = not active()
        C[tag + "_taps"] = C["taps"] - C["t0"]
        sim.tap('ESC')

    wait(2)


dropdown_round("esc")
dropdown_round("released", release_space_first=True)
dropdown_round("away", close="CLICK")


def zone_round(tag, button):
    @step
    def a():
        ev('MOUSEMOVE', 'NOTHING', x=C["x"], y=C["y"])
        ev('SPACE', 'PRESS')
        C["t0"] = C["taps"]
        del C["opened"][:]

    wait(2)

    @step
    def b():
        ev(button, 'PRESS', x=C["x"], y=C["y"])

    wait(2)

    @step
    def c():
        ev(button, 'RELEASE', x=C["x"], y=C["y"])

    wait(3)

    @step
    def d():
        C[tag + "_menu"] = list(C["opened"])
        C[tag + "_session"] = "session" in active()
        C[tag + "_under"] = "hotbox" in active()
        sim.tap('ESC')
        ev('MOUSEMOVE', 'NOTHING', x=C["x"] + 3, y=C["y"])

    wait(4)

    @step
    def e():
        C[tag + "_back"] = "hotbox" in active()
        ev('SPACE', 'RELEASE')

    wait(8)

    @step
    def f():
        C[tag + "_gone"] = not active()
        C[tag + "_taps"] = C["taps"] - C["t0"]


zone_round("mmb", 'MIDDLEMOUSE')
zone_round("lmb", 'LEFTMOUSE')


@step
def s_check():
    check(f"Edit dropdown open: the hotbox stays drawn under it ({C['esc_open']})", C["esc_open"])
    check(f"dropdown closed with Esc, Space held: the hotbox is back ({C['esc_back']})", C["esc_back"])
    check(f"... Space released: hotbox gone ({C['esc_gone']}), no pane toggle ({C['esc_taps']})",
          C["esc_gone"] and C["esc_taps"] == 0)
    check(f"Space released while the dropdown is open: no hotbox after it closes ({C['released_back']}, "
          f"{C['released_gone']}), no pane toggle ({C['released_taps']})",
          not C["released_back"] and C["released_gone"] and C["released_taps"] == 0)
    check(f"dropdown closed by a click away, Space held: the hotbox is back ({C['away_back']})", C["away_back"])
    check(f"... then gone after Space ({C['away_gone']}, taps {C['away_taps']})",
          C["away_gone"] and C["away_taps"] == 0)
    check(f"centre zone middle click opens the custom menu set to it ({C['mmb_menu']}, shown {C['mmb_session']})",
          C["mmb_menu"] == [(C["custom"], 'MIDDLEMOUSE')] and C["mmb_session"])
    check(f"centre zone left click opens the zone's own menu ({C['lmb_menu']}, shown {C['lmb_session']})",
          C["lmb_menu"] == [("HB_CENTER", 'LEFTMOUSE')] and C["lmb_session"])
    check(f"the hotbox stays drawn under the zone menus (mmb {C['mmb_under']}, lmb {C['lmb_under']})",
          C["mmb_under"] and C["lmb_under"])
    check(f"after each zone menu closes with Space held the hotbox is back (mmb {C['mmb_back']}, lmb {C['lmb_back']})",
          C["mmb_back"] and C["lmb_back"])
    check(f"... and gone after Space, no pane toggle (mmb {C['mmb_gone']}/{C['mmb_taps']}, "
          f"lmb {C['lmb_gone']}/{C['lmb_taps']})",
          C["mmb_gone"] and C["lmb_gone"] and C["mmb_taps"] == 0 and C["lmb_taps"] == 0)


@step
def s_cleanup():
    modal, orig, open_orig = C["restore"]
    modal.pane_tap = orig
    modal.open_menu = open_orig
    um = mod(".marking.user_menus")
    path, text = C["um_backup"]
    if text is None:
        if os.path.isfile(path):
            os.remove(path)
    else:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    um._data.clear()
    um.load()
    mod(".marking").apply_user_menus()


run(interval=0.05, first=2.0)
