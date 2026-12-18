"""Issue #735: in a real UI: the Game Exporter window draws its preset row (the tab's preset list, New / Rename /
Load / Save / Delete), the window makes "Model Default" / "Anim Default", the Create Preset dialog adds
"New Model Default" with Enter, and Delete asks first, then deletes with Enter. Then the row's buttons are clicked with
mouse events in the Game Exporter window: New (Enter), the preset menu (pick the other preset), Rename (type a name,
Enter), Save (the file browser starts in the kit's preset folder; Enter writes the file there) and Load (the file
browser starts there; the picked file becomes a new preset on its tab)."""

import json
import os
import sys
from importlib import import_module

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, _steps, check, ev, px, run, step, setup, view3d, win  # noqa: E402

GUI_TIMEOUT = 300
SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
OPS = ("game_preset_new", "game_preset_rename", "game_preset_load", "game_preset_save", "game_preset_delete")
C = {"drawn": 0, "draw_error": None}


def mw():
    return import_module(MODULE + ".ui.marked_window")


def ge():
    return import_module(MODULE + ".operators.game_exporter")


def exporter():
    return mw().find_window(bpy.context, "GAME_EXPORTER")


def names(kind='MODEL'):
    return [p.name for p in ge().presets_of(bpy.context.scene.allset_game_exporter, kind)]


@step
def s_setup():
    C["x"], C["y"] = setup()
    mod = ge()
    real = mod.draw_presets

    def watched(layout, context):           # the window's draw reaches the preset row without an error
        try:
            real(layout, context)
            C["drawn"] += 1
        except Exception as ex:             # noqa: BLE001 - reported as a check
            C["draw_error"] = repr(ex)
            raise
    mod.draw_presets = watched
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.allset.menu_item(item="File/Game Exporter")


@step
def s_wait():
    if exporter() is None and C.setdefault("waits", 0) < 10:
        C["waits"] += 1
        _steps.insert(0, s_wait)


@step
def s_open():
    w = exporter()
    check("File > Game Exporter opened a kit window", w is not None)
    check(f"the window made the default presets ({names()} / {names('ANIMATION')})",
          names() == ["Model Default"] and names('ANIMATION') == ["Anim Default"])
    if w is not None:
        for a in w.screen.areas:
            a.tag_redraw()


@step
def s_drawn():
    check(f"the preset row is drawn without an error ({C['draw_error']})",
          C["drawn"] > 0 and C["draw_error"] is None)
    w = exporter()
    if w is not None and SHOTS:
        with bpy.context.temp_override(window=w):
            bpy.ops.screen.screenshot(filepath=os.path.join(SHOTS, "gui_issue735_game_exporter_presets.png"))
    area, region = view3d()
    ev('MOUSEMOVE', 'NOTHING', x=C["x"], y=C["y"])
    with bpy.context.temp_override(window=win(), area=area, region=region):
        C["new"] = bpy.ops.allset.game_preset_new('INVOKE_DEFAULT')


@step
def s_new_dialog():
    check(f"New Preset opens the Create Preset dialog ({C['new']})", C["new"] == {'RUNNING_MODAL'})
    if SHOTS:
        with bpy.context.temp_override(window=win()):
            bpy.ops.screen.screenshot(filepath=os.path.join(SHOTS, "gui_issue735_create_preset.png"))
    ev('RET', 'PRESS', x=C["x"], y=C["y"])
    ev('RET', 'RELEASE', x=C["x"], y=C["y"])


@step
def s_new_done():
    s = bpy.context.scene.allset_game_exporter
    check(f"Enter adds \"New Model Default\" and shows it ({names()})",
          names() == ["Model Default", "New Model Default"]
          and ge().active_preset(s, 'MODEL').name == "New Model Default")
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        C["del"] = bpy.ops.allset.game_preset_delete('INVOKE_DEFAULT')


@step
def s_del_dialog():
    check(f"Delete asks first ({C['del']}, {names()})",
          C["del"] == {'RUNNING_MODAL'} and len(names()) == 2)
    ev('RET', 'PRESS', x=C["x"], y=C["y"])
    ev('RET', 'RELEASE', x=C["x"], y=C["y"])


@step
def s_del_done():
    check(f"Enter deletes the preset ({names()})", names() == ["Model Default"])


def norm(path):
    return os.path.normcase(os.path.normpath(path)) if path else path


def again(fn, cond, limit=40):
    """Run ``fn`` again next tick while ``cond()`` is false (at most ``limit`` times); True = waiting."""
    n = C.setdefault("wait_" + fn.__name__, 0)
    if not cond() and n < limit:
        C["wait_" + fn.__name__] = n + 1
        _steps.insert(0, fn)
        return True
    C["wait_" + fn.__name__] = 0
    return False


