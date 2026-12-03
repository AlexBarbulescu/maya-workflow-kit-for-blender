# SPDX-License-Identifier: GPL-3.0-or-later
"""Picking, moving and deleting the keys of the driven-key curves the kit draws in the Graph Editor (#635,
``ui/graph_driven.py``).

Maya edits a driven-key curve's keys in the Graph Editor like any other key (the horizontal position is the driver's
value). Blender's Graph Editor edits drivers only in its Drivers mode, so the kit does it for the curves it draws:

- a left press on a driven key (closer than every key Blender draws) picks it: plain / Ctrl = only it (a key that is
  already selected keeps the selection for a drag, so several keys drag together; a click without a drag keeps only
  it), Shift = toggle (on the release; a Shift drag
  moves the selected keys along time or value only, the first 3 px pick the axis), Ctrl+Shift = add. A drag from
  there moves every selected key, the driven ones and Blender's (``graph_move.KeySet``), time snap included.
- a left drag from the end of a selected driven key's tangent turns it like the kit's other tangents (its time
  length stays a third of the way to the neighbour key; an aligned tangent turns its other side along).
- a plain press anywhere else deselects the driven keys (Blender's own click / marquee then runs); a plain press on a
  selected Blender key while driven keys are selected drags them all too (a click without a drag selects only that
  key, like Blender's click).
- a marquee also picks the driven keys inside it (Shift toggles, Ctrl deselects, Ctrl+Shift adds).
- Delete / Backspace delete the selected driven keys (and Blender's selected keys); a curve left without its last key
  goes and its channel keeps its value.
- Copy / Paste (Ctrl+C / Ctrl+V, the Edit menu and its Paste options): the selected driven keys go to the kit's own
  clipboard (Blender's key buffer holds no driver keys) and paste like Maya's Graph Editor: the first key lands at
  the current time number on the driver axis (Time Range Clipboard: where they were copied), Merge replaces only keys
  at the same place, values in the Graph Editor's display units (rotations in degrees). Driven keys paste onto
  driven-key curves only and time keys onto time curves only (pasting across makes no usable curve). Target: the
  driven curves with selected keys, else the curves they were copied from, else the only driven curve shown.

The middle-drag key tools (move / turn tangents / scale), Shift+middle drag, the tangent and infinity commands, the
key edit menus and F / A framing take the selected driven keys along (their own modules ask ``ui/graph_driven``).
Each edit is one undo step.
"""

import bpy
from bpy.props import EnumProperty

from . import graph_move

EPS = 1e-4                # keys this close on the driver axis are one key
CLICK_PX = 10.0           # how close to a key a press picks it (x UI scale), Blender's key pick distance


def _ui(context):
    return context.preferences.system.ui_scale or 1.0


def _gd():
    from ..ui import graph_driven
    return graph_driven


def _redraw(context):
    graph_move._redraw(context)


# --- Maya auto tangents ------------------------------------------------------------------------------------------
# A driven-key curve's keys carry Maya auto tangents (driven_key_drivers.maya_auto: aligned handles). Maya keeps an
# auto tangent automatic when keys move or go: a key whose handles are still the auto ones gets them again.

def _close(a, b):
    return all(abs(p - q) <= 1e-5 + 1e-4 * abs(q) for p, q in zip(a, b))


def _sorted(fc):
    kps = fc.keyframe_points
    order = sorted(range(len(kps)), key=lambda i: kps[i].co.x)
    from .driven_key_drivers import auto_handles
    return order, auto_handles([tuple(kps[i].co) for i in order])


def auto_indices(fc):
    """Indices of the keys of ``fc`` that have Maya auto tangents."""
    kps = fc.keyframe_points
    order, want = _sorted(fc)
    out = set()
    for (left, right), i in zip(want, order):
        kp = kps[i]
        if (kp.interpolation == 'BEZIER' and kp.handle_left_type == 'ALIGNED' == kp.handle_right_type
                and _close(kp.handle_left, left) and _close(kp.handle_right, right)):
            out.add(i)
    return out


