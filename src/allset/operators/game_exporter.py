# SPDX-License-Identifier: GPL-3.0-or-later
"""Maya File > Game Exporter (Issue #135): the Model / Animation export window with
Maya's Animation Clips list, written with the kit's Maya FBX preset (operators/file_io.py, with its rig post-process).

Maya 2026 (the Game Exporter window):

- settings live on a ``gameFbxExporter`` node; default values (createNode, ``FACTORY``): Export All, Model tab,
  one file, Bake Animation on, Skinning / Blend Shapes on, Smoothing Groups / Tangents and Binormals on, Triangulate /
  Move to Origin / Embed Media / Include Children / Input Connections off, Up Axis Y, Cameras / Lights on;
- a new clip starts with the playback range, an empty name, export on; a typed name
  that exists gets the next number (walk -> walk1, run09 -> run10);
- clips export as FBX takes (``FBXExportSplitAnimationIntoTakes`` name start end): **one file** = the file name
  (``.fbx`` added) with a take per exported clip; **a file per clip** = file name used as a prefix + clip name +
  ``.fbx``. Maya's files also carry the FBX plug-in's own ``Take 001`` and its
  per-clip loop never clears the take list, so a later clip file repeats the earlier clips' takes — the
  kit writes only the clip's own takes (engines would import those extra clips).

Presets (#735): the window's preset list, like Maya's. Each tab lists its own presets ("Model Default" /
"Anim Default" made the first time the window opens); a preset holds every setting of its tab (clips, Path and File
Name too) and is saved with the scene. New Preset starts from a template (the two defaults or a saved preset file),
Rename, Delete (deleting a tab's last preset makes a new default one), Save Preset writes the preset to a file and
Load Preset adds a preset from a file. Preset files are kept in the kit's own user folder
(``game_exporter_presets``), so any scene can start from them.

Blender (Issue #140): each clip is the scene's timeline take written by the kit's Maya FBX preset (the
rig rewrite included, so a clip file has Export Selection's joints), one write per clip with the scene's
range set to the clip; several clips of one file are merged into it as takes (``merge_takes``). Blender's NLA-strip
takes are not used: they evaluate one object at a time (``_ClipTimeline``).
"""

import json
import os
import re

import bpy
from bpy.props import BoolProperty, CollectionProperty, EnumProperty, FloatProperty, IntProperty, PointerProperty, \
    StringProperty

from .. import results
from .. import i18n

FACTORY = {"export_type": 'MODEL', "export_set": 'ALL', "model_file_mode": 'SINGLE', "file_split": 'SINGLE',
           "bake_animation": True, "skinning": True, "blendshapes": True, "smoothing_groups": True,
           "tangents": True, "triangulate": False, "move_to_origin": False, "embed_media": False,
           "include_children": False, "input_connections": False, "up_axis": 'Y', "include_cameras": True,
           "include_lights": True}
# What a user sees: the window applies its default presets the first time it opens
# — Model tab "Model Default", Animation Clips tab "Anim Default" (both
# presets applied to a fresh node). The kit keeps the per-tab values.
PRESET_MODEL = {"embed_media": True, "include_children": True, "input_connections": True}
PRESET_ANIM = {"file_split": 'PER_CLIP', "embed_media": True, "include_cameras": False, "include_children": False,
               "input_connections": False}
TAB_PROPS = ("embed_media", "include_children", "input_connections", "include_cameras")


class ALLSET_PG_game_clip(bpy.types.PropertyGroup):
    name: StringProperty(name="Clip Name")
    start: FloatProperty(name="Start", default=1.0)
    end: FloatProperty(name="End", default=24.0)
    export: BoolProperty(name="Export", default=True)


# One preset of the preset list (Maya: one exporter node per preset); ``data`` = its settings as JSON while
# another preset is the one in the window.
class ALLSET_PG_game_preset(bpy.types.PropertyGroup):
    name: StringProperty(name="Preset")
    kind: EnumProperty(items=[('MODEL', "Model", ""), ('ANIMATION', "Animation Clips", "")], default='MODEL')
    selected: BoolProperty(default=False)
    data: StringProperty(default="")


def _type_changed(self, context):
    if self.presets and self.live_kind != self.export_type:
        activate(self, active_preset(self, self.export_type))


