# SPDX-License-Identifier: GPL-3.0-or-later
"""Other add-ons' 3D View sidebar tabs as shelf buttons (#727).

Most add-ons put their tools in a tab of the 3D View sidebar (N). Maya users start a plug-in's tools from a shelf
button, so the Shelf menu's "Add-on Tabs" submenu adds a button for such a tab to the shelf shown, and the add-on
preference "Add-on Tabs on the Custom Shelf" (off unless turned on) adds one to the first user shelf ("Custom") for
every add-on tab it has not added before, when it is turned on, when Blender starts and when a file is loaded. A
button deleted from the shelf is not added again. The buttons are ordinary script buttons
(``bpy.ops.allset.sidebar_tab``), so the Shelf Editor edits, moves and deletes them like any other.

``addon_tabs`` lists the tabs: sidebar categories used only by panels of other add-ons (not Blender's own tabs such
as Item / Tool / View, not the kit's)."""

import bpy

from . import shelf_store

# Blender's own sidebar tabs: an add-on panel in one of these is reached through Blender's tab
BLENDER_TABS = {"Item", "Tool", "View", "Animation", "Edit", "Create", "Misc"}
SEEN_KEY = "addon_tabs"         # shelves.json: the tabs the preference has added (so a deleted one stays deleted)


def _subclasses(cls):
    for sub in cls.__subclasses__():
        yield sub
        yield from _subclasses(sub)


def addon_tabs():
    """Names of the 3D View sidebar tabs that only other add-ons' panels use, in registration order."""
    kit = shelf_store._package()
    blender, out = set(BLENDER_TABS), []
    for cls in _subclasses(bpy.types.Panel):
        if getattr(cls, "bl_space_type", "") != 'VIEW_3D' or getattr(cls, "bl_region_type", "") != 'UI':
            continue
        if getattr(cls, "bl_parent_id", "") or not getattr(cls, "is_registered", False):
            continue
        category = getattr(cls, "bl_category", "") or "Misc"
        module = cls.__module__ or ""
        if module.startswith(kit) or cls.__name__.startswith("ALLSET_"):
            blender.add(category)          # the kit's own tabs
            continue
        if module.startswith(("bl_ui", "bl_operators", "bpy")):
            blender.add(category)
            continue
        if category not in out:
            out.append(category)
    return [c for c in out if c not in blender]


def script(category):
    return f"import bpy\nbpy.ops.allset.sidebar_tab(category={category!r})"


def on_shelf(buttons, category):
    return any(b.get("script", "") == script(category) for b in buttons)


def add_button(buttons, category):
    buttons.append({"label": category, "icon": 'SCRIPT', "script": script(category)})


def redraw():
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            area.tag_redraw()


def auto_add():
    """Preference on: a button on the first user shelf for each add-on tab not added before. Returns the tabs
    added."""
    from .. import preferences
    try:
        if not preferences.get().shelf_addon_tabs:
            return []
    except KeyError:
        return []
    data = shelf_store.user_data()
    if not data["shelves"]:
        return []
    seen = data.get(SEEN_KEY)
    if not isinstance(seen, list):
        seen = data[SEEN_KEY] = []
    buttons = data["shelves"][0]["buttons"]
    added = []
    for category in addon_tabs():
        if category in seen:
            continue
        seen.append(category)
        if not on_shelf(buttons, category):
            add_button(buttons, category)
            added.append(category)
    if added or seen:
        shelf_store.save_user()
    if added:
        redraw()
    return added


def _auto_later():
    try:
        auto_add()
    except (AttributeError, ReferenceError, RuntimeError, OSError):
        import traceback
        traceback.print_exc()
    return None


def schedule():
    """Look for new add-on tabs on the next tick (add-ons enabled after the kit are registered by then)."""
    if not bpy.app.timers.is_registered(_auto_later):
        bpy.app.timers.register(_auto_later, first_interval=1.0)


@bpy.app.handlers.persistent
def _on_load(_dummy):
    schedule()


