# SPDX-License-Identifier: GPL-3.0-or-later
"""Maya marquee: edit-mode box / lasso selection also picks occluded components
.

Maya's marquee selects everything inside the rectangle, hidden or not, unless
"Camera based selection" is on (``selectPrefUseDepth false``).
Blender's edit-mode box
select skips occluded elements unless the view's X-ray flag is set; the flag
alone is enough, so with X-ray alpha 1.0 surfaces stay opaque (checked in
tests/gui/gui_step30_selection.py). The flag also draws hidden wires and
vertices through the surfaces and lights the header button, while Maya's marquee
draws only its rectangle (#687), so the flag is set only for the release that
ends the drag (Blender reads it when the box / lasso selects):

``allset.select_through`` sits in front of ``view3d.select_box`` /
``select_lasso`` in the select tool keymaps (same LMB CLICK_DRAG event) and
returns PASS_THROUGH so the select operator gets the event. A timer of the same
main-loop pass (timers run after the event handlers) starts
``allset.select_through_release``, a modal above the select operator's: it sets
the flag on the button release and passes it on, and a timer of that pass puts
the view back before it is drawn. In an isolated view a replacing Object Mode drag
first takes the objects the view hides out of the selection (``drop_hidden_selection``).
"""

import bpy
from bpy.props import BoolProperty

from .. import live_refs

MODES = {'EDIT_MESH'}
SELECT_MODALS = {"VIEW3D_OT_select_box", "VIEW3D_OT_select_lasso"}
_TICK = 0.05
_GIVE_UP = 1.0   # s without seeing the select modal: restore anyway

# space pointer -> [space pointer, window pointer, flag attr, alpha attr, old alpha, seen modal, waited s]: pointers,
# looked up each tick (a Space / Window kept after its window closed crashes, #36)
_active = {}


def _attrs(shading):
    if shading.type == 'WIREFRAME':
        return "show_xray_wireframe", "xray_alpha_wireframe"
    return "show_xray", "xray_alpha"


def begin(context):
    """Set the X-ray flag of this 3D View for one drag; False if not needed."""
    from .. import preferences
    try:
        if not preferences.get().select_through:
            return False
    except KeyError:
        return False
    space = context.space_data
    if context.mode not in MODES or space is None or space.type != 'VIEW_3D':
        return False
    shading = space.shading
    flag, alpha = _attrs(shading)
    if getattr(shading, flag) or space.as_pointer() in _active:
        return False   # X-ray already on: Blender selects through by itself
    region = context.region
    # [space, window, flag attr, alpha attr, old alpha, seen modal, waited s, region, armed]
    _active[space.as_pointer()] = [space.as_pointer(), live_refs.pointer(context.window), flag, alpha,
                                   getattr(shading, alpha), False, 0.0,
                                   region.as_pointer() if region is not None else 0, False]
    bpy.app.timers.register(lambda key=space.as_pointer(): _start_release_watch(key), first_interval=0.0)
    if not bpy.app.timers.is_registered(_watch):
        bpy.app.timers.register(_watch, first_interval=_TICK)
    return True


def _start_release_watch(key):
    """Start ``allset.select_through_release`` over the select operator this drag started."""
    entry = _active.get(key)
    if entry is None:
        return None
    window, area, _space = live_refs.find_space(entry[0], entry[1] or None)
    region = None if area is None else next((r for r in area.regions if r.as_pointer() == entry[7]), None)
    if region is None:
        return None
    try:
        with bpy.context.temp_override(window=window, area=area, region=region):
            bpy.ops.allset.select_through_release('INVOKE_DEFAULT', key=str(key))
    except RuntimeError:
        pass
    return None


def _arm(entry):
    """The drag's button went up: X-ray on (alpha 1.0, surfaces stay opaque) for the select operator's result, and
    the watch timer put back in this main-loop pass, before anything is drawn."""
    space = _lookup_space(entry[0], entry[1])
    if space is None:
        return
    setattr(space.shading, entry[2], True)
    setattr(space.shading, entry[3], 1.0)
    entry[8] = True
    if bpy.app.timers.is_registered(_watch):
        bpy.app.timers.unregister(_watch)
    bpy.app.timers.register(_watch, first_interval=0.0)


def _lookup_space(space_ptr, win_ptr):
    return live_refs.find_space(space_ptr, win_ptr or None)[2]


def _lookup_window(win_ptr):
    return live_refs.window(win_ptr)


def _restore(entry):
    space_ptr, win_ptr, flag, alpha, old_alpha = entry[:5]
    space = _lookup_space(space_ptr, win_ptr)
    if space is None:       # its window or area is gone
        return
    try:
        setattr(space.shading, flag, False)
        setattr(space.shading, alpha, old_alpha)
    except ReferenceError:
        pass


