# SPDX-License-Identifier: GPL-3.0-or-later
"""Maya's Light Linking Editor (Lighting/Shading > Light Linking Editor > Light-Centric / Object-Centric, Windows >
Relationship Editors > Light Linking): a floating kit window (``marked_window`` kind ``LIGHT_LINKING``).

Like Maya's Relationship Editor in its light linking modes: a mode list at the top (Light centric / Object centric
light linking), two lists side by side, each with its title, an Edit menu and a search field.

- Light centric: Light Sources on the left, Illuminated Objects on the right; Object centric: the other way round.
- A click on the left list highlights that row (Ctrl+click adds or removes a row, Shift+click adds one); nothing is
  highlighted when the window opens.
- The right list highlights what the highlighted left rows are linked to; a click on a right row links it to them,
  or unlinks it when it is highlighted.

The links are Blender's own light linking on each light (``operators/light_link_select.set_link``), so EEVEE and
Cycles render them and undo / saving keep them.
"""

import bpy
from bpy.props import EnumProperty, StringProperty

from .. import results
from ..operators import light_link_select
from . import marked_window

KIND = "LIGHT_LINKING"
MARK = ("show_properties_view_layer", "show_properties_particles")      # marked_window.KINDS
PLACE = f"marked:{KIND}"
WINDOW_PX = (480, 330)          # first-open size at UI scale 1
WINDOW_MARGIN_PX = 60
SEP = "\t"

# geometry Blender renders and light linking reaches
RENDER_TYPES = {'MESH', 'CURVE', 'SURFACE', 'META', 'FONT', 'CURVES', 'POINTCLOUD', 'VOLUME'}

_WM_PROPS = ("allset_lle_mode", "allset_lle_hl_light", "allset_lle_hl_object", "allset_lle_search_left",
             "allset_lle_search_right")


def _order(ob):
    return (ob.get("allset_dag_order", 1 << 30), ob.name)


def lights(scene):
    return sorted((ob for ob in scene.objects if ob.type == 'LIGHT'), key=_order)


def objects(scene):
    return sorted((ob for ob in scene.objects if ob.type in RENDER_TYPES), key=_order)


def sides(wm):
    """(left kind, right kind): 'LIGHT' / 'OBJECT' rows of each list in the current mode."""
    return ('LIGHT', 'OBJECT') if wm.allset_lle_mode == 'LIGHT' else ('OBJECT', 'LIGHT')


def _hl_prop(wm):
    return "allset_lle_hl_light" if wm.allset_lle_mode == 'LIGHT' else "allset_lle_hl_object"


def highlighted(wm):
    """Names highlighted in the left list (kept per mode while the window is open)."""
    return [n for n in getattr(wm, _hl_prop(wm)).split(SEP) if n]


def set_highlighted(wm, names):
    setattr(wm, _hl_prop(wm), SEP.join(names))


def rows(scene, kind):
    return lights(scene) if kind == 'LIGHT' else objects(scene)


def _pair(wm, left, right):
    """(light, object) of a left row and a right row in the current mode."""
    return (left, right) if wm.allset_lle_mode == 'LIGHT' else (right, left)


def right_state(context, ob):
    """Is the right row ``ob`` linked to every highlighted left row (none highlighted: False)?"""
    wm, scene = context.window_manager, context.scene
    left = [scene.objects.get(n) for n in highlighted(wm)]
    left = [o for o in left if o is not None]
    if not left:
        return False
    return all(light_link_select.reaches(*_pair(wm, o, ob)) for o in left)


def first_place(context):
    window = context.window
    area = max(window.screen.areas, key=lambda a: a.width * a.height, default=None)
    if area is None:
        return None
    scale = context.preferences.system.ui_scale or 1.0
    w, h = int(WINDOW_PX[0] * scale), int(WINDOW_PX[1] * scale)
    return (window.x + area.x + WINDOW_MARGIN_PX, window.y + area.y + area.height - h - WINDOW_MARGIN_PX, w, h)