# --- the sidebar tab ---------------------------------------------------------------------------------------------

def _ui_region(area):
    return next((r for r in area.regions if r.type == 'UI'), None)


def _set_tab(area_ptr, category, tries):
    from .. import live_refs
    area = live_refs.area(area_ptr)
    region = _ui_region(area) if area is not None else None
    if region is None:
        return None
    try:
        region.active_panel_category = category
        area.tag_redraw()
        return None
    except (TypeError, AttributeError, RuntimeError):
        # read-only until the sidebar has drawn its tabs
        return 0.05 if tries > 1 else None


class ALLSET_OT_sidebar_tab(bpy.types.Operator):
    """Show an add-on's tab in the 3D View sidebar; again on the tab shown hides the sidebar"""
    bl_idname = "allset.sidebar_tab"
    bl_label = "Show Sidebar Tab"
    bl_options = {'INTERNAL'}

    category: bpy.props.StringProperty(name="Tab", options={'SKIP_SAVE'})

    def execute(self, context):
        from .status_line_buttons import main_view3d
        window = context.window or (context.window_manager.windows[0] if context.window_manager.windows else None)
        area, _region = main_view3d(window.screen if window is not None else None)
        if area is None:
            self.report({'WARNING'}, "No 3D View to show the tab in")
            return {'CANCELLED'}
        space = area.spaces.active
        region = _ui_region(area)
        shown = space.show_region_ui
        active = getattr(region, "active_panel_category", "") if region is not None else ""
        if shown and active == self.category:
            space.show_region_ui = False
            area.tag_redraw()
            return {'FINISHED'}
        space.show_region_ui = True
        area.tag_redraw()
        ptr, category = area.as_pointer(), self.category
        state = {"tries": 20}

        def tick():
            state["tries"] -= 1
            return _set_tab(ptr, category, state["tries"])
        if tick() is not None:
            bpy.app.timers.register(tick, first_interval=0.05)
        return {'FINISHED'}


class ALLSET_OT_shelf_add_addon_tab(bpy.types.Operator):
    """Add a button that shows this add-on tab of the 3D View sidebar to the shelf shown"""
    bl_idname = "allset.shelf_add_addon_tab"
    bl_label = "Add Add-on Tab Button"
    bl_options = {'INTERNAL'}

    category: bpy.props.StringProperty(name="Tab", options={'SKIP_SAVE'})

    def execute(self, context):
        shelf_id = shelf_store.current(context)
        buttons = shelf_store.editable_buttons(shelf_id, create=True)
        if buttons is None:
            return {'CANCELLED'}
        if on_shelf(buttons, self.category):
            return {'CANCELLED'}
        add_button(buttons, self.category)
        shelf_store.save_user()
        redraw()
        return {'FINISHED'}


class ALLSET_MT_shelf_addon_tabs(bpy.types.Menu):
    """Buttons for other add-ons' 3D View sidebar tabs"""
    bl_idname = "ALLSET_MT_shelf_addon_tabs"
    bl_label = "Add-on Tabs"

    def draw(self, context):
        layout = self.layout
        tabs = addon_tabs()
        buttons = shelf_store.editable_buttons(shelf_store.current(context)) or []
        for category in tabs:
            row = layout.row()
            row.enabled = not on_shelf(buttons, category)
            row.operator(ALLSET_OT_shelf_add_addon_tab.bl_idname, text=category, icon='PLUGIN',
                         translate=False).category = category
        if not tabs:
            layout.label(text="No add-on sidebar tabs")
        layout.separator()
        from .. import preferences
        layout.prop(preferences.get(context), "shelf_addon_tabs")


classes = (ALLSET_OT_sidebar_tab, ALLSET_OT_shelf_add_addon_tab, ALLSET_MT_shelf_addon_tabs)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.app.handlers.load_post.append(_on_load)
    schedule()


def unregister():
    if _on_load in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_on_load)
    if bpy.app.timers.is_registered(_auto_later):
        bpy.app.timers.unregister(_auto_later)
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
