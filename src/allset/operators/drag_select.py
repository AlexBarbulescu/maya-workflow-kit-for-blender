# SPDX-License-Identifier: GPL-3.0-or-later
"""Tab held + LMB drag in component mode = drag selection, like Maya (#687).

While Tab is held, an LMB drag selects the components the cursor passes over, only the ones that are visible
(the drag selection of Maya's Select Tool). No modifier replaces the selection, Shift adds, Ctrl removes,
Ctrl+Shift adds. A Tab tap without a click keeps the Tab key's own action (the operator search, or the Edit Mode
toggle when "Keep Blender Keys > Tab" is on). The picking is Blender's own click select (``view3d.select``) run
along the stroke.
"""

import bpy

from . import taphold

STEP_PX = 3.0          # stroke samples between two mouse events at most this many pixels apart


def stroke_points(a, b, step=STEP_PX):
    """Points from ``a`` (exclusive) to ``b`` (inclusive), at most ``step`` pixels apart."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = max(1, int((dx * dx + dy * dy) ** 0.5 // step) + 1)
    return [(a[0] + dx * i / n, a[1] + dy * i / n) for i in range(1, n + 1)]


def mode_from_mods(shift, ctrl):
    """'SET' (replace), 'ADD' or 'SUB'."""
    if shift:
        return 'ADD'
    return 'SUB' if ctrl else 'SET'


def tab_tap(context):
    """The Tab key's own action when no drag happened."""
    from ..keymap import blender_keys
    if "TAB" in blender_keys():
        bpy.ops.object.mode_set(mode='EDIT', toggle=True)
    else:
        bpy.ops.wm.search_menu('INVOKE_DEFAULT')


class DragSelectBinding(taphold.TapHoldBinding):
    """Tab: tap = the Tab key's action; hold + LMB drag = select the visible components under the stroke."""
    name = "drag_select"
    label = "Drag Select"

    def tap(self, context):
        tab_tap(context)

    def click(self, context, event):
        region = context.region
        if region is None or region.type != 'WINDOW' or context.mode != 'EDIT_MESH':
            return None
        self._region = region
        self._mode = mode_from_mods(event.shift, event.ctrl)
        if self._mode == 'SET':
            bpy.ops.mesh.select_all(action='DESELECT')
        self._last = (event.mouse_x - region.x, event.mouse_y - region.y)
        self._pick(context, self._last)
        return 'DRAG'

    def drag(self, context, event, start):
        p = (event.mouse_x - self._region.x, event.mouse_y - self._region.y)
        for q in stroke_points(self._last, p):
            self._pick(context, q)
        self._last = p

    def drag_end(self, context):
        bpy.ops.ed.undo_push(message="Drag Select")

    def drag_cancel(self, context):
        bpy.ops.ed.undo_push(message="Drag Select")

    def _pick(self, context, p):
        x, y = int(round(p[0])), int(round(p[1]))
        if not (0 <= x < self._region.width and 0 <= y < self._region.height):
            return
        sub = self._mode == 'SUB'
        bpy.ops.view3d.select(extend=not sub, deselect=sub, toggle=False, deselect_all=False,
                              select_passthrough=False, location=(x, y))


def register_bindings():
    taphold.register_binding(DragSelectBinding())


def unregister_bindings():
    taphold.unregister_binding(DragSelectBinding.name)