class ALLSET_OT_light_linking_window(bpy.types.Operator):
    """Open the Light Linking Editor: lights and the objects they light side by side, click to link or unlink"""
    bl_idname = "allset.light_linking_window"
    bl_label = "Light Linking Editor"

    mode: EnumProperty(items=(('LIGHT', "Light-Centric", ""), ('OBJECT', "Object-Centric", "")), name="Mode",
                       default='LIGHT')

    def execute(self, context):
        from . import window_places
        if context.window is None:
            return {'CANCELLED'}
        wm = context.window_manager
        opened = marked_window.find_window(context, KIND) is not None
        wm.allset_lle_mode = self.mode
        if not opened:                       # a new window starts with nothing highlighted
            wm.allset_lle_hl_light = wm.allset_lle_hl_object = ""
        if context.scene.render.engine not in {'BLENDER_EEVEE', 'CYCLES'}:
            results.result(self, "Light links show in EEVEE and Cycles (Renderer menu of the viewport)")
        if window_places.place(PLACE) is None:
            rect = first_place(context)
            if rect is not None:
                window_places.remember(PLACE, rect)
        if marked_window.open_window(context, KIND) is None:
            if not window_places.deferred():
                self.report({'ERROR'}, "Could not open the Light Linking Editor window")
            return {'CANCELLED'}
        marked_window.redraw(context, KIND)
        return {'FINISHED'}


class ALLSET_OT_lle_pick(bpy.types.Operator):
    """Highlight this row: its links show in the other list (Ctrl+click: add or remove, Shift+click: add)"""
    bl_idname = "allset.lle_pick"
    bl_label = "Highlight"
    bl_options = {'INTERNAL'}

    name: StringProperty(options={'SKIP_SAVE'})

    def invoke(self, context, event):
        wm = context.window_manager
        names = highlighted(wm)
        if event.ctrl:
            names = [n for n in names if n != self.name] if self.name in names else names + [self.name]
        elif event.shift:
            names = names if self.name in names else names + [self.name]
        else:
            names = [self.name]
        set_highlighted(wm, names)
        marked_window.redraw(context, KIND)
        return {'FINISHED'}

    def execute(self, context):
        set_highlighted(context.window_manager, [self.name])
        marked_window.redraw(context, KIND)
        return {'FINISHED'}


class ALLSET_OT_lle_toggle(bpy.types.Operator):
    """Link this row to the highlighted rows of the other list, or unlink it when it is highlighted"""
    bl_idname = "allset.lle_toggle"
    bl_label = "Link / Unlink"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}

    name: StringProperty(options={'SKIP_SAVE'})

    def execute(self, context):
        wm, scene = context.window_manager, context.scene
        ob = scene.objects.get(self.name)
        left = [o for o in (scene.objects.get(n) for n in highlighted(wm)) if o is not None]
        if ob is None or not left:
            results.result(self, "Highlight a row of the left list first")
            return {'CANCELLED'}
        on = not right_state(context, ob)
        candidates = objects(scene)
        for o in left:
            light, target = _pair(wm, o, ob)
            light_link_select.set_link(light, target, on, candidates=candidates)
        marked_window.redraw(context, KIND)
        for area in context.screen.areas if context.screen else ():
            if area.type == 'VIEW_3D':
                area.tag_redraw()
        return {'FINISHED'}


class ALLSET_OT_lle_select_highlighted(bpy.types.Operator):
    """Select the highlighted rows of this list in the scene"""
    bl_idname = "allset.lle_select_highlighted"
    bl_label = "Select Highlighted"
    bl_options = {'REGISTER', 'UNDO'}

    side: EnumProperty(items=(('LEFT', "Left", ""), ('RIGHT', "Right", "")), options={'SKIP_SAVE'})

    def execute(self, context):
        wm, scene = context.window_manager, context.scene
        if self.side == 'LEFT':
            names = highlighted(wm)
        else:
            names = [ob.name for ob in rows(scene, sides(wm)[1]) if right_state(context, ob)]
        obs = [o for o in (scene.objects.get(n) for n in names) if o is not None and o.visible_get()]
        if context.mode != 'OBJECT' or not obs:
            return {'CANCELLED'}
        for o in context.selected_objects:
            o.select_set(False)
        for o in obs:
            o.select_set(True)
        context.view_layer.objects.active = obs[-1]
        return {'FINISHED'}


class ALLSET_MT_lle_edit_left(bpy.types.Menu):
    bl_label = "Edit"

    def draw(self, context):
        self.layout.operator(ALLSET_OT_lle_select_highlighted.bl_idname).side = 'LEFT'


class ALLSET_MT_lle_edit_right(bpy.types.Menu):
    bl_label = "Edit"

    def draw(self, context):
        self.layout.operator(ALLSET_OT_lle_select_highlighted.bl_idname).side = 'RIGHT'


