"""Issue #596: Panels > Layouts lists Maya's arrangements (Single Pane, Two Panes Side by Side / Stacked, Three Panes
Split Top / Left / Bottom / Right, Four Panes, Previous / Next Arrangement) and each one lays the panels out like Maya:
the panes keep their order (a new scene: persp, side, front, top), Single Pane keeps the panel the menu belongs to,
Space brings the arrangement back, Previous / Next walk the arrangements shown."""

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


def panel_set(key, area):
    region = next(r for r in area.regions if r.type == 'WINDOW')
    with bpy.context.temp_override(window=win(), area=area, region=region, space_data=area.spaces.active):
        return bpy.ops.allset.panel_set(key=key)


def tap(area):
    region = next(r for r in area.regions if r.type == 'WINDOW')
    with bpy.context.temp_override(window=win(), area=area, region=region, space_data=area.spaces.active,
                                   region_data=region.data):
        return bpy.ops.allset.toggle_quad_view()


def cam(area):
    """The Maya camera a 3D View panel looks through: persp, top, front or side."""
    key = import_module(f"{MODULE}.operators.view").ortho_key(area.spaces.active.region_3d)
    import re
    return "persp" if key is None else re.match(r"[A-Za-z]+", str(key)).group(0).lower()


def places():
    """{camera: (column, row)} of the panels shown: column / row of the panel's centre in the layout (0 / 1 = left /
    right, top / bottom; 0.5 = across both)."""
    placed = fv().block(win().screen)
    if not placed:
        return {}
    u = fv().union(fv().rect(a) for a in placed.values())
    out = {}
    for a in placed.values():
        r = fv().rect(a)
        x0, x1 = (r[0] - u[0]) / (u[2] - u[0]), (r[2] - u[0]) / (u[2] - u[0])
        y0, y1 = (u[3] - r[3]) / (u[3] - u[1]), (u[3] - r[1]) / (u[3] - u[1])     # from the top
        col = 0.5 if x1 - x0 > 0.75 else (0 if x0 < 0.25 else 1)
        row = 0.5 if y1 - y0 > 0.75 else (0 if y0 < 0.25 else 1)
        out[cam(a)] = (col, row)
    return out


def settle(n=6):
    for _i in range(n):
        step(redraw)


@step
def s_setup():
    setup()
    load_maya_layout()


settle(5)


@step
def s_menu():
    data = import_module(f"{MODULE}.ui.panel_menu_data")
    labels = [r[2] if r[0] == "set" else "---" for r in data.LAYOUTS]
    check(f"Panels > Layouts rows {labels}", labels == [
        "Single Pane", "Two Panes Side by Side", "Two Panes Stacked", "Three Panes Split Top", "Three Panes Split Left",
        "Three Panes Split Bottom", "Three Panes Split Right", "Four Panes", "---", "Previous Arrangement",
        "Next Arrangement"])
    area, _r = view3d()
    check("Two Panes Side by Side -> FINISHED", panel_set("ARR_VERTICAL2", area) == {'FINISHED'})


settle()


@step
def s_two():
    p = places()
    check(f"a new scene's two panes: persp | side {p}", p == {"persp": (0, 0.5), "side": (1, 0.5)})
    C["area"] = fv().block(win().screen)["persp"]
    check("Three Panes Split Top -> FINISHED", panel_set("ARR_TOP3", C["area"]) == {'FINISHED'})


settle(10)


@step
def s_top3():
    p = places()
    check(f"Three Panes Split Top: persp | side over front {p}",
          p == {"persp": (0, 0), "side": (1, 0), "front": (0.5, 1)})
    check("every panel of the arrangement found", fv().whole_on(win().screen))
    panel_set("ARR_QUAD", fv().block(win().screen)["side"])


settle(10)


@step
def s_quad():
    p = places()
    check(f"Four Panes keeps the order: persp | side over top | front {p}",
          p == {"persp": (0, 0), "side": (1, 0), "top": (0, 1), "front": (1, 1)})
    for cfg, want in (("ARR_LEFT3", {"persp": (0, 0), "side": (1, 0.5), "front": (0, 1)}),):
        C["want"] = (cfg, want)
    panel_set("ARR_LEFT3", fv().block(win().screen)["persp"])


