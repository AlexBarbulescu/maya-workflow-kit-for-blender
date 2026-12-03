# SPDX-License-Identifier: GPL-3.0-or-later
"""D / Insert in the UV Editor (#641): edit the pivot of the UV manipulator, like Maya's.

With the UV Editor's Move, Rotate or Scale tool, holding D (or Insert, a toggle; a short D tap toggles too) shows the
Move handles at the pivot: the U and V arrows drag it along U or V, the centre drags it freely, and the UVs stay. The
pivot is the UV Editor's 2D cursor with the Pivot Point set to the 2D cursor. After the edit:

- the manipulator sits on the placed pivot; Rotate and Scale turn and scale the UVs about it;
- a Move drag of the UVs takes the pivot along;
- a new UV selection drops it (the manipulator goes back to the selection's centre);
- Ctrl+Z takes back a pivot drag (and a Move drag with the pivot it took along), Shift+Z brings it forward.

While the pivot is edited a click away from the manipulator ends the edit and selects as usual. With the Select tool
D and Insert do nothing.
"""

import time

import bpy

from .. import live_refs
from . import keystate

TOOLS = ("builtin.move", "builtin.rotate", "builtin.scale")
TAP_SECONDS = 0.3
_TICK = 0.1


def uv_edit(context):
    space = getattr(context, "space_data", None)
    return (space is not None and space.type == 'IMAGE_EDITOR' and space.mode == 'UV'
            and getattr(context, "mode", None) == 'EDIT_MESH')


def pivot_tool(context):
    """The UV Editor's active tool edits the pivot with D / Insert (Move / Rotate / Scale, like Maya)."""
    try:
        tool = context.workspace.tools.from_space_image_mode('UV', create=False)
    except (TypeError, RuntimeError, AttributeError):
        return False
    return tool is not None and tool.idname in TOOLS


def _cursor(space):
    from .uv_transform import cursor_uv
    return cursor_uv(space)


def _set_cursor(space, uv):
    from .uv_transform import set_cursor_uv
    set_cursor_uv(space, uv[0], uv[1])


def _redraw(area=None):
    if area is not None:
        area.tag_redraw()
        return
    for w in live_refs.windows():
        for a in w.screen.areas:
            if a.type == 'IMAGE_EDITOR':
                a.tag_redraw()


class UVPivotEdit:
    """The UV manipulator's pivot: being edited (``on``), placed (``custom``), in the UV Editor ``area``."""

    def __init__(self):
        self.on = False
        self.toggled = False
        self.custom = False
        self.area = 0                 # pointer of the UV Editor area
        self.saved = None             # the Pivot Point before the placed pivot
        self.key = None               # the UV selection the pivot was placed for
        self.start_uv = None
        self.session = 0

    def space(self):
        _w, area = live_refs.find_area(self.area)
        if area is None or area.type != 'IMAGE_EDITOR':
            return None, None
        return area, area.spaces.active

    def editing(self, context):
        area = getattr(context, "area", None)
        return self.on and area is not None and area.as_pointer() == self.area

    def placed(self, context):
        area = getattr(context, "area", None)
        return self.custom and area is not None and area.as_pointer() == self.area

    def start(self, context, toggled=False):
        space = context.space_data
        ptr = context.area.as_pointer()
        if not (self.custom and self.area == ptr and space.pivot_point == 'CURSOR'):
            if self.custom:
                self.drop()
            self.saved = space.pivot_point
            from ..ui.uv_manipulator import selected_uv_bounds
            bounds = selected_uv_bounds(context)
            if bounds is not None:            # the pivot starts where the manipulator is: the selection's centre
                _set_cursor(space, ((bounds[0] + bounds[2]) / 2.0, (bounds[1] + bounds[3]) / 2.0))
        self.area = ptr
        space.pivot_point = 'CURSOR'
        self.start_uv = _cursor(space)
        self.on, self.toggled = True, toggled
        self.session += 1
        _redraw(context.area)

    def finish(self, context=None):
        if not self.on:
            return
        self.on = self.toggled = False
        area, space = self.space()
        if space is None:
            self.custom = False
            return
        now = _cursor(space)
        moved = self.start_uv is None or abs(now[0] - self.start_uv[0]) + abs(now[1] - self.start_uv[1]) > 1e-9
        if moved or self.custom:
            self.custom = True
            from ..ui.uv_manipulator import selected_uv_key
            self.key = selected_uv_key(bpy.context)
            watch()
        else:
            space.pivot_point = self.saved or 'BOUNDING_BOX_CENTER'
        _redraw(area)

    def drop(self):
        """The placed pivot no longer applies: the Pivot Point goes back to what it was before it."""
        area, space = self.space()
        if space is not None and space.pivot_point == 'CURSOR':
            space.pivot_point = self.saved or 'BOUNDING_BOX_CENTER'
            _redraw(area)
        self.custom, self.key = False, None

    def tick(self, context):
        """Timer: a placed pivot ends with a new UV selection (Maya), outside UV editing or when the Pivot Point was
        changed by hand."""
        if not self.custom or self.on:
            return
        area, space = self.space()
        if space is None or space.mode != 'UV' or context.mode != 'EDIT_MESH':
            self.custom, self.key = False, None
            if space is not None and space.pivot_point == 'CURSOR':
                space.pivot_point = self.saved or 'BOUNDING_BOX_CENTER'
            return
        if space.pivot_point != 'CURSOR':
            self.custom, self.key = False, None
            return
        from ..ui.uv_manipulator import selected_uv_key
        if selected_uv_key(context) != self.key:
            self.drop()