class ALLSET_PG_game_exporter(bpy.types.PropertyGroup):
    export_type: EnumProperty(name="Export", items=[('MODEL', "Model", "Export the models (no animation)"),
                                                  ('ANIMATION', "Animation Clips", "Export the animation clips")],
                              default='MODEL', update=_type_changed)
    presets: CollectionProperty(type=ALLSET_PG_game_preset)
    live_kind: StringProperty(default="")       # the tab whose selected preset the fields below hold
    export_set: EnumProperty(name="Export", items=[('ALL', "Export All", ""), ('SELECTION', "Export Selection", "")],
                             default='ALL')
    model_file_mode: EnumProperty(name="File Type", items=[('SINGLE', "Single File", ""),
                                                          ('PER_ROOT', "Multiple Files", "A file per root object")],
                                  default='SINGLE')
    file_split: EnumProperty(name="File Type", items=[('SINGLE', "Multiple Clips to Single File", ""),
                                                     ('PER_CLIP', "Clips to Multiple Files", "")], default='PER_CLIP')
    clips: CollectionProperty(type=ALLSET_PG_game_clip)
    clip_index: IntProperty(default=0)
    bake_animation: BoolProperty(name="Bake Animation", default=True)
    skinning: BoolProperty(name="Skinning", default=True)
    blendshapes: BoolProperty(name="Blend Shapes", default=True)
    smoothing_groups: BoolProperty(name="Smoothing Groups", default=True)
    tangents: BoolProperty(name="Tangents and Binormals", default=True)
    triangulate: BoolProperty(name="Triangulate", default=False)
    move_to_origin: BoolProperty(name="Move to Origin", default=False)
    embed_media: BoolProperty(name="Embed Media", default=True)
    include_children: BoolProperty(name="Include Children", default=True)
    input_connections: BoolProperty(name="Input Connections", default=True)
    up_axis: EnumProperty(name="Up Axis", items=[('Y', "Y", ""), ('Z', "Z", "")], default='Y')
    include_cameras: BoolProperty(name="Cameras", default=True)
    include_lights: BoolProperty(name="Lights", default=True)
    # the Animation Clips tab's own values (Maya "Anim Default" preset)
    anim_embed_media: BoolProperty(name="Embed Media", default=True)
    anim_include_children: BoolProperty(name="Include Children", default=False)
    anim_input_connections: BoolProperty(name="Input Connections", default=False)
    anim_include_cameras: BoolProperty(name="Cameras", default=False)
    export_path: StringProperty(name="Path", subtype='DIR_PATH')
    export_filename: StringProperty(name="File Name")


def settings(context):
    return context.scene.allset_game_exporter


def tab_prop(s, name):
    """The property holding ``name`` for the tab in use (the Animation Clips tab keeps its own values)."""
    return "anim_" + name if s.export_type == 'ANIMATION' and name in TAB_PROPS else name


def value(s, name):
    return getattr(s, tab_prop(s, name))


# --- presets -----------------------------------------------------------------------------------------------------

DEFAULT_NAMES = {'MODEL': i18n.mark("Model Default"), 'ANIMATION': i18n.mark("Anim Default")}   # Maya's names
NEW_PREFIX = "New "
PRESET_FOLDER = "game_exporter_presets"
PRESET_SUFFIX = ".json"
FILE_KIND = "Maya Workflow Kit Game Exporter preset"
_NOT_SETTINGS = {"rna_type", "name", "export_type", "presets", "live_kind", "clip_index"}
CLIP_FIELDS = ("name", "start", "end", "export")


def _fields(s):
    return [p for p in s.bl_rna.properties if p.identifier not in _NOT_SETTINGS]


def snapshot(s):
    """Every setting of the window's fields (clips, Path and File Name too) as plain data."""
    out = {}
    for p in _fields(s):
        if p.identifier == "clips":
            out["clips"] = [{f: getattr(c, f) for f in CLIP_FIELDS} for c in s.clips]
        else:
            out[p.identifier] = getattr(s, p.identifier)
    return out


def default_values():
    """A fresh preset's settings (the property defaults: the Model / Anim Default values of each tab)."""
    out = {}
    for p in ALLSET_PG_game_exporter.bl_rna.properties:
        if p.identifier in _NOT_SETTINGS:
            continue
        out[p.identifier] = [] if p.identifier == "clips" else p.default
    return out


def apply(s, values):
    """Put a preset's settings into the fields; a missing or unreadable value gets its default."""
    values = values if isinstance(values, dict) else {}
    for p in _fields(s):
        key = p.identifier
        if key == "clips":
            s.clips.clear()
            for c in values.get("clips") or ():
                if not isinstance(c, dict):
                    continue
                clip = s.clips.add()
                for f in CLIP_FIELDS:
                    if f in c:
                        try:
                            setattr(clip, f, c[f])
                        except (TypeError, ValueError):
                            pass
            s.clip_index = 0
            continue
        try:
            setattr(s, key, values[key] if key in values else p.default)
        except (TypeError, ValueError):
            setattr(s, key, p.default)


def presets_of(s, kind):
    return [p for p in s.presets if p.kind == kind]


def active_preset(s, kind):
    """The preset the tab shows (Maya: the one picked last on that tab), else the tab's first."""
    items = presets_of(s, kind)
    return next((p for p in items if p.selected), items[0] if items else None)


def preset_values(s, preset):
    """A preset's settings: the fields' when it is the one shown, else what it keeps."""
    if preset.kind == s.live_kind and preset == active_preset(s, preset.kind):
        return snapshot(s)
    return preset_values_stored(preset)


def preset_values_stored(preset):
    try:
        values = json.loads(preset.data) if preset.data else None
    except ValueError:
        values = None
    return values if isinstance(values, dict) else default_values()


def _add_preset(s, kind, name, values):
    p = s.presets.add()
    p.kind = kind
    p.name = unique_name(name, {q.name for q in presets_of(s, kind) if q != p})
    p.data = json.dumps(values)
    return p