settle(10)


@step
def s_left3():
    cfg, want = C["want"]
    p = places()
    check(f"Three Panes Split Left: persp over front | side {p}", p == want)
    panel_set("ARR_BOTTOM3", fv().block(win().screen)["persp"])


settle(10)


@step
def s_bottom3():
    p = places()
    check(f"Three Panes Split Bottom: persp over front | side {p}",
          p == {"persp": (0.5, 0), "front": (0, 1), "side": (1, 1)})
    panel_set("ARR_RIGHT3", fv().block(win().screen)["persp"])


settle(10)


@step
def s_right3():
    p = places()
    check(f"Three Panes Split Right: persp | side over front {p}",
          p == {"persp": (0, 0.5), "side": (1, 0), "front": (1, 1)})
    panel_set("ARR_HORIZONTAL2", fv().block(win().screen)["persp"])


settle(10)


@step
def s_stacked():
    p = places()
    check(f"Two Panes Stacked: persp over side {p}", p == {"persp": (0.5, 0), "side": (0.5, 1)})
    panel_set("ARR_QUAD", fv().block(win().screen)["persp"])


settle(10)


@step
def s_single_pane():
    check("Four Panes again", len(places()) == 4)
    front = fv().block(win().screen)["front"]
    panel_set("ARR_SINGLE", front)


settle()


@step
def s_single_check():
    panes = fv().panes(win().screen)
    check(f"Single Pane keeps the panel the menu belongs to ({[cam(a) for a in panes]})",
          len(panes) == 1 and cam(panes[0]) == "front")
    tap(panes[0])


settle()


@step
def s_space_back():
    p = places()
    check(f"Space brings the arrangement back as it was {p}",
          p == {"persp": (0, 0), "side": (1, 0), "top": (0, 1), "front": (1, 1)})
    area = fv().block(win().screen)["persp"]
    check("Previous Arrangement -> FINISHED", panel_set("ARR_PREV", area) == {'FINISHED'})


settle()


@step
def s_prev():
    panes = fv().panes(win().screen)
    check(f"Previous Arrangement: the single front panel ({[cam(a) for a in panes]})",
          len(panes) == 1 and cam(panes[0]) == "front")
    panel_set("ARR_PREV", panes[0])


settle(10)


@step
def s_prev2():
    p = places()
    check(f"Previous Arrangement again: Four Panes {p}",
          p == {"persp": (0, 0), "side": (1, 0), "top": (0, 1), "front": (1, 1)})
    panel_set("ARR_NEXT", fv().block(win().screen)["persp"])


settle(10)


@step
def s_next():
    panes = fv().panes(win().screen)
    check(f"Next Arrangement: the single front panel again ({[cam(a) for a in panes]})",
          len(panes) == 1 and cam(panes[0]) == "front")
    C["single"] = panes[0]
    panel_set("ARR_VERTICAL2", panes[0])


settle()


@step
def s_swap():
    # from one panel an arrangement starts with that panel: front changes places with persp in pane 1
    p = places()
    check(f"from the front panel alone: front | side {p}", p == {"front": (0, 0.5), "side": (1, 0.5)})
    tap(fv().block(win().screen)["side"])


settle()


@step
def s_pop_side():
    panes = fv().panes(win().screen)
    check(f"Space over the side panel: it alone ({[cam(a) for a in panes]})",
          len(panes) == 1 and cam(panes[0]) == "side")
    panel_set("ARR_PREV", panes[0])


settle(10)


@step
def s_pop_prev():
    p = places()
    check(f"Previous: the arrangement as it was, front | side {p}", p == {"front": (0, 0.5), "side": (1, 0.5)})
    panel_set("ARR_PREV", fv().block(win().screen)["front"])


settle(10)


@step
def s_pop_prev2():
    p = places()
    check(f"Previous again: the same arrangement with the side panel first, side | front {p}",
          p == {"side": (0, 0.5), "front": (1, 0.5)})
    saved("Persp/Graph", fv().block(win().screen)["side"])


settle(12)


def saved(name, area):
    region = next(r for r in area.regions if r.type == 'WINDOW')
    with bpy.context.temp_override(window=win(), area=area, region=region):
        return bpy.ops.allset.saved_layout(name=name)