def keep_auto(fc, indices):
    """Maya auto tangents again on the keys ``indices`` of ``fc`` (after keys moved)."""
    if not indices:
        return
    kps = fc.keyframe_points
    order, want = _sorted(fc)
    for (left, right), i in zip(want, order):
        if i in indices:
            kps[i].handle_left = left
            kps[i].handle_right = right


def press_pick(context, x, y):
    """(curve, key index) of the driven key a press at region (x, y) picks: within ``CLICK_PX`` and closer than every
    key Blender draws; else None."""
    from . import graph_handle_drag
    hit = _gd().nearest(context, context.region, x, y, CLICK_PX * _ui(context))
    if hit is None:
        return None
    fc, i, d = hit
    if graph_handle_drag._key_distance(context, context.space_data, context.region, x, y) < d:
        return None
    return fc, i


def deselect_native(context):
    """Deselect every key and tangent of the curves Blender draws in this Graph Editor."""
    from . import graph_handle_drag
    graph_handle_drag.deselect_all(context)


def box_rule(mode, before, inside):
    """Driven keys a marquee leaves selected: SET = the keys inside, ADD = before + inside, SUB = before - inside,
    XOR = before toggled by inside."""
    if mode == 'SUB':
        return before - inside
    if mode == 'ADD':
        return before | inside
    if mode == 'XOR':
        return before ^ inside
    return set(inside)


def set_state(context, want):
    """Select exactly the driven keys in ``want`` ({(curve pointer, key index)}); returns how many changed."""
    n = 0
    for fc, _chan in _gd().editable(context):
        p = fc.as_pointer()
        for i, kp in enumerate(fc.keyframe_points):
            on = (p, i) in want
            if bool(kp.select_control_point) != on:
                kp.select_control_point = on
                if not on:
                    kp.select_left_handle = kp.select_right_handle = False
                n += 1
    return n


# --- tangents -----------------------------------------------------------------------------------------------------

def tangent_pick(context, x, y):
    """The shown driven tangent end (``ui/graph_driven.tangent_ends`` item) a press at region (x, y) grabs: within
    ``CLICK_PX`` and closer than every key; else None."""
    from . import graph_handle_drag
    tol = CLICK_PX * _ui(context)
    best = None
    for item in _gd().tangent_ends(context, context.region):
        ex, ey = item[5]
        d = ((ex - x) ** 2 + (ey - y) ** 2) ** 0.5
        if d <= tol and (best is None or d < best[0]):
            best = (d, item)
    if best is None:
        return None
    d, item = best
    near = _gd().nearest(context, context.region, x, y, d)
    if near is not None and near[2] < d:
        return None
    if graph_handle_drag._key_distance(context, context.space_data, context.region, x, y) < d:
        return None
    return item