def ensure_presets(s):
    """Each tab has a preset (Maya makes "Model Default" / "Anim Default" when the window opens). The first time,
    both start from the fields as they are, so the settings a scene already has are kept."""
    if not s.presets:
        s.live_kind = s.export_type
    for kind, name in DEFAULT_NAMES.items():
        if not presets_of(s, kind):
            _add_preset(s, kind, name, snapshot(s)).selected = True
    for kind in DEFAULT_NAMES:
        cur = active_preset(s, kind)
        for p in presets_of(s, kind):
            p.selected = p == cur
    if s.live_kind not in DEFAULT_NAMES:
        s.live_kind = s.export_type
    if s.live_kind != s.export_type:
        activate(s, active_preset(s, s.export_type))


def activate(s, preset):
    """Show ``preset``: the fields' settings go back to the preset shown so far, the preset's come in, and its tab
    is picked."""
    if preset is None:
        return
    values = preset_values(s, preset)
    shown = active_preset(s, s.live_kind) if s.live_kind in DEFAULT_NAMES else None
    if shown is not None and shown != preset:
        shown.data = json.dumps(snapshot(s))
    for p in presets_of(s, preset.kind):
        p.selected = p == preset
    s.live_kind = preset.kind
    apply(s, values)
    if s.export_type != preset.kind:
        s.export_type = preset.kind


def preset_folder(create=False):
    """``game_exporter_presets`` in the extension's user folder (legacy add-on build: inside the add-on's folder)."""
    try:
        return bpy.utils.extension_path_user(__package__.rsplit(".", 1)[0], path=PRESET_FOLDER, create=create)
    except (ValueError, AttributeError):
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "user_data",
                            PRESET_FOLDER)
        if create:
            os.makedirs(path, exist_ok=True)
        return path


def preset_files():
    """[(name, path)] of the saved preset files, by name."""
    folder = preset_folder()
    if not os.path.isdir(folder):
        return []
    return sorted((os.path.splitext(f)[0], os.path.join(folder, f)) for f in os.listdir(folder)
                  if f.lower().endswith(PRESET_SUFFIX))


def write_preset_file(path, s, preset):
    data = {"kind": FILE_KIND, "version": 1, "export_type": preset.kind, "settings": preset_values(s, preset)}
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1)


def read_preset_file(path):
    """(kind, settings) of a preset file; ValueError when it is not one."""
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError) as ex:
        raise ValueError(f"Could not read the preset file: {os.path.basename(path)}") from ex
    if not isinstance(data, dict) or data.get("kind") != FILE_KIND or data.get("export_type") not in DEFAULT_NAMES:
        raise ValueError(f"Not a Game Exporter preset file: {os.path.basename(path)}")
    return data["export_type"], data.get("settings") if isinstance(data.get("settings"), dict) else {}


def new_preset(s, name, kind, values):
    """Add a preset to its tab's list and show it."""
    ensure_presets(s)
    p = _add_preset(s, kind, name or DEFAULT_NAMES[kind], values)
    activate(s, p)
    return p


def rename_preset(s, preset, name):
    if name:
        preset.name = unique_name(name, {q.name for q in presets_of(s, preset.kind) if q != preset})


def delete_preset(s, preset):
    """Delete a preset; the tab shows its next one, or a new default one when it was the tab's last."""
    kind, shown = preset.kind, preset == active_preset(s, preset.kind)
    for i, p in enumerate(s.presets):
        if p == preset:
            s.presets.remove(i)
            break
    if not presets_of(s, kind):
        _add_preset(s, kind, DEFAULT_NAMES[kind], default_values())
    if shown:
        nxt = presets_of(s, kind)[0]
        for p in presets_of(s, kind):
            p.selected = p == nxt
        if s.live_kind == kind:
            apply(s, preset_values_stored(nxt))



# --- clips -------------------------------------------------------------------------------------------------------

def playback_range(scene):
    """Maya's playback range = the kit's preview range when it is on, else the scene range."""
    if scene.use_preview_range:
        return float(scene.frame_preview_start), float(scene.frame_preview_end)
    return float(scene.frame_start), float(scene.frame_end)


def add_clip(scene):
    s = scene.allset_game_exporter
    clip = s.clips.add()
    clip.name = ""
    clip.start, clip.end = playback_range(scene)
    clip.export = True
    s.clip_index = len(s.clips) - 1
    return clip


def unique_name(name, taken):
    """Maya Game Exporter clip names: count up a trailing number (keeping its zeros), else append 1."""
    while name in taken:
        m = re.search(r"\d+$", name)
        if m:
            digits = m.group(0)
            number = int(digits) + 1
            width = len(digits) if len(str(number)) <= len(digits) else len(str(number))
            name = name[:m.start()] + str(number).zfill(width)
        else:
            name = name + "1"
    return name


def clip_files(s, folder):
    """[(path, [clips])] Maya writes for the exported clips."""
    clips = [c for c in s.clips if c.export]
    stem = s.export_filename
    if s.file_split == 'SINGLE':
        name = stem if os.path.splitext(stem)[1] else stem + ".fbx"
        return [(os.path.join(folder, name), clips)] if clips and stem else []
    base = stem[:-4] if stem.lower().endswith(".fbx") else stem
    out = []
    for c in clips:
        name = base + c.name
        out.append((os.path.join(folder, name if os.path.splitext(name)[1] else name + ".fbx"), [c]))
    return out


