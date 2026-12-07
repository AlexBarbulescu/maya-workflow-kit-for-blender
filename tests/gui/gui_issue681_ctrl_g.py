"""Issue #681: in the Maya Workflow Kit layout, two spheres made from the Create menu, both selected, Ctrl+G (a held
Ctrl key, then G) groups them under a new group with the mouse over the main view, the Outliner, the view's menu bar
and its tool bar, like Maya. P with the mouse over the view's tool bar parents the first sphere under the second.
Real key events."""

import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim  # noqa: E402
from sim import check, load_maya_layout, run, setup, step, view3d, win  # noqa: E402

C = {}


def redraw():
    for a in win().screen.areas:
        a.tag_redraw()


def groups():
    return [o for o in bpy.context.scene.objects if o.type == 'EMPTY' and o.children]


def area_centre(kind):
    if kind == 'VIEW':
        area, reg = view3d()
    elif kind in ('HEADER', 'TOOL_HEADER'):
        area, _reg = view3d()
        reg = next(r for r in area.regions if r.type == kind and r.height > 1)
        return reg.x + reg.width // 2, reg.y + reg.height // 2
    else:
        area = next(a for a in win().screen.areas if a.type == 'OUTLINER')
        reg = next(r for r in area.regions if r.type == 'WINDOW')
    return reg.x + reg.width // 2, reg.y + reg.height // 2


def spheres():
    area, region = view3d()
    for o in list(bpy.context.scene.objects):
        if o.type == 'MESH' or o.type == 'EMPTY':
            bpy.data.objects.remove(o)
    with bpy.context.temp_override(window=win(), area=area, region=region):
        for x in (-2, 2):
            bpy.ops.allset.create(kind='SPHERE')
            bpy.context.active_object.location.x = x
    for o in bpy.context.scene.objects:
        o.select_set(o.type == 'MESH')
    C["n"] = len(groups())


def ctrl_g(kind):
    def move():
        C["xy"] = area_centre(kind)
        sim.ev('MOUSEMOVE', 'NOTHING', x=C["xy"][0], y=C["xy"][1])

    def key():
        x, y = C["xy"]
        sim.ev('MOUSEMOVE', 'NOTHING', x=x + 1, y=y)
        sim.ev('LEFT_CTRL', 'PRESS', x=x, y=y)
        sim.ev('G', 'PRESS', x=x, y=y, ctrl=True)
        sim.ev('G', 'RELEASE', x=x, y=y, ctrl=True)
        sim.ev('LEFT_CTRL', 'RELEASE', x=x, y=y)

    def look():
        got = groups()
        check(f"Ctrl+G over the {kind} grouped the two spheres ({[o.name for o in got]})",
              len(got) == C["n"] + 1 and any(len(o.children) == 2 for o in got))
    step(move)
    step(key)
    step(redraw)
    step(look)


@step
def s_setup():
    setup()
    load_maya_layout()


step(redraw)
step(spheres)
ctrl_g('VIEW')
step(spheres)
ctrl_g('OUTLINER')
for _k in ('HEADER', 'TOOL_HEADER'):
    step(spheres)
    ctrl_g(_k)


def s_select_child():
    a, b = sorted((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: o.location.x)
    for o in bpy.context.scene.objects:
        o.select_set(False)
    a.select_set(True)
    b.select_set(True)
    bpy.context.view_layer.objects.active = b       # Maya: the last picked one is the parent
    C["pair"] = (a.name, b.name)
    C["xy"] = area_centre('TOOL_HEADER')
    sim.ev('MOUSEMOVE', 'NOTHING', x=C["xy"][0], y=C["xy"][1])


def s_p():
    x, y = C["xy"]
    sim.ev('MOUSEMOVE', 'NOTHING', x=x + 1, y=y)
    sim.ev('P', 'PRESS', x=x, y=y)
    sim.ev('P', 'RELEASE', x=x, y=y)


def s_parented():
    a, b = (bpy.data.objects[n] for n in C["pair"])
    check(f"P over the tool bar parented {a.name} under {b.name} (parent {a.parent and a.parent.name})", a.parent == b)


step(spheres)
step(s_select_child)
step(s_p)
step(redraw)
step(s_parented)

run()