@step
def s_persp_graph():
    placed = fv().block(win().screen)
    kinds = sorted(a.type for a in placed.values())
    check(f"Saved Layouts > Persp/Graph: a 3D View over a Graph Editor ({kinds})",
          kinds == ['GRAPH_EDITOR', 'VIEW_3D'])
    if kinds == ['GRAPH_EDITOR', 'VIEW_3D']:
        v = next(a for a in placed.values() if a.type == 'VIEW_3D')
        g = next(a for a in placed.values() if a.type == 'GRAPH_EDITOR')
        share = g.height / (g.height + v.height)
        check(f"the persp view on top, the Graph Editor below, {share:.2f} of the height",
              v.y > g.y and cam(v) == "persp" and abs(share - 0.539) < 0.04)
    saved("Persp/Graph/Outliner", view3d_main())


settle(12)


@step
def s_persp_graph_outliner():
    placed = fv().block(win().screen)
    kinds = {a.type: a for a in placed.values()}
    check(f"Persp/Graph/Outliner: 3D View, Graph Editor, Outliner ({sorted(kinds)})",
          sorted(kinds) == ['GRAPH_EDITOR', 'OUTLINER', 'VIEW_3D'])
    if len(kinds) == 3:
        v, g, o = kinds['VIEW_3D'], kinds['GRAPH_EDITOR'], kinds['OUTLINER']
        check("the persp view across the top, the Outliner bottom left, the Graph Editor bottom right",
              v.y > g.y and v.y > o.y and o.x < g.x and v.width > g.width)
    region = next(r for r in view3d_main().regions if r.type == 'WINDOW')
    with bpy.context.temp_override(window=win(), area=view3d_main(), region=region):
        check("Tool Box Front/Persp -> FINISHED", bpy.ops.allset.quick_layout(layout='FRONT_PERSP') == {'FINISHED'})


def view3d_main():
    placed = fv().block(win().screen) or {}
    return next((a for a in placed.values() if a.type == 'VIEW_3D'), None) or view3d()[0]


settle(12)


@step
def s_front_persp():
    placed = fv().block(win().screen)
    kinds = sorted(a.type for a in placed.values())
    p = places() if kinds == ['VIEW_3D', 'VIEW_3D'] else kinds
    check(f"Front/Persp: front | persp {p}", p == {"front": (0, 0.5), "persp": (1, 0.5)})
    saved("Persp/Relationship Editor", view3d_main())


settle(12)


@step
def s_relationship():
    placed = fv().block(win().screen) or {}
    kinds = {a.type: a for a in placed.values()}
    check(f"Persp/Relationship Editor: a 3D View over an Outliner ({sorted(kinds)})",
          sorted(kinds) == ['OUTLINER', 'VIEW_3D'])
    if len(kinds) == 2:
        v, o = kinds['VIEW_3D'], kinds['OUTLINER']
        share = o.height / (o.height + v.height)
        check(f"the Outliner below, {share:.2f} of the height", v.y > o.y and abs(share - 0.39) < 0.04)
    C["windows"] = len(bpy.context.window_manager.windows)
    C["hs"] = saved("Hypershade/Persp", view3d_main())


settle(12)


@step
def s_hypershade_persp():
    wm = bpy.context.window_manager
    n = sum(1 for a in win().screen.areas if a.type == 'VIEW_3D' and not _column(a))
    check(f"Hypershade/Persp ran ({C['hs']}): the persp view alone in the main window ({n} 3D View panes)",
          C["hs"] == {'FINISHED'} and n == 1)
    check(f"... and the Hypershade window opened beside it ({C['windows']} -> {len(wm.windows)} windows)",
          len(wm.windows) == C["windows"] + 1)
    for w in list(wm.windows):
        if w != win():
            with bpy.context.temp_override(window=w):
                bpy.ops.wm.window_close()
    import_module(f"{MODULE}.switch").set_mode(False)


def _column(area):
    return import_module(f"{MODULE}.ui.toolbox").is_toolbox(area.spaces.active)


C = {}


settle(4)


@step
def s_blender():
    n = sum(1 for a in win().screen.areas if a.type == 'VIEW_3D')
    check(f"switching to Blender folds the arrangement back ({n} 3D Views)", n == 1)


run()
