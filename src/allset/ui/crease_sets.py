# SPDX-License-Identifier: GPL-3.0-or-later
"""Maya's Crease Set Editor window (Issue #689): Windows > Modeling Editors > Crease Sets.

Maya: a table of crease sets (Color, Set, Crease, Members, Selected) with New / Add / Remove / Select / Delete, and
Edit > Bake Crease Values to Mesh / Create Crease Sets from Mesh. A crease set holds edges and vertices; its Crease
value is the crease of every member (changing it re-creases them all). A component is in one set at most: adding it
to a set takes it out of the one it was in. New = creaseSet<N> at 2.0 from the selected components; Remove / Delete
set the members' crease back to 0; Bake drops the sets and keeps the creases.

Blender: the crease itself is the mesh's ``crease_edge`` / ``crease_vert`` attribute (what the Subdivision Surface
modifier and exporters read). A set's members are two int attributes on each mesh (edge and point domain, 1 =
member), so an Edit Mode undo step takes the set's membership back together with the creases; the scene keeps the
set's name, value and colour (``Scene.allset_crease_sets``). A set is listed while one of its attributes exists.

The window = ``marked_window`` kind CREASE_SET_EDITOR; menus from ``editor_menu_data`` ("Crease Set Editor"),
actions from ``editor_menu_map``.
"""

import re

import bmesh
import bpy
from bpy.app.handlers import persistent
from bpy.props import CollectionProperty, FloatProperty, FloatVectorProperty, IntProperty

from . import marked_window

KIND = "CREASE_SET_EDITOR"
EDITOR = "Crease Set Editor"
PREFIX = "allset_crease_set_"      # + "<id>_e" (edge domain) / "<id>_v" (point domain): int, 1 = member
BASE_NAME = "creaseSet"
NEW_VALUE = 2.0
_LAYER = re.compile(PREFIX + r"(\d+)_([ev])$")
COLORS = ((0.90, 0.35, 0.25), (0.30, 0.65, 0.95), (0.95, 0.80, 0.25), (0.45, 0.85, 0.40),
          (0.80, 0.45, 0.90), (0.95, 0.55, 0.20), (0.35, 0.85, 0.80), (0.90, 0.40, 0.60))


def layer_name(sid, kind):
    return f"{PREFIX}{sid}_{'v' if kind == 'VERT' else 'e'}"


# --- mesh access ----------------------------------------------------------------------------------------------------

def meshes(scene):
    """The scene's meshes, each once (a mesh shared by two objects holds one set of members)."""
    seen, out = set(), []
    for ob in scene.objects:
        if ob.type == 'MESH' and ob.data not in seen:
            seen.add(ob.data)
            out.append(ob.data)
    return out


class _Bm:
    """``with _Bm(me) as bm``: the edit BMesh of a mesh in Edit Mode, else a BMesh written back on exit."""

    def __init__(self, me, write=True):
        self.me, self.write = me, write

    def __enter__(self):
        if self.me.is_editmode:
            self.bm = bmesh.from_edit_mesh(self.me)
        else:
            self.bm = bmesh.new()
            self.bm.from_mesh(self.me)
        return self.bm

    def __exit__(self, *exc):
        if self.me.is_editmode:
            if self.write:
                bmesh.update_edit_mesh(self.me, loop_triangles=False, destructive=False)
        else:
            if self.write:
                self.bm.to_mesh(self.me)
                self.me.update()
            self.bm.free()
        return False


def _seq(bm, kind):
    return bm.verts if kind == 'VERT' else bm.edges


def _layers(bm, kind):
    """{set id: int layer} of ``bm``'s ``kind`` domain."""
    out = {}
    for name, lay in _seq(bm, kind).layers.int.items():
        m = _LAYER.match(name)
        if m and (m.group(2) == 'v') == (kind == 'VERT'):
            out[int(m.group(1))] = lay
    return out


def _layer(bm, sid, kind, create=True):
    coll = _seq(bm, kind).layers.int
    name = layer_name(sid, kind)
    return coll.get(name) or (coll.new(name) if create else None)


def _crease(bm, kind):
    from ..operators import mesh_tools
    return mesh_tools.crease_layer(bm, kind)


def _blender(value):
    from ..operators import mesh_tools
    return mesh_tools.maya_to_blender_crease(value)


def _maya(value):
    from ..operators import mesh_tools
    return mesh_tools.blender_to_maya_crease(value)