class TangentDrag:
    """One driven tangent turned by the mouse like the kit's other tangents: its time length stays a third of the
    way to the neighbour key, its direction points at the mouse; an aligned tangent turns its other side along."""

    def __init__(self, context, item):
        from . import graph_handle_drag as hd, graph_weights
        fc, chan, i, side, key_px, end_px = item
        kp = fc.keyframe_points[i]
        self.fc, self.i, self.side = fc, i, side
        self.key_px, self.end_px = key_px, end_px
        self.saved = (tuple(kp.co), tuple(kp.handle_left), tuple(kp.handle_right), hd._types(kp))
        self.factor = _gd().mapping(context, fc, chan)[1] or 1.0
        v2d = context.region.view2d
        x0, y0 = v2d.view_to_region(0.0, 0.0, clip=False)
        x1, y1 = v2d.view_to_region(100.0, 100.0, clip=False)
        self.px_frame = ((x1 - x0) / 100.0) or 1.0
        self.px_value = ((y1 - y0) / 100.0) or 1.0
        self.third = graph_weights.third(fc, i, side)
        self.other_third = graph_weights.third(fc, i, 1 - side)
        self.types = hd.dragged_types(hd._types(kp), side)
        self.coupled = self.types[0] == 'ALIGNED' and self.types[1] == 'ALIGNED'

    def apply(self, dx, dy):
        from . import graph_handle_drag as hd
        kp = self.fc.keyframe_points[self.i]
        ex, ey = self.end_px[0] + dx, self.end_px[1] + dy
        arm = hd.arm_for(self.side, ex - self.key_px[0], ey - self.key_px[1], self.px_frame, self.px_value,
                         self.factor, False, self.third)
        if arm is None:
            return
        hd._set_types(kp, self.types)
        hd._set_arm(kp, self.side, *arm)
        if self.coupled:
            opp = hd.opposite_arm(arm, None, self.other_third, False)
            if opp is not None:
                hd._set_arm(kp, 1 - self.side, *opp)
        self.fc.id_data.update_tag()

    def restore(self):
        from . import graph_handle_drag as hd
        kp = self.fc.keyframe_points[self.i]
        co, left, right, types = self.saved
        hd._set_types(kp, types)
        kp.co, kp.handle_left, kp.handle_right = co, left, right
        self.finish()

    def finish(self):
        self.fc.update()
        self.fc.id_data.update_tag()


_MODES = (('SET', "Set", "Select only this key"), ('TOGGLE', "Toggle", "Toggle this key"),
          ('ADD', "Add", "Add this key"))
_PRESS = {}


