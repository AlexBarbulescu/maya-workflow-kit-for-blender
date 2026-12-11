"""#627: a Maya menu opened as a popup at the pointer (the Space hotbox opens them with ``wm.call_menu``) runs its items
without an event. Where the OS key state is unknown (macOS, Linux; forced here), Ctrl / Shift come from Blender's
latest event state, read inside the item through ``option_click.latest_modifiers``.

A plain click on Display > Grid in such a popup: the item runs, ``latest_modifiers`` answered with the click's event
(nothing held). The same click with Ctrl + Shift held (the simulation can't put held modifiers into Blender's event
state, so they are added to what ``latest_modifiers`` read): a Grid button goes to the shelf and the item does not
run. The sandbox's shelves.json is restored at the end.
"""

import os
import sys
from importlib import import_module

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, menu_item_row, run, setup, step, tap, view3d, win  # noqa: E402

PATH = "Display/Grid"
C = {"calls": [], "read": [], "held": {}}


def mod(name):
    return import_module(MODULE + name)


@step
def s_setup():
    C["x"], C["y"] = setup()
    bpy.ops.allset.keymap_activate()
    bpy.context.preferences.view.show_tooltips = False
    mod(".operators.keystate").is_down = lambda _t: None         # this OS can't tell
    shelf = mod(".ui.shelf")
    path = shelf.store_path()
    C["backup"] = open(path, encoding="utf-8").read() if os.path.isfile(path) else None
    shelf.reload_user()
    bpy.ops.allset.shelf_select(shelf="Animation")
    oc = mod(".ui.option_click")
    real = oc.latest_modifiers

    def latest():
        got = real()
        C["read"].append(dict(got))
        return {k: bool(got.get(k)) or C["held"].get(k, False) for k in ("ctrl", "shift")} if got else got
    oc.latest_modifiers = latest
    C["restore_latest"] = (oc, real)
    ops = mod(".ui.menu_item_ops")
    orig = ops.ALLSET_OT_menu_item.execute

    def execute(self, context):
        C["calls"].append(getattr(self, "item", ""))
        return orig(self, context)
    ops.ALLSET_OT_menu_item.execute = execute
    C["restore_exec"] = (ops.ALLSET_OT_menu_item, orig)
    C["grid0"] = view3d()[0].spaces.active.overlay.show_floor


def popup_click(tag, held):
    def s_open():
        C["held"] = held
        del C["calls"][:]
        del C["read"][:]
        ev('MOUSEMOVE', 'NOTHING', x=C["x"], y=C["y"])
        area, region = view3d()
        with bpy.context.temp_override(window=win(), area=area, region=region, space_data=area.spaces.active):
            bpy.ops.wm.call_menu(name=mod(".ui.menu_sets").menu_idname("mainDisplayMenu"))

    def s_hover():
        row = menu_item_row(C["x"], C["y"])       # Grid: the first item under the tear-off line
        C["row"] = (C["x"], C["y"] if row is None else row)
        ev('MOUSEMOVE', 'NOTHING', x=C["row"][0] - 4, y=C["row"][1])

    def s_hover2():
        ev('MOUSEMOVE', 'NOTHING', x=C["row"][0], y=C["row"][1])

    def s_click():
        C["extras0"] = len(mod(".ui.shelf").factory_extras("Animation") or [])
        ev('LEFTMOUSE', 'PRESS', x=C["row"][0], y=C["row"][1])
        ev('LEFTMOUSE', 'RELEASE', x=C["row"][0], y=C["row"][1])

    def s_result():
        extras = mod(".ui.shelf").factory_extras("Animation") or []
        C[tag] = (list(C["calls"]), list(C["read"]), len(extras) - C["extras0"])
        print("GUI627", tag, C[tag], flush=True)
        tap('ESC')
    for f in (s_open, lambda: None, s_hover, s_hover2, lambda: None, s_click, lambda: None, s_result, lambda: None):
        step(f)


popup_click("plain", {})
popup_click("ctrl_shift", {"ctrl": True, "shift": True})


@step
def s_check():
    calls, read, added = C["plain"]
    check(f"plain click in the popup runs Display > Grid with EXEC ({calls})", calls == [PATH])
    check(f"... the item read Blender's latest event: a dict, nothing held ({read})",
          bool(read) and all(r == {"ctrl": False, "shift": False, "alt": False} for r in read))
    check(f"... nothing added to the shelf ({added})", added == 0)
    calls, read, added = C["ctrl_shift"]
    check(f"Ctrl+Shift+click in the popup: one Grid button added to the shelf ({added}, calls {calls})",
          calls == [PATH] and added == 1)
    extras = mod(".ui.shelf").factory_extras("Animation") or []
    check("... the button runs Display > Grid", bool(extras) and extras[-1]["menu"] == PATH)


@step
def s_cleanup():
    oc, real = C["restore_latest"]
    oc.latest_modifiers = real
    cls, orig = C["restore_exec"]
    cls.execute = orig
    shelf = mod(".ui.shelf")
    path = shelf.store_path()
    if C["backup"] is None:
        if os.path.isfile(path):
            os.remove(path)
    else:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(C["backup"])
    shelf.reload_user()


run()
