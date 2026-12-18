"""Your own saved layouts: Save Current Layout... keeps the panels shown (arrangement, editors, sizes) under a name,
Panels > Saved Layouts shows it again, and a Tool Box quick layout button given it from its right-click menu shows it
when clicked, like Maya. Deleting it puts the button back to its Maya layout."""

import os
import sys
from importlib import import_module

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, find_button, load_maya_layout, run, screenshot, setup, step, view3d, win  # noqa: E402

C = {}

NAME = "My Graph"


def fv():
    return import_module(f"{MODULE}.ui.four_view")


def ul():
    return import_module(f"{MODULE}.ui.user_layouts")


def redraw():
    for a in win().screen.areas:
        a.tag_redraw()


def settle(n=12):
    for _i in range(n):
        step(redraw)


def in_view(op, *args, **kw):
    placed = fv().block(win().screen) or {}
    area = next((a for a in placed.values() if a.type == 'VIEW_3D'), None) or view3d()[0]
    region = next(r for r in area.regions if r.type == 'WINDOW')
    with bpy.context.temp_override(window=win(), area=area, region=region):
        return op(*args, **kw)


def kinds():
    return sorted(a.type for a in (fv().block(win().screen) or {}).values())


@step
def s_setup():
    setup()
    load_maya_layout()
    for name in ul().names():
        ul().delete(name)
    ul().set_button(2, ul().BUTTONS[2])


settle(5)


@step
def s_persp_graph():
    check("Maya's Persp/Graph -> FINISHED", in_view(bpy.ops.allset.saved_layout, name="Persp/Graph") == {'FINISHED'})


settle()


@step
def s_save():
    check(f"Persp/Graph shown ({kinds()})", kinds() == ['GRAPH_EDITOR', 'VIEW_3D'])
    got = in_view(bpy.ops.allset.save_layout, 'EXEC_DEFAULT', name=NAME, slot=2)
    check(f"Save Current Layout -> FINISHED ({got})", got == {'FINISHED'})
    saved = ul().layouts().get(NAME)
    check(f"saved: two panes stacked, persp over a Graph Editor ({saved})",
          saved is not None and saved[0] == "horizontal2" and sorted(t for _r, t in saved[1]) == ['FCURVES', 'VIEW_3D'])
    check("the third quick layout button now holds it", ul().button_layout(2) == NAME)
    check("Maya's layout names can't be taken",
          in_view(bpy.ops.allset.save_layout, 'EXEC_DEFAULT', name="Four View") == {'CANCELLED'})
    in_view(bpy.ops.allset.quick_layout, layout='SINGLE')


settle()


@step
def s_single():
    check(f"Single Perspective View: one panel ({kinds()})", kinds() == [])
    # the Tool Box's third button (slot 2): the layout put on it, not Front/Persp
    in_view(bpy.ops.allset.quick_layout, layout='FRONT_PERSP', slot=2)


settle()


@step
def s_button():
    check(f"the button shows the saved layout: persp over a Graph Editor ({kinds()})",
          kinds() == ['GRAPH_EDITOR', 'VIEW_3D'])
    in_view(bpy.ops.allset.quick_layout, layout='FOUR')


settle()


@step
def s_menu():
    check(f"Four View: four panels ({kinds()})", len(kinds()) == 4)
    check("Panels > Saved Layouts runs it -> FINISHED",
          in_view(bpy.ops.allset.saved_layout, name=NAME) == {'FINISHED'})


settle()


# --- right-click on the third Tool Box quick layout button: Maya's list, the pick goes on the button ---------------

def toolbox():
    tb = import_module(f"{MODULE}.ui.toolbox")
    area = next(a for a in win().screen.areas if a.type == 'VIEW_3D' and tb.is_toolbox(a.spaces.active))
    return area, next(r for r in area.regions if r.type == 'TOOLS')


step(find_button(toolbox, lambda path, cmd: "quick_layout" in cmd and "FRONT_PERSP" in cmd, C, "third", step_px=4,
                 x_frac=0.5))


@step
def s_shown():
    check(f"Saved Layouts > {NAME} shows it ({kinds()})", kinds() == ['GRAPH_EDITOR', 'VIEW_3D'])


@step
def s_rmb():
    check(f"found the third quick layout button ({C.get('third')})", C.get("third"))
    if C.get("third"):
        ev('MOUSEMOVE', 'NOTHING', x=C["third"][0], y=C["third"][1])
        ev('RIGHTMOUSE', 'PRESS')
        ev('RIGHTMOUSE', 'RELEASE')


settle(4)


@step
def s_rmb_menu():
    shots = os.environ.get("ALLSET_GUI_SHOTS")
    if shots:
        screenshot(os.path.join(shots, "user_saved_layouts_rmb.png"))
    ev('ESC', 'PRESS')
    ev('ESC', 'RELEASE')


settle(4)


@step
def s_delete():
    check("Delete -> FINISHED", bpy.ops.allset.delete_layout(name=NAME) == {'FINISHED'})
    check("deleted: gone from the list, the button back to Front/Persp",
          NAME not in ul().names() and ul().button_layout(2) == "Front/Persp")


run()