def model_files(s, folder, roots):
    stem = s.export_filename
    if s.model_file_mode == 'SINGLE':
        return [(os.path.join(folder, stem if os.path.splitext(stem)[1] else stem + ".fbx"), roots)] if stem else []
    base = stem[:-4] if stem.lower().endswith(".fbx") else stem
    return [(os.path.join(folder, base + r.name + ".fbx"), [r]) for r in roots]


# --- FBX ---------------------------------------------------------------------------------------------------------

def fbx_args(context, s, selection):
    from . import file_io, units
    _op, args = file_io.export_args('FBX', units.maya_unit(context.scene), selection)
    types = {'MESH', 'EMPTY', 'OTHER'}
    if s.skinning:
        types.add('ARMATURE')
    if value(s, "include_cameras"):
        types.add('CAMERA')
    if s.include_lights:
        types.add('LIGHT')
    args.update(object_types=types, mesh_smooth_type='FACE' if s.smoothing_groups else 'OFF',
                use_tspace=s.tangents, use_triangles=s.triangulate,
                axis_up=s.up_axis, axis_forward='-Z' if s.up_axis == 'Y' else 'Y')
    if value(s, "embed_media"):
        args.update(embed_textures=True, path_mode='COPY')
    return args


KTIME = 46186158000            # FBX ticks per second
ANIM_IDS = (b"AnimationStack", b"AnimationLayer", b"AnimationCurveNode", b"AnimationCurve")


class _ClipTimeline:
    """The scene's timeline = one clip while Blender's writer bakes it (its scene take, not NLA strips).

    Issue #140: the writer's NLA-strip takes evaluate one object's strip at a time (export_fbx_bin.py
    ``bake_anim_use_nla_strips``: every other strip muted, every active action removed), so a joint chain driven
    by another object (an IK handle's keys, a constraint target) was written without that object's animation.
    The timeline take evaluates the whole scene, like Maya's exporter, and leaves the
    kit's animation-layer NLA tracks out of the take list (they evaluate into the result instead). The scene gets
    a unique name while it writes: Blender derives a take's element ids from the scene name, so the takes of
    several clips can be merged into one file (``merge_takes``)."""

    def __init__(self, scene, clip, index):
        self.scene, self.clip, self.index = scene, clip, index

    def __enter__(self):
        sc = self.scene
        self.saved = (sc.name, sc.frame_start, sc.frame_end, sc.frame_current)
        start, end = int(round(self.clip.start)), int(round(self.clip.end))
        if end < start:
            raise ValueError(f"Clip {self.clip.name}: the end is before the start")
        name, n = f"{sc.name}.clip{self.index}", 0
        while name in bpy.data.scenes:
            n += 1
            name = f"{self.saved[0]}.clip{self.index}.{n}"
        sc.name = name
        _set_range(sc, start, end)
        return self

    def __exit__(self, *exc):
        sc = self.scene
        name, start, end, current = self.saved
        sc.name = name
        _set_range(sc, start, end)
        sc.frame_set(current)


def _set_range(sc, start, end):
    # Blender clamps frame_start to frame_end and back: widen first, then narrow
    sc.frame_end = max(end, sc.frame_end)
    sc.frame_start = start
    sc.frame_end = end


def _rename(elem, name):
    """An FBX object name is ``<name>\x00\x01<class>``."""
    old = elem.props[1]
    tail = old[old.index(b"\x00\x01"):] if b"\x00\x01" in old else b""
    elem.props[1] = name.encode("utf-8") + tail


def _text(v):
    return v.decode("utf-8", "replace") if isinstance(v, bytes) else v


def _same_kind(old, new):
    return new.encode("utf-8") if isinstance(old, bytes) else new


def merge_takes(path, parts, clips):
    """One file with a take per clip: ``path`` holds clip 0's take, ``parts[i]`` clip i+1's (the same objects
    written again, so the same object ids). Takes are renamed after their clips. Returns the take names."""
    from . import fbx_rig
    tree, version = fbx_rig.load(path)
    objects, conns = tree.first(b"Objects"), tree.first(b"Connections")
    takes = tree.first(b"Takes")
    have = {e.props[0] for e in objects.elems if e.props}
    added = {}
    for part in parts:
        other, _v = fbx_rig.load(part)
        anim = [e for e in other.first(b"Objects").elems if e.id in ANIM_IDS]
        ids = {e.props[0] for e in anim}
        if ids & have:
            raise RuntimeError("Game Exporter: two clips wrote the same take ids")
        objects.elems.extend(anim)
        have |= ids
        for e in anim:
            added[e.id] = added.get(e.id, 0) + 1
        conns.elems.extend(c for c in other.first(b"Connections").elems if c.props[1] in ids)
        o_takes = other.first(b"Takes")
        if takes is not None and o_takes is not None:
            takes.elems.extend(t for t in o_takes.elems if t.id == b"Take")
    defs = tree.first(b"Definitions")
    if defs is not None and added:
        for ot in defs.find(b"ObjectType"):
            n, cnt = added.get(ot.props[0]), ot.first(b"Count")
            if n and cnt is not None:
                cnt.props[0] += n
        total = defs.first(b"Count")
        if total is not None:
            total.props[0] += sum(added.values())
    stacks = objects.find(b"AnimationStack")
    children = {}
    for c in conns.elems:
        if c.props[0] == b"OO":
            children.setdefault(c.props[2], []).append(c.props[1])
    layers = {e.props[0]: e for e in objects.find(b"AnimationLayer")}
    names = []
    for st, clip in zip(stacks, clips):
        old = fbx_rig.name_of(st)
        _rename(st, clip.name)
        for lid in children.get(st.props[0], ()):
            if lid in layers:
                _rename(layers[lid], clip.name)
        for t in (takes.find(b"Take") if takes is not None else ()):
            if _text(t.props[0]) == old:
                t.props[0] = _same_kind(t.props[0], clip.name)
                for sub in t.elems:
                    if sub.id == b"FileName":
                        sub.props[0] = _same_kind(sub.props[0], clip.name + ".tak")
        names.append(clip.name)
    if takes is not None and names:
        cur = takes.first(b"Current")
        if cur is not None:
            cur.props[0] = _same_kind(cur.props[0], names[0])
    fbx_rig.save(path, tree, version)
    return names


