# SPDX-License-Identifier: GPL-3.0-or-later
"""Your own saved layouts and the Tool Box quick layout buttons' right-click menu, like Maya's.

Save Current Layout... (Panels > Saved Layouts, and the right-click menu of a quick layout button) keeps the
arrangement shown (Panels > Layouts), the editor in each pane and the pane sizes under a name. The layouts you save
are listed under Panels > Saved Layouts after Maya's, in every scene. Right-click a Tool Box quick layout button for
the list of saved layouts: the one you pick goes on that button (and is shown), like Maya's Tool Box.

Kept in ``saved_layouts.json`` in the extension's user folder: ``{"layouts": {name: {"config", "panes", "split"}},
"buttons": {"0".."2": name}}``. Only the layout is saved: no scene, cameras or editor contents.
"""

import json
import os

import bpy
from bpy.props import IntProperty, StringProperty

from . import four_view

FILE = "saved_layouts.json"
# Maya's quick layout buttons, top to bottom (ALLSET_OT_quick_layout's layouts)
BUTTONS = ("Single Perspective View", "Four View", "Front/Persp")
BUTTON_KEYS = ('SINGLE', 'FOUR', 'FRONT_PERSP')


def path(create=False):
    """``saved_layouts.json`` in the extension's user folder (legacy add-on build: ``user_data`` in the add-on)."""
    try:
        base = bpy.utils.extension_path_user(__package__.rsplit(".", 1)[0], create=create)
    except (ValueError, AttributeError):
        base = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "user_data")
        if create:
            os.makedirs(base, exist_ok=True)
    return os.path.join(base, FILE)


_cache = {}     # path -> (mtime, data): the Tool Box reads the buttons on every redraw


def _read():
    p = path()
    try:
        mtime = os.path.getmtime(p)
        if _cache.get(p, (None,))[0] != mtime:
            with open(p, encoding="utf-8") as fh:
                _cache[p] = (mtime, json.load(fh))
        data = json.loads(json.dumps(_cache[p][1]))      # a copy: callers change it before writing
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write(data):
    p = path(create=True)
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1)
    _cache.pop(p, None)


def layouts():
    """{name: (arrangement, [(role, editor) for panes 1..], split)} of the layouts you saved (``four_view.SAVED``)."""
    out = {}
    got = _read().get("layouts")
    for name, v in (got.items() if isinstance(got, dict) else ()):
        try:
            cfg, panes, split = v["config"], [(str(r), str(t)) for r, t in v["panes"]], v.get("split")
        except (KeyError, TypeError, ValueError):
            continue
        if cfg in four_view.TREES and len(panes) == four_view.COUNT[cfg] and {r for r, _t in panes} <= set(
                four_view.ROLES):
            out[name] = (cfg, panes, split if isinstance(split, list) else None)
    return out


def names():
    """Names of the layouts you saved, sorted."""
    return sorted(layouts(), key=str.casefold)


def builtin_names():
    """Maya's saved layouts the kit can show (Panels > Saved Layouts, without the greyed ones)."""
    from .panel_menu_data import SAVED_LAYOUT_NAMES, SAVED_LAYOUTS_GREY
    return [n for n in SAVED_LAYOUT_NAMES if n not in SAVED_LAYOUTS_GREY]


def capture(screen):
    """The layout ``screen`` shows, as saved: {"config", "panes", "split"}; None while it shows one panel."""
    placed = four_view.block(screen)
    if not placed:
        return None
    st = four_view.state(screen)
    cfg, o = four_view.config(st), four_view.order(st)
    shown = o[:four_view.COUNT[cfg]]
    if any(r not in placed for r in shown):
        return None
    return {"config": cfg, "panes": [[r, placed[r].ui_type] for r in shown],
            "split": four_view.proportions(placed, cfg, o)}


def save(name, entry):
    data = _read()
    if not isinstance(data.get("layouts"), dict):
        data["layouts"] = {}
    data["layouts"][name] = entry
    _write(data)


