# SPDX-License-Identifier: GPL-3.0-or-later
"""The Renderer menu's lights: where a Maya render plug-in adds its own lights, Blender's own features.

- Physical Sky: a sky made by Blender's Sky Texture on the scene's World, through the dome (``dome_light``): the
  domeLight locator's Rotate Z turns the sun and its Intensity is the World strength. Skydome Light and Physical Sky share the dome;
  the one chosen last lights the scene.
- Light Portal: an area light marked as a Cycles light portal (it guides the World's light in through a window or
  opening; it gives no light of its own). Other engines ignore it, which the result message says.
"""

import bpy

from . import dome_light

N_SKY = "Maya Physical Sky"


def physical_sky(context):
    """The dome with Blender's Sky Texture feeding its Background; returns the dome locator."""
    ob = dome_light.create(context)
    tree = context.scene.world.node_tree
    out = dome_light._output(tree)
    x, y = (out.location.x, out.location.y) if out is not None else (0.0, 0.0)
    sky = dome_light._node(tree, 'ShaderNodeTexSky', N_SKY, (x - 520, y - 320))
    tree.links.new(sky.outputs["Color"], tree.nodes[dome_light.N_BG].inputs["Color"])
    if hasattr(sky, "sun_rotation"):           # the sky has no vector input: the locator's Rotate Z turns the sun
        dome_light._driver(sky, "sun_rotation", None, ob, "rotation_euler[2]")
    context.scene.world.update_tag()
    return ob


class ALLSET_OT_physical_sky(bpy.types.Operator):
    """Physical Sky: Blender's Sky Texture around the scene on the World (both render engines). Rotate Z of the
    domeLight locator turns the sun; its Intensity attribute is the brightness"""
    bl_idname = "allset.physical_sky"
    bl_label = "Physical Sky"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.scene is not None and context.mode == 'OBJECT'

    def execute(self, context):
        ob = physical_sky(context)
        from .. import results
        results.result(self, f"Result: {ob.name}")
        return {'FINISHED'}


class ALLSET_OT_light_portal(bpy.types.Operator):
    """Light Portal: an area light marked as a Cycles portal; place it in a window or opening to guide the World's
    light into an interior"""
    bl_idname = "allset.light_portal"
    bl_label = "Light Portal"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.scene is not None and context.mode == 'OBJECT'

    def execute(self, context):
        if bpy.ops.allset.create(kind='AREA_LIGHT') != {'FINISHED'}:
            return {'CANCELLED'}
        ob = context.active_object
        ob.data.cycles.is_portal = True
        from .. import results
        results.result(self, f"Result: {ob.name}")
        if context.scene.render.engine != 'CYCLES':
            self.report({'WARNING'}, "Light portals work in Cycles")
        return {'FINISHED'}


classes = (ALLSET_OT_physical_sky, ALLSET_OT_light_portal)
