"""#734: in a real UI, the kit Hotkey Editor with Search by Hotkey: clicking the search field and typing "Shift"
lists every hotkey that uses Shift (the list follows while typing), and going on to "Shift+r" lists Shift+R and
Ctrl+Shift+R (Maya's Hotkey Editor finds a key with more modifiers too)."""

import os
import sys
from importlib import import_module

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, load_maya_layout, run, setup, step, view3d, win  # noqa: E402

GUI_TIMEOUT = 150
SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
C = {}


def mod(name):
    return import_module(MODULE + name)


def shot(name, window=None):
    if SHOTS:
        with bpy.context.temp_override(window=window or win()):
            bpy.ops.screen.screenshot(filepath=os.path.join(SHOTS, name))


def hk():
    """(window, area, WINDOW region) of the Hotkey Editor, else (None, None, None)."""
    mw = mod(".ui.marked_window")
    w = mw.find_window(bpy.context, "HOTKEY_EDITOR")
    if w is None:
        return None, None, None
    area = next(a for a in w.screen.areas if mw.kind_of(a) == "HOTKEY_EDITOR")
    return w, area, next(r for r in area.regions if r.type == 'WINDOW')


def ev2(type, value, **kw):
    """An event into the Hotkey Editor window (sim.ev always goes to the main window)."""
    w, _a, _r = hk()
    if "x" in kw:
        C["pos"] = (kw["x"], kw["y"])
    else:
        kw.update(x=C["pos"][0], y=C["pos"][1])
    w.event_simulate(type=type, value=value, **kw)


def path_under_mouse():
    w, area, region = hk()
    wm = bpy.context.window_manager
    wm.clipboard = ""
    try:
        with bpy.context.temp_override(window=w, screen=w.screen, area=area, region=region):
            bpy.ops.ui.copy_data_path_button(full_path=False)
    except RuntimeError:
        pass
    return wm.clipboard


def redraw():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            a.tag_redraw()


def v3d_center():
    _area, r = view3d()
    return r.x + r.width // 2, r.y + r.height // 2


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_open():
    bpy.ops.allset.keymap_activate()
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        C["open"] = bpy.ops.allset.menu_item(item="Windows/Settings/Preferences/Hotkey Editor")


@step
def s_opened():
    redraw()


@step
def s_mode():
    w, _a, _r = hk()
    check(f"the Hotkey Editor is open ({C['open']})", w is not None)
    bpy.context.window_manager.allset_hk_by = "HOTKEY"
    redraw()


def _sweep():
    """Find the search field: rows below the region top, right to left, one probe per tick."""
    w, area, region = hk()
    st = C.setdefault("sw", {"dy": 18, "x": None})
    if st["x"] is not None:
        if path_under_mouse() == "allset_hk_search":
            hits = st.setdefault("hits", [])
            hits.append((st["x"], region.y + region.height - st["dy"]))
        elif st.get("hits"):
            xs = [h[0] for h in st["hits"]]
            C["field"] = ((min(xs) + max(xs)) // 2, st["hits"][0][1])
            return True
    if st["x"] is None or st["x"] < region.x + 4:
        if st["x"] is not None:
            st["dy"] += 8
        if st["dy"] > 160:
            return True
        st["x"] = region.x + region.width - 6
    else:
        st["x"] -= 12
    ev2('MOUSEMOVE', 'NOTHING', x=st["x"], y=region.y + region.height - st["dy"])
    return False


@step
def s_find_field():
    if hk()[0] is None:
        return
    if not _sweep():
        import sim
        sim._steps.insert(0, s_find_field)


@step
def s_hover_field():
    f = C.get("field")
    check(f"the search field is found ({f})", f is not None)
    if f:
        ev2('MOUSEMOVE', 'NOTHING', x=f[0], y=f[1])


@step
def s_click_field():
    if C.get("field"):
        ev2('LEFTMOUSE', 'PRESS')
        ev2('LEFTMOUSE', 'RELEASE')


@step
def s_type_shift():
    if C.get("field"):
        for ch in "Shift":
            ev2('TEXTINPUT', 'PRESS', unicode=ch)


def _shown():
    he = mod(".ui.hotkey_editor")
    wm = bpy.context.window_manager
    return [(r.command, r.maya_key, r.kit_key, he.row_of(r.index)) for r in wm.allset_hk_rows]


def _every_shift():
    he = mod(".ui.hotkey_editor")
    return [r for r in he.rows() if r["event"] is not None and r["event"].get("shift")]


@step
def s_typed_shift():
    shown = _shown()
    want = _every_shift()
    check(f"while typing, the list shows every Shift hotkey ({len(shown)} rows, {len(want)} Maya Shift keys)",
          len(shown) >= len(want) > 30)
    odd = [s[:3] for s in shown if "Shift" not in s[1] + s[2]
           and s[3]["event"] is not None and not s[3]["event"].get("shift")]
    check(f"no row without Shift ({odd[:3]})", not odd)


@step
def s_type_r():
    if C.get("field"):
        for ch in "+r":
            ev2('TEXTINPUT', 'PRESS', unicode=ch)


@step
def s_enter():
    if C.get("field"):
        ev2('RET', 'PRESS')
        ev2('RET', 'RELEASE')
    redraw()


@step
def s_typed_shift_r():
    wm = bpy.context.window_manager
    names = [s[0] for s in _shown()]
    check(f"typed search = {wm.allset_hk_search!r}", wm.allset_hk_search == "Shift+r")
    check(f"Shift+R finds SetKeyScale and Ctrl+Shift+R InsertKeyScale ({names[:8]})",
          "SetKeyScale" in names and "InsertKeyScale" in names)
    check("Ctrl+R CreateReference is not listed", "CreateReference" not in names)
    w, _a, _r = hk()
    if w is not None:
        shot("gui_issue734_hotkey_search.png", w)
    wm.allset_hk_search = ""
    wm.allset_hk_by = "NAME"


@step
def s_close():
    w, _a, _r = hk()
    if w is not None:
        with bpy.context.temp_override(window=w):
            bpy.ops.wm.window_close()


run()