class ALLSET_OT_graph_driven_click(bpy.types.Operator):
    """Pick and drag the keys of a driven-key curve in the Graph Editor like any other key"""
    bl_idname = "allset.graph_driven_click"
    bl_label = "Select Driven Keys"
    bl_options = {'UNDO', 'INTERNAL'}

    mode: EnumProperty(items=_MODES, options={'SKIP_SAVE'})

    def invoke(self, context, event):
        _PRESS.clear()
        _SEQ[0] += 1
        if not graph_move._graph_window(context):
            return {'PASS_THROUGH'}
        gd = _gd()
        try:
            curves = gd.editable(context)
        except (AttributeError, ReferenceError, RuntimeError):
            curves = []
        if not curves:
            return {'PASS_THROUGH'}
        region = context.region
        x, y = event.mouse_x - region.x, event.mouse_y - region.y
        from . import graph_handle_drag
        if graph_handle_drag.on_scale_box(context, x, y):
            return {'PASS_THROUGH'}             # the Scale Keys box's side / corner wins
        _PRESS.update(area=context.area.as_pointer(), before=gd.key_state(context),
                      keys=[(fc.as_pointer(), i, kx, ky) for fc, i, kx, ky in gd.key_pixels(context, region)])
        self._tangent = None
        tangent = tangent_pick(context, x, y)
        if tangent is not None:
            self._tangent = TangentDrag(context, tangent)
        hit = press_pick(context, x, y) if tangent is None else None
        self._native = False
        self._toggle_off = None
        self._only = None
        changed = False
        if self._tangent is not None:
            pass                                # a tangent end: a drag turns it, the selection stays
        elif hit is None:
            if self.mode != 'SET':
                return {'PASS_THROUGH'}
            if gd.has_selection(context) and graph_move.near_selected_key(context, x, y):
                self._native = True             # a selected Blender key: drag every selected key
            else:
                if gd.deselect_all(context):
                    _redraw(context)
                return {'PASS_THROUGH'}         # Blender's click / marquee
        else:
            fc, i = hit
            kp = fc.keyframe_points[i]
            if self.mode == 'SET' and kp.select_control_point:
                self._only = (fc, i)            # a click without a drag keeps only this key
            elif self.mode == 'SET':
                deselect_native(context)
                gd.deselect_all(context)
                kp.select_control_point = True
                changed = True
            elif self.mode == 'ADD' and not kp.select_control_point:
                kp.select_control_point = True
                changed = True
            elif self.mode == 'TOGGLE':
                if kp.select_control_point:
                    self._toggle_off = (fc, i)  # on the release, unless it becomes a drag
                else:
                    kp.select_control_point = True
                    changed = True
        self._region = region
        self._press = (x, y)
        self._changed = changed
        self._moved = False
        self._keys = None
        self._lock = self.mode == 'TOGGLE'      # Shift: along time or value only
        self._axis = None
        self._origin = self._press
        self._snap = graph_move.time_snap_on(context.scene)
        self._drag_px = max(1, context.preferences.inputs.drag_threshold_mouse) * _ui(context)
        context.window_manager.modal_handler_add(self)
        _redraw(context)
        return {'RUNNING_MODAL'}

    def _view(self, x, y):
        return self._region.view2d.region_to_view(x, y)

    def _drag(self, context, x, y):
        if self._tangent is not None:
            self._tangent.apply(x - self._press[0], y - self._press[1])
            self._keys = self._tangent
            return True
        if self._keys is None:
            self._toggle_off = self._only = None    # a drag keeps the selection it moves
            self._keys = graph_move.KeySet(context)
        if not self._keys:
            return False
        if self._lock and self._axis is None:
            self._axis = graph_move.decide(x - self._press[0], y - self._press[1])
            if self._axis is not None:
                self._origin = (x, y)           # the deciding move itself is dropped
            return False
        t0, v0 = self._view(*self._origin)
        t1, v1 = self._view(x, y)
        dt, dv = t1 - t0, v1 - v0
        if self._axis == 'TIME':
            dv = 0.0
        elif self._axis == 'VALUE':
            dt = 0.0
        self._keys.apply(dt, dv, self._snap, time_axis=self._axis != 'VALUE')
        return True

    def modal(self, context, event):
        if event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
            if self._keys:
                self._keys.restore()
                self._keys.finish()
            _redraw(context)
            return {'FINISHED'} if self._changed else {'CANCELLED'}
        if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
            x, y = event.mouse_x - self._region.x, event.mouse_y - self._region.y
            if self._keys is None and max(abs(x - self._press[0]), abs(y - self._press[1])) < self._drag_px:
                return {'RUNNING_MODAL'}        # not a drag yet: a click stays a click
            if self._drag(context, x, y):
                self._moved = True
                _redraw(context)
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            if self._moved:
                self._keys.finish()
                _redraw(context)
                return {'FINISHED'}
            if self._native:                    # a click on a selected Blender key: only that key, like Blender
                _gd().deselect_all(context)
                try:
                    bpy.ops.graph.clickselect(mouse_x=int(self._press[0]), mouse_y=int(self._press[1]),
                                              deselect_all=True)
                except (RuntimeError, TypeError):
                    pass
                self._changed = True
            if self._only is not None:
                fc, i = self._only
                deselect_native(context)
                _gd().deselect_all(context)
                fc.keyframe_points[i].select_control_point = True
                self._changed = True
            if self._toggle_off is not None:
                fc, i = self._toggle_off
                kp = fc.keyframe_points[i]
                kp.select_control_point = kp.select_left_handle = kp.select_right_handle = False
                self._changed = True
            _redraw(context)
            return {'FINISHED'} if self._changed else {'CANCELLED'}
        return {'RUNNING_MODAL'}


# --- marquee ----------------------------------------------------------------------------------------------------

_PENDING = {}
_SEQ = [0]                # left presses seen: a marquee is read only until the next press
WAIT_TICKS = 3000         # 60 s: a marquee may be dragged slowly


def apply_box(context, p, xmin, ymin, xmax, ymax):
    """Put the driven-key selection to the marquee rule; returns how many keys changed."""
    inside = {(c, i) for c, i, x, y in p["keys"] if xmin <= x <= xmax and ymin <= y <= ymax}
    return set_state(context, box_rule(p["mode"], set(p["before"]), inside))


