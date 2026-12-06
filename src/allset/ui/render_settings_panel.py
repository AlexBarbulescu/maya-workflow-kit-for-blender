# SPDX-License-Identifier: GPL-3.0-or-later
"""Render Settings in Maya mode: Maya's Common tab values that Render Sequence uses, in Blender's Properties >
Render tab (the tab the kit's Render Settings opens), right under Render Engine like Maya's Common tab under
Render Using (a sub-panel of Blender's engine panel, so it stays there whatever panel order the editor keeps):

- Frame Range > Skip existing frames: Blender's Overwrite off + Placeholders on (``Scene.allset_skip_existing``);
- Renderable Cameras: each camera's Renderable check (``Camera.allset_renderable``, the same check as the Attribute
  Editor camera tab and the Render Sequence option window).

Above the panels of the Render, Output and View Layer tabs a row of Maya's Render Settings tab names switches between
them: Common = Output (image format, frame range, file name), the renderer's own tab = Render (named after the render
engine), AOVs = View Layer (passes).

With Maya mode off the panels aren't shown: plain Blender stays as it is.
"""

import bpy


class ALLSET_PT_render_common(bpy.types.Panel):
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = "render"
    bl_label = "Common"
    bl_parent_id = "RENDER_PT_context"

    @classmethod
    def poll(cls, context):
        from .. import switch
        return context.scene is not None and switch.is_on()

    def draw(self, context):
        from ..operators import render_cameras
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        render_cameras.draw_settings(layout, context.scene)


# Maya Render Settings tab -> Blender Properties tab
TABS = (("Common", 'OUTPUT'), (None, 'RENDER'), ("AOVs", 'VIEW_LAYER'))


BUILTIN_ENGINES = {'BLENDER_EEVEE': "EEVEE", 'BLENDER_WORKBENCH': "Workbench"}


def _engine_classes(cls=bpy.types.RenderEngine):
    for sub in cls.__subclasses__():
        yield sub
        yield from _engine_classes(sub)


def engine_label(scene):
    """The render engine's name as Blender's Render Engine menu shows it (the renderer tab's name)."""
    engine = scene.render.engine
    if engine in BUILTIN_ENGINES:
        return BUILTIN_ENGINES[engine]
    for cls in _engine_classes():
        if getattr(cls, "bl_idname", None) == engine:
            return getattr(cls, "bl_label", engine) or engine
    return engine


def draw_tabs(layout, context):
    """The tab name row: one button per Maya tab, the current Blender tab pressed."""
    row = layout.row(align=True)
    row.use_property_split = False      # Blender's engine panel splits label / value columns
    for text, tab in TABS:
        row.prop_enum(context.space_data, "context", tab, text=text if text else engine_label(context.scene))


def _draw_in_engine_panel(self, context):
    # Render tab: the row goes right under Render Engine, like Maya's tabs under Render Using
    from .. import switch
    if switch.is_on() and context.space_data is not None and context.space_data.type == 'PROPERTIES':
        draw_tabs(self.layout, context)


class _RenderTabs:
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_label = "Render Settings Tabs"
    bl_options = {'HIDE_HEADER'}
    bl_order = -100

    @classmethod
    def poll(cls, context):
        from .. import switch
        return context.scene is not None and switch.is_on()

    def draw(self, context):
        draw_tabs(self.layout, context)


class ALLSET_PT_render_tabs_output(_RenderTabs, bpy.types.Panel):
    bl_context = "output"


class ALLSET_PT_render_tabs_view_layer(_RenderTabs, bpy.types.Panel):
    bl_context = "view_layer"


classes = (ALLSET_PT_render_common, ALLSET_PT_render_tabs_output, ALLSET_PT_render_tabs_view_layer)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.RENDER_PT_context.append(_draw_in_engine_panel)


def unregister():
    bpy.types.RENDER_PT_context.remove(_draw_in_engine_panel)
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
