"""Issue #732: Four View pressed again (Tool Box quick layout, Panels > Layouts, hotbox) never adds panels, also when
pressed again before the four view is whole; Single Perspective View brings any number of panels in the viewport
back to one persp panel, and Four View then makes four of it; Space tapped twice quickly leaves one or four panels."""

import os
import sys
from importlib import import_module

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, load_maya_layout, run, setup, step, view3d, win  # noqa: E402

C = {}


def fv():
    return import_module(f"{MODULE}.ui.four_view")


def redraw():
    for a in win().screen.areas:
        a.tag_redraw()


def settle(n=8):
    for _i in range(n):
        step(redraw)


def region_of(area):
    return next(r for r in area.regions if r.type == 'WINDOW')


def quick(layout):
    area = fv().panes(win().screen)[0]
    with bpy.context.temp_override(window=win(), area=area, region=region_of(area)):
        return bpy.ops.allset.quick_layout(layout=layout)


def tap(area):
    region = region_of(area)
    with bpy.context.temp_override(window=win(), area=area, region=region, space_data=area.spaces.active,
                                   region_data=region.data):
        return bpy.ops.allset.toggle_quad_view()


def n_panes():
    return len(fv().panes(win().screen))


def n_areas():
    return len(win().screen.areas)


@step
def s_setup():
    setup()
    load_maya_layout()


settle(5)


@step
def s_four_twice():
    C["areas"] = n_areas()
    C["one"] = n_panes()
    quick('FOUR')
    quick('FOUR')            # pressed again before the four view's last row is split


settle()


@step
def s_four_twice_check():
    check(f"one panel at the start ({C['one']})", C["one"] == 1)
    check(f"Four View pressed twice quickly: four panels ({n_panes()}), {n_areas()} areas (was {C['areas']})",
          n_panes() == 4 and n_areas() == C["areas"] + 3 and fv().whole_on(win().screen))
    for _i in range(3):
        quick('FOUR')


settle()


@step
def s_four_again_check():
    check(f"Four View pressed three more times: still four panels ({n_panes()})",
          n_panes() == 4 and n_areas() == C["areas"] + 3 and fv().whole_on(win().screen))
    # a viewport split many times (an older kit, or Blender's own Split): the persp panel split twice more
    persp = fv().block(win().screen)["persp"]
    with bpy.context.temp_override(window=win(), screen=win().screen, area=persp, region=region_of(persp)):
        bpy.ops.screen.area_split(direction='VERTICAL', factor=0.4)


settle(3)


@step
def s_split_more():
    big = max(fv().panes(win().screen), key=lambda a: a.width * a.height)
    with bpy.context.temp_override(window=win(), screen=win().screen, area=big, region=region_of(big)):
        bpy.ops.screen.area_split(direction='HORIZONTAL', factor=0.6)


settle(3)


@step
def s_broken_single():
    C["broken"] = n_panes()
    quick('SINGLE')


settle()


@step
def s_broken_single_check():
    panes = fv().panes(win().screen)
    check(f"a viewport of {C['broken']} panels: Single Perspective View leaves one ({len(panes)})",
          C["broken"] >= 6 and len(panes) == 1 and n_areas() == C["areas"])
    cam = import_module(f"{MODULE}.operators.view").ortho_key(panes[0].spaces.active.region_3d) if panes else "?"
    check(f"... the persp camera's panel ({cam})", cam is None)
    quick('FOUR')


settle()


@step
def s_four_after_repair():
    check(f"Four View after that: four panels ({n_panes()})",
          n_panes() == 4 and n_areas() == C["areas"] + 3 and fv().whole_on(win().screen))
    quick('SINGLE')
    quick('SINGLE')


settle()


@step
def s_single_twice():
    check(f"Single Perspective View pressed twice: one panel ({n_panes()})",
          n_panes() == 1 and n_areas() == C["areas"])
    area = fv().panes(win().screen)[0]
    tap(area)
    tap(area)            # Space tapped twice quickly


settle()


@step
def s_space_twice():
    n = n_panes()
    check(f"Space tapped twice quickly: one or four panels, never more ({n}, {n_areas()} areas)",
          (n == 1 and n_areas() == C["areas"]) or (n == 4 and n_areas() == C["areas"] + 3))
    area = fv().panes(win().screen)[0]
    for _i in range(3):
        tap(area)


settle(12)


@step
def s_space_more():
    n = n_panes()
    check(f"Space tapped three more times quickly: one or four panels ({n}, {n_areas()} areas)",
          (n == 1 and n_areas() == C["areas"]) or (n == 4 and n_areas() == C["areas"] + 3))
    if n == 1:
        quick('FOUR')


settle()


def split_biggest(direction, factor):
    def fn():
        big = max(fv().panes(win().screen), key=lambda a: a.width * a.height)
        with bpy.context.temp_override(window=win(), screen=win().screen, area=big, region=region_of(big)):
            bpy.ops.screen.area_split(direction=direction, factor=factor)
    step(fn)
    settle(3)


split_biggest('VERTICAL', 0.4)
split_biggest('HORIZONTAL', 0.6)


@step
def s_broken_four():
    C["broken"] = n_panes()
    quick('FOUR')


settle(10)


@step
def s_broken_four_check():
    check(f"a viewport of {C['broken']} panels: Four View makes four of it ({n_panes()}, {n_areas()} areas)",
          C["broken"] >= 6 and n_panes() == 4 and n_areas() == C["areas"] + 3 and fv().whole_on(win().screen))


split_biggest('VERTICAL', 0.4)
split_biggest('HORIZONTAL', 0.6)


@step
def s_broken_pane():
    C["broken"] = n_panes()
    area = fv().panes(win().screen)[0]
    with bpy.context.temp_override(window=win(), area=area, region=region_of(area)):
        C["got"] = bpy.ops.allset.panel_set(key="ARR_SINGLE")


settle()


@step
def s_broken_pane_check():
    check(f"a viewport of {C['broken']} panels: Panels > Layouts > Single Pane leaves one ({n_panes()}, {C['got']})",
          C["broken"] >= 6 and n_panes() == 1 and n_areas() == C["areas"])


run()
