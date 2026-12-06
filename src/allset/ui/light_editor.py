# SPDX-License-Identifier: GPL-3.0-or-later
"""Maya's Light Editor (Windows > Rendering Editors > Light Editor, the Status Line button): a floating kit window
(``marked_window`` kind ``LIGHT_EDITOR``) with one row per light of the scene.

Columns like Maya's: Name, Enable, Isolate, Color, Intensity, Exposure, Samples.

- Name: a click selects the light (Ctrl+click adds or removes it).
- Enable: the light's visibility, in the viewport and the render (Maya: the light's visibility).
- Isolate: the first light isolated keeps every light's Enable and turns the others off; more lights can be isolated
  next to it. Turning Isolate off on a light turns that light off while another light stays isolated; the last one
  brings every light's Enable back. The kept values live on the lights while an isolate is on (Maya keeps them on
  the light too), so a saved file can still be un-isolated.
- Color, Intensity (Blender's Power), Exposure: the Blender light's own values.
- Samples: Blender lights have no sample count of their own, so the column is greyed.

Every click is one undo step.
"""

import bpy

from . import marked_window

KIND = "LIGHT_EDITOR"
MARK = ("show_properties_world", "show_properties_data")      # marked_window.KINDS
PLACE = f"marked:{KIND}"
WINDOW_PX = (680, 300)          # first-open size at UI scale 1
WINDOW_MARGIN_PX = 60

P_ISOLATE = "allset_le_isolate"          # light object ID property: Isolate is on
P_WAS = "allset_le_was_enabled"          # light object ID property: its Enable before the first Isolate

COLUMNS = ("Name", "Enable", "Isolate", "Color", "Intensity", "Exposure", "Samples")
SPLIT = 0.3                     # share of the Name column
WIDTHS = (2.5, 2.5, 4, 4, 4, 3)  # ui units of the cells after Name: the heading row and the light rows share them
CENTERED = (0, 1)               # the Enable and Isolate cells: heading and button centred

ICONS = {'POINT': 'LIGHT_POINT', 'SPOT': 'LIGHT_SPOT', 'SUN': 'LIGHT_SUN', 'AREA': 'LIGHT_AREA'}


def _order(ob):
    return (ob.get("allset_dag_order", 1 << 30), ob.name)


def lights(scene):
    return sorted((ob for ob in scene.objects if ob.type == 'LIGHT'), key=_order)


def is_enabled(ob):
    return not (ob.hide_viewport or ob.hide_render)


def set_enabled(ob, value):
    ob.hide_viewport = ob.hide_render = not value


def is_isolated(ob):
    return bool(ob.get(P_ISOLATE, False))


def any_isolated(scene):
    return any(is_isolated(ob) for ob in lights(scene))


def set_isolate(scene, ob, value):
    """Maya's Light Editor Isolate on ``ob``: see the module text."""
    if value:
        first = not any_isolated(scene)
        if first:
            for other in lights(scene):
                other[P_WAS] = is_enabled(other)
        ob[P_ISOLATE] = True
        set_enabled(ob, True)
        if first:
            for other in lights(scene):
                if not is_isolated(other):
                    set_enabled(other, False)
        return
    if P_ISOLATE in ob:
        del ob[P_ISOLATE]
    if any_isolated(scene):
        set_enabled(ob, False)
        return
    for other in lights(scene):
        if P_WAS in other:
            set_enabled(other, bool(other[P_WAS]))
            del other[P_WAS]


def redraw(context):
    marked_window.redraw(context, KIND)


def first_place(context):
    window = context.window
    area = max(window.screen.areas, key=lambda a: a.width * a.height, default=None)
    if area is None:
        return None
    scale = context.preferences.system.ui_scale or 1.0
    w, h = int(WINDOW_PX[0] * scale), int(WINDOW_PX[1] * scale)
    return (window.x + area.x + WINDOW_MARGIN_PX, window.y + area.y + area.height - h - WINDOW_MARGIN_PX, w, h)


def _light(context, name):
    ob = context.scene.objects.get(name)
    return ob if ob is not None and ob.type == 'LIGHT' else None


class ALLSET_OT_light_editor(bpy.types.Operator):
    """Open the Light Editor: the scene's lights in a table (Enable, Isolate, Color, Intensity, Exposure)"""
    bl_idname = "allset.light_editor"
    bl_label = "Light Editor"

    def execute(self, context):
        from . import window_places
        if context.window is None:
            return {'CANCELLED'}
        if window_places.place(PLACE) is None:
            rect = first_place(context)
            if rect is not None:
                window_places.remember(PLACE, rect)
        if marked_window.open_window(context, KIND) is None:
            if not window_places.deferred():
                self.report({'ERROR'}, "Could not open the Light Editor window")
            return {'CANCELLED'}
        redraw(context)
        return {'FINISHED'}