def _finish_box():
    from .. import live_refs
    p = _PENDING.get("box")
    if p is None:
        return None
    wm = bpy.context.window_manager
    running = any(op.bl_idname == "GRAPH_OT_select_box" for w in wm.windows for op in live_refs.running_modals(w))
    if not p["started"]:
        last = wm.operators[-1].as_pointer() if len(wm.operators) else 0
        p["started"] = running or last != p["last"]
        p["ticks"] += 1
        if not p["started"]:
            if _SEQ[0] != p["seq"] or p["ticks"] > WAIT_TICKS:
                _PENDING.pop("box", None)       # the drag was no marquee (a newer press came)
                return None
            return 0.02
    if running:
        return 0.02
    _PENDING.pop("box", None)
    last = wm.operators[-1] if len(wm.operators) else None

    if last is None or last.as_pointer() == p["last"] or last.bl_idname != "GRAPH_OT_select_box":
        return None
    win, area = live_refs.find_area(p["area"], p["window"])
    if area is None:
        return None
    region = next((r for r in area.regions if r.type == 'WINDOW'), None)
    props = last.properties
    try:
        with bpy.context.temp_override(window=win, area=area, region=region, space_data=area.spaces.active):
            if apply_box(bpy.context, p, props.xmin, props.ymin, props.xmax, props.ymax):
                area.tag_redraw()
    except (AttributeError, ReferenceError, RuntimeError, TypeError, IndexError):
        pass
    return None


def _draw_box(op):
    import gpu
    from gpu_extras.batch import batch_for_shader
    if bpy.context.region is None or bpy.context.region.as_pointer() != op._region_ptr or op._now is None:
        return
    (x0, y0), (x1, y1) = op._start, op._now
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    gpu.state.blend_set('ALPHA')
    shader.uniform_float("color", (1.0, 1.0, 1.0, 0.08))
    batch_for_shader(shader, 'TRI_FAN', {"pos": pts}).draw(shader)
    shader.uniform_float("color", (1.0, 1.0, 1.0, 0.8))
    batch_for_shader(shader, 'LINE_LOOP', {"pos": pts}).draw(shader)
    gpu.state.blend_set('NONE')