def _mesh_ids(me):
    """Set ids with an attribute on ``me`` (read without opening a BMesh in Object Mode)."""
    if me.is_editmode:
        bm = bmesh.from_edit_mesh(me)
        return set(_layers(bm, 'EDGE')) | set(_layers(bm, 'VERT'))
    return {int(m.group(1)) for m in (_LAYER.match(a.name) for a in me.attributes) if m}


# --- sets -----------------------------------------------------------------------------------------------------------

_gen = [0]          # bumped on every depsgraph update and kit change: the counts below are cached per generation
_stats = {}


def touched():
    _gen[0] += 1


def live_ids(scene):
    return set().union(*(_mesh_ids(me) for me in meshes(scene))) if scene is not None else set()


def sets(scene):
    """The scene's crease sets in creation order (a set whose attributes were undone away is not listed)."""
    live = live_ids(scene)
    return [s for s in scene.allset_crease_sets if s.set_id in live]


def find(scene, sid):
    return next((s for s in sets(scene) if s.set_id == sid), None)


def current(context):
    scene = context.scene
    return find(scene, context.window_manager.allset_cs_current) if scene else None


def free_name(scene, base=BASE_NAME):
    used = {s.name for s in sets(scene)}
    n = 1
    while f"{base}{n}" in used:
        n += 1
    return f"{base}{n}"


def _prune(context):
    """Forget the sets no mesh has any more; only outside Edit Mode, where the undo step keeps the scene too (an Edit
    Mode undo step takes back mesh data only: its sets must stay listed for an undo to bring them back)."""
    if any(me.is_editmode for me in meshes(context.scene)):
        return
    live = live_ids(context.scene)
    coll = context.scene.allset_crease_sets
    for i in reversed(range(len(coll))):
        if coll[i].set_id not in live:
            coll.remove(i)


def add_set(scene, name=None, value=NEW_VALUE):
    coll = scene.allset_crease_sets
    sid = max((s.set_id for s in coll), default=0) + 1
    item = coll.add()
    item.set_id = sid
    item.name = name or free_name(scene)
    item.color = COLORS[(sid - 1) % len(COLORS)]
    item["value"] = value          # no members yet: nothing to re-crease
    return item


def stats(scene):
    """{set id: (members, selected members)} over the scene's meshes (selected = in Edit Mode)."""
    key = (_gen[0], scene.as_pointer())
    if _stats.get("key") == key:
        return _stats["value"]
    out = {}
    for me in meshes(scene):
        if me.is_editmode:
            bm = bmesh.from_edit_mesh(me)
            for kind in ('EDGE', 'VERT'):
                seq = _seq(bm, kind)
                for sid, lay in _layers(bm, kind).items():
                    n = s = 0
                    for el in seq:
                        if el[lay]:
                            n += 1
                            s += el.select
                    a, b = out.get(sid, (0, 0))
                    out[sid] = (a + n, b + s)
            continue
        for attr in me.attributes:
            m = _LAYER.match(attr.name)
            if not m:
                continue
            values = [0] * len(attr.data)
            attr.data.foreach_get("value", values)
            a, b = out.get(int(m.group(1)), (0, 0))
            out[int(m.group(1))] = (a + sum(1 for v in values if v), b)
    _stats["key"], _stats["value"] = key, out
    return out


def _edit_meshes(context):
    return [me for me in meshes(context.scene) if me.is_editmode]


def _selected(bm, context):
    """The selected components a crease applies to: vertices in vertex mode, else edges (face mode: their edges)."""
    from ..operators import mesh_tools
    kind = mesh_tools.crease_kind(tuple(context.tool_settings.mesh_select_mode))
    return kind, mesh_tools.crease_elements(bm, kind)


def _set_members(bm, kind, elements, sid, value):
    """Make ``elements`` members of set ``sid`` (out of any other set) creased at Maya ``value``."""
    indices = [el.index for el in elements]
    lay = _layer(bm, sid, kind)            # a new layer frees the element wrappers: look them up again below
    crease = _crease(bm, kind)
    others = [o for other, o in _layers(bm, kind).items() if other != sid]
    seq = _seq(bm, kind)
    seq.ensure_lookup_table()
    b = _blender(value)
    for el in (seq[i] for i in indices):
        for o in others:
            el[o] = 0
        el[lay] = 1
        el[crease] = b