def _running(win_ptr):
    window = _lookup_window(win_ptr)
    if window is None:
        return False
    try:
        return any(op.bl_idname in SELECT_MODALS for op in live_refs.running_modals(window))
    except ReferenceError:
        return False


def _watch():
    for key, entry in list(_active.items()):
        running = _running(entry[1])
        entry[5] = entry[5] or running
        entry[6] += _TICK
        if (entry[5] and not running) or (not entry[5] and entry[6] >= _GIVE_UP):
            _restore(entry)
            del _active[key]
    if not _active:
        return None
    return 0.0 if any(e[8] for e in _active.values()) else _TICK


def restore_all():
    from . import joint_marquee
    joint_marquee.cancel_all()
    from . import lattice_pick
    lattice_pick.cancel_all()
    for entry in _active.values():
        _restore(entry)
    _active.clear()
    if bpy.app.timers.is_registered(_watch):
        bpy.app.timers.unregister(_watch)


def drop_hidden_selection(context, event):
    """Isolate Select: a replacing marquee / lasso in Object Mode replaces the whole selection, like Maya, also
    objects the view hides (picked in the Outliner or selected before Ctrl+1). Blender's box and lasso only deselect
    what the view shows. Returns the number of objects taken out."""
    space = context.space_data
    if (event.shift or event.ctrl or context.mode != 'OBJECT' or space is None or space.type != 'VIEW_3D'
            or space.local_view is None):
        return 0
    n = 0
    for ob in context.view_layer.objects:
        if ob is not None and ob.select_get() and not ob.local_view_get(space):
            ob.select_set(False)
            n += 1
    return n


class ALLSET_OT_select_through_release(bpy.types.Operator):
    """Turn X-ray on for the release that ends a marquee / lasso drag, so it also selects hidden components"""
    bl_idname = "allset.select_through_release"
    bl_label = "Marquee Release"
    bl_options = {'INTERNAL'}

    key: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})

    def invoke(self, context, event):
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        entry = _active.get(int(self.key or 0))
        if entry is None or entry[8]:
            return {'FINISHED', 'PASS_THROUGH'}
        if event.value == 'RELEASE' and event.type in {'LEFTMOUSE', 'MIDDLEMOUSE', 'RIGHTMOUSE'}:
            _arm(entry)
            return {'FINISHED', 'PASS_THROUGH'}
        if event.type == 'ESC' or (event.type == 'RIGHTMOUSE' and event.value == 'PRESS'):
            return {'FINISHED', 'PASS_THROUGH'}     # the select operator cancels
        if not _running(entry[1]):
            return {'FINISHED', 'PASS_THROUGH'}
        return {'PASS_THROUGH'}


class ALLSET_OT_select_through(bpy.types.Operator):
    """Let this edit-mode box / lasso drag also select hidden components (Maya marquee)"""
    bl_idname = "allset.select_through"
    bl_label = "Marquee Selects Hidden Components"
    bl_options = {'INTERNAL'}

    lasso: BoolProperty(options={'HIDDEN', 'SKIP_SAVE'})      # the item of a Lasso keymap (the tool or a fallback)

    def invoke(self, context, event):
        from . import edge_marquee         # #438: an edge marquee picks every edge it touches
        from . import face_marquee         # #661: faces by Maya's Whole face / Center rule (marquee and lasso)
        if self.lasso:
            if edge_marquee.lasso_takes(context):
                face_marquee.start_lasso(context, event, 'EDGES')
                return {'FINISHED'}
            if face_marquee.lasso_takes(context):
                face_marquee.start_lasso(context, event, 'VIEW_3D')
                return {'FINISHED'}
        elif edge_marquee.box_takes(context):
            edge_marquee.start_box(context, event)
            return {'FINISHED'}
        elif face_marquee.box_takes(context):
            face_marquee.start_box(context, event, 'VIEW_3D')
            return {'FINISHED'}
        from . import symmetry_select      # #445: with Symmetry on the partners of what the drag picks too
        if symmetry_select.drag_takes(context):
            symmetry_select.start_drag(context, event)
            return {'FINISHED'}
        if not face_marquee.blender_whole(context):     # Whole face, not through: Blender's drag without X-ray
            begin(context)
        drop_hidden_selection(context, event)
        from . import joint_marquee
        joint_marquee.begin(context)      # joints drawn by the kit: Maya's marquee rules once the drag ends
        from . import lattice_pick         # #274: a deformed lattice's points boxed where they are drawn
        if lattice_pick.box_takes(context):
            lattice_pick.start_box(context, event)
            return {'FINISHED'}
        lattice_pick.begin_box(context)
        return {'PASS_THROUGH'}


classes = (ALLSET_OT_select_through, ALLSET_OT_select_through_release)
