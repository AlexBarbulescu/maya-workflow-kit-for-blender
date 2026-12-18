"""In a real UI: File > Create Reference's option box opens the Reference Options window (Lock, Group, Group Name,
Load Settings, namespace, the Maya options Blender lacks greyed) with Reference / Apply / Save Settings / Reset
Settings; screenshot (ALLSET_GUI_SHOTS)."""

import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import check, ev, run, step, setup, screenshot, view3d, win  # noqa: E402

SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
C = {}


@step
def s_setup():
    setup()
    a, _r = view3d()
    C["mid"] = (a.x + a.width // 2, a.y + a.height // 2)
    ev('MOUSEMOVE', 'NOTHING', x=C["mid"][0], y=C["mid"][1])


@step
def s_open():
    cls = bpy.types.ALLSET_OT_opt_create_reference
    draw = cls.draw

    def spy(self, context):
        C["drawn"] = True
        return draw(self, context)
    cls.draw = spy
    with bpy.context.temp_override(window=win()):
        res = bpy.ops.allset.menu_option_box('INVOKE_DEFAULT', item="File/Create Reference...")
    check("the Create Reference option box runs", res in ({'FINISHED'}, {'RUNNING_MODAL'}))


@step
def s_wait():
    ev('MOUSEMOVE', 'NOTHING', x=20, y=win().height // 2)     # no tooltip over the rows


@step
def s_shot():
    check("the Reference Options window is open (drawn)", C.get("drawn", False))
    if SHOTS:
        screenshot(os.path.join(SHOTS, "gui_reference_options.png"))
    ev('ESC', 'PRESS')
    ev('ESC', 'RELEASE')


@step
def s_reference():
    # the window's Reference button = its command: the file browser, then Create Reference with these options
    with bpy.context.temp_override(window=win()):
        res = bpy.ops.allset.opt_create_reference('EXEC_DEFAULT', lock=True)
    check("Reference runs the command", res == {'FINISHED'})


@step
def s_wait2():
    pass


@step
def s_browser():
    wm = bpy.context.window_manager
    browsers = [a for w in wm.windows for a in w.screen.areas if a.type == 'FILE_BROWSER']
    check("Reference opens the file browser", bool(browsers))
    ops = [op.bl_idname for w in wm.windows for op in w.modal_operators]
    check("the browser belongs to Create Reference", any("create_reference" in i.lower() for i in ops))
    if SHOTS:
        screenshot(os.path.join(SHOTS, "gui_reference_options_browser.png"))
    ev('ESC', 'PRESS')
    ev('ESC', 'RELEASE')


run()