class _Scope:
    """What a kit export leaves out (file_io ``_FileDialog``): Export All = no startup
    cameras, never control shapes; Export Selection with Include Children = the selection with its hierarchy."""

    def __init__(self, context, selection, children):
        self.context, self.selection, self.children = context, selection, children
        self.stack = []

    def __enter__(self):
        from . import dag, startup_cameras
        from .control_shapes import excluded as shapes_excluded
        sc, vl = self.context.scene, self.context.view_layer
        cms = [shapes_excluded(sc, vl)]
        if not self.selection:
            cms.append(startup_cameras.excluded(sc, vl))
        elif self.children:
            cms.append(dag.selected_hierarchy(self.context))
        for cm in cms:
            cm.__enter__()
            self.stack.append(cm)
        return self

    def __exit__(self, *exc):
        while self.stack:
            self.stack.pop().__exit__(*exc)


def export(context, s):
    """Write the files; returns [(path, take names)]."""
    from . import file_io, units
    folder = bpy.path.abspath(s.export_path) or ""
    if not folder:
        raise ValueError("The file path is empty")            # Maya's error text
    if not os.path.isdir(folder):
        raise ValueError(f"The directory doesn't exist: {folder}")
    selection = s.export_set == 'SELECTION'
    view_layer = context.view_layer
    obs = list(context.selected_objects) if selection else [o for o in context.scene.objects
                                                            if o.name in view_layer.objects]
    if selection and not obs:
        raise ValueError("Nothing selected to export.")
    k = units.maya_unit(context.scene)
    out = []
    if s.export_type == 'ANIMATION':
        files = clip_files(s, folder)
        if not files:
            raise ValueError("Choose a file name to export" if not s.export_filename
                             else "The file name is empty or no clip is checked for export")
        names = [c.name for c in s.clips if c.export]
        if any(not n for n in names):
            raise ValueError("Cannot export a clip without a name.")         # Maya's wording
        if len(set(names)) != len(names):
            raise ValueError("Every exported clip needs a unique name")
        for path, clips in files:
            args = dict(fbx_args(context, s, selection), bake_anim=True, bake_anim_use_nla_strips=False,
                        bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True)
            parts = []
            try:
                with _Scope(context, selection, value(s, "include_children")):
                    for i, clip in enumerate(clips):
                        part = path if i == 0 else os.path.splitext(path)[0] + f".clip{i}.tmp.fbx"
                        if i:
                            parts.append(part)
                        with _ClipTimeline(context.scene, clip, i):
                            file_io.write(context, 'FBX', part, "export_scene.fbx", args, True, k)
                out.append((path, merge_takes(path, parts, clips)))
            finally:
                for part in parts:                 # written beside the user's file, deleted at once
                    if os.path.exists(part):
                        os.remove(part)
        return out
    # Issue #723: Export All leaves the startup cameras and control shapes out (Maya: every top transform but
    # persp / top / front / side), like the Animation Clips tab
    with _Scope(context, selection, False):
        return _export_models(context, s, folder, selection, k)


def _export_models(context, s, folder, selection, k):
    from . import file_io
    view_layer = context.view_layer
    obs = list(context.selected_objects) if selection else [o for o in context.scene.objects
                                                            if o.name in view_layer.objects]
    roots = [o for o in obs if o.parent is None or o.parent not in obs]
    args = dict(fbx_args(context, s, True), bake_anim=False)
    if s.model_file_mode != 'SINGLE':
        # a file per top object; none for one whose hierarchy has nothing the boxes export (a lone camera with
        # Cameras off, a light with Lights off)
        types = args["object_types"]
        roots = [r for r in roots if any(o.type in types for o in [r, *r.children_recursive] if o in obs)]
        if not roots:
            raise ValueError("No object to export")
    files = model_files(s, folder, roots)
    if not files:
        raise ValueError("Choose a file name to export")            # Maya's wording
    out = []
    for path, part in files:
        keep = list(context.selected_objects)
        try:
            for o in context.selected_objects:
                o.select_set(False)
            for r in part:
                for o in [r, *r.children_recursive]:
                    if o in obs and o.name in view_layer.objects:
                        o.select_set(True)
            file_io.write(context, 'FBX', path, "export_scene.fbx", args, True, k)
        finally:
            for o in context.selected_objects:
                o.select_set(False)
            for o in keep:
                o.select_set(True)
        out.append((path, []))
    return out


