# SPDX-License-Identifier: GPL-3.0-or-later
"""Lighting/Shading > Select Lights Illuminating Object / Select Lights Shadowing Object: from the selected objects,
select the lights that reach them, read from Blender's own light linking on each light. ``set_link`` links or
unlinks one light and one object there (the Light Linking Editor's clicks).

A light keeps its links in a collection (``light_linking.receiver_collection`` for light,
``blocker_collection`` for shadows). Each entry of that collection (an object, or a child collection with all its
objects) is Include or Exclude. No collection: the light reaches every object. A collection with an Include entry:
only the included objects. Otherwise: every object except the excluded ones.
"""

import bpy
from bpy.props import EnumProperty

from .. import results

KINDS = (('RECEIVER', "Light", "Lights that light the selected objects"),
         ('BLOCKER', "Shadow", "Lights whose shadows the selected objects cast"))


def entry_states(collection):
    """{object name: 'INCLUDE' / 'EXCLUDE'} of a link collection; an entry of the collection itself wins over the
    entry of a child collection that also holds the object."""
    states = {}
    for child, entry in zip(collection.children, collection.collection_children):
        state = entry.light_linking.link_state
        for ob in child.all_objects:
            states.setdefault(ob.name, state)
    for ob, entry in zip(collection.objects, collection.collection_objects):
        states[ob.name] = entry.light_linking.link_state
    return states


def reaches(light, ob, kind='RECEIVER'):
    """Does ``light`` reach ``ob`` (light it, or with ``kind`` BLOCKER: take its shadow)?"""
    links = light.light_linking
    collection = links.receiver_collection if kind == 'RECEIVER' else links.blocker_collection
    if collection is None:
        return True
    states = entry_states(collection)
    if 'INCLUDE' in states.values():
        return states.get(ob.name) == 'INCLUDE'
    return states.get(ob.name) != 'EXCLUDE'


def _collection(light, kind, create=False):
    links = light.light_linking
    attr = "receiver_collection" if kind == 'RECEIVER' else "blocker_collection"
    collection = getattr(links, attr)
    if collection is None and create:
        label = "Light Linking" if kind == 'RECEIVER' else "Shadow Linking"
        collection = bpy.data.collections.new(f"{label} for {light.name}")
        setattr(links, attr, collection)
    return collection


def _set_entry(collection, ob, state):
    """Give ``ob`` its own entry ``state`` in ``collection`` (None: no own entry)."""
    if ob.name in collection.objects:
        if state is None:
            collection.objects.unlink(ob)
            return
    elif state is None:
        return
    else:
        collection.objects.link(ob)
    entry = collection.collection_objects[list(collection.objects).index(ob)]
    entry.light_linking.link_state = state


def set_link(light, ob, on, kind='RECEIVER', candidates=()):
    """Make ``light`` reach ``ob`` (``on``) or not, keeping what it reaches otherwise.

    A light that reaches every object but some (no Include entry) gets / loses an Exclude entry. A light that
    reaches only its Include entries gets / loses an Include entry; taking its last one away would let it reach
    everything again, so then the other ``candidates`` it doesn't reach get Exclude entries instead."""
    if reaches(light, ob, kind) == on:
        return
    collection = _collection(light, kind, create=True)
    states = entry_states(collection)
    include_mode = 'INCLUDE' in states.values()
    if include_mode:
        if on:
            _set_entry(collection, ob, 'INCLUDE')
            return
        if [name for name, state in states.items() if state == 'INCLUDE' and name != ob.name]:
            _set_entry(collection, ob, None)
            return
        # last Include: switch the light to "every object but some"
        for other in list(collection.objects):
            _set_entry(collection, other, None)
        for child in list(collection.children):
            collection.children.unlink(child)
        for other in candidates:
            if other != ob and other.type != 'LIGHT':
                _set_entry(collection, other, 'EXCLUDE')
        _set_entry(collection, ob, 'EXCLUDE')
        return
    if on:
        _set_entry(collection, ob, None)
        if not reaches(light, ob, kind):     # left out by a child collection's entry: its own entry wins
            _set_entry(collection, ob, 'INCLUDE')
            # an Include entry switches the light to "only its Include entries": keep the others it reached
            for other in candidates:
                if other != ob and other.type != 'LIGHT' and states.get(other.name) != 'EXCLUDE':
                    _set_entry(collection, other, 'INCLUDE')
        return
    _set_entry(collection, ob, 'EXCLUDE')


def lights_reaching(scene, objects, kind='RECEIVER'):
    """The scene's lights that reach any of ``objects``, in scene order."""
    targets = [ob for ob in objects if ob.type != 'LIGHT']
    return [light for light in scene.objects
            if light.type == 'LIGHT' and any(reaches(light, ob, kind) for ob in targets)]


class ALLSET_OT_select_linking_lights(bpy.types.Operator):
    """Select the lights that light the selected objects (or whose shadows they cast)"""
    bl_idname = "allset.select_linking_lights"
    bl_label = "Select Lights"
    bl_options = {'REGISTER', 'UNDO'}

    kind: EnumProperty(items=KINDS, name="Links", default='RECEIVER')

    @classmethod
    def poll(cls, context):
        return context.scene is not None and context.mode == 'OBJECT'

    def execute(self, context):
        targets = [ob for ob in context.selected_objects if ob.type != 'LIGHT']
        if not targets:
            results.result(self, "Select the objects whose lights are selected")
            return {'CANCELLED'}
        lights = lights_reaching(context.scene, targets, self.kind)
        for ob in context.selected_objects:
            ob.select_set(False)
        for light in lights:
            if light.visible_get():
                light.select_set(True)
        if lights:
            context.view_layer.objects.active = lights[-1]
        return {'FINISHED'}


classes = (ALLSET_OT_select_linking_lights,)
