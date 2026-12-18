# SPDX-License-Identifier: GPL-3.0-or-later
"""Maya Outliner chrome on Blender's Outliner.

Maya's Outliner has a menu bar Display / Show / Help and a search field on a row below it.
Outliners set up the Maya way (the Maya Workflow Kit layout and Windows > Outliner:
View Layer mode, no collection rows; ``is_maya_outliner``) get that header: ``OUTLINER_HT_header.draw`` is swapped
while the kit is enabled and restored on unregister; other Outliners draw as usual. The rows of an Outliner the kit
set up are the kit's own (``ui/outliner_tree.py``: joints as rows under their parent joint, Maya's startup cameras
and default sets); Display > Shapes adds the shape rows, Show filters the object types.
"""

import bpy

from .. import compat
from . import chrome, own_draw

HELP_URL = "https://docs.blender.org/manual/en/5.2/editors/outliner/index.html"
MENU_BAR = (("Display", "ALLSET_MT_outliner_display"), ("Show", "ALLSET_MT_outliner_show"),
            ("Help", "ALLSET_MT_outliner_help"))


def is_maya_outliner(space):
    """The Maya header goes on this Outliner: View Layer mode, no collection rows, and either no object contents (how
    the kit sets it up) or Display > Shapes on in an Outliner the kit set up — no mode column, and no render or
    exclude column (``mark``: the kit turns the exclude column off), which a plain Blender Outliner shows."""
    if (space is None or space.type != 'OUTLINER' or space.display_mode != 'VIEW_LAYER'
            or space.use_filter_collection):
        return False
    return not space.use_filter_object_content or not (
        space.show_mode_column or (space.show_restrict_column_render and space.show_restrict_column_enable))


def mark(space):
    """The first time the kit claims a Maya Outliner: the exclude column (unused: no collection rows) goes off to
    mark it as the kit's. With the Outliner Column Icons preference on, Blender's select / eye / render columns go
    on once too (``show_columns``); the Display menu keeps later choices."""
    if space.show_restrict_column_enable:
        space.show_restrict_column_enable = False
        from .. import preferences
        if preferences.get().outliner_columns:
            show_columns(space)


def show_columns(space):
    """Turn Blender's select / eye / render columns on in this Outliner."""
    space.show_restrict_column_select = True
    space.show_restrict_column_hide = True
    space.show_restrict_column_render = True


def setup(space):
    """Maya Outliner filters (DAG only, from the world; no eye / mode column: Maya hides with H). Blender's select /
    eye / render columns only with the Outliner Column Icons preference (``mark``)."""
    space.display_mode = 'VIEW_LAYER'
    space.use_filter_object_content = False
    space.use_filter_collection = False
    space.use_filter_children = True
    space.show_restrict_column_render = False
    space.show_restrict_column_hide = False
    space.show_restrict_column_enable = True
    mark(space)
    space.show_mode_column = False      # Maya has no mode column (Blender shows it in edit mode)
    from . import outliner_tree         # the kit draws the rows (joints under their skeleton, #348)
    outliner_tree.set_sort_alpha(space, False)  # Maya lists the DAG in creation order, startup cameras first
    outliner_tree.hide_rows(space)


OUTLINER = "Outliner"

# Maya Show > Objects: a checked item shows only its types (several = all of their types); nothing checked = every
# type. label -> Blender object type groups (``outliner_tree_rows.TYPE_PROPS``); None = no Blender counterpart.
SHOW_OBJECTS = (("Asset", None), ("Geometry", ('MESH', 'OTHERS')), ("NURBS Objects", ('OTHERS',)),
                ("Polygon Objects", ('MESH',)), ("Subdiv Objects", None), ("Cameras", ('CAMERA',)),
                ("Joints", ('ARMATURE',)), ("IkHandles", None), ("Characters", None), ("Clips", None), ("Sets", None),
                ("Lights", ('LIGHT',)), ("Optical FX", None), ("Lights and Light Sets", None), ("Light Sets", None),
                ("Lights: Illum. Linked Objects", None), ("Lights: Illum. by Default", None),
                ("Not In Render Layers", None), ("In Render Layers", None), ("Not In Selected Render Layers", None),
                ("In Selected Render Layers", None))