class ALLSET_OT_graph_driven_box(bpy.types.Operator):
    """The Graph Editor marquee also picks the keys of the driven-key curves the kit draws (passes through to the
    marquee; with no key of Blender's own to pick, the kit runs the marquee)"""
    bl_idname = "allset.graph_driven_box"
    bl_label = "Marquee Driven Keys"
    bl_options = {'UNDO', 'INTERNAL'}

    mode: EnumProperty(items=(('SET', "Set", ""), ('XOR', "Toggle", ""), ('SUB', "Deselect", ""),
                              ('ADD', "Add", "")), options={'SKIP_SAVE'})

    def invoke(self, context, event):
        press = dict(_PRESS)
        _PRESS.clear()
        if (not graph_move._graph_window(context) or press.get("area") != context.area.as_pointer()
                or not press.get("keys")):
            return {'PASS_THROUGH'}
        wm = context.window_manager
        p = {"mode": self.mode, "before": press["before"], "keys": press["keys"],
             "last": wm.operators[-1].as_pointer() if len(wm.operators) else 0,
             "started": False, "ticks": 0, "seq": _SEQ[0], "window": context.window.as_pointer(),
             "area": context.area.as_pointer()}
        if bpy.ops.graph.select_box.poll():
            _PENDING["box"] = p                 # Blender's marquee runs; its box is read when it ends
            if not bpy.app.timers.is_registered(_finish_box):
                bpy.app.timers.register(_finish_box, first_interval=0.02)
            return {'PASS_THROUGH'}
        # only driven-key curves shown: Blender's marquee has nothing to pick and doesn't start, the kit runs it
        region = context.region
        self._p = p
        self._region = region
        self._region_ptr = region.as_pointer()
        self._start = (getattr(event, "mouse_prev_press_x", event.mouse_x) - region.x,
                       getattr(event, "mouse_prev_press_y", event.mouse_y) - region.y)
        self._now = (event.mouse_x - region.x, event.mouse_y - region.y)
        self._draw = bpy.types.SpaceGraphEditor.draw_handler_add(_draw_box, (self,), 'WINDOW', 'POST_PIXEL')
        wm.modal_handler_add(self)
        region.tag_redraw()
        return {'RUNNING_MODAL'}

    def _end(self):
        bpy.types.SpaceGraphEditor.draw_handler_remove(self._draw, 'WINDOW')
        self._region.tag_redraw()

    def modal(self, context, event):
        if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
            self._now = (event.mouse_x - self._region.x, event.mouse_y - self._region.y)
            self._region.tag_redraw()
            return {'RUNNING_MODAL'}
        if event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
            self._end()
            return {'CANCELLED'}
        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            self._end()
            (x0, y0), (x1, y1) = self._start, self._now
            apply_box(context, self._p, min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
            _redraw(context)
            return {'FINISHED'}
        return {'RUNNING_MODAL'}


# --- Delete -----------------------------------------------------------------------------------------------------

def delete_selected(context):
    """Delete the selected driven keys; a curve left without keys is muted (its channel keeps its own value).
    Returns how many keys were deleted."""
    from . import graph_key_edits, time_keys
    n = 0
    for fc, chan, pts in _gd().selected_keys(context):
        n += len(pts)
        owner = fc.id_data
        gone = {kp.as_pointer() for kp in pts}
        auto = auto_indices(fc)
        auto_x = [kp.co.x for i, kp in enumerate(fc.keyframe_points) if i in auto and kp.as_pointer() not in gone]
        graph_key_edits._remove(fc, pts)
        if len(fc.keyframe_points):
            keep_auto(fc, {i for i, kp in enumerate(fc.keyframe_points)
                           if any(abs(kp.co.x - x) < 1e-9 for x in auto_x)})
            time_keys._maya_auto(fc)
            fc.update()
        else:
            drop_curve(fc, chan)        # fc is gone from here on
        owner.update_tag()
    return n


def _holder(owner, path):
    """(struct, name, is ID property) of the property an F-curve data path names."""
    if path.endswith('"]'):
        base, _sep, name = path.rpartition('["')
        return (owner.path_resolve(base) if base else owner), name[:-2], True
    base, _sep, name = path.rpartition(".")
    return (owner.path_resolve(base) if base else owner), name, False


def _read(owner, path, index):
    holder, name, idprop = _holder(owner, path)
    value = holder[name] if idprop else getattr(holder, name)
    return value[index] if index >= 0 and hasattr(value, "__len__") else value


def _write(owner, path, index, value):
    holder, name, idprop = _holder(owner, path)
    old = holder[name] if idprop else getattr(holder, name)
    if index >= 0 and hasattr(old, "__len__"):
        arr = list(old)
        arr[index] = value
        value = arr
    if idprop:
        holder[name] = value
    else:
        setattr(holder, name, value)


def drop_curve(fc, chan):
    """A driven-key curve lost its last key: like Maya the channel is no longer driven by it and keeps its value
    (a one-driver channel loses its driver; a summed channel's input stops adding)."""
    owner, path, index = fc.id_data, fc.data_path, fc.array_index
    if fc != chan:                      # a summed channel's input: it adds nothing from now on
        fc.mute = True
        try:
            _write(owner, path, index, 0.0)
        except (ValueError, KeyError, TypeError, AttributeError):
            pass
        chan.id_data.update_tag()
        return
    try:
        value = _read(owner, path, index)
    except (ValueError, KeyError, TypeError, AttributeError):
        value = None
    owner.animation_data.drivers.remove(fc)
    if value is not None:
        try:
            _write(owner, path, index, value)
        except (ValueError, KeyError, TypeError, AttributeError):
            pass


# --- Copy / Paste -------------------------------------------------------------------------------------------------

_CLIP = {"curves": [], "native": False}


def _curve_id(fc):
    return (fc.id_data.name, type(fc.id_data).__name__, fc.data_path, fc.array_index)


def has_clip():
    return bool(_CLIP["curves"])


def clip_native():
    return _CLIP["native"]


def clear_clip():
    _CLIP["curves"] = []
    _CLIP["native"] = False


def copy_selected(context, native=None):
    """Copy the selected driven keys to the kit clipboard: per curve its keys relative to the earliest copied key, in
    display units. ``native`` = Blender's own selected keys were copied too. Returns how many driven keys."""
    sel = _gd().selected_keys(context)
    if not sel:
        clear_clip()
        return 0
    start = min(kp.co.x for _fc, _chan, pts in sel for kp in pts)
    curves = []
    n = 0
    from ..ui.graph_layers import value_factor
    for fc, chan, pts in sel:
        k = value_factor(context.scene, chan) or 1.0       # display units (rotations in degrees) per stored value
        auto = auto_indices(fc)
        index = {kp.as_pointer(): i for i, kp in enumerate(fc.keyframe_points)}
        keys = []
        for kp in sorted(pts, key=lambda p: p.co.x):
            x = kp.co.x - start
            keys.append({"co": (x, kp.co.y * k), "hl": (kp.handle_left.x - kp.co.x, (kp.handle_left.y - kp.co.y) * k),
                         "hr": (kp.handle_right.x - kp.co.x, (kp.handle_right.y - kp.co.y) * k),
                         "interp": kp.interpolation, "types": (kp.handle_left_type, kp.handle_right_type),
                         "auto": index.get(kp.as_pointer()) in auto})
        curves.append({"id": _curve_id(fc), "start": start, "keys": keys})
        n += len(keys)
    _CLIP["curves"] = curves
    _CLIP["native"] = bool(native) if native is not None else any(
        kp.select_control_point for fc in (getattr(context, "editable_fcurves", None) or ())
        for kp in fc.keyframe_points)
    return n


def _targets(context):
    """[(target curve, channel curve, clip curve)] a paste fills."""
    shown = _gd().editable(context)
    clips = _CLIP["curves"]
    if not shown or not clips:
        return []
    picked = [(fc, chan) for fc, chan in shown if any(kp.select_control_point for kp in fc.keyframe_points)]
    if picked:
        if len(clips) == 1:
            return [(fc, chan, clips[0]) for fc, chan in picked]
        return [(fc, chan, c) for (fc, chan), c in zip(picked, clips)]
    by_id = {_curve_id(fc): (fc, chan) for fc, chan in shown}
    same = [(by_id[c["id"]][0], by_id[c["id"]][1], c) for c in clips if c["id"] in by_id]
    if same:
        return same
    if len(shown) == 1 and len(clips) == 1:
        return [(shown[0][0], shown[0][1], clips[0])]
    return []


def paste(context, time_range="Current", time_offset=0.0, value_offset=0.0, copies=1, method="Merge"):
    """Paste the kit clipboard's driven keys (Maya Graph Editor paste). Returns how many keys were pasted."""
    from . import time_keys
    targets = _targets(context)
    if not targets:
        return 0
    scene = context.scene
    now = scene.frame_current + scene.frame_subframe
    for fc, _chan in _gd().editable(context):
        for kp in fc.keyframe_points:
            kp.select_control_point = kp.select_left_handle = kp.select_right_handle = False
    n = 0
    for fc, chan, clip in targets:
        from ..ui.graph_layers import value_factor
        k = value_factor(context.scene, chan) or 1.0       # display units per stored value
        keys = clip["keys"]
        span = keys[-1]["co"][0] - keys[0]["co"][0]
        base = (clip["start"] if time_range == "Clipboard" else now) + time_offset
        auto_x = [fc.keyframe_points[i].co.x for i in auto_indices(fc)]
        for c in range(max(1, int(copies))):
            start = base + c * (span + 1.0)
            if method == "Replace":
                gone = [kp for kp in fc.keyframe_points if start - EPS <= kp.co.x <= start + span + EPS]
                from . import graph_key_edits
                graph_key_edits._remove(fc, gone)
            elif method == "Insert":
                for kp in fc.keyframe_points:
                    if kp.co.x >= start - EPS:
                        time_keys._move(kp, span + 1.0)
                auto_x = [x + span + 1.0 if x >= start - EPS else x for x in auto_x]
            for key in keys:
                x = start + key["co"][0]
                y = (key["co"][1] + value_offset) / k
                old = next((kp for kp in fc.keyframe_points if abs(kp.co.x - x) < EPS), None)
                kp = old if old is not None else fc.keyframe_points.insert(x, y, options={'FAST'})
                kp.co = (x, y)
                kp.interpolation = key["interp"]
                kp.handle_left_type, kp.handle_right_type = key["types"]
                kp.handle_left = (x + key["hl"][0], y + key["hl"][1] / k)
                kp.handle_right = (x + key["hr"][0], y + key["hr"][1] / k)
                kp.select_control_point = True
                auto_x = [a for a in auto_x if abs(a - x) >= EPS]
                if key["auto"]:
                    auto_x.append(x)
                n += 1
        fc.update()
        keep_auto(fc, {i for i, kp in enumerate(fc.keyframe_points) if any(abs(kp.co.x - a) < EPS for a in auto_x)})
        time_keys._maya_auto(fc)
        fc.mute = False
        fc.id_data.update_tag()
    return n


class ALLSET_OT_graph_driven_copy(bpy.types.Operator):
    """Copy the selected keys in the Graph Editor, the keys of driven-key curves too"""
    bl_idname = "allset.graph_driven_copy"
    bl_label = "Copy Keys"
    bl_options = {'INTERNAL'}

    def invoke(self, context, event):
        if not graph_move._graph_window(context) or not _gd().has_selection(context):
            clear_clip()                        # Blender's own copy: the time keys are the clipboard now
            return {'PASS_THROUGH'}
        from . import graph_key_edits
        graph_key_edits.copy_selected(context)
        return {'FINISHED'}


class ALLSET_OT_graph_driven_paste(bpy.types.Operator):
    """Paste keys in the Graph Editor, the copied keys of driven-key curves too"""
    bl_idname = "allset.graph_driven_paste"
    bl_label = "Paste Keys"
    bl_options = {'UNDO', 'INTERNAL'}

    def invoke(self, context, event):
        if not graph_move._graph_window(context) or not has_clip():
            return {'PASS_THROUGH'}
        from . import graph_key_edits
        if not graph_key_edits.paste_editor(context):
            self.report({'WARNING'}, "No driven-key curve to paste into: select one of its keys")
            return {'CANCELLED'}
        _redraw(context)
        return {'FINISHED'}


class ALLSET_OT_graph_driven_delete(bpy.types.Operator):
    """Delete the selected keys in the Graph Editor, the keys of driven-key curves too"""
    bl_idname = "allset.graph_driven_delete"
    bl_label = "Delete Keys"
    bl_options = {'UNDO', 'INTERNAL'}

    def invoke(self, context, event):
        if not graph_move._graph_window(context) or not _gd().has_selection(context):
            return {'PASS_THROUGH'}
        return self.execute(context)

    def execute(self, context):
        native = any(kp.select_control_point for fc in (getattr(context, "editable_fcurves", None) or ())
                     for kp in fc.keyframe_points)
        n = delete_selected(context)
        if native:
            bpy.ops.graph.delete(confirm=False)
        _redraw(context)
        return {'FINISHED'} if n or native else {'CANCELLED'}


classes = (ALLSET_OT_graph_driven_click, ALLSET_OT_graph_driven_box, ALLSET_OT_graph_driven_delete,
           ALLSET_OT_graph_driven_copy, ALLSET_OT_graph_driven_paste)


def unregister_timers():
    clear_clip()
    _PENDING.clear()
    _PRESS.clear()
    if bpy.app.timers.is_registered(_finish_box):
        bpy.app.timers.unregister(_finish_box)