def ex_region():
    w = exporter()
    area = next(a for a in w.screen.areas if mw().kind_of(a) == "GAME_EXPORTER")
    return w, area, next(r for r in area.regions if r.type == 'WINDOW')


def hover(window, area, region):
    """The Python command of the button under the mouse ("" when none)."""
    wm = bpy.context.window_manager
    wm.clipboard = ""
    try:
        with bpy.context.temp_override(window=window, screen=window.screen, area=area, region=region):
            bpy.ops.ui.copy_python_command_button()
    except RuntimeError:
        pass
    return wm.clipboard


def mev(type, value, x, y, **kw):
    exporter().event_simulate(type=type, value=value, x=int(x), y=int(y), **kw)


def click(point):
    """Move over ``point``; the press and release follow on the next tick (a button takes a click once the mouse
    has been over it)."""
    mev('MOUSEMOVE', 'NOTHING', *point)

    def press():
        mev('LEFTMOUSE', 'PRESS', *point)
        mev('LEFTMOUSE', 'RELEASE', *point)
    _steps.insert(0, press)


def key(type, point, **kw):
    mev(type, 'PRESS', *point, **kw)
    mev(type, 'RELEASE', *point)


def file_browser():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == 'FILE_BROWSER' and a.spaces.active.params is not None \
                    and a.spaces.active.active_operator is not None:
                return w, a
    return None, None


def browser_dir():
    _w, a = file_browser()
    if a is None:
        return None
    d = a.spaces.active.params.directory
    return norm(bpy.path.abspath(d.decode() if isinstance(d, bytes) else d))


def browser_enter():
    """Enter over the file browser's file list (= its Open / Save button)."""
    w, a = file_browser()
    r = next(r for r in a.regions if r.type == 'WINDOW')
    x, y = r.x + r.width // 2, r.y + r.height // 2
    w.event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y)
    w.event_simulate(type='RET', value='PRESS', x=x, y=y)
    w.event_simulate(type='RET', value='RELEASE', x=x, y=y)


def browser_wait(fn, limit=40):
    """True while ``fn`` waits: no file browser yet, or one shown less than three ticks ago (it moves to its start
    folder after its first draw)."""
    n = C.get("bw_" + fn.__name__, 0)
    shown = C.get("bs_" + fn.__name__, 0) + (file_browser()[0] is not None)
    if shown < 3 and n < limit:
        C["bw_" + fn.__name__], C["bs_" + fn.__name__] = n + 1, shown
        _steps.insert(0, fn)
        return True
    return False