# Blender object types Maya's list has no item for
SHOW_KIT = (("Groups / Locators", ('EMPTY',)), ("Grease Pencil", ('GREASEPENCIL',)))
SHOW_TYPES = {label: types for label, types in SHOW_OBJECTS + SHOW_KIT if types}


def _type_props():
    from .outliner_tree_rows import TYPE_PROPS
    return TYPE_PROPS


def shown_types(space):
    """The object type groups this Outliner shows."""
    return {t for t, prop in _type_props() if getattr(space, prop, True)}


def filtering(space):
    """A Show > Objects filter is on (some type hidden)."""
    return any(not getattr(space, prop, True) for _t, prop in _type_props())


def set_shown_types(space, types):
    """Show only ``types`` (empty = every type, Maya's Show All / Clear Below)."""
    for t, prop in _type_props():
        if hasattr(space, prop):
            setattr(space, prop, not types or t in types)


def show_checked(space, label):
    """Maya's check mark of a Show > Objects item: a filter is on and it shows all of the item's types."""
    types = SHOW_TYPES.get(label)
    return bool(types) and filtering(space) and set(types) <= shown_types(space)


def toggle_show(space, label):
    """Maya's click on a Show > Objects item: checking adds its types to the filter (the first check shows only
    them), unchecking takes them out; nothing left = every type."""
    types = set(SHOW_TYPES[label])
    if show_checked(space, label):
        set_shown_types(space, shown_types(space) - types)
    else:
        set_shown_types(space, (shown_types(space) if filtering(space) else set()) | types)


def _redraw(context):
    from . import outliner_tree
    outliner_tree.redraw_outliners(context)


def _greyed(layout, path, text):
    layout.operator("allset.menu_unavailable", text=text).item = f"{OUTLINER}/{path}"