def _icon(ob):
    if ob.type == 'LIGHT':
        return {'POINT': 'LIGHT_POINT', 'SPOT': 'LIGHT_SPOT', 'SUN': 'LIGHT_SUN', 'AREA': 'LIGHT_AREA'}.get(
            ob.data.type, 'LIGHT')
    return 'OUTLINER_OB_' + ob.type if ob.type != 'SURFACE' else 'OUTLINER_OB_SURFACE'


def _column(layout, context, side):
    wm, scene = context.window_manager, context.scene
    kind = sides(wm)[0 if side == 'LEFT' else 1]
    col = layout.column(align=False)
    col.alignment = 'CENTER'
    title = col.row()
    title.alignment = 'CENTER'
    if kind == 'LIGHT':
        title.label(text="Light Sources")
    else:
        title.label(text="Illuminated Objects")
    bar = col.row(align=True)
    bar.alignment = 'LEFT'
    bar.emboss = 'PULLDOWN_MENU'
    bar.menu(ALLSET_MT_lle_edit_left.__name__ if side == 'LEFT' else ALLSET_MT_lle_edit_right.__name__)
    search = "allset_lle_search_left" if side == 'LEFT' else "allset_lle_search_right"
    col.prop(wm, search, text="", icon='VIEWZOOM', placeholder="Search...")
    text = getattr(wm, search).strip().lower()
    box = col.box().column(align=True)
    shown = 0
    hl = set(highlighted(wm))
    for ob in rows(scene, kind):
        if text and text not in ob.name.lower():
            continue
        shown += 1
        on = ob.name in hl if side == 'LEFT' else right_state(context, ob)
        idname = ALLSET_OT_lle_pick.bl_idname if side == 'LEFT' else ALLSET_OT_lle_toggle.bl_idname
        box.operator(idname, text=ob.name, icon=_icon(ob), depress=on, emboss=on).name = ob.name
    if not shown:
        box.label(text="")


def draw(layout, context):
    wm = context.window_manager
    layout.prop(wm, "allset_lle_mode", text="")
    split = layout.split(factor=0.5, align=False)
    _column(split, context, 'LEFT')
    _column(split, context, 'RIGHT')


class ALLSET_PT_light_linking_editor(bpy.types.Panel):
    bl_idname = "ALLSET_PT_light_linking_editor"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Tool"            # = drawn by the Properties Tool tab
    bl_label = "Light Linking Editor"
    bl_options = {'HIDE_HEADER'}
    bl_order = -300

    @classmethod
    def poll(cls, context):
        return marked_window.context_kind(context) == KIND

    def draw(self, context):
        draw(self.layout, context)


classes = (ALLSET_OT_light_linking_window, ALLSET_OT_lle_pick, ALLSET_OT_lle_toggle, ALLSET_OT_lle_select_highlighted,
           ALLSET_MT_lle_edit_left, ALLSET_MT_lle_edit_right, ALLSET_PT_light_linking_editor)


def _mode_update(self, context):
    marked_window.redraw(context, KIND)


def register():
    from . import window_places
    for cls in classes:
        bpy.utils.register_class(cls)
    wm = bpy.types.WindowManager
    wm.allset_lle_mode = EnumProperty(
        items=(('LIGHT', "Light centric light linking", "Lights on the left, the objects they light on the right"),
               ('OBJECT', "Object centric light linking",
                "Objects on the left, the lights that light them on the right")),
        name="Mode", default='LIGHT', options={'SKIP_SAVE'}, update=_mode_update)
    wm.allset_lle_hl_light = StringProperty(options={'SKIP_SAVE', 'HIDDEN'})
    wm.allset_lle_hl_object = StringProperty(options={'SKIP_SAVE', 'HIDDEN'})
    wm.allset_lle_search_left = StringProperty(name="Search", options={'SKIP_SAVE', 'TEXTEDIT_UPDATE'},
                                               update=_mode_update)
    wm.allset_lle_search_right = StringProperty(name="Search", options={'SKIP_SAVE', 'TEXTEDIT_UPDATE'},
                                                update=_mode_update)
    marked_window.KINDS[KIND] = MARK
    window_places.STRICT.add(PLACE)


def unregister():
    from . import window_places
    marked_window.KINDS.pop(KIND, None)
    window_places.STRICT.discard(PLACE)
    for name in _WM_PROPS:
        if hasattr(bpy.types.WindowManager, name):
            delattr(bpy.types.WindowManager, name)
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