def delete(name):
    data = _read()
    if name not in (data.get("layouts") or {}):
        return False
    del data["layouts"][name]
    buttons = data.get("buttons") or {}
    for k in [k for k, v in buttons.items() if v == name]:
        del buttons[k]           # the button goes back to its Maya layout
    _write(data)
    return True


def button_layout(slot):
    """The saved layout on quick layout button ``slot`` (0..2, top to bottom)."""
    got = (_read().get("buttons") or {}).get(str(slot))
    if isinstance(got, str) and (got in builtin_names() or got in layouts()):
        return got
    return BUTTONS[slot]


def set_button(slot, name):
    data = _read()
    buttons = data.get("buttons") if isinstance(data.get("buttons"), dict) else {}
    if name == BUTTONS[slot]:
        buttons.pop(str(slot), None)
    else:
        buttons[str(slot)] = name
    data["buttons"] = buttons
    _write(data)


def button_icon(name):
    """(kit glyph, Blender icon) of a quick layout button showing saved layout ``name``."""
    glyph = {"Single Perspective View": "layout:SINGLE", "Four View": "layout:FOUR",
             "Front/Persp": "layout:FRONT_PERSP"}.get(name)
    if glyph:
        return glyph, 'VIEW_PERSPECTIVE'
    plan = four_view.saved_plan(name)
    cfg = plan[0] if plan else None
    if cfg == "quad":
        return "layout:FOUR", 'VIEW_ORTHO'
    if cfg == "vertical2":
        return "layout:FRONT_PERSP", 'SPLIT_VERTICAL'
    return "", 'SPLIT_HORIZONTAL' if cfg == "horizontal2" else 'WORKSPACE'


def _apply(context, name):
    try:
        return bpy.ops.allset.saved_layout(name=name)
    except RuntimeError as ex:
        print(f"Maya Workflow Kit: saved layout {name!r} not shown: {ex}")
        return {'CANCELLED'}


# --- operators -------------------------------------------------------------------------------------------------------

class ALLSET_OT_save_layout(bpy.types.Operator):
    """Save the panels shown (their arrangement, editors and sizes) under a name: it is listed under Panels > Saved
    Layouts and in the Tool Box quick layout buttons' right-click menu, in every scene"""
    bl_idname = "allset.save_layout"
    bl_label = "Save Current Layout"
    bl_options = {'REGISTER'}

    name: StringProperty(name="Name", options={'SKIP_SAVE'})
    slot: IntProperty(default=-1, options={'SKIP_SAVE', 'HIDDEN'})   # a quick layout button it also goes on

    def _entry(self, context):
        from .status_line import main_view3d
        from .maya_dock_windows import main_window
        window = context.window
        if window is not None and not four_view.block(window.screen) and main_view3d(window.screen)[0] is None:
            window = main_window(context.window_manager)
        return capture(window.screen) if window is not None else None

    def invoke(self, context, _event):
        if self._entry(context) is None:
            self.report({'WARNING'}, "Show two or more panels (Panels > Layouts) to save them as a layout")
            return {'CANCELLED'}
        taken, n = set(names()), 1
        while f"Layout {n}" in taken:
            n += 1
        self.name = f"Layout {n}"
        return context.window_manager.invoke_props_dialog(self, title="Save Current Layout", confirm_text="Save")

    def draw(self, _context):
        lay = self.layout
        lay.prop(self, "name")
        if self.name.strip() in layouts():
            lay.label(text="Replaces the saved layout of this name", icon='INFO')

    def execute(self, context):
        name = self.name.strip()
        if not name:
            self.report({'WARNING'}, "Type a name for the layout")
            return {'CANCELLED'}
        if name in four_view.SAVED or name in four_view.WINDOWS or name in builtin_names():
            self.report({'WARNING'}, f'"{name}" is one of Maya\'s saved layouts: choose another name')
            return {'CANCELLED'}
        entry = self._entry(context)
        if entry is None:
            self.report({'WARNING'}, "Show two or more panels (Panels > Layouts) to save them as a layout")
            return {'CANCELLED'}
        try:
            save(name, entry)
            if 0 <= self.slot < len(BUTTONS):
                set_button(self.slot, name)
        except OSError as ex:
            self.report({'ERROR'}, f"The layout could not be saved: {ex}")
            return {'CANCELLED'}
        from .. import results
        results.result(self, f'Saved layout "{name}"')
        return {'FINISHED'}