class ALLSET_OT_outliner_show_type(bpy.types.Operator):
    """Show only this type of object in this Outliner; again to stop showing it (Maya Show > Objects)"""
    bl_idname = "allset.outliner_show_type"
    bl_label = "Show Type"
    bl_options = {'INTERNAL'}

    item: bpy.props.StringProperty(options={'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return context.space_data is not None and context.space_data.type == 'OUTLINER'

    def execute(self, context):
        if self.item not in SHOW_TYPES:
            return {'CANCELLED'}
        toggle_show(context.space_data, self.item)
        _redraw(context)
        return {'FINISHED'}


class ALLSET_OT_outliner_show_selected_types(bpy.types.Operator):
    """Show only the types of the selected objects in this Outliner (Maya Show > Show Selected Type(s))"""
    bl_idname = "allset.outliner_show_selected_types"
    bl_label = "Show Selected Type(s)"
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return context.space_data is not None and context.space_data.type == 'OUTLINER'

    def execute(self, context):
        from .outliner_tree_rows import type_group
        types = {type_group(ob) for ob in context.selected_objects}
        if not types:
            self.report({'WARNING'}, "Nothing selected")
            return {'CANCELLED'}
        set_shown_types(context.space_data, types)
        _redraw(context)
        return {'FINISHED'}


class ALLSET_OT_outliner_sort_order(bpy.types.Operator):
    """Maya Display > Sort Order: the scene hierarchy (creation order) or by name"""
    bl_idname = "allset.outliner_sort_order"
    bl_label = "Sort Order"
    bl_options = {'INTERNAL'}

    alphabetical: bpy.props.BoolProperty(options={'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return context.space_data is not None and context.space_data.type == 'OUTLINER'

    def execute(self, context):
        from . import outliner_tree
        outliner_tree.set_sort_alpha(context.space_data, self.alphabetical)
        _redraw(context)
        return {'FINISHED'}


def _radio(layout, idname, text, on):
    return layout.operator(idname, text=text, icon='RADIOBUT_ON' if on else 'RADIOBUT_OFF')


class ALLSET_MT_outliner_sort_order(bpy.types.Menu):
    bl_label = "Sort Order"

    def draw(self, context):
        from . import outliner_tree
        alpha = outliner_tree.sort_alpha(context.space_data)
        _radio(self.layout, ALLSET_OT_outliner_sort_order.bl_idname, "Scene Hierarchy", not alpha).alphabetical = False
        _radio(self.layout, ALLSET_OT_outliner_sort_order.bl_idname, "Alphabetical Within Type",
               alpha).alphabetical = True


def draw_display_items(lay, sp):
    """Maya's Display items after DAG Objects Only / Shapes (the right-click Display submenu starts here)."""
    for text in ("Assigned Materials", "Time Editor", "Reference Nodes", "Reference Members",
                 "Attributes (Channels)", "Set Members", "Connected", "Show Namespace",
                 "Ignore 'Hidden In Outliner'", "Ignore 'Use Outliner Color'", "Show Mute Information"):
        _greyed(lay, "Display", text)
    lay.separator()
    for text in ("Organize by Layer", "Organize by Clip", "Auto-expand Layers", "Window Layout"):
        _greyed(lay, "Display", text)
    lay.separator()
    for text in ("Advanced Asset Contents", "Channel Names"):
        _greyed(lay, "Display", text)
    lay.menu(ALLSET_MT_outliner_sort_order.__name__)
    lay.separator()
    _greyed(lay, "Display", "Attribute Order")
    lay.separator()
    for text in ("Animation Layers Filter", "Render Setup Filter"):
        _greyed(lay, "Display", text)
    # the kit's own: Blender's flat list, its columns and its collections
    lay.separator()
    lay.prop(sp, "use_filter_children", text="Children (DAG Hierarchy)")
    lay.prop(sp, "show_restrict_column_hide", text="Visibility Column")
    from .. import preferences   # the add-on's switch for Blender's column icons (off: the kit's eye column only)
    prefs = preferences.get()
    lay.prop(prefs, "outliner_columns", text="Column Icons")
    col = lay.column()
    col.active = prefs.outliner_columns
    col.prop(sp, "show_restrict_column_select", text="Selectable Column")
    col.prop(sp, "show_restrict_column_render", text="Render Column")
    lay.separator()
    # Blender's collections have no Maya counterpart: this Outliner shows them with Blender's own rows
    lay.operator("allset.outliner_collections", text="Blender Collections").show = True


def draw_dag_only(lay, text):
    """Maya's DAG Objects Only check: the kit's Outliner always lists DAG objects only."""
    row = lay.row()
    row.enabled = False
    row.label(text=text, icon='CHECKBOX_HLT')


class ALLSET_MT_outliner_display(bpy.types.Menu):
    """Maya Outliner Display menu"""
    bl_label = "Display"

    def draw(self, context):
        sp, lay = context.space_data, self.layout
        draw_dag_only(lay, "DAG Objects Only")
        # Maya Display > Shapes: a shape row (pCubeShape1) under each transform
        lay.prop(sp, "use_filter_object_content", text="Shapes")
        draw_display_items(lay, sp)


class ALLSET_MT_outliner_show_objects(bpy.types.Menu):
    """Maya Show > Objects: a checked type is shown alone"""
    bl_label = "Objects"

    def draw(self, context):
        sp, lay = context.space_data, self.layout
        lay.operator("allset.outliner_tree_show_all", text="Clear Below")
        lay.separator()
        for label, types in SHOW_OBJECTS + (("", None),) + SHOW_KIT:
            if not label:
                lay.separator()
            elif types:
                lay.operator(ALLSET_OT_outliner_show_type.bl_idname, text=label,
                             icon='CHECKBOX_HLT' if show_checked(sp, label) else 'CHECKBOX_DEHLT').item = label
            else:
                _greyed(lay, "Show/Objects", label)


class ALLSET_MT_outliner_show(bpy.types.Menu):
    """Maya Outliner Show menu: object type filters"""
    bl_label = "Show"

    def draw(self, context):
        lay = self.layout
        lay.menu(ALLSET_MT_outliner_show_objects.__name__)
        _greyed(lay, "Show", "Attributes")
        lay.separator()
        _greyed(lay, "Show", "Invert Shown")
        lay.operator("allset.outliner_tree_show_all", text="Show All")
        lay.separator()
        lay.operator(ALLSET_OT_outliner_show_selected_types.bl_idname, text="Show Selected Type(s)")
        for text in ("Select Attributes...", "Create Entry...", "Delete Entry..."):
            _greyed(lay, "Show", text)
        lay.separator()
        for text in ("Show Auxiliary Nodes", "Auxiliary Nodes..."):
            _greyed(lay, "Show", text)


class ALLSET_MT_outliner_help(bpy.types.Menu):
    bl_label = "Help"

    def draw(self, context):
        self.layout.operator("wm.url_open", text="Help on Outliner").url = compat.docs_url(HELP_URL)


def is_collection_view(space):
    """A Maya Outliner switched to Blender Collections: View Layer mode with collection rows and no mode column (the
    kit's setup; Blender's Outliner shows the mode column)."""
    return (space is not None and space.type == 'OUTLINER' and space.display_mode == 'VIEW_LAYER'
            and space.use_filter_collection and not space.show_mode_column)


class ALLSET_OT_outliner_collections(bpy.types.Operator):
    """Show Blender's collections in this Outliner with Blender's own rows and header; Maya Outliner goes back to the
    Maya Outliner"""
    bl_idname = "allset.outliner_collections"
    bl_label = "Blender Collections"
    bl_options = {'INTERNAL'}

    show: bpy.props.BoolProperty(default=True, options={'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        space = context.space_data
        return space is not None and space.type == 'OUTLINER'

    def execute(self, context):
        space = context.space_data
        if self.show:
            space.display_mode = 'VIEW_LAYER'
            space.use_filter_collection = True
            space.use_filter_object = True      # Blender's rows: collections with their objects
            space.show_mode_column = False
        else:
            space.use_filter_collection = False
            from . import outliner_tree         # the kit draws the Maya rows again
            outliner_tree.hide_rows(space)
        if context.area is not None:
            context.area.tag_redraw()
        return {'FINISHED'}


@own_draw.kit_draw("OUTLINER_HT_header")
def _draw(self, context):
    space = context.space_data
    if not is_maya_outliner(space):
        if is_collection_view(space):           # back to the Maya Outliner (first: a narrow header clips the end)
            self.layout.operator("allset.outliner_collections", text="Maya Outliner").show = False
        return own_draw.original("OUTLINER_HT_header", _draw)(self, context)
    layout = self.layout
    from . import maya_dock      # Maya's dotted handle: tear the Outliner off / dock it back
    layout.operator("allset.dock_handle", text=maya_dock.HANDLE[:8], emboss=False)
    chrome.menu_bar(layout, MENU_BAR)
    from . import outliner_tree
    if not outliner_tree.is_tree(space):   # Blender's own rows: no drawn search row, the field stays in the header
        layout.prop(space, "filter_text", text="", icon='VIEWZOOM', placeholder="Search...")


class ALLSET_PT_outliner_search(bpy.types.Panel):
    """The Maya Outliner's search field: Blender's header has one row, so the kit tree draws Maya's search row above
    its rows (``outliner_tree``) and a click on it opens the real field here"""
    bl_label = "Search"
    bl_space_type = 'OUTLINER'
    bl_region_type = 'HEADER'
    bl_ui_units_x = 10

    def draw(self, context):
        self.layout.activate_init = True   # typing starts at once, like clicking Maya's field
        self.layout.prop(context.space_data, "filter_text", text="", icon='VIEWZOOM', placeholder="Search...")


classes = (ALLSET_OT_outliner_show_type, ALLSET_OT_outliner_show_selected_types, ALLSET_OT_outliner_sort_order,
           ALLSET_MT_outliner_sort_order, ALLSET_MT_outliner_display, ALLSET_MT_outliner_show_objects,
           ALLSET_MT_outliner_show, ALLSET_MT_outliner_help,
           ALLSET_OT_outliner_collections, ALLSET_PT_outliner_search)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    own_draw.swap("OUTLINER_HT_header", _draw)   # Blender's own draw only


def unregister():
    own_draw.restore("OUTLINER_HT_header", _draw)
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