# --- window ------------------------------------------------------------------------------------------------------

class ALLSET_UL_game_clips(bpy.types.UIList):
    def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index=0):
        row = layout.row(align=True)
        row.prop(item, "export", text="")
        row.prop(item, "name", text="", emboss=True, placeholder="Clip Name")
        row.prop(item, "start", text="")
        row.prop(item, "end", text="")


class ALLSET_OT_game_clip(bpy.types.Operator):
    """Add a clip with the playback range, or delete the picked clip"""
    bl_idname = "allset.game_clip"
    bl_label = "Animation Clip"
    bl_options = {'INTERNAL', 'UNDO'}

    action: EnumProperty(items=[('ADD', "Add", ""), ('REMOVE', "Delete", "")], options={'SKIP_SAVE'})

    def execute(self, context):
        s = settings(context)
        if self.action == 'ADD':
            add_clip(context.scene)
        elif 0 <= s.clip_index < len(s.clips):
            s.clips.remove(s.clip_index)
            s.clip_index = max(0, min(s.clip_index, len(s.clips) - 1))
        return {'FINISHED'}


class ALLSET_MT_game_presets(bpy.types.Menu):
    """Export presets in the scene"""
    bl_idname = "ALLSET_MT_game_presets"
    bl_label = "Presets"

    def draw(self, context):
        s = settings(context)
        layout = self.layout
        if not presets_of(s, s.export_type):
            layout.operator("allset.game_preset_pick", text=DEFAULT_NAMES[s.export_type]).index = -1
        for i, p in enumerate(s.presets):
            if p.kind == s.export_type:
                layout.operator("allset.game_preset_pick", text=p.name, translate=False,
                                icon='CHECKMARK' if p.selected else 'BLANK1').index = i


class ALLSET_OT_game_preset_pick(bpy.types.Operator):
    """Show this preset's settings"""
    bl_idname = "allset.game_preset_pick"
    bl_label = "Pick Preset"
    bl_options = {'INTERNAL', 'UNDO'}

    index: IntProperty(default=-1, options={'SKIP_SAVE'})

    def execute(self, context):
        s = settings(context)
        ensure_presets(s)
        if 0 <= self.index < len(s.presets):
            activate(s, s.presets[self.index])
        return {'FINISHED'}


_TEMPLATES = []          # the New Preset dialog's template items (kept: Blender reads the strings later)


def _template_items(self, context):
    items = [(kind, name, "") for kind, name in DEFAULT_NAMES.items()]
    items += [("FILE:" + name, name, path) for name, path in preset_files()]
    _TEMPLATES[:] = items
    return _TEMPLATES


def _template_name(template):
    return template[5:] if template.startswith("FILE:") else DEFAULT_NAMES.get(template, "")


def _template_changed(self, context):
    self.preset_name = NEW_PREFIX + _template_name(self.template)      # Maya: "New " + the template's name


class ALLSET_OT_game_preset_new(bpy.types.Operator):
    """Add new export preset"""
    bl_idname = "allset.game_preset_new"
    bl_label = "Create Preset"
    bl_options = {'INTERNAL', 'UNDO'}

    preset_name: StringProperty(name="Enter Name", options={'SKIP_SAVE'})
    template: EnumProperty(name="Template", items=_template_items, update=_template_changed,
                           options={'SKIP_SAVE'})

    def invoke(self, context, event):
        self.preset_name = NEW_PREFIX + _template_name(self.template)
        return context.window_manager.invoke_props_dialog(self, title=i18n.mark("Create Preset"),
                                                     confirm_text="OK")

    def draw(self, context):
        col = self.layout.column()
        col.prop(self, "preset_name", placeholder=i18n.mark("Enter a preset name"))
        col.prop(self, "template")

    def execute(self, context):
        s = settings(context)
        if self.template in DEFAULT_NAMES:
            kind, values = self.template, default_values()
        else:
            path = dict(preset_files()).get(_template_name(self.template))
            try:
                if not path:
                    raise ValueError("No such preset file")
                kind, values = read_preset_file(path)
            except ValueError as ex:
                self.report({'ERROR'}, str(ex))
                return {'CANCELLED'}
        new_preset(s, self.preset_name.strip() or _template_name(self.template), kind, values)
        if not s.export_path:
            from . import project
            s.export_path = project.ensure_root(context)
        return {'FINISHED'}


