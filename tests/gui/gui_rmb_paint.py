"""RMB on a mesh > Paint in a real UI: the cascade is filled from the object under the pointer (Paint Select, 3D Paint,
then deltaMush and mesh, like Maya), a node's cascade opens from it, and releasing on deltaMush1-weights starts Weight
Paint on that deformer's weights. Screenshot: gui_rmb_paint.png."""

import os
import sys
from importlib import import_module

import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, run, setup, screenshot, step, win, load_maya_layout  # noqa: E402

SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
C = {}


def draw():
    return import_module(MODULE + ".marking.draw")


def main_view():
    status_line = import_module(MODULE + ".ui.status_line")
    return status_line.main_view3d(win().screen)


def redraw():
    for a in win().screen.areas:
        a.tag_redraw()


def session():
    return draw().ACTIVE.get("session")


def row_xy(s, label, level):
    lay, (cx, cy) = s.stack[level]
    it = next((i for i in lay.items if i.label == label), None)
    if it is None:
        return None
    _area, region = main_view()
    return (region.x + int(cx + (it.rect[0] + it.rect[2]) / 2),
            region.y + int(cy + (it.rect[1] + it.rect[3]) / 2))


def _glide():
    pts = C.get("pts")
    if not pts:
        return
    x, y = pts.pop(0)
    C["pos"] = (x, y)
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
    if pts:
        import sim
        sim._steps.insert(0, _glide)


def move_to(xy, n=8):
    """One MOUSEMOVE per tick from the last position to ``xy``: across first, then up or down (a cascade's row is
    reached without crossing the rows of the menu under it), ``n`` steps per leg."""
    a = C.get("pos") or C["rmb"]
    pts = []
    for b, c in ((a, (xy[0], a[1])), ((xy[0], a[1]), xy)):
        pts += [(round(b[0] + (c[0] - b[0]) * k / n), round(b[1] + (c[1] - b[1]) * k / n)) for k in range(1, n + 1)]
    C["pts"] = pts
    import sim
    sim._steps.insert(0, _glide)


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_scene():
    bpy.ops.allset.keymap_activate()
    area, region = main_view()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.allset.create(kind='CUBE')
    ob = bpy.data.objects["pCube1"]
    ob.modifiers.new("deltaMush1", 'CORRECTIVE_SMOOTH')
    bpy.ops.object.select_all(action='DESELECT')
    redraw()


@step
def s_rmb_press():
    area, region = main_view()
    ob = bpy.data.objects["pCube1"]
    p = location_3d_to_region_2d(region, region.data, ob.location)
    x, y = region.x + int(p.x), region.y + int(p.y)
    C["rmb"] = (x, y)
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
    ev('RIGHTMOUSE', 'PRESS', x=x, y=y)


@step
def s_rmb_wait():
    redraw()


@step
def s_to_paint():
    s = session()
    check("RMB on pCube1 opens the object marking menu", s is not None)
    xy = s and row_xy(s, "Paint", 0)
    check("the list has a Paint row", xy is not None)
    if xy:
        move_to(xy)


@step
def s_paint_open():
    s = session()
    labels = [it.label for it in s.stack[-1][0].items] if s and len(s.stack) > 1 else None
    check(f"Paint cascade = Paint Select, 3D Paint, deltaMush, mesh ({labels})",
          labels == ["Paint Select", "3D Paint", "deltaMush", "mesh"])
    xy = row_xy(s, "deltaMush", 1) if labels else None
    if xy:
        move_to(xy)


@step
def s_node_open():
    s = session()
    labels = [it.label for it in s.stack[-1][0].items] if s and len(s.stack) > 2 else None
    check(f"deltaMush cascade = deltaMush1-weights ({labels})", labels == ["deltaMush1-weights"])
    redraw()


@step
def s_shot():
    if SHOTS:
        screenshot(os.path.join(SHOTS, "gui_rmb_paint.png"))
    s = session()
    xy = row_xy(s, "deltaMush1-weights", 2) if s and len(s.stack) > 2 else C["rmb"]
    move_to(xy)


@step
def s_release():
    x, y = C.get("pos") or C["rmb"]
    ev('RIGHTMOUSE', 'RELEASE', x=x, y=y)


@step
def s_released():
    redraw()


@step
def s_painting():
    ob = bpy.data.objects["pCube1"]
    md = ob.modifiers.get("deltaMush1")
    check(f"Weight Paint on pCube1 ({bpy.context.mode})", bpy.context.mode == 'PAINT_WEIGHT')
    check("deltaMush1 has a weight group, the active one",
          md is not None and md.vertex_group in ob.vertex_groups
          and ob.vertex_groups.active is not None and ob.vertex_groups.active.name == md.vertex_group)


run()