def write_value(scene, item):
    """Crease every member of ``item`` at its value (Maya: the set's crease level drives its members)."""
    b = _blender(item.value)
    for me in meshes(scene):
        if item.set_id not in _mesh_ids(me):
            continue
        with _Bm(me) as bm:
            for kind in ('EDGE', 'VERT'):
                lay = _layer(bm, item.set_id, kind, create=False)
                if lay is None:
                    continue
                crease = _crease(bm, kind)
                for el in _seq(bm, kind):
                    if el[lay]:
                        el[crease] = b
    touched()


def _value_update(self, context):
    if not _quiet[0]:
        write_value(context.scene, self)


_quiet = [False]


def drop(scene, sid, keep_crease=False):
    """Remove set ``sid``'s attributes; its members' crease goes back to 0 unless ``keep_crease`` (Bake)."""
    for me in meshes(scene):
        if sid not in _mesh_ids(me):
            continue
        with _Bm(me) as bm:
            for kind in ('EDGE', 'VERT'):
                lay = _layer(bm, sid, kind, create=False)
                if lay is None:
                    continue
                if not keep_crease:
                    crease = _crease(bm, kind)
                    for el in _seq(bm, kind):
                        if el[lay]:
                            el[crease] = 0.0
                _seq(bm, kind).layers.int.remove(lay)
    touched()


def create_from_mesh(scene, mesh_list):
    """One set per crease value of the components no set holds (Maya: Create Crease Sets from Mesh)."""
    groups = {}            # rounded Maya value -> [(mesh, kind, index)]
    live = {s.set_id for s in sets(scene)}
    for me in mesh_list:
        with _Bm(me, write=False) as bm:
            for kind in ('EDGE', 'VERT'):
                crease = _seq(bm, kind).layers.float.get("crease_vert" if kind == 'VERT' else "crease_edge")
                if crease is None:
                    continue
                held = [lay for sid, lay in _layers(bm, kind).items() if sid in live]
                for el in _seq(bm, kind):
                    if el[crease] > 0.0 and not any(el[lay] for lay in held):
                        groups.setdefault(round(_maya(el[crease]), 3), []).append((me, kind, el.index))
    made = []
    for value in sorted(groups):
        item = add_set(scene, value=value)
        made.append(item)
        by_mesh = {}
        for me, kind, index in groups[value]:
            by_mesh.setdefault(me, []).append((kind, index))
        for me, rows in by_mesh.items():
            with _Bm(me) as bm:
                for kind in ('EDGE', 'VERT'):
                    indices = [i for k, i in rows if k == kind]
                    if indices:
                        lay = _layer(bm, item.set_id, kind)     # before the lookups: a new layer frees wrappers
                        seq = _seq(bm, kind)
                        seq.ensure_lookup_table()
                        for i in indices:
                            seq[i][lay] = 1
    touched()
    return made


def redraw(context):
    touched()
    marked_window.redraw(context, KIND)


# --- operators ------------------------------------------------------------------------------------------------------

class ALLSET_OT_crease_set_editor(bpy.types.Operator):
    """Open the Crease Set Editor: sets of creased edges and vertices sharing one crease value
    (Maya Windows > Modeling Editors > Crease Sets)"""
    bl_idname = "allset.crease_set_editor"
    bl_label = "Crease Set Editor"

    def execute(self, context):
        if context.window is None:
            return {'CANCELLED'}
        if marked_window.open_window(context, KIND) is None:
            from . import window_places
            if not window_places.deferred():
                self.report({'ERROR'}, "Could not open the Crease Set Editor window")
            return {'CANCELLED'}
        return {'FINISHED'}


class ALLSET_OT_crease_set_pick(bpy.types.Operator):
    """Make this the current crease set"""
    bl_idname = "allset.crease_set_pick"
    bl_label = "Pick Crease Set"
    bl_options = {'INTERNAL'}

    set_id: IntProperty(name="Set", default=0)

    def execute(self, context):
        context.window_manager.allset_cs_current = self.set_id
        redraw(context)
        return {'FINISHED'}