class ALLSET_OT_delete_layout(bpy.types.Operator):
    """Delete this saved layout (a quick layout button that showed it goes back to its Maya layout)"""
    bl_idname = "allset.delete_layout"
    bl_label = "Delete Saved Layout"
    bl_options = {'REGISTER'}

    name: StringProperty(options={'SKIP_SAVE'})

    def execute(self, _context):
        try:
            done = delete(self.name)
        except OSError as ex:
            self.report({'ERROR'}, f"The layout could not be deleted: {ex}")
            return {'CANCELLED'}
        return {'FINISHED'} if done else {'CANCELLED'}


class ALLSET_OT_quick_layout_set(bpy.types.Operator):
    """Put this saved layout on the quick layout button and show it"""
    bl_idname = "allset.quick_layout_set"
    bl_label = "Set Quick Layout"
    bl_options = {'INTERNAL'}

    slot: IntProperty(options={'SKIP_SAVE'})
    name: StringProperty(options={'SKIP_SAVE'})

    def execute(self, context):
        if not 0 <= self.slot < len(BUTTONS):
            return {'CANCELLED'}
        try:
            set_button(self.slot, self.name)
        except OSError as ex:
            self.report({'ERROR'}, f"The quick layout could not be set: {ex}")
            return {'CANCELLED'}
        for a in context.screen.areas if context.screen else ():
            a.tag_redraw()
        return _apply(context, self.name)


class ALLSET_MT_delete_saved_layout(bpy.types.Menu):
    """Delete one of the layouts you saved"""
    bl_idname = "ALLSET_MT_delete_saved_layout"
    bl_label = "Delete Saved Layout"

    def draw(self, _context):
        for name in names():
            self.layout.operator(ALLSET_OT_delete_layout.bl_idname, text=name, translate=False).name = name


def draw_saved_menu_extra(layout):
    """Panels > Saved Layouts after Maya's: the layouts you saved, Save Current Layout... and Delete."""
    mine = names()
    if mine:
        layout.separator()
        for name in mine:
            layout.operator("allset.saved_layout", text=name, translate=False).name = name
    layout.separator()
    layout.operator_context = 'INVOKE_DEFAULT'
    layout.operator(ALLSET_OT_save_layout.bl_idname, text="Save Current Layout...")
    if mine:
        layout.menu(ALLSET_MT_delete_saved_layout.bl_idname)


def draw_button_menu(self, context):
    """Right-click on a Tool Box quick layout button: Maya's list of saved layouts; the one picked goes on the
    button."""
    op = getattr(context, "button_operator", None)
    if op is None or op.bl_rna.identifier != "ALLSET_OT_quick_layout":
        return
    slot = getattr(op, "slot", -1)
    if not 0 <= slot < len(BUTTONS):
        return
    lay = self.layout
    lay.operator_context = 'EXEC_DEFAULT'
    now = button_layout(slot)
    mine = names()
    rows = [(n, True) for n in builtin_names()] + ([None] if mine else []) + [(n, False) for n in mine]
    for row in rows:
        if row is None:
            lay.separator()
            continue
        name, maya = row
        props = lay.operator(ALLSET_OT_quick_layout_set.bl_idname, text=name, translate=maya,
                             icon='CHECKMARK' if name == now else 'BLANK1')
        props.slot, props.name = slot, name
    lay.separator()
    lay.operator_context = 'INVOKE_DEFAULT'
    lay.operator(ALLSET_OT_save_layout.bl_idname, text="Save Current Layout...").slot = slot
    lay.separator()


classes = (ALLSET_OT_save_layout, ALLSET_OT_delete_layout, ALLSET_OT_quick_layout_set, ALLSET_MT_delete_saved_layout)
