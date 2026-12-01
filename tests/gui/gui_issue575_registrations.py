"""#575 in a real UI: everything the kit registers with Blender while it runs is taken back by Maya mode off +
disable.

Timers (any callable: module functions, closures, bound methods, partials), draw handlers of every editor type and
msgbus subscriptions are recorded as the kit registers them (the registering functions are wrapped before the kit is
enabled), through a short Maya session: the Maya layout, primitives, the hotbox and a marking menu, W / E / R, edit
mode and back, undo, frame changes. After Maya mode off and disable no recorded timer is still registered, every
recorded draw handler was removed and every msgbus owner was cleared: a callback left behind would run kit code
after the extension is gone."""

import os
import sys
from importlib import import_module

import addon_utils
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, run, step, setup, tap, view3d, win, load_maya_layout  # noqa: E402

REC = {"timers": [], "draw": [], "removed": set(), "owners": [], "cleared": set()}


def _from_kit():
    """The kit module making the call, when the direct caller is the kit's own code (an add-on of Blender's that
    reacts to something the kit did is not the kit)."""
    name = sys._getframe(2).f_globals.get("__name__", "")
    return name if name.startswith(MODULE) else None


def _wrap():
    timers = bpy.app.timers
    orig_register = timers.register

    def register(fn, *args, **kw):
        mod = _from_kit()
        if mod:
            REC["timers"].append((mod, fn))
        return orig_register(fn, *args, **kw)
    timers.register = register

    # the originals first (bound to each editor type; the base Space can't add one), then the wrappers
    spaces = []
    for name in dir(bpy.types):
        cls = getattr(bpy.types, name)
        if (isinstance(cls, type) and issubclass(cls, bpy.types.Space) and cls is not bpy.types.Space
                and hasattr(cls, "draw_handler_add")):
            spaces.append((name, cls, cls.draw_handler_add, cls.draw_handler_remove))
    for name, cls, add, remove in spaces:
        def draw_add(*args, _add=add, _cls=name, **kw):
            h = _add(*args, **kw)
            mod = _from_kit()
            if mod:
                REC["draw"].append((mod, _cls, h))
            return h

        def draw_remove(handle, *args, _remove=remove, **kw):
            REC["removed"].add(id(handle))
            return _remove(handle, *args, **kw)
        try:
            cls.draw_handler_add = draw_add
            cls.draw_handler_remove = draw_remove
        except (AttributeError, TypeError):
            pass

    msgbus = bpy.msgbus
    sub, clear = msgbus.subscribe_rna, msgbus.clear_by_owner

    def subscribe_rna(*args, **kw):
        mod = _from_kit()
        owner = kw.get("owner", args[1] if len(args) > 1 else None)
        if mod:
            REC["owners"].append((mod, owner))
        return sub(*args, **kw)

    def clear_by_owner(owner):
        REC["cleared"].add(id(owner))
        return clear(owner)
    msgbus.subscribe_rna = subscribe_rna
    msgbus.clear_by_owner = clear_by_owner



_wrap()


def in_3d(fn):
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        return fn()


def mid():
    _a, r = view3d()
    return r.x + r.width // 2, r.y + r.height // 2


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_create():
    bpy.ops.allset.keymap_activate()
    for kind in ('CUBE', 'SPHERE'):
        in_3d(lambda: bpy.ops.allset.create(kind=kind))


@step
def s_hotbox_press():
    x, y = mid()
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
    ev('SPACE', 'PRESS', x=x, y=y)


@step
def s_hotbox_release():
    x, y = mid()
    ev('SPACE', 'RELEASE', x=x, y=y)


@step
def s_tools():
    x, y = mid()
    for key in ('W', 'E', 'R', 'W'):
        ev(key, 'PRESS', x=x, y=y)
        ev(key, 'RELEASE', x=x, y=y)


@step
def s_marking_press():
    x, y = mid()
    ev('RIGHTMOUSE', 'PRESS', x=x, y=y)


@step
def s_marking_release():
    x, y = mid()
    ev('MOUSEMOVE', 'NOTHING', x=x + 2, y=y + 2)
    ev('RIGHTMOUSE', 'RELEASE', x=x + 2, y=y + 2)
    ev('ESC', 'PRESS', x=x, y=y)
    ev('ESC', 'RELEASE', x=x, y=y)


@step
def s_edit():
    in_3d(lambda: bpy.ops.object.mode_set(mode='EDIT'))


@step
def s_object():
    in_3d(lambda: bpy.ops.object.mode_set(mode='OBJECT'))
    for f in (5, 10, 1):
        bpy.context.scene.frame_set(f)
    in_3d(lambda: bpy.ops.ed.undo_push(message="575"))


@step
def s_off():
    import_module(MODULE + ".switch").set_mode(False, layout=False)


@step
def s_disable():
    addon_utils.disable(MODULE, default_set=True)


@step
def s_check():
    check(f"the session registered timers / draw handlers / msgbus subscriptions ({len(REC['timers'])}, "
          f"{len(REC['draw'])}, {len(REC['owners'])})", REC["timers"] and REC["draw"])
    left = sorted({f"{mod}: {getattr(fn, '__qualname__', repr(fn))}" for mod, fn in REC["timers"]
                   if bpy.app.timers.is_registered(fn)})
    check(f"no kit timer is still registered after disable ({left})", not left)
    draws = sorted({f"{mod} ({cls})" for mod, cls, h in REC["draw"] if id(h) not in REC["removed"]})
    check(f"every kit draw handler was removed ({draws})", not draws)
    owners = sorted({f"{mod}: {owner!r}" for mod, owner in REC["owners"] if id(owner) not in REC["cleared"]})
    check(f"every kit msgbus owner was cleared ({owners})", not owners)


run()