@step
def s_find_row():
    """Sweep down the window's right edge to the preset row (the Delete button), then left along it."""
    w, area, region = ex_region()
    st = C.setdefault("sweep", {})
    if not st:
        st.update(x=region.x + region.width - px(14), y=region.y + region.height - 4, row=None)
    else:
        cmd = hover(w, area, region)
        if st["row"] is None:
            if "game_preset_delete" in cmd:
                st["row"] = st["y"]
                C["at"] = {}
            else:
                st["y"] -= 4
                if st["y"] < region.y + 4:
                    return
        if st["row"] is not None:
            for op in OPS:
                if "allset." + op + "(" in cmd:
                    C["at"].setdefault(op, []).append(st["x"])
            if "game_preset_new" in C["at"] and "game_preset_new(" not in cmd:
                C["menu"] = (region.x + px(30), st["row"])
                C["at"] = {op: ((min(xs) + max(xs)) // 2, st["row"]) for op, xs in C["at"].items()}
                return
            st["x"] -= 3
            if st["x"] < region.x + 2:
                return
    mev('MOUSEMOVE', 'NOTHING', st["x"], st["y"])
    _steps.insert(0, s_find_row)


@step
def s_row_found():
    at = C.get("at") or {}
    check(f"the preset row's five buttons are found under the mouse ({sorted(at)})",
          all(isinstance(at.get(op), tuple) for op in OPS) and "menu" in C)
    if "menu" not in C:
        _steps.clear()
        return
    click(at["game_preset_new"])


def shot(name):
    if SHOTS:
        with bpy.context.temp_override(window=exporter()):
            bpy.ops.screen.screenshot(filepath=os.path.join(SHOTS, name))


def enter_until(fn, cond, point, tries=6):
    """Enter over ``point`` each tick until ``cond()`` (the dialog opens a tick after the click; a name being typed
    takes one Enter to end the edit, then one for OK); True = waiting."""
    if cond():
        return False
    n = C.setdefault("enters_" + fn.__name__, 0)
    if n >= tries:
        return False
    C["enters_" + fn.__name__] = n + 1
    key('RET', point)
    _steps.insert(0, fn)
    return True


@step
def s_click_new_done():
    s = bpy.context.scene.allset_game_exporter
    if enter_until(s_click_new_done, lambda: len(names()) == 2, C["at"]["game_preset_new"]):
        return
    check(f"clicking New + Enter adds \"New Model Default\" and shows it ({names()})",
          names() == ["Model Default", "New Model Default"]
          and ge().active_preset(s, 'MODEL').name == "New Model Default")
    click(C["menu"])


@step
def s_menu_wait():
    pass                                    # the menu opens on the next tick


@step
def s_menu_open():
    # the open menu: arrow down to its first item ("Model Default"), Enter picks it
    key('DOWN_ARROW', C["menu"])


@step
def s_menu_pick():
    shot("gui_issue735_preset_menu.png")
    key('RET', C["menu"])


@step
def s_menu_picked():
    s = bpy.context.scene.allset_game_exporter
    if again(s_menu_picked, lambda: ge().active_preset(s, 'MODEL').name == "Model Default", 6):
        return
    check(f"the preset menu (click, arrow, Enter) shows \"Model Default\" ({ge().active_preset(s, 'MODEL').name})",
          ge().active_preset(s, 'MODEL').name == "Model Default")
    click(C["at"]["game_preset_rename"])


@step
def s_rename_wait():
    pass                                    # the dialog opens


@step
def s_rename_type():
    # the dialog's name field is being edited with its text selected: typing replaces it
    pt = C["at"]["game_preset_rename"]
    for ch in "Hero":
        key(ch.upper(), pt, unicode=ch, shift=ch.isupper())


@step
def s_renamed():
    if enter_until(s_renamed, lambda: "Hero" in names(), C["at"]["game_preset_rename"]):
        return
    check(f"clicking Rename, typing \"Hero\" and Enter renames the shown preset ({names()})",
          names() == ["Hero", "New Model Default"])
    s = bpy.context.scene.allset_game_exporter
    s.skinning = not s.skinning           # a setting of "Hero" that differs from the other preset's
    C["skin"] = s.skinning
    click(C["at"]["game_preset_save"])


@step
def s_save_browser():
    if browser_wait(s_save_browser):
        return
    w, a = file_browser()
    folder = norm(ge().preset_folder())
    tmp = norm(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tmp"))
    check(f"clicking Save opens a file browser in the kit's preset folder ({browser_dir()} / {folder})",
          a is not None and browser_dir() == folder)
    check(f"the preset folder is inside the sandboxed extension folder ({folder})",
          folder.startswith(tmp) and folder.endswith("game_exporter_presets"))
    name = a.spaces.active.params.filename if a else ""
    check(f"the file name is the preset's name ({name})", name == "Hero.json")
    C["file"] = os.path.join(ge().preset_folder(), "Hero.json")
    if os.path.exists(C["file"]):
        os.remove(C["file"])
    if a is not None:
        if SHOTS:
            with bpy.context.temp_override(window=w):
                bpy.ops.screen.screenshot(filepath=os.path.join(SHOTS, "gui_issue735_save_browser.png"))
        browser_enter()


@step
def s_saved():
    if again(s_saved, lambda: os.path.exists(C["file"]) and file_browser()[0] is None, 10):
        return
    ok = False
    if os.path.exists(C["file"]):
        with open(C["file"], encoding="utf-8") as fh:
            data = json.load(fh)
        ok = data.get("kind") == ge().FILE_KIND and data.get("export_type") == 'MODEL' \
            and data["settings"].get("skinning") == C["skin"]
    check(f"Enter in the browser writes Hero.json with the preset's settings ({os.path.exists(C['file'])}, {ok})",
          ok and file_browser()[0] is None)
    click(C["at"]["game_preset_load"])


@step
def s_load_browser():
    if browser_wait(s_load_browser):
        return
    w, a = file_browser()
    check(f"clicking Load opens a file browser in the kit's preset folder ({browser_dir()})",
          a is not None and browser_dir() == norm(ge().preset_folder()))
    if a is not None:
        a.spaces.active.params.filename = "Hero.json"      # the file picked in the list
        browser_enter()


@step
def s_loaded():
    s = bpy.context.scene.allset_game_exporter
    if again(s_loaded, lambda: len(names()) == 3, 10):
        return
    cur = ge().active_preset(s, 'MODEL')
    check(f"Enter loads Hero.json as a new preset named after the file, shown ({names()}, {cur.name})",
          names() == ["Hero", "New Model Default", "Hero1"] and cur.name == "Hero1"
          and file_browser()[0] is None)
    check(f"the loaded preset has the saved settings ({s.skinning})", s.skinning == C["skin"])
    if os.path.exists(C["file"]):
        os.remove(C["file"])


@step
def s_close():
    w = exporter()
    if w is not None:
        mw().close_later(w)


run()
