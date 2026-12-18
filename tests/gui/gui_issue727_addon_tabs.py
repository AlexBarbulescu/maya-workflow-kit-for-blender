"""#727: a shelf button made from Shelf > Add-on Tabs shows that add-on's tab in the 3D View sidebar of the Maya layout,
and the same button on the shown tab hides the sidebar again. A sample add-on panel stands in for the add-on."""

import os
import sys
from importlib import import_module

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, load_maya_layout, run, setup, step, win  # noqa: E402


class SAMPLE_PT_rig(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "SampleRig"
    bl_label = "Sample Rig"

    def draw(self, context):
        self.layout.label(text="rig")


SAMPLE_PT_rig.__module__ = "sample_addon"
C = {}


def view():
    return import_module(MODULE + ".ui.status_line").main_view3d(win().screen)


def sidebar():
    area = view()[0]
    return area.spaces.active, next(r for r in area.regions if r.type == 'UI')


def store():
    return import_module(MODULE + ".ui.shelf_store")


def run_button():
    """Run the Custom shelf button the way the shelf runs a script button."""
    shelf_run = import_module(MODULE + ".ui.shelf_run")
    rec = next(b for b in store().user_data()["shelves"][0]["buttons"] if b["label"] == "SampleRig")
    with bpy.context.temp_override(window=win()):
        ok, msg = shelf_run.run_script(bpy.context, rec["label"], rec["script"])
    C.setdefault("runs", []).append((ok, msg))


def idle():
    pass


@step
def s_setup():
    setup()
    load_maya_layout()
    bpy.utils.register_class(SAMPLE_PT_rig)


@step
def s_add():
    tabs = import_module(MODULE + ".ui.shelf_addon_tabs")
    check(f"the sample add-on tab is listed ({tabs.addon_tabs()})", "SampleRig" in tabs.addon_tabs())
    store().set_current(bpy.context, store().USER_PREFIX + "Custom")
    with bpy.context.temp_override(window=win()):
        res = bpy.ops.allset.shelf_add_addon_tab(category="SampleRig")
    check(f"Shelf > Add-on Tabs adds the button to Custom ({res})", res == {'FINISHED'})
    space, _region = sidebar()
    space.show_region_ui = False


step(run_button)
step(idle)
step(idle)


@step
def s_shown():
    space, region = sidebar()
    check(f"the button ran ({C['runs'][-1]})", C["runs"][-1][0])
    check("the 3D View sidebar is shown", space.show_region_ui)
    check(f"on the add-on's tab ({region.active_panel_category})", region.active_panel_category == "SampleRig")


step(run_button)
step(idle)


@step
def s_hidden():
    space, _region = sidebar()
    check("the button again on the shown tab hides the sidebar", not space.show_region_ui)
    data = store().user_data()
    data["shelves"][0]["buttons"][:] = [b for b in data["shelves"][0]["buttons"] if b["label"] != "SampleRig"]
    store().save_user()
    bpy.utils.unregister_class(SAMPLE_PT_rig)


run()
