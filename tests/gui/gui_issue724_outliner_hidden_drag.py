"""#724: hidden objects middle-drag in the Maya Outliner like visible ones. A hidden row that is not picked, and a
row picked then hidden with h (Maya keeps it selected), dropped onto another row = parented under it."""

import os
import sys
from importlib import import_module

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, load_maya_layout, run, setup, step, win  # noqa: E402

C = {}


def tree():
    return import_module(MODULE + ".ui.outliner_tree")


def outliner():
    area = max((a for a in win().screen.areas if a.type == 'OUTLINER'), key=lambda a: a.height)
    return area, next(r for r in area.regions if r.type == 'WINDOW')


def redraw_all():
    for area in win().screen.areas:
        area.tag_redraw()


def rows():
    area, region = outliner()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        return tree().rows_for(bpy.context, area.spaces.active)


def row_point(label):
    area, region = outliner()
    rs = rows()
    t = tree()
    u = t.unit(bpy.context.preferences)
    k = next(i for i, r in enumerate(rs) if r.label == label)
    y0, y1 = t.row_rect(area, region, k, u, len(rs))
    return region.x + int((rs[k].depth + 3.0) * u), region.y + int(y1 - 0.5 * (y1 - y0))


def park():
    _area, region = outliner()
    ev('MOUSEMOVE', 'NOTHING', x=region.x + 10, y=region.y + 4)


def wait(n=6):
    for _ in range(n):
        step(redraw_all)


def mmb_drag(src, dst):
    def s():
        p0, p1 = row_point(src), row_point(dst)
        ev('MOUSEMOVE', 'NOTHING', x=p0[0], y=p0[1])
        ev('MIDDLEMOUSE', 'PRESS', x=p0[0], y=p0[1])
        for k in range(1, 7):
            ev('MOUSEMOVE', 'NOTHING', x=p0[0] + (p1[0] - p0[0]) * k // 6, y=p0[1] + (p1[1] - p0[1]) * k // 6)
        ev('MIDDLEMOUSE', 'RELEASE', x=p1[0], y=p1[1])
    step(s)
    step(park)
    wait()


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_scene():
    tree().ENABLED = True
    bpy.ops.allset.keymap_activate()
    coll = bpy.context.scene.collection
    for name, x in (("pCube1", 0.0), ("pSphere1", 4.0), ("pCylinder1", -4.0)):
        ob = bpy.data.objects.new(name, bpy.data.meshes.new(name.replace("1", "Shape1")))
        ob.location = (x, 2.0, 0.0)
        coll.objects.link(ob)
    for ob in bpy.context.view_layer.objects:
        ob.select_set(False)
    bpy.data.objects["pCylinder1"].hide_viewport = True       # hidden, its row not picked
    bpy.context.view_layer.update()
    C["cyl"] = bpy.data.objects["pCylinder1"].matrix_world.translation.copy()
    C["cube"] = bpy.data.objects["pCube1"].matrix_world.translation.copy()
    park()


wait()
mmb_drag("pCylinder1", "pSphere1")


@step
def s_unpicked():
    cyl = bpy.data.objects["pCylinder1"]
    check(f"a hidden row middle-dragged onto pSphere1 goes under it ({cyl.parent and cyl.parent.name})",
          cyl.parent is not None and cyl.parent.name == "pSphere1")
    moved = (cyl.matrix_world.translation - C["cyl"]).length
    check(f"it stays where it was ({moved:.4f})", moved < 1e-3)
    check("it stays hidden", cyl.hide_viewport)
    # pick pCube1 in the Outliner, then h over the Outliner: hidden and still picked (Maya)
    x, y = row_point("pCube1")
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
    ev('LEFTMOUSE', 'PRESS', x=x, y=y)
    ev('LEFTMOUSE', 'RELEASE', x=x, y=y)


wait()


@step
def s_hide():
    x, y = row_point("pCube1")
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
    ev('H', 'PRESS', x=x, y=y)
    ev('H', 'RELEASE', x=x, y=y)


wait()


@step
def s_hidden():
    cube = bpy.data.objects["pCube1"]
    area, _region = outliner()
    with bpy.context.temp_override(window=win(), area=area):
        picked = tree().row_state(bpy.context, next(r for r in rows() if r.label == "pCube1"), set())[0]
    check(f"h hid pCube1 and its row stays picked ({cube.hide_viewport}, {picked})", cube.hide_viewport and picked)


mmb_drag("pCube1", "pSphere1")


@step
def s_picked():
    cube = bpy.data.objects["pCube1"]
    check(f"the picked hidden row middle-dragged onto pSphere1 goes under it ({cube.parent and cube.parent.name})",
          cube.parent is not None and cube.parent.name == "pSphere1")
    moved = (cube.matrix_world.translation - C["cube"]).length
    check(f"it stays where it was ({moved:.4f})", moved < 1e-3)
    check("it stays hidden", cube.hide_viewport)


run()