class ALLSET_OT_game_preset_rename(bpy.types.Operator):
    """Rename the export preset"""
    bl_idname = "allset.game_preset_rename"
    bl_label = "Rename Preset"
    bl_options = {'INTERNAL', 'UNDO'}

    preset_name: StringProperty(name="Enter New Name", options={'SKIP_SAVE'})

    def invoke(self, context, event):
        s = settings(context)
        ensure_presets(s)
        self.preset_name = active_preset(s, s.export_type).name
        return context.window_manager.invoke_props_dialog(self, title=i18n.mark("Rename Preset"),
                                                     confirm_text="OK")

    def draw(self, context):
        self.layout.activate_init = True    # Maya: the name is selected, typing replaces it
        self.layout.prop(self, "preset_name")

    def execute(self, context):
        s = settings(context)
        ensure_presets(s)
        rename_preset(s, active_preset(s, s.export_type), self.preset_name.strip())
        return {'FINISHED'}


class ALLSET_OT_game_preset_delete(bpy.types.Operator):
    """Delete export preset"""
    bl_idname = "allset.game_preset_delete"
    bl_label = "Delete Current Preset"
    bl_options = {'INTERNAL', 'UNDO'}

    def invoke(self, context, event):
        s = settings(context)
        ensure_presets(s)
        kind = s.export_type
        name = active_preset(s, kind).name
        if len(presets_of(s, kind)) > 1:
            msg = i18n.compose("Do you really want to delete: \"{name}\" ?", name=name)
        elif kind == 'MODEL':
            msg = i18n.compose("This is the last model preset, if you delete it a default one will be created. "
                               "Do you really want to delete \"{name}\" ?", name=name)
        else:
            msg = i18n.compose("This is the last animation preset, if you delete it a default one will be "
                               "created. Do you really want to delete \"{name}\" ?", name=name)
        return context.window_manager.invoke_confirm(self, event, title=i18n.mark("Delete Current Preset"),
                                                     message=msg, confirm_text="Yes")

    def execute(self, context):
        s = settings(context)
        ensure_presets(s)
        delete_preset(s, active_preset(s, s.export_type))
        return {'FINISHED'}


def _file_name(name):
    return (re.sub(r'[\\/:*?"<>|]', "_", name).strip() or "preset") + PRESET_SUFFIX


class ALLSET_OT_game_preset_save(bpy.types.Operator):
    """Save preset file to disk"""
    bl_idname = "allset.game_preset_save"
    bl_label = "Save As"
    bl_options = {'INTERNAL'}

    filepath: StringProperty(subtype='FILE_PATH', options={'SKIP_SAVE'})
    filter_glob: StringProperty(default="*" + PRESET_SUFFIX, options={'HIDDEN'})

    def invoke(self, context, event):
        s = settings(context)
        ensure_presets(s)
        self.filepath = os.path.join(preset_folder(create=True), _file_name(active_preset(s, s.export_type).name))
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        s = settings(context)
        ensure_presets(s)
        path = bpy.path.ensure_ext(bpy.path.abspath(self.filepath), PRESET_SUFFIX)
        try:
            write_preset_file(path, s, active_preset(s, s.export_type))
        except OSError:
            self.report({'ERROR'}, f"Could not save the preset file: {path}")
            return {'CANCELLED'}
        results.result(self, "Saved " + os.path.basename(path))
        return {'FINISHED'}


class ALLSET_OT_game_preset_load(bpy.types.Operator):
    """Load preset file from disk"""
    bl_idname = "allset.game_preset_load"
    bl_label = "Load"
    bl_options = {'INTERNAL', 'UNDO'}

    filepath: StringProperty(subtype='FILE_PATH', options={'SKIP_SAVE'})
    filter_glob: StringProperty(default="*" + PRESET_SUFFIX, options={'HIDDEN'})

    def invoke(self, context, event):
        self.filepath = preset_folder(create=True) + os.sep
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        s = settings(context)
        path = bpy.path.abspath(self.filepath)
        try:
            kind, values = read_preset_file(path)
        except ValueError as ex:
            self.report({'ERROR'}, str(ex))
            return {'CANCELLED'}
        # Maya: the loaded file is a new preset named after the file, on its own tab
        new_preset(s, os.path.splitext(os.path.basename(path))[0], kind, values)
        return {'FINISHED'}


def draw_presets(layout, context):
    """Maya's preset row: the tab's preset list, then New / Rename / Load / Save / Delete."""
    s = settings(context)
    cur = active_preset(s, s.export_type)
    row = layout.row(align=True)
    row.menu("ALLSET_MT_game_presets", text=cur.name if cur else DEFAULT_NAMES[s.export_type],
             translate=cur is None)
    row.operator("allset.game_preset_new", text="", icon='ADD')
    row.operator("allset.game_preset_rename", text="", icon='GREASEPENCIL')
    row.operator("allset.game_preset_load", text="", icon='FILE_FOLDER')
    row.operator("allset.game_preset_save", text="", icon='FILE_TICK')
    row.operator("allset.game_preset_delete", text="", icon='TRASH')


KIND = "GAME_EXPORTER"      # ui/marked_window.KINDS


def _row(layout, label):
    """A Maya form row: the label left, the field right."""
    split = layout.split(factor=0.32)
    split.alignment = 'RIGHT'
    split.label(text=label)
    return split