class ALLSET_OT_crease_set_new(bpy.types.Operator):
    """New: a crease set (creaseSet1, creaseSet2, ...) of the selected edges or vertices, creased at 2.0"""
    bl_idname = "allset.crease_set_new"
    bl_label = "New Crease Set"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        scene = context.scene
        _prune(context)
        picked = []
        for me in _edit_meshes(context):
            bm = bmesh.from_edit_mesh(me)
            kind, els = _selected(bm, context)
            if els:
                picked.append((me, kind, len(els)))
        item = add_set(scene)
        target = [me for me, _k, _n in picked] or _edit_meshes(context) or \
            ([context.active_object.data] if context.active_object and context.active_object.type == 'MESH' else [])
        if not target:
            scene.allset_crease_sets.remove(len(scene.allset_crease_sets) - 1)
            self.report({'WARNING'}, "Select a polygon mesh, or edges or vertices on it")
            return {'CANCELLED'}
        for me in target:
            with _Bm(me) as bm:
                _layer(bm, item.set_id, 'EDGE')       # the set exists on this mesh even with no members
                if me.is_editmode:
                    kind, els = _selected(bm, context)
                else:
                    kind, els = 'EDGE', []
                _set_members(bm, kind, els, item.set_id, item.value)
        context.window_manager.allset_cs_current = item.set_id
        redraw(context)
        return {'FINISHED'}


def _need_set(op, context):
    item = current(context)
    if item is None:
        op.report({'WARNING'}, "Pick a crease set in the Crease Set Editor first")
    return item


class ALLSET_OT_crease_set_add(bpy.types.Operator):
    """Add members: put the selected edges or vertices in the current crease set (out of any other set)"""
    bl_idname = "allset.crease_set_add"
    bl_label = "Add Members"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        item = _need_set(self, context)
        if item is None:
            return {'CANCELLED'}
        for me in _edit_meshes(context):
            with _Bm(me) as bm:
                kind, els = _selected(bm, context)
                if els:
                    _set_members(bm, kind, els, item.set_id, item.value)
        redraw(context)
        return {'FINISHED'}


class ALLSET_OT_crease_set_remove(bpy.types.Operator):
    """Remove members: take the selected edges or vertices out of the current crease set (crease back to 0)"""
    bl_idname = "allset.crease_set_remove"
    bl_label = "Remove Members"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        item = _need_set(self, context)
        if item is None:
            return {'CANCELLED'}
        for me in _edit_meshes(context):
            with _Bm(me) as bm:
                for kind in ('EDGE', 'VERT'):
                    lay = _layer(bm, item.set_id, kind, create=False)
                    if lay is None:
                        continue
                    crease = _crease(bm, kind)
                    for el in _seq(bm, kind):
                        if el.select and el[lay]:
                            el[lay] = 0
                            el[crease] = 0.0
        redraw(context)
        return {'FINISHED'}


class ALLSET_OT_crease_set_select(bpy.types.Operator):
    """Select members: select the current crease set's edges and vertices"""
    bl_idname = "allset.crease_set_select"
    bl_label = "Select Members"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        item = _need_set(self, context)
        if item is None:
            return {'CANCELLED'}
        sid = item.set_id
        holders = [ob for ob in context.scene.objects if ob.type == 'MESH' and sid in _mesh_ids(ob.data)]
        if not holders:
            return {'CANCELLED'}
        if context.mode != 'EDIT_MESH':
            if context.mode != 'OBJECT':
                bpy.ops.object.mode_set(mode='OBJECT')
            for ob in context.view_layer.objects:
                ob.select_set(ob in holders)
            context.view_layer.objects.active = holders[0]
            bpy.ops.object.mode_set(mode='EDIT')
        found = []                      # (mesh, [members]) read before the select mode changes
        for me in _edit_meshes(context):
            bm = bmesh.from_edit_mesh(me)
            els = []
            for kind in ('EDGE', 'VERT'):
                lay = _layer(bm, sid, kind, create=False)
                if lay is not None:
                    els += [el for el in _seq(bm, kind) if el[lay]]
            found.append((me, els))
        edges = any(isinstance(el, bmesh.types.BMEdge) for _me, els in found for el in els)
        verts = any(isinstance(el, bmesh.types.BMVert) for _me, els in found for el in els)
        if edges or verts:
            context.tool_settings.mesh_select_mode = (verts, edges, False)
        for me, els in found:
            with _Bm(me) as bm:
                for seq in (bm.faces, bm.edges, bm.verts):
                    for el in seq:
                        el.select = False
                for el in els:
                    el.select_set(True)
        redraw(context)
        return {'FINISHED'}


