"""#616 in a real UI: a kit skeleton hidden with Ctrl+H in Object Mode (its root joint hidden) is left out of
Ctrl+Shift+A (Select All), Ctrl+Shift+I (Invert Selection), a lasso and a marquee, like Maya's Select All; Select >
Hierarchy from its parent still picks it (Maya picks hidden joints there)."""

import os
import sys
from importlib import import_module

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, load_maya_layout, run, setup, step, win  # noqa: E402

GUI_TIMEOUT = 200
C = {}


def mod(name):
    return import_module(MODULE + name)


def v3d():
    area = max((a for a in win().screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)
    return area, next(r for r in area.regions if r.type == 'WINDOW')


def redraw():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            a.tag_redraw()


def again(fn, cond, limit=40):
    C.setdefault(fn.__name__, 0)
    if not cond() and C[fn.__name__] < limit:
        C[fn.__name__] += 1
        import sim
        sim._steps.insert(0, fn)
        redraw()
        return True
    return False


def hg_area():
    mw = mod(".ui.marked_window")
    w = mw.find_window(bpy.context, "HYPERGRAPH")
    if w is None:
        return None, None, None
    area = next(a for a in w.screen.areas if mw.kind_of(a) == "HYPERGRAPH")
    return w, area, next(r for r in area.regions if r.type == 'WINDOW')


def arm():
    return bpy.data.objects[C["arm"]]


def hidden():
    """Joints hidden in the views (own Visibility off, or below a joint whose Visibility is off)."""
    lj = mod(".ui.layer_joints")
    return sorted(n for n, v in lj.state(arm()).items() if v == lj.HIDDEN)


def over_view():
    _a, r = v3d()
    ev('MOUSEMOVE', 'NOTHING', x=r.x + r.width // 2, y=r.y + r.height // 3)


def key(t, **m):
    ev(t, 'PRESS', **m)
    ev(t, 'RELEASE', **m)


def hev(type, value, x, y, **kw):
    C["w"].event_simulate(type=type, value=value, x=int(x), y=int(y), **kw)


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_scene():
    bpy.ops.allset.keymap_activate()
    ctx = bpy.context
    joints = mod(".operators.joints")
    a = joints.new_skeleton(ctx)
    names, parent = [], None
    for z in (0.0, 1.0, 2.0):
        parent = joints.add_joint(a, Vector((0, 0, z)), parent, length=0.5)
        names.append(parent)
    joints.finish(ctx, a, names)
    if ctx.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for o in ctx.view_layer.objects:
        o.select_set(o == a)
    ctx.view_layer.objects.active = a
    C.update(arm=a.name, names=names)
    over_view()
    key('H', ctrl=True)


@step
def s_hidden():
    check(f"Ctrl+H hides the skeleton's root joint ({hidden()})", hidden() == sorted(C["names"]))
    area, region = v3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.allset.create(kind='CUBE')
    C["cube"] = bpy.context.active_object.name
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    over_view()
    key('A', ctrl=True, shift=True)          # Select All


@step
def s_select_all_check():
    cube = bpy.data.objects[C["cube"]]
    check(f"Ctrl+Shift+A selects the cube, not the skeleton with its root joint hidden (cube {cube.select_get()}, "
          f"skeleton {arm().select_get()})", cube.select_get() and not arm().select_get())
    for o in bpy.context.view_layer.objects:
        o.select_set(o == cube)
    over_view()
    key('I', ctrl=True, shift=True)          # Invert Selection


@step
def s_invert_check():
    cube = bpy.data.objects[C["cube"]]
    check(f"Ctrl+Shift+I leaves the hidden skeleton out (cube {cube.select_get()}, skeleton {arm().select_get()})",
          not cube.select_get() and not arm().select_get())
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    area, region = v3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.wm.tool_set_by_id(name="builtin.select_lasso")
    import math
    from bpy_extras.view3d_utils import location_3d_to_region_2d
    c = location_3d_to_region_2d(region, area.spaces.active.region_3d, Vector((0.0, 0.0, 0.0)))
    cx, cy = c.x + region.x, c.y + region.y           # a ring around the cube and the skeleton's origin
    C["lasso"] = [(int(cx + 60 * math.cos(2 * math.pi * k / 16)), int(cy + 60 * math.sin(2 * math.pi * k / 16)))
                  for k in range(17)]


@step
def s_lasso_press():
    x0, y0 = C["lasso"][0]               # a tick after the tool change: its keymap is in use
    for k in ('LEFT_CTRL', 'LEFT_SHIFT'):  # the Ctrl+Shift keys before are let go
        ev(k, 'PRESS')
        ev(k, 'RELEASE')
    ev('MOUSEMOVE', 'NOTHING', x=x0, y=y0)
    ev('LEFTMOUSE', 'PRESS', x=x0, y=y0)


def _lasso_move(k):
    def f():
        x, y = C["lasso"][k + 1]
        ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
    f.__name__ = f"s_lasso_move_{k}"
    return f


for _k in range(16):            # one pointer move per tick, like a hand-drawn lasso
    step(_lasso_move(_k))


@step
def s_lasso_release():
    x, y = C["lasso"][-1]
    ev('LEFTMOUSE', 'RELEASE', x=x, y=y)


@step
def s_lasso_wait():
    pass


@step
def s_lasso_check():
    cube = bpy.data.objects[C["cube"]]
    check(f"a lasso around them picks the cube, not the hidden skeleton (cube {cube.select_get()}, "
          f"skeleton {arm().select_get()})", cube.select_get() and not arm().select_get())
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    area, region = v3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.wm.tool_set_by_id(name="builtin.select_box")
    C["box"] = ((region.x + 30, region.y + 30), (region.x + region.width - 30, region.y + region.height - 60))


@step
def s_marquee_press():
    (x0, y0), (x1, y1) = C["box"]
    ev('MOUSEMOVE', 'NOTHING', x=x0, y=y0)
    ev('LEFTMOUSE', 'PRESS', x=x0, y=y0)


@step
def s_marquee_move():
    (x0, y0), (x1, y1) = C["box"]
    for i in range(1, 9):
        ev('MOUSEMOVE', 'NOTHING', x=x0 + (x1 - x0) * i // 8, y=y0 + (y1 - y0) * i // 8)


@step
def s_marquee_release():
    (x0, y0), (x1, y1) = C["box"]
    ev('LEFTMOUSE', 'RELEASE', x=x1, y=y1)


@step
def s_marquee_check():
    cube = bpy.data.objects[C["cube"]]
    check(f"a marquee over the whole view picks the cube, not the hidden skeleton (cube {cube.select_get()}, "
          f"skeleton {arm().select_get()})", cube.select_get() and not arm().select_get())
    grp = bpy.data.objects.new("group1", None)
    bpy.context.scene.collection.objects.link(grp)
    arm().parent = grp
    for o in bpy.context.view_layer.objects:
        o.select_set(o == grp)
    bpy.context.view_layer.objects.active = grp
    area, region = v3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        C["hier"] = bpy.ops.allset.menu_item(item="Select/Hierarchy")


@step
def s_hierarchy_check():
    check(f"Select > Hierarchy from its parent picks the hidden skeleton too, like Maya ({C['hier']}, "
          f"skeleton {arm().select_get()})", arm().select_get())



run()
