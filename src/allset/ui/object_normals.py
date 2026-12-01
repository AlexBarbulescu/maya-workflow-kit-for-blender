# SPDX-License-Identifier: GPL-3.0-or-later
"""Face / vertex normals display kept on each mesh, like Maya's Display > Polygons > Face / Vertex Normals.

Maya keeps the normals display on the mesh itself: it stays on after the mesh is deselected, shows in every view, is
saved with the scene and follows undo. Display > Polygons > Limit to Selected (a check item Maya remembers between
sessions) picks what the toggles act on: off = every mesh in the scene, on = the selected meshes only.

The kit keeps the same switch on each object (``Object.allset_face_normals`` / ``allset_vertex_normals``) and draws
the normals itself, in Object and Edit Mode, with the 3D View's Normal Size and the theme's normal colours (Blender
draws its own overlay normals only on meshes in Edit Mode, per view; those check boxes stay Blender's). Uses the
evaluated mesh (modifiers on) and, in Edit Mode, the mesh being edited.

When the meshes a toggle acts on are mixed (some on, some off), all of them get the same new state: the opposite of
the active mesh (or the first one by name), so one toggle turns the display on or off everywhere.
"""

import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty

from .. import results

PROPS = {"FACE": "allset_face_normals", "VERTEX": "allset_vertex_normals"}
THEME = {"FACE": "normal", "VERTEX": "vertex_normal"}     # 3D Viewport theme colours
LIMIT_PREF = "poly_display_limit_selected"                # add-on preference: Display > Polygons > Limit to Selected

_handle = []
_cache = {}     # (object pointer, kind) -> (geometry stamp, matrix, length, batch)
_reported = []  # the first draw error, printed once
_stamp = [0]    # bumped on every geometry update: a cached batch with an older stamp is rebuilt
# (scene name, view layer name) -> names of the meshes with a normals display on. Found again only after something
# other than a move (a switch set, objects added / removed, undo, a file load), not on every redraw of a busy scene.
_on = {}


def colours(theme):
    """{normals kind: its colour} from the 3D Viewport theme (Blender calls the face normal colour ``normal``)."""
    return {kind: getattr(theme, name) for kind, name in THEME.items()}


def limited(context):
    """Display > Polygons > Limit to Selected (off when the preference can't be read)."""
    from .. import preferences
    prefs = preferences.get(context)
    return bool(getattr(prefs, LIMIT_PREF, False))


def targets(context, limit=None):
    """The meshes a Display > Polygons toggle acts on: every mesh in the view layer, or with Limit to Selected the
    selected meshes."""
    if limit is None:
        limit = limited(context)
    obs = context.selected_objects if limit else context.view_layer.objects
    return [ob for ob in obs if ob.type == 'MESH']


def _leader(context, obs):
    active = context.view_layer.objects.active
    return active if active in obs else min(obs, key=lambda ob: ob.name)


def toggle(context, kind, limit=None):
    """Turn ``kind`` normals on or off on the meshes the toggle acts on; returns (meshes, new state)."""
    obs = targets(context, limit)
    if not obs:
        return [], None
    prop = PROPS[kind]
    state = not getattr(_leader(context, obs), prop)
    for ob in obs:
        setattr(ob, prop, state)
    return obs, state


@bpy.app.handlers.persistent     # a load_post handler that isn't persistent is gone before the load ends
def _forget(*_args):
    _on.clear()


def _switched(_self, context):
    _on.clear()
    if context is not None and context.window_manager is not None:
        _redraw_views(context)


def meshes_on(view_layer, scene):
    """The meshes of ``view_layer`` with a normals display on (names kept between redraws, see ``_on``)."""
    key = (scene.name, view_layer.name)
    names = _on.get(key)
    if names is None:
        face, vert = PROPS["FACE"], PROPS["VERTEX"]
        names = _on[key] = tuple(ob.name for ob in view_layer.objects
                                 if ob.type == 'MESH' and (getattr(ob, face, False) or getattr(ob, vert, False)))
    objects = view_layer.objects
    out = []
    for name in names:
        ob = objects.get(name)
        if ob is None:              # renamed or gone: look again next time
            _on.pop(key, None)
            continue
        out.append(ob)
    return out


def shown(ob, kinds=PROPS):
    """The normals kinds turned on for object ``ob``."""
    return [kind for kind in kinds if getattr(ob, PROPS[kind], False)]


def _arr(seq, attr, n, width=3):
    out = np.empty(n * width, dtype=np.float32)
    seq.foreach_get(attr, out)
    return out.reshape(n, width)


def object_space(me, kind):
    """(points, unit directions) of one normals kind on mesh ``me``, in object space."""
    if kind == "FACE":
        n = len(me.polygons)
        return _arr(me.polygons, "center", n), _arr(me.polygons, "normal", n)
    n = len(me.vertices)
    return _arr(me.vertices, "co", n), _arr(me.vertices, "normal", n)


def segments(points, dirs, matrix, length):
    """World-space line pairs: each point, then the point + its normal (world direction) * ``length``."""
    m = np.array(matrix, dtype=np.float32)
    p = points @ m[:3, :3].T + m[:3, 3]
    d = dirs @ np.linalg.inv(m[:3, :3])          # normals transform by the inverse transpose
    norm = np.linalg.norm(d, axis=1, keepdims=True)
    d = d / np.where(norm > 0, norm, 1) * length
    out = np.empty((len(p) * 2, 3), dtype=np.float32)
    out[0::2] = p
    out[1::2] = p + d
    return out