class ALLSET_OT_crease_set_delete(bpy.types.Operator):
    """Delete: delete the current crease set; its members' crease goes back to 0"""
    bl_idname = "allset.crease_set_delete"
    bl_label = "Delete Crease Set"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        item = _need_set(self, context)
        if item is None:
            return {'CANCELLED'}
        listed = sets(context.scene)
        i = listed.index(item)
        drop(context.scene, item.set_id)
        rest = [s for s in listed if s != item]
        context.window_manager.allset_cs_current = rest[min(i, len(rest) - 1)].set_id if rest else 0
        _prune(context)
        redraw(context)
        return {'FINISHED'}


class ALLSET_OT_crease_set_bake(bpy.types.Operator):
    """Bake Crease Values to Mesh: delete every crease set and keep the creases on the meshes"""
    bl_idname = "allset.crease_set_bake"
    bl_label = "Bake Crease Values to Mesh"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        for item in sets(context.scene):
            drop(context.scene, item.set_id, keep_crease=True)
        context.window_manager.allset_cs_current = 0
        _prune(context)
        redraw(context)
        return {'FINISHED'}


class ALLSET_OT_crease_set_from_mesh(bpy.types.Operator):
    """Create Crease Sets from Mesh: one crease set per crease value of the selected meshes' creased edges and
    vertices that are in no set"""
    bl_idname = "allset.crease_set_from_mesh"
    bl_label = "Create Crease Sets from Mesh"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        _prune(context)
        picked = {ob.data for ob in context.selected_objects if ob.type == 'MESH'} | set(_edit_meshes(context))
        mesh_list = [me for me in meshes(context.scene) if me in picked] or meshes(context.scene)
        made = create_from_mesh(context.scene, mesh_list)
        if made:
            context.window_manager.allset_cs_current = made[0].set_id
        redraw(context)
        return {'FINISHED'}


class ALLSET_OT_crease_set_from_selection(bpy.types.Operator):
    """Select Crease Sets From Selection: make the set of the selected edges or vertices the current one"""
    bl_idname = "allset.crease_set_from_selection"
    bl_label = "Select Crease Sets From Selection"

    def execute(self, context):
        for me in _edit_meshes(context):
            bm = bmesh.from_edit_mesh(me)
            for kind in ('EDGE', 'VERT'):
                for sid, lay in _layers(bm, kind).items():
                    if any(el.select and el[lay] for el in _seq(bm, kind)):
                        context.window_manager.allset_cs_current = sid
                        redraw(context)
                        return {'FINISHED'}
        return {'CANCELLED'}


class ALLSET_OT_crease_set_hardness(bpy.types.Operator):
    """Set Edge Hardness from Crease Values: creased edges become hard (sharp)"""
    bl_idname = "allset.crease_set_hardness"
    bl_label = "Set Edge Hardness from Crease Values"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        picked = {ob.data for ob in context.selected_objects if ob.type == 'MESH'} | set(_edit_meshes(context))
        for me in meshes(context.scene):
            if me not in picked:
                continue
            with _Bm(me) as bm:
                crease = bm.edges.layers.float.get("crease_edge")
                if crease is None:
                    continue
                for e in bm.edges:
                    if e[crease] > 0.0:
                        e.smooth = False
        redraw(context)
        return {'FINISHED'}


# --- the window's panel ---------------------------------------------------------------------------------------------

def draw_toolbar(layout, context):
    row = layout.row(align=True)
    row.operator("allset.crease_set_new", text="New", icon='ADD')
    row.operator("allset.crease_set_add", text="Add", icon='PLUS')
    row.operator("allset.crease_set_remove", text="Remove", icon='REMOVE')
    row.operator("allset.crease_set_select", text="Select", icon='RESTRICT_SELECT_OFF')
    row.operator("allset.crease_set_delete", text="Delete", icon='TRASH')


def _columns(layout):
    row = layout.row(align=True)
    color = row.row(align=True)
    color.ui_units_x = 2
    split = row.split(factor=0.42, align=True)
    name = split.row(align=True)
    rest = split.split(factor=0.36, align=True)
    value = rest.row(align=True)
    counts = rest.split(factor=0.5, align=True)
    return color, name, value, counts.row(align=True), counts.row(align=True)


