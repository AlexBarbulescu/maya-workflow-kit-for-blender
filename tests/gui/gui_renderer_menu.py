"""The Renderer menu in a real UI: in the Rendering menu set the menu bar ends with Renderer; it opens with Render View
and the lights, Mesh Light / Photometric Light greyed; Physical Sky from it lights the scene with a sky on the dome's
World. Shots with ``--shots``."""

import os
import sys
from importlib import import_module

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, load_maya_layout, run, screenshot, setup, step, view3d, win  # noqa: E402

SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
C = {}


def mod(name):
    return import_module(MODULE + name)


def shot(name):
    if SHOTS:
        screenshot(os.path.join(SHOTS, name))


@step
def s_setup():
    setup()
    load_maya_layout()
    mod(".preferences").get(bpy.context).menu_set = "renderingMenuSet"
    for a in win().screen.areas:
        a.tag_redraw()


@step
def s_bar():
    tree = mod(".ui.menu_tree")
    names = tree.menus_for_set(tree.current_set(bpy.context))
    check(f"the Rendering menu set's bar has Renderer ({names[-3:]})", "kitRendererMenu" in names)
    area, region = view3d()
    x, y = region.x + 200, region.y + region.height - 40
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
    with bpy.context.temp_override(window=win(), area=area, region=region):
        C["menu"] = bpy.ops.wm.call_menu(name=tree.menu_idname("kitRendererMenu"))


@step
def s_menu_shot():
    shot("renderer_menu.png")
    check(f"the Renderer menu opens ({C['menu']})", C["menu"] == {'FINISHED'} or C["menu"] == {'INTERFACE'})
    area, region = view3d()
    ev('ESC', 'PRESS', x=region.x + 200, y=region.y + 200)
    ev('ESC', 'RELEASE', x=region.x + 200, y=region.y + 200)
    with bpy.context.temp_override(window=win(), area=area, region=region):
        C["sky"] = bpy.ops.allset.menu_item(item="Renderer/Physical Sky")


@step
def s_sky():
    world = bpy.context.scene.world
    bg = world.node_tree.nodes.get("Maya Dome") if world is not None else None
    src = bg.inputs["Color"].links[0].from_node.type if bg is not None and bg.inputs["Color"].is_linked else None
    check(f"Renderer > Physical Sky puts a sky on the World ({C['sky']}, {src})", src == 'TEX_SKY')


run()