class ALLSET_OT_le_pick(bpy.types.Operator):
    """Select this light (Ctrl+click: add it to the selection or take it out)"""
    bl_idname = "allset.le_pick"
    bl_label = "Select Light"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}

    name: bpy.props.StringProperty(options={'SKIP_SAVE'})
    extend: bpy.props.BoolProperty(options={'SKIP_SAVE'})

    def invoke(self, context, event):
        self.extend = event.ctrl or event.shift
        return self.execute(context)

    def execute(self, context):
        ob = _light(context, self.name)
        if ob is None:
            return {'CANCELLED'}
        layer = context.view_layer
        if self.extend:
            on = not ob.select_get()
            ob.select_set(on)
            if on:
                layer.objects.active = ob
        else:
            for other in context.selected_objects:
                other.select_set(False)
            ob.select_set(True)
            layer.objects.active = ob
        redraw(context)
        return {'FINISHED'}


class ALLSET_OT_le_enable(bpy.types.Operator):
    """Turn this light on or off in the viewport and the render"""
    bl_idname = "allset.le_enable"
    bl_label = "Enable Light"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}

    name: bpy.props.StringProperty(options={'SKIP_SAVE'})

    def execute(self, context):
        ob = _light(context, self.name)
        if ob is None:
            return {'CANCELLED'}
        set_enabled(ob, not is_enabled(ob))
        redraw(context)
        return {'FINISHED'}


class ALLSET_OT_le_isolate(bpy.types.Operator):
    """Light only with the isolated lights; turn the last Isolate off to bring every light back"""
    bl_idname = "allset.le_isolate"
    bl_label = "Isolate Light"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}

    name: bpy.props.StringProperty(options={'SKIP_SAVE'})

    def execute(self, context):
        ob = _light(context, self.name)
        if ob is None:
            return {'CANCELLED'}
        set_isolate(context.scene, ob, not is_isolated(ob))
        redraw(context)
        return {'FINISHED'}


def _cells(row):
    """(name cell, [one sub-row per other cell]) of one table row; every row gets the same cell widths, so the
    headings stay above their cells."""
    split = row.split(factor=SPLIT, align=True)
    name, rest = split.row(align=True), split.row(align=True)
    cells = []
    for i, units in enumerate(WIDTHS):
        cell = rest.row(align=True)
        cell.ui_units_x = units
        if i in CENTERED:
            cell.alignment = 'CENTER'
        cells.append(cell)
    return name, cells


def draw(layout, context):
    name, cells = _cells(layout.row(align=True))
    name.label(text=COLUMNS[0])
    for cell, text in zip(cells, COLUMNS[1:]):
        cell.label(text=text)
    box = layout.box().column(align=True)
    rows = lights(context.scene)
    if not rows:
        box.label(text="No lights in the scene")
        return
    for ob in rows:
        name, (enable, isolate, color, energy, exposure, samples) = _cells(box.row(align=True))
        sel = ob.select_get()
        name.operator(ALLSET_OT_le_pick.bl_idname, text=ob.name, icon=ICONS.get(ob.data.type, 'LIGHT'),
                      depress=sel).name = ob.name
        on = is_enabled(ob)
        enable.operator(ALLSET_OT_le_enable.bl_idname, text="", depress=on,
                        icon='CHECKBOX_HLT' if on else 'CHECKBOX_DEHLT').name = ob.name
        iso = is_isolated(ob)
        isolate.operator(ALLSET_OT_le_isolate.bl_idname, text="", depress=iso,
                         icon='RADIOBUT_ON' if iso else 'RADIOBUT_OFF').name = ob.name
        color.prop(ob.data, "color", text="")
        energy.prop(ob.data, "energy", text="")
        exposure.prop(ob.data, "exposure", text="")
        samples.enabled = False
        samples.label(text="-")


class ALLSET_PT_light_editor(bpy.types.Panel):
    bl_idname = "ALLSET_PT_light_editor"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Tool"            # = drawn by the Properties Tool tab
    bl_label = "Light Editor"
    bl_options = {'HIDE_HEADER'}
    bl_order = -300

    @classmethod
    def poll(cls, context):
        return marked_window.context_kind(context) == KIND

    def draw(self, context):
        draw(self.layout, context)


classes = (ALLSET_OT_light_editor, ALLSET_OT_le_pick, ALLSET_OT_le_enable, ALLSET_OT_le_isolate,
           ALLSET_PT_light_editor)


def register():
    from . import window_places
    for cls in classes:
        bpy.utils.register_class(cls)
    marked_window.KINDS[KIND] = MARK
    window_places.STRICT.add(PLACE)


def unregister():
    from . import window_places
    marked_window.KINDS.pop(KIND, None)
    window_places.STRICT.discard(PLACE)
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