def draw_table(layout, context):
    scene = context.scene
    col = layout.column(align=True)
    for cell, text in zip(_columns(col), ("Color", "Set", "Crease", "Members", "Selected")):
        cell.label(text=text)
    listed = sets(scene)
    if not listed:
        col.label(text="No crease set: select edges or vertices and press New", icon='INFO')
        return
    counts = stats(scene)
    cur = context.window_manager.allset_cs_current
    for item in listed:
        color, name, value, members, selected = _columns(col)
        color.prop(item, "color", text="")
        if item.set_id == cur:
            name.prop(item, "name", text="")
        else:
            op = name.operator("allset.crease_set_pick", text=item.name, emboss=False)
            op.set_id = item.set_id
        value.prop(item, "value", text="")
        n, s = counts.get(item.set_id, (0, 0))
        members.label(text=str(n))
        selected.label(text=str(s))


class ALLSET_PT_crease_set_editor(bpy.types.Panel):
    """Maya's Crease Set Editor (a marked Properties Tool tab in its own window)"""
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Tool"            # = drawn by the Properties Tool tab
    bl_label = "Crease Set Editor"
    bl_options = {'HIDE_HEADER'}
    bl_order = -300

    @classmethod
    def poll(cls, context):
        return marked_window.context_kind(context) == KIND

    def draw(self, context):
        layout = self.layout
        marked_window.draw_menu_bar(layout, context, EDITOR)
        draw_toolbar(layout, context)
        draw_table(layout, context)


class ALLSET_PG_crease_set(bpy.types.PropertyGroup):
    """One crease set: its name, crease level and colour"""
    set_id: IntProperty(name="Set Id", default=0)
    value: FloatProperty(name="Crease", description="Crease level of every member of this set",
                         default=NEW_VALUE, min=0.0, max=10.0, step=10, precision=2, update=_value_update)
    color: FloatVectorProperty(name="Color", subtype='COLOR', size=3, min=0.0, max=1.0, default=COLORS[0])


@persistent
def _on_depsgraph(_scene, _depsgraph):
    touched()


@persistent
def _on_undo(scene, *_args):
    """An Edit Mode undo step takes back the members' creases but not the scene's set values: read them back."""
    touched()
    if scene is None or not hasattr(scene, "allset_crease_sets"):
        return
    for item in sets(scene):
        level = None
        for me in meshes(scene):
            if item.set_id not in _mesh_ids(me):
                continue
            with _Bm(me, write=False) as bm:
                for kind in ('EDGE', 'VERT'):
                    lay = _layer(bm, item.set_id, kind, create=False)
                    crease = _seq(bm, kind).layers.float.get("crease_vert" if kind == 'VERT' else "crease_edge")
                    if lay is None or crease is None:
                        continue
                    el = next((el for el in _seq(bm, kind) if el[lay]), None)
                    if el is not None:
                        level = _maya(el[crease])
                        break
            if level is not None:
                break
        if level is not None and abs(level - item.value) > 1e-4:
            _quiet[0] = True
            try:
                item.value = level
            finally:
                _quiet[0] = False


classes = (ALLSET_PG_crease_set, ALLSET_OT_crease_set_editor, ALLSET_OT_crease_set_pick, ALLSET_OT_crease_set_new,
           ALLSET_OT_crease_set_add, ALLSET_OT_crease_set_remove, ALLSET_OT_crease_set_select,
           ALLSET_OT_crease_set_delete, ALLSET_OT_crease_set_bake, ALLSET_OT_crease_set_from_mesh,
           ALLSET_OT_crease_set_from_selection, ALLSET_OT_crease_set_hardness, ALLSET_PT_crease_set_editor)

_HANDLERS = ((bpy.app.handlers.depsgraph_update_post, _on_depsgraph), (bpy.app.handlers.undo_post, _on_undo),
             (bpy.app.handlers.redo_post, _on_undo))


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.allset_crease_sets = CollectionProperty(type=ALLSET_PG_crease_set)
    bpy.types.WindowManager.allset_cs_current = IntProperty(name="Current Crease Set",
                                                            description="The Crease Set Editor's current row")
    for hooks, fn in _HANDLERS:
        if fn not in hooks:
            hooks.append(fn)


def unregister():
    for hooks, fn in _HANDLERS:
        if fn in hooks:
            hooks.remove(fn)
    for owner, name in ((bpy.types.WindowManager, "allset_cs_current"), (bpy.types.Scene, "allset_crease_sets")):
        if hasattr(owner, name):
            delattr(owner, name)
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
    _stats.clear()