def world_segments(ob, kind, depsgraph, length):
    """The normals lines of object ``ob`` in world space. In Edit Mode the evaluated object's own data is not filled
    in; ``to_mesh`` gives the mesh being edited."""
    ev = ob.evaluated_get(depsgraph)
    if ob.mode == 'EDIT':
        me = ev.to_mesh()
        try:
            pts, dirs = object_space(me, kind)
        finally:
            ev.to_mesh_clear()
    else:
        pts, dirs = object_space(ev.data, kind)
    return segments(pts, dirs, ob.matrix_world, length) if len(pts) else None


def _batch(ob, kind, depsgraph, length, shader):
    from gpu_extras.batch import batch_for_shader
    key = (ob.as_pointer(), kind)
    got = _cache.get(key)
    if got is not None and got[0] == _stamp[0] and got[1] == ob.matrix_world and got[2] == length:
        return got[3]
    lines = world_segments(ob, kind, depsgraph, length)
    batch = None if lines is None else batch_for_shader(shader, 'LINES', {"pos": lines})
    if len(_cache) > 256:
        _cache.clear()
    _cache[key] = (_stamp[0], ob.matrix_world.copy(), length, batch)
    return batch


def _draw():
    context = bpy.context
    try:
        space = context.space_data
        ov = space.overlay
        if not ov.show_overlays:
            return
        # no pass over every object and no list or tuple per object on each redraw: thousands of meshes must not
        # cost a draw time or set off the garbage collector
        obs = [(ob, shown(ob)) for ob in meshes_on(context.view_layer, context.scene)
               if ob.visible_get(viewport=space)]
        obs = [(ob, kinds) for ob, kinds in obs if kinds]
        if not obs:
            return
        import gpu
        colour = colours(context.preferences.themes[0].view_3d)
        depsgraph = context.evaluated_depsgraph_get()
        sh = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
        region = context.region
        gpu.state.depth_test_set('LESS_EQUAL')
        gpu.state.blend_set('ALPHA')
        try:
            sh.uniform_float("viewportSize", (region.width, region.height))
            sh.uniform_float("lineWidth", context.preferences.system.pixel_size)
            for kind in PROPS:
                sh.uniform_float("color", (*colour[kind][:3], 1.0))
                for ob, kinds in obs:
                    if kind in kinds:
                        batch = _batch(ob, kind, depsgraph, ov.normals_length, sh)
                        if batch is not None:
                            batch.draw(sh)
        finally:
            gpu.state.blend_set('NONE')
            gpu.state.depth_test_set('NONE')
    except (ReferenceError, AttributeError, KeyError, ValueError, RuntimeError, TypeError) as ex:
        if not _reported:       # once: a draw handler error must not spam the console every redraw
            _reported.append(ex)
            print(f"Maya Workflow Kit: mesh normals not drawn: {ex!r}")
        return


def _redraw_views(context):
    for window in context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == 'VIEW_3D':
                area.tag_redraw()


class ALLSET_OT_poly_normals_display(bpy.types.Operator):
    """Maya Display > Polygons > Face / Vertex Normals: show or hide the normals on every mesh (with Limit to
    Selected: on the selected meshes)"""
    bl_idname = "allset.poly_normals_display"
    bl_label = "Normals Display"
    bl_options = {'REGISTER', 'UNDO'}

    kind: EnumProperty(items=(("FACE", "Face Normals", "Normals at the face centres"),
                              ("VERTEX", "Vertex Normals", "Normals at the vertices")),
                       name="Normals", default="FACE", options={'SKIP_SAVE'})

    def execute(self, context):
        obs, state = toggle(context, self.kind)
        if not obs:
            self.report({'WARNING'}, "Select a polygon mesh first" if limited(context) else "No polygon meshes")
            return {'CANCELLED'}
        _redraw_views(context)
        label = "Face normals" if self.kind == "FACE" else "Vertex normals"
        results.result(self, f"{label} {'shown' if state else 'hidden'}")
        return {'FINISHED'}


classes = (ALLSET_OT_poly_normals_display,)


@bpy.app.handlers.persistent
def _on_depsgraph(_scene, depsgraph):
    moves_only = True
    for u in depsgraph.updates:
        if u.is_updated_geometry:
            _stamp[0] += 1
            _on.clear()
            return
        if moves_only and not (u.is_updated_transform and isinstance(u.id, bpy.types.Object)):
            moves_only = False
    if not moves_only:          # objects added, removed, linked ...: the meshes with normals on are found again
        _on.clear()


_RESETS = ("load_post", "undo_post", "redo_post")


def register():
    bpy.types.Object.allset_face_normals = BoolProperty(
        name="Display Normals (Face)", description="Draw this mesh's face normals in the 3D View", update=_switched)
    bpy.types.Object.allset_vertex_normals = BoolProperty(
        name="Display Normals (Vertex)", description="Draw this mesh's vertex normals in the 3D View", update=_switched)
    for cls in classes:
        bpy.utils.register_class(cls)
    if not _handle:
        _handle.append(bpy.types.SpaceView3D.draw_handler_add(_draw, (), 'WINDOW', 'POST_VIEW'))
        bpy.app.handlers.depsgraph_update_post.append(_on_depsgraph)
        for name in _RESETS:
            getattr(bpy.app.handlers, name).append(_forget)


def unregister():
    while _handle:
        bpy.types.SpaceView3D.draw_handler_remove(_handle.pop(), 'WINDOW')
    if _on_depsgraph in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(_on_depsgraph)
    for name in _RESETS:
        handlers = getattr(bpy.app.handlers, name)
        if _forget in handlers:
            handlers.remove(_forget)
    _cache.clear()
    _on.clear()
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
    for prop in PROPS.values():
        if hasattr(bpy.types.Object, prop):
            delattr(bpy.types.Object, prop)