def draw(layout, context):
    """The Game Exporter window (Maya's Game Exporter: tabs, export set, settings, Up Axis, Path / file name)."""
    s = settings(context)
    layout.row().prop(s, "export_type", expand=True)
    draw_presets(layout, context)
    box = layout.box()
    box.row().prop(s, "export_set", expand=True)
    if s.export_type == 'MODEL':
        box.row().prop(s, "model_file_mode", expand=True)
    else:
        box.label(text="Animation Clips")
        row = box.row()
        row.template_list("ALLSET_UL_game_clips", "", s, "clips", s, "clip_index", rows=4)
        col = row.column(align=True)
        col.operator("allset.game_clip", text="", icon='ADD').action = 'ADD'
        col.operator("allset.game_clip", text="", icon='REMOVE').action = 'REMOVE'
        box.row().prop(s, "file_split", expand=True)
        box.prop(s, "bake_animation")
    col = layout.box().column(align=True)
    col.label(text="Export Settings")
    grid = col.grid_flow(columns=2, align=True)
    for name in ("skinning", "blendshapes", "smoothing_groups", "tangents", "triangulate", "move_to_origin",
                 "embed_media", "include_children", "include_cameras", "include_lights"):
        sub = grid.row()
        sub.enabled = name not in {"blendshapes", "move_to_origin"}
        sub.prop(s, tab_prop(s, name))
    # Maya: the "Up Axis" label, then Y / Z
    _row(col, "Up Axis").row().prop(s, "up_axis", expand=True)
    box = layout.box()
    _row(box, "Path").prop(s, "export_path", text="", placeholder="Choose an export directory")
    _row(box, "File Name").prop(s, "export_filename", text="", placeholder=filename_placeholder(s))
    folder = bpy.path.abspath(s.export_path)
    files = clip_files(s, folder) if s.export_type == 'ANIMATION' else []
    for path, clips in files[:4]:
        box.label(text=os.path.basename(path) + ("   " + ", ".join(c.name for c in clips) if clips else ""),
                  icon='FILE')
    layout.separator()
    layout.operator("allset.game_export", text="Export")


def filename_placeholder(s):
    """Maya's grey hint in the empty file name field (B6): one file vs a prefix for several files."""
    if s.export_type == 'MODEL':
        return "Enter a filename" if s.model_file_mode == 'SINGLE' else "Multi File Prefix"
    return "Enter a filename" if s.file_split == 'SINGLE' else "Clip File Prefix"


class ALLSET_OT_game_exporter(bpy.types.Operator):
    """Maya Game Exporter: export models or animation clips (one FBX take per clip) for a game engine"""
    bl_idname = "allset.game_exporter"
    bl_label = "Game Exporter"

    def execute(self, context):
        # Issue #154: Maya's Game Exporter is an ordinary floating window that stays open while you work
        # (a floating Maya window, B6) — a kit window, no longer a popup a click outside closed
        from ..ui import marked_window
        s = settings(context)
        ensure_presets(s)                  # Maya makes the default presets when the window opens
        if not s.export_path:
            from . import project
            s.export_path = project.ensure_root(context)   # the default project's folders exist
        if context.window is None:
            return {'CANCELLED'}
        if marked_window.open_window(context, KIND) is None:
            from ..ui import window_places
            if not window_places.deferred():     # opens on a later tick (#203)
                self.report({'ERROR'}, "Could not open the Game Exporter window")
            return {'CANCELLED'}
        return {'FINISHED'}


class ALLSET_OT_game_export(bpy.types.Operator):
    """Export with the Game Exporter's settings"""
    bl_idname = "allset.game_export"
    bl_label = "Export"
    bl_options = {'UNDO'}

    def execute(self, context):
        try:
            done = export(context, settings(context))
        except (ValueError, RuntimeError) as ex:
            self.report({'ERROR'}, str(ex).strip().splitlines()[-1])
            return {'CANCELLED'}
        results.result(self, "Exported " + ", ".join(os.path.basename(p) for p, _t in done))
        return {'FINISHED'}


class ALLSET_PT_game_exporter(bpy.types.Panel):
    bl_idname = "ALLSET_PT_game_exporter"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Tool"            # = drawn by the Properties Tool tab
    bl_label = "Game Exporter"
    bl_options = {'HIDE_HEADER'}
    bl_order = -300

    @classmethod
    def poll(cls, context):
        from ..ui import marked_window
        return marked_window.context_kind(context) == KIND

    def draw(self, context):
        draw(self.layout, context)


classes = (ALLSET_PG_game_clip, ALLSET_PG_game_preset, ALLSET_PG_game_exporter, ALLSET_UL_game_clips,
           ALLSET_OT_game_clip, ALLSET_MT_game_presets, ALLSET_OT_game_preset_pick, ALLSET_OT_game_preset_new,
           ALLSET_OT_game_preset_rename, ALLSET_OT_game_preset_delete, ALLSET_OT_game_preset_save,
           ALLSET_OT_game_preset_load, ALLSET_OT_game_exporter, ALLSET_OT_game_export, ALLSET_PT_game_exporter)


def register_props():
    bpy.types.Scene.allset_game_exporter = PointerProperty(type=ALLSET_PG_game_exporter)


def unregister_props():
    del bpy.types.Scene.allset_game_exporter