EDIT = UVPivotEdit()


def _tick():
    try:
        EDIT.tick(bpy.context)
    except (AttributeError, ReferenceError, RuntimeError, TypeError):
        pass
    return _TICK if EDIT.custom else None


def watch():
    if not bpy.app.timers.is_registered(_tick):
        bpy.app.timers.register(_tick, first_interval=_TICK)


def forget():
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)
    try:
        if EDIT.on:
            EDIT.finish()
        if EDIT.custom:
            EDIT.drop()
    except (AttributeError, ReferenceError, RuntimeError):
        pass
    EDIT.__init__()


# --- undo: a pivot drag is a step of its own; a Move drag takes the pivot along ------------------------------------

def _setter(area_ptr):
    def apply(_context, uv):
        _w, area = live_refs.find_area(area_ptr)
        if area is None or area.type != 'IMAGE_EDITOR':
            return
        _set_cursor(area.spaces.active, uv)
        area.tag_redraw()
    return apply


def pivot_step(context, before, label="Move UV Pivot"):
    """A pivot drag ended: one undo step, which takes the pivot back to ``before`` (and Shift+Z forward again)."""
    space = context.space_data
    after = _cursor(space)
    from .. import undo_steps
    sid = undo_steps.push(label)
    if sid is not None:
        from . import pivot_follow
        pivot_follow.remember_step(sid, _setter(context.area.as_pointer()), tuple(before), tuple(after))


def follow(context, du, dv):
    """A Move drag moved the UVs by (``du``, ``dv``): a placed pivot goes along, and back with the move's undo."""
    if not EDIT.placed(context) or context.space_data.pivot_point != 'CURSOR':
        return
    space = context.space_data
    before = _cursor(space)
    after = (before[0] + du, before[1] + dv)
    _set_cursor(space, after)
    ops = context.window_manager.operators
    if not len(ops):
        return
    try:
        from ..command_line import undo_text
    except ImportError:
        return
    sid = undo_text.step_of(ops[-1].as_pointer())
    if sid is not None:
        from . import pivot_follow
        pivot_follow.remember_step(sid, _setter(context.area.as_pointer()), before, after)


# --- D / Insert (operators/hold.py runs these for its "uv_pivot" hold) ----------------------------------------------

def _on_handle(context, event):
    """The press is on the UV manipulator's handles."""
    from ..ui import uv_manipulator
    region = context.region
    if region is None or region.type != 'WINDOW':
        return False
    c = uv_manipulator.LAST.get(region.as_pointer())
    if c is None:
        return False
    dx, dy = event.mouse_region_x - c[0], event.mouse_region_y - c[1]
    length = uv_manipulator.length_px(context)
    return any(uv_manipulator.hit('TRANSLATE', h, dx, dy, length) for h in ('U', 'V', 'UV'))


def invoke(op, context, event):
    if event.value != 'PRESS':
        return {'CANCELLED'}
    if EDIT.on:                       # D / Insert while the pivot is edited: the edit ends (a toggle, like Maya)
        EDIT.finish(context)
        return {'FINISHED'}
    if not uv_edit(context) or not pivot_tool(context):
        return {'PASS_THROUGH'}       # Maya: the Select tool has no pivot edit, D does nothing
    EDIT.start(context, toggled=op.toggle)
    op._key = event.type
    op._pressed_at = time.monotonic()
    op._used = False
    op._session = EDIT.session
    op._timer = context.window_manager.event_timer_add(0.05, window=context.window)
    context.window_manager.modal_handler_add(op)
    return {'RUNNING_MODAL'}


def _end(op, context, passing=False):
    if getattr(op, "_timer", None) is not None:
        context.window_manager.event_timer_remove(op._timer)
        op._timer = None
    return {'FINISHED', 'PASS_THROUGH'} if passing else {'FINISHED'}


def modal(op, context, event):
    if not EDIT.on or EDIT.session != op._session:
        return _end(op, context, passing=True)
    if event.type == op._key and not EDIT.toggled:
        if event.value == 'RELEASE':
            if not op._used and time.monotonic() - op._pressed_at < TAP_SECONDS:
                EDIT.toggled = True       # a short D tap leaves the edit on until D / Insert again
                _redraw()
                return {'RUNNING_MODAL'}
            EDIT.finish(context)
            return _end(op, context)
        return {'PASS_THROUGH'} if event.is_repeat else {'RUNNING_MODAL'}
    if event.type in {'LEFTMOUSE', 'MIDDLEMOUSE', 'RIGHTMOUSE'} and event.value == 'PRESS':
        op._used = True
        if event.type == 'LEFTMOUSE' and uv_edit(context) and not _on_handle(context, event):
            # Maya: a click away from the manipulator ends the pivot edit and selects as usual
            EDIT.finish(context)
            return _end(op, context, passing=True)
    if event.type == 'TIMER':
        if not uv_edit_any(context):
            EDIT.finish(context)
            return _end(op, context, passing=True)
        if not EDIT.toggled and keystate.is_down(op._key) is False:
            # the release went to the pivot drag: end once that drag is over
            window = context.window
            if window is None or not any(o.bl_idname == "ALLSET_OT_uv_manip_drag"
                                         for o in live_refs.running_modals(window)):
                EDIT.finish(context)
                return _end(op, context, passing=True)
    return {'PASS_THROUGH'}


def uv_edit_any(context):
    """The pivot's UV Editor still shows UVs of a mesh in edit mode."""
    _area, space = EDIT.space()
    return space is not None and space.mode == 'UV' and context.mode == 'EDIT_MESH'
