"""#616 in a real UI: a kit skeleton picked in Object Mode, Ctrl+H over the viewport hides its root joint (the object
stays shown), Ctrl+Z / Shift+Z undo and redo it in one step each; in the Hypergraph the hidden joint2 node is
picked with a click and Delete over the graph deletes joint2 and joint3, Ctrl+Z brings them back; Ctrl+1 isolates
the skeleton and comes back with its root joint still hidden. Select All and the like: gui_issue616_select_all.py."""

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
    bpy.ops.ed.undo_push(message="setup")
    over_view()


@step
def s_hide():
    over_view()
    key('H', ctrl=True)


@step
def s_hide_check():
    check(f"Ctrl+H on the skeleton hides its root joint and the joints below ({hidden()}), not the object "
          f"(hide_viewport {arm().hide_viewport})", hidden() == sorted(C["names"]) and not arm().hide_viewport)
    over_view()
    key('Z', ctrl=True)


@step
def s_undo_check():
    check(f"Ctrl+Z shows them again in one step ({hidden()})", hidden() == [])
    over_view()
    key('Z', shift=True)


@step
def s_redo_check():
    check(f"Shift+Z hides them again ({hidden()})", hidden() == sorted(C["names"]))
    area, region = v3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.allset.menu_item(item="Windows/General Editors/Hypergraph: Hierarchy")


@step
def s_open():
    hg = mod(".ui.hypergraph")
    if again(s_open, lambda: hg_area()[0] is not None and hg_area()[1].as_pointer() in hg.VIEWS):
        return
    C["w"] = hg_area()[0]
    check("the Hypergraph opens", C["w"] is not None)


@step
def s_click_joint2():
    hg = mod(".ui.hypergraph")
    _w, area, region = hg_area()
    view = hg.VIEWS[area.as_pointer()]
    cents, _n, _b = hg.centres(bpy.context.scene)
    rx, ry = view.to_region(*cents[('B', arm().session_uid, C["names"][1])])
    C["p"] = (region.x + rx, region.y + ry)
    hev('MOUSEMOVE', 'NOTHING', *C["p"])
    hev('LEFTMOUSE', 'PRESS', *C["p"])
    hev('LEFTMOUSE', 'RELEASE', *C["p"])


@step
def s_picked():
    pb = arm().pose.bones[C["names"][1]]
    check(f"a click on the hidden joint2 node picks it (mode {arm().mode}, selected {pb.select})",
          arm().mode == 'POSE' and pb.select)
    hev('DEL', 'PRESS', *C["p"])
    hev('DEL', 'RELEASE', *C["p"])


@step
def s_deleted():
    bones = [b.name for b in arm().data.bones]
    check(f"Delete over the graph deletes joint2 and joint3 ({bones})", bones == [C["names"][0]])
    hev('Z', 'PRESS', *C["p"], ctrl=True)
    hev('Z', 'RELEASE', *C["p"], ctrl=True)


@step
def s_undone():
    bones = sorted(b.name for b in arm().data.bones)
    check(f"Ctrl+Z over the graph brings them back ({bones})", bones == sorted(C["names"]))
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for o in bpy.context.view_layer.objects:
        o.select_set(o == arm())
    bpy.context.view_layer.objects.active = arm()
    over_view()
    key('ONE', ctrl=True)                    # isolate the (hidden) skeleton


@step
def s_isolated():
    area, _r = v3d()
    C["local"] = area.spaces.active.local_view is not None
    over_view()
    key('ONE', ctrl=True)


@step
def s_isolate_back():
    area, _r = v3d()
    check(f"Ctrl+1 isolates and comes back (local view {C['local']} -> {area.spaces.active.local_view is not None}), "
          f"the root joint stays hidden ({hidden()})", C["local"] and area.spaces.active.local_view is None
          and hidden() == sorted(C["names"]) and not arm().hide_viewport)


run()
