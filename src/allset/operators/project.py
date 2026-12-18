# SPDX-License-Identifier: GPL-3.0-or-later
"""Maya projects, scene saving and references.

Blender has no project system. A Maya Workflow Kit project is a root folder with Maya's standard sub-folders
(Project Window) and a marker file; the current project and Recent Projects live in
the add-on preferences (like Maya keeps the workspace in its prefs). Effects:

- File > Open / Save As (Ctrl+O / Ctrl+S on a new file / Ctrl+Shift+S) and Create Reference start in
  ``<root>/scenes`` (``wm.open_mainfile`` / ``wm.save_as_mainfile`` invoked with that ``filepath``);
- a file browser that picks a texture for an empty image slot (Image Open, Dome Light) starts in
  ``<root>/sourceimages`` when that folder exists (``texture_folder``; the file browser side is
  ``ui/file_project.py``);
- a file saved inside the project renders to ``<root>/images`` (relative ``//../images/``) when its render
  output is still Blender's default (``save_pre`` gets the path being saved);
- opening a ``.blend`` under ``<root>/scenes`` of a marked project makes it the current project.

Create Reference (Ctrl+R) = link the other file's scene contents and make them editable with a library override
(Maya reference edits), under a ``<namespace>`` collection with ``ns:`` name prefixes (Blender has no namespaces).
"""

import json
import os

import bpy
from bpy.app.handlers import persistent
from bpy.props import BoolProperty, EnumProperty, StringProperty

from .. import results
from ..names import PRODUCT

# Maya's standard project folders (Scenes, Templates = assets, Images, Source Images, Render Data,
# Clips, Sound, Scripts, Disk Cache = data, Movies, ..., AutoSave); "cache" for Blender's simulation caches.
FOLDERS = ("scenes", "assets", "images", "sourceimages", "renderData", "clips", "sound", "scripts", "data", "movies",
           "cache", "autosave")
MARKER = "allset_project.json"
RECENT_MAX = 10
DIALOG_WIDTH = 420
# Blender's factory render output ('/tmp\\' on Windows).
DEFAULT_RENDER_PATHS = {"", "/tmp\\", "/tmp/", "//"}
NOTICE = ("Blender has no project system: Maya Workflow Kit keeps this folder as your project. File dialogs open in its "
          "scenes folder, renders go to its images folder and paths are saved relative (//).")


def _prefs(context=None):
    from .. import preferences
    try:
        return preferences.get(context)
    except KeyError:
        return None


def _norm(path):
    return os.path.normcase(os.path.abspath(bpy.path.abspath(path))) if path else ""


# Like Maya, which keeps a default project under <Documents>/maya/projects, a dialog never starts in a
# bare Documents folder. The kit's own default sits next to it
# under "Maya Workflow Kit/" (the product name; the user's real Maya folder is never written);
# ALLSET_PROJECTS_DIR moves it (test sandboxes).
DEFAULT_NAME = "default"


def projects_dir():
    return os.environ.get("ALLSET_PROJECTS_DIR") or \
        os.path.join(os.path.expanduser("~"), "Documents", PRODUCT, "projects")


def default_root():
    return os.path.join(projects_dir(), DEFAULT_NAME)


def current_root(context=None):
    """The current project: the one set (Set Project / Project Window / opened scene), else the default project."""
    prefs = _prefs(context)
    root = prefs.project_root if prefs is not None else ""
    return os.path.abspath(bpy.path.abspath(root)) if root else default_root()


def ensure_root(context=None):
    """The current project root; the default project's folders are made on first use (like Maya's first start)."""
    root = current_root(context)
    if _norm(root) == _norm(default_root()) and not is_project(root):
        try:
            create_project(root)
        except OSError:
            pass
    return root


def recent(context=None):
    prefs = _prefs(context)
    return [p for p in (prefs.recent_projects.split("\n") if prefs else []) if p]


def set_current(root, context=None):
    """Make ``root`` the current project and put it first in Recent Projects."""
    prefs = _prefs(context)
    if prefs is None:
        return
    root = os.path.abspath(root)
    prefs.project_root = root
    items = [root] + [p for p in recent(context) if _norm(p) != _norm(root)]
    prefs.recent_projects = "\n".join(items[:RECENT_MAX])


def create_project(root, folders=FOLDERS):
    """Make the project folders and the marker file; returns the folders made."""
    made = []
    for name in folders:
        path = os.path.join(root, name)
        if not os.path.isdir(path):
            os.makedirs(path, exist_ok=True)
            made.append(name)
    with open(os.path.join(root, MARKER), "w", encoding="utf-8") as fh:
        json.dump({"folders": list(folders)}, fh, indent=1)
    return made


def is_project(root):
    return bool(root) and os.path.isfile(os.path.join(root, MARKER))


def inside(path, root):
    if not path or not root:
        return False
    path, root = _norm(path), _norm(root)
    return path == root or path.startswith(root.rstrip(os.sep) + os.sep)


def detect_root(blend_path):
    """The marked project whose ``scenes`` folder holds ``blend_path`` (any depth), or ""."""
    folder = os.path.dirname(os.path.abspath(blend_path)) if blend_path else ""
    while folder and os.path.dirname(folder) != folder:
        if os.path.basename(folder).lower() == "scenes" and is_project(os.path.dirname(folder)):
            return os.path.dirname(folder)
        folder = os.path.dirname(folder)
    return ""


def scenes_dir(context=None):
    root = ensure_root(context)
    return os.path.join(root, "scenes") if root else ""


def open_path(context=None):
    """Where File > Open starts: the project's scenes folder ("" = Blender's own choice)."""
    folder = scenes_dir(context)
    return os.path.join(folder, "") if folder and os.path.isdir(folder) else ""


def save_as_path(context=None):
    """Where Save As starts: a file already in the project keeps its folder, else the project's scenes folder."""
    folder = scenes_dir(context)
    current = bpy.data.filepath
    if not folder or not os.path.isdir(folder):
        return ""
    if current and inside(current, current_root(context)):
        return current
    return os.path.join(folder, os.path.basename(current) if current else "untitled.blend")


def sourceimages_dir(context=None):
    """The current project's sourceimages folder, "" when it doesn't exist (never made here)."""
    folder = os.path.join(current_root(context), "sourceimages")
    return folder if os.path.isdir(folder) else ""


def texture_folder(context, start=None):
    """Where a file browser that picks a texture for an empty image slot starts: the project's sourceimages folder,
    like Maya. ``start`` is the path Blender opens the browser at (Image Open: the Preferences > File Paths >
    Textures path for an empty slot, the slot image's own file otherwise); None = a kit dialog with no image yet.
    "" (Blender's own start) when Maya mode is off, the folder is missing, the Textures path isn't the default
    ``//`` or the slot already has an image."""
    from .. import switch
    textures = context.preferences.filepaths.texture_directory
    if textures != "//" or (start is not None and start != textures) or not switch.is_on():
        return ""
    return sourceimages_dir(context)


def images_relpath(blend_path, root):
    rel = os.path.relpath(os.path.join(root, "images"), os.path.dirname(os.path.abspath(blend_path)))
    return "//" + rel.replace("\\", "/").rstrip("/") + "/"


def fix_render_output(blend_path, root):
    """Point Blender-default render outputs of every scene at the project's images folder; scenes changed."""
    changed = []
    for scene in bpy.data.scenes:
        if scene.library is None and scene.render.filepath in DEFAULT_RENDER_PATHS:
            scene.render.filepath = images_relpath(blend_path, root)
            changed.append(scene.name)
    return changed


@persistent
def _on_save_pre(filepath, *_args):
    if not isinstance(filepath, str) or not filepath:
        return
    from . import autosave, references
    for ref in [c for c in bpy.data.collections if c.library is None and c.get("allset_reference")]:
        references.keep_added(ref)      # Blender doesn't save attributes added to overrides (autosave too)
    if autosave.saving():       # an autosave copy leaves the open scene as it is
        return
    root = current_root() or detect_root(filepath)
    if root and inside(filepath, root):
        fix_render_output(filepath, root)


@persistent
def _on_load_post(filepath, *_args):
    relink_all()
    from . import references
    for ref in [c for c in bpy.data.collections if c.library is None and c.get("allset_reference")]:
        references.restore_added(ref)
    path = filepath if isinstance(filepath, str) else bpy.data.filepath
    root = detect_root(path)
    if root and _norm(root) != _norm(current_root()):
        set_current(root)


# --- operators: project ---------------------------------------------------------------------------

class ALLSET_OT_set_project(bpy.types.Operator):
    """Choose the project folder: file dialogs open in its scenes folder, renders go to its images folder
    (Maya File > Set Project; Blender has no projects)"""
    bl_idname = "allset.set_project"
    bl_label = "Set Project"

    directory: StringProperty(subtype='DIR_PATH')
    filter_folder: BoolProperty(default=True, options={'HIDDEN'})
    create_folders: BoolProperty(name="Create Default Folders", default=True,
                                 description="Make Maya's project folders (scenes, sourceimages, images ...) "
                                             "that are missing (Maya: Create Default Workspace)")

    def invoke(self, context, event):
        self.directory = ensure_root(context)
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        root = os.path.abspath(bpy.path.abspath(self.directory))
        if not os.path.isdir(root):
            self.report({'ERROR'}, f"No such folder: {root}")
            return {'CANCELLED'}
        if self.create_folders or is_project(root):
            create_project(root)
        set_current(root, context)
        results.result(self, f"Project: {root}")
        return {'FINISHED'}


class ALLSET_OT_project_window(bpy.types.Operator):
    """Create a project: a folder with Maya's standard sub-folders (Maya File > Project Window)"""
    bl_idname = "allset.project_window"
    bl_label = "Project Window"

    # The Blender notice is this field's tooltip, not a paragraph in the window.
    name: StringProperty(name="Current Project", default=DEFAULT_NAME, description=NOTICE)
    location: StringProperty(name="Location", subtype='DIR_PATH')

    def invoke(self, context, event):
        root = current_root(context)
        self.name, self.location = os.path.basename(root), os.path.dirname(root)
        return context.window_manager.invoke_props_dialog(self, width=DIALOG_WIDTH, confirm_text="Accept")

    def draw(self, context):
        layout = self.layout
        layout.prop(self, "name")
        layout.prop(self, "location")
        box = layout.box()
        box.label(text="Primary Project Locations")
        grid = box.grid_flow(columns=3, even_columns=True)
        for folder in FOLDERS:
            grid.label(text=folder, icon='FILE_FOLDER')

    def execute(self, context):
        if not self.name.strip():
            self.report({'ERROR'}, "Give the project a name")
            return {'CANCELLED'}
        root = os.path.join(os.path.abspath(bpy.path.abspath(self.location)), self.name.strip())
        try:
            made = create_project(root)
        except OSError as exc:
            self.report({'ERROR'}, f"Could not create {root}: {exc}")
            return {'CANCELLED'}
        set_current(root, context)
        results.result(self, f"Project {self.name}: {len(made)} folder(s) created in {root}")
        return {'FINISHED'}


class ALLSET_OT_project_recent(bpy.types.Operator):
    """Make this the current project (Maya File > Recent Projects)"""
    bl_idname = "allset.project_recent"
    bl_label = "Recent Project"

    path: StringProperty(options={'SKIP_SAVE'})

    def execute(self, context):
        if not os.path.isdir(self.path):
            self.report({'WARNING'}, f"Project folder is gone: {self.path}")
            return {'CANCELLED'}
        set_current(self.path, context)
        return {'FINISHED'}


class ALLSET_MT_recent_projects(bpy.types.Menu):
    """Recently used projects (Maya File > Recent Projects)"""
    bl_idname = "ALLSET_MT_recent_projects"
    bl_label = "Recent Projects"

    def draw(self, context):
        items = recent(context)
        if not items:
            self.layout.label(text="No recent projects")
        for path in items:
            self.layout.operator("allset.project_recent", text=path, icon='FILE_FOLDER').path = path


# --- operators: open / save -------------------------------------------------------------------------

def browse_from_later(folder, op_idname="WM_OT_open_mainfile", tries=40):
    """Point the file browser that ``op_idname`` opens at ``folder`` once it is there (a few ticks later).
    Blender's Open dialog starts at the most recent file whatever ``filepath`` it is given (Ctrl+O
    goes to Documents), unlike Save As."""
    left = [tries]

    def tick():
        for window in bpy.context.window_manager.windows:
            for area in window.screen.areas:
                space = area.spaces.active
                op = getattr(space, "active_operator", None) if area.type == 'FILE_BROWSER' else None
                if op is not None and op.bl_idname == op_idname and space.params is not None:
                    space.params.directory = folder.encode()
                    return None
        left[0] -= 1
        return 0.05 if left[0] > 0 else None
    bpy.app.timers.register(tick, first_interval=0.01)


_OPTION_BOX = BoolProperty(options={'HIDDEN', 'SKIP_SAVE'},
                           description="Maya option box: the file dialog's Options panel shows the settings")


class ALLSET_OT_open_scene(bpy.types.Operator):
    """Open a scene; the file browser starts in the project's scenes folder (Maya Open Scene)"""
    bl_idname = "allset.open_scene"
    bl_label = "Open Scene"

    option_box: _OPTION_BOX

    def invoke(self, context, event):
        path = open_path(context)
        if path:
            result = bpy.ops.wm.open_mainfile('INVOKE_DEFAULT', filepath=path)
            browse_from_later(path)
            return result
        return bpy.ops.wm.open_mainfile('INVOKE_DEFAULT')

    def execute(self, context):
        return self.invoke(context, None)


class ALLSET_OT_save_scene_as(bpy.types.Operator):
    """Save the scene under a new name; the file browser starts in the project's scenes folder
    (Maya Save Scene As)"""
    bl_idname = "allset.save_scene_as"
    bl_label = "Save Scene As"

    option_box: _OPTION_BOX

    def invoke(self, context, event):
        path = save_as_path(context)
        if path:
            return bpy.ops.wm.save_as_mainfile('INVOKE_DEFAULT', filepath=path, **_save_args(bpy.ops.wm.save_as_mainfile))
        return bpy.ops.wm.save_as_mainfile('INVOKE_DEFAULT', **_save_args(bpy.ops.wm.save_as_mainfile))

    def execute(self, context):
        return self.invoke(context, None)


def _save_args(op):
    from .. import compat
    return compat.save_dialog_args(op)


class ALLSET_OT_save_scene(bpy.types.Operator):
    """Save the scene; a scene never saved asks for a name in the project's scenes folder (Maya Save Scene)"""
    bl_idname = "allset.save_scene"
    bl_label = "Save Scene"

    def invoke(self, context, event):
        if bpy.data.filepath:
            return bpy.ops.wm.save_mainfile('INVOKE_DEFAULT', **_save_args(bpy.ops.wm.save_mainfile))
        return bpy.ops.allset.save_scene_as('INVOKE_DEFAULT')

    def execute(self, context):
        return self.invoke(context, None)


# --- references ------------------------------------------------------------------------------------------

def unique_namespace(ns, scene):
    """Maya: a namespace already in use gets a number (prop, prop1, prop2 ...)."""
    taken = {c.name for c in scene.collection.children}
    taken |= {o.name.split(":", 1)[0] for o in scene.objects if ":" in o.name}
    if ns not in taken:
        return ns
    n = 1
    while f"{ns}{n}" in taken:
        n += 1
    return f"{ns}{n}"


def _source_name(id_):
    ov = id_.override_library
    ref = ov.reference if ov is not None else None
    return ref.name if ref is not None else id_.name


def _users_first(ids):
    """``ids`` with each one before the IDs of ``ids`` it uses (``bpy.data.user_map``: collection contents, parents,
    modifiers, constraints, drivers ...); IDs that use each other keep their order."""
    users = bpy.data.user_map(subset=ids)
    wanted = set(ids)
    left = {i: {u for u in users.get(i, ()) if u in wanted and u is not i} for i in ids}
    out, done = [], set()
    while len(out) < len(ids):
        ready = [i for i in ids if i not in done and left[i] <= done]
        if not ready:                         # a loop: the first left goes next
            ready = [next(i for i in ids if i not in done)]
        for i in ready:
            out.append(i)
            done.add(i)
    return out


def _swap_pointers(struct, swap):
    """Set every editable ID pointer of ``struct`` that names a key of ``swap`` (linked ID pointer -> override)."""
    for p in struct.bl_rna.properties:
        if p.type != 'POINTER' or p.is_readonly or p.identifier in {"rna_type", "override_library", "original"}:
            continue
        try:
            v = getattr(struct, p.identifier)
        except (AttributeError, RuntimeError):
            continue
        if isinstance(v, bpy.types.ID):
            new = swap.get(v.as_pointer())
            if new is not None:
                try:
                    setattr(struct, p.identifier, new)
                except (AttributeError, TypeError, RuntimeError):
                    pass


def _swap_id_props(owner, swap):
    """Custom properties of ``owner`` that hold a key of ``swap`` (the kit's links: an IK handle's pole helper and
    Pole Vector target, a constraint helper's owner ...) -> the override."""
    for k in list(owner.keys()):
        v = owner.get(k)
        if isinstance(v, bpy.types.ID):
            new = swap.get(v.as_pointer())
            if new is not None:
                try:
                    owner[k] = new
                except (TypeError, AttributeError, RuntimeError):
                    pass


def _point_at_overrides(ob, swap):
    """Object override ``ob``'s parent, constraint, modifier and driver targets and the objects its custom
    properties name: the overrides in ``swap`` in place of their linked IDs."""
    _swap_pointers(ob, swap)
    _swap_id_props(ob, swap)
    for c in ob.constraints:
        _swap_pointers(c, swap)
    for m in ob.modifiers:
        _swap_pointers(m, swap)
    if ob.pose is not None:
        for pb in ob.pose.bones:
            _swap_id_props(pb, swap)
            for c in pb.constraints:
                _swap_pointers(c, swap)
    ad = ob.animation_data
    if ad is not None:
        for fc in ad.drivers:
            for var in fc.driver.variables:
                for t in var.targets:
                    _swap_pointers(t, swap)


REF_HELPERS = "allset_reference_helpers"    # on the namespace collection: the collection of its hidden helpers


def _hidden_used(linked, ids):
    """Linked objects of ``linked``'s file outside its scene that the scene's objects use, directly or through one
    another (the kit's hidden constraint helpers, kept in a collection of no scene)."""
    lib = linked.library
    used = set()
    for id_ in ids:
        used.add(id_.as_pointer())
        data = getattr(id_, "data", None)
        if data is not None:
            used.add(data.as_pointer())
    cand = [o for o in bpy.data.objects if o.library is lib and o.as_pointer() not in used]
    if not cand:
        return []
    users = bpy.data.user_map(subset=cand)
    out = []
    grew = True
    while grew:
        grew = False
        for o in cand:
            if o not in out and any(u.as_pointer() in used for u in users.get(o, ())):
                out.append(o)
                used.add(o.as_pointer())
                if o.data is not None:
                    used.add(o.data.as_pointer())
                grew = True
    return out


def helper_objects(group):
    """The overrides of the referenced file's hidden helpers (in no scene, like in the file)."""
    hold = group.get(REF_HELPERS)
    return list(hold.objects) if isinstance(hold, bpy.types.Collection) else []


def relink(group):
    """Point the reference's overrides at one another again. Blender keeps an override's parent, constraint and
    driver targets in the file, but not the objects named in its custom properties: those come back from the source
    (the linked objects) when the file is opened or the reference reloaded."""
    obs = [o for o in (*group.all_objects, *helper_objects(group))
           if o.library is None and o.override_library is not None and o.override_library.reference is not None]
    swap = {o.override_library.reference.as_pointer(): o for o in obs}
    for o in obs:
        _point_at_overrides(o, swap)


REF_SCENE = "allset_reference_scene"     # on the namespace collection: the referenced file's scene


def _linked_scene(group, lib):
    scenes = [s for s in bpy.data.scenes if s.library == lib]
    name = group.get(REF_SCENE)
    return next((s for s in scenes if s.name == name), scenes[0] if scenes else None)


def _source_of(idb):
    ov = idb.override_library
    return ov.reference if ov is not None else idb


def _top_changes(group, lib, linked):
    """First part of ``sync``: nodes the source deleted go, nodes it added at the top of its scene come in (editable:
    as overrides). Returns (the new overrides, the top collections to build again: (source collection, old
    override collection or None))."""
    from . import references
    editable = any(i.override_library is not None for i in references.ids(group))
    for ob in [*group.all_objects, *helper_objects(group)]:
        src = _source_of(ob)
        if ob.library is None and (src is None or src.is_missing):     # deleted in the source
            bpy.data.objects.remove(ob, do_unlink=True)
    have = {_source_of(o).as_pointer() for o in group.objects}
    added = [ob for ob in linked.collection.objects if ob.as_pointer() not in have]
    have = {_source_of(c).as_pointer() for c in group.children}
    added_colls = [c for c in linked.collection.children if c.as_pointer() not in have]
    if not editable:
        for ob in added:
            group.objects.link(ob)
        for c in added_colls:
            group.children.link(c)
        return [], []
    made = []
    for ob in added:
        group.objects.link(ob)      # Blender overrides a linked node a local collection uses
        ov = ob.override_create(remap_local_usages=False)
        if ov is not None:
            group.objects.unlink(ob)
            group.objects.link(ov)
            made.append(ov)
    rebuild = [(c, None) for c in added_colls]
    for c in group.children:
        if c.override_library is not None and c.override_library.reference is not None and any(
                i.library == lib for i in (*c.children_recursive, *c.all_objects)):
            rebuild.append((c.override_library.reference, c))
    return made, rebuild


def _build(group, lib, source, own):
    """A new override of the source collection ``source`` under ``group``, its members this reference's overrides:
    ``own`` (source pointer -> the reference's existing object override, its edits kept) or new ones. Blender can't
    change an override collection's members: each linked member's override takes its place in its only local user,
    the new collection. Returns the new overrides."""
    made = []
    top = source.override_create(remap_local_usages=False)
    group.children.link(top)
    made.append(top)
    queue = [top]
    while queue:
        coll = queue.pop(0)
        for m in [*coll.children, *coll.objects]:
            if m.library != lib:
                continue
            # remap_local_usages: the new collection is the linked member's only local user now
            ov = m.override_create(remap_local_usages=True)
            if ov is None:
                continue
            keep = own.get(m.as_pointer())
            if keep is not None and isinstance(ov, bpy.types.Object):
                ov.user_remap(keep)         # the reference's existing node, its edits kept
                bpy.data.objects.remove(ov)
                continue
            made.append(ov)
            if isinstance(ov, bpy.types.Collection):
                queue.append(ov)
    return made


def sync_and_relink(groups, reload=False):
    """Show each reference of ``groups`` as its file is saved now (Maya: opening the scene or Reload Reference shows
    the source's current contents, the reference edits kept): nodes the source added come in (an editable reference:
    as overrides named ``ns:name``), nodes it deleted go; the reference's existing nodes and their edits stay
    (``reload``: read the files again first). Then each reference's overrides point at one another (``relink``)."""
    from . import references
    libs = []
    for g in groups:
        lib = references.library(g)
        if lib is not None and lib not in libs:
            libs.append(lib)
    if reload:
        for lib in libs:
            lib.reload()
    made_by = {}
    rebuilds = []
    for g in groups:
        lib = references.library(g)
        linked = _linked_scene(g, lib) if lib is not None else None
        if linked is None:
            continue
        made, rebuild = _top_changes(g, lib, linked)
        made_by[g.name] = made
        for source, old in rebuild:
            own = {}
            if old is not None:
                for ob in old.all_objects:
                    if ob.library is None and ob.override_library is not None and ob.override_library.reference:
                        own[ob.override_library.reference.as_pointer()] = ob
                g.children.unlink(old)
                for c in [old, *old.children_recursive]:
                    if c == old or (c.library is None and c.override_library is not None and c.users == 0):
                        try:
                            bpy.data.collections.remove(c)
                        except (RuntimeError, ReferenceError):
                            pass
            else:
                g.children.unlink(source)
            rebuilds.append((g, lib, source, own))
    # one reference after another: the linked members' only local user is then the collection being built
    for g, lib, source, own in rebuilds:
        made_by[g.name] += _build(g, lib, source, own)
    for g in groups:
        made = made_by.get(g.name, [])
        if not made:
            relink(g)
            continue
        lib = references.library(g)
        linked = _linked_scene(g, lib)
        known = [_source_of(i) for i in references.ids(g) if i.override_library is not None]
        hidden = [o for o in _hidden_used(linked, known) if o not in known] if linked is not None else []
        if hidden:
            hold = g.get(REF_HELPERS)
            if not isinstance(hold, bpy.types.Collection):
                hold = bpy.data.collections.new(f"{g.name}:.AllsetReferenceHelpers")
                hold.use_fake_user = True
                g[REF_HELPERS] = hold
            for src in hidden:
                ov = src.override_create(remap_local_usages=False)
                if ov is not None:
                    hold.objects.link(ov)
                    made.append(ov)
        for ov in made:
            if not ov.name.startswith(f"{g.name}:"):
                ov.name = f"{g.name}:{_source_name(ov)}"
        relink(g)
        # a new override may point at another reference's copy of a node (a linked node it used was handed over
        # while that reference was built): this reference's own copy instead
        mine = {}
        for i in references.ids(g):
            if i.library is None and i.override_library is not None and i.override_library.reference is not None:
                mine[i.override_library.reference.as_pointer()] = i
        swap = {}
        for other in bpy.data.objects:
            o = other.override_library
            if other.library is None and o is not None and o.reference is not None:
                own = mine.get(o.reference.as_pointer())
                if own is not None and own != other:
                    swap[other.as_pointer()] = own
        for ov in made:
            if isinstance(ov, bpy.types.Object):
                _point_at_overrides(ov, swap)
        if references.is_locked(g):
            references.set_locked(g, True)      # the new nodes locked like the rest of the reference


def relink_all():
    groups = [c for c in bpy.data.collections if c.library is None and c.get("allset_reference")]
    try:
        sync_and_relink(groups)
    except (ReferenceError, RuntimeError):
        for c in groups:
            try:
                relink(c)
            except (ReferenceError, RuntimeError):
                pass


def reference(path, ns, context, editable=True):
    """Bring the scene of ``path`` in as a reference under the collection ``ns``; returns that collection.

    Linked collections / objects of the source's first scene are put under ``ns``, then (editable) replaced by
    library overrides whose objects and collections are renamed ``ns:name``."""
    scene = context.scene
    with bpy.data.libraries.load(path, link=True) as (src, dst):
        if not src.scenes:
            raise ValueError("no scene in the file")
        dst.scenes = [src.scenes[0]]
    linked = dst.scenes[0]
    group = bpy.data.collections.new(ns)
    group[REF_SCENE] = linked.name
    scene.collection.children.link(group)
    for coll in list(linked.collection.children):
        group.children.link(coll)
    for ob in linked.collection.objects:
        group.objects.link(ob)
    if editable:
        # one override per collection and per object, each standing on its own (no override made for another one's
        # sake: nothing comes in twice, and nothing is dropped when the file is opened again)
        ids = []
        for id_ in (*linked.collection.children_recursive, *linked.collection.all_objects):
            if id_ not in ids:
                ids.append(id_)
        # hidden objects the rig uses (orient / parent constraint helpers): overridden too, or the rig keeps
        # following the hidden linked controls
        hidden = _hidden_used(linked, ids)
        ids.extend(hidden)
        # an override takes the place of its linked ID in every local ID made before it: made users first (a mesh
        # before its skeleton, a collection before its objects), the overrides' collections, parents, skins,
        # constraints and drivers point at the overrides
        made = [(id_, id_.override_create(remap_local_usages=True)) for id_ in _users_first(ids)]
        # objects that use each other (a skeleton aiming at a control parented under it, a pole parented to a bone)
        # can't all be made after their users: an override made before the one it uses still points at the hidden
        # linked object (a control parented to the linked top). Point those uses at the overrides now.
        swap = {src.as_pointer(): ov for src, ov in made if ov is not None}
        if hidden:
            # in a collection of no scene, like in the file (kept by its fake user)
            hold = bpy.data.collections.new(f"{ns}:.AllsetReferenceHelpers")
            hold.use_fake_user = True
            group[REF_HELPERS] = hold
            for src, ov in made:
                if src in hidden and isinstance(ov, bpy.types.Object):
                    hold.objects.link(ov)
        for _src, ov in made:
            if isinstance(ov, bpy.types.Object):
                _point_at_overrides(ov, swap)
    if editable:
        # the source's names, not the ".001" Blender gave an override whose name was taken locally (Maya: prop:pCube1)
        for coll in list(group.children_recursive):
            if coll.library is None and not coll.name.startswith(f"{ns}:"):
                coll.name = f"{ns}:{_source_name(coll)}"
        for ob in (*group.all_objects, *helper_objects(group)):
            if ob.library is None and not ob.name.startswith(f"{ns}:"):
                ob.name = f"{ns}:{_source_name(ob)}"
    group["allset_reference"] = path
    return group


# Maya Reference Options > Load Settings; a new reference without references of its own is loaded unless "Load no
# references"
LOAD_SETTINGS = (('SAVED', "Load saved reference load state", ""), ('ALL', "Load all references", ""),
                 ('TOP', "Load top-level references only", ""), ('NONE', "Load no references", ""))
_LOAD_LABELS = {label: key for key, label, _d in LOAD_SETTINGS}


def _reference_options(values):
    """create_reference properties from the Reference Options window's values."""
    out = {}
    for key in ("lock", "group", "editable"):
        if key in values:
            out[key] = bool(values[key])
    if "group_name" in values:
        out["group_name"] = str(values["group_name"])
    if values.get("load") in _LOAD_LABELS:
        out["load"] = _LOAD_LABELS[values["load"]]
    if values.get("namespace_from") == "this string:" and str(values.get("namespace", "")).strip():
        out["namespace"] = str(values["namespace"]).strip()
    return out


def make_group(group, name, context):
    """Maya's Group option: an Empty in the scene (not in the reference: it stays when the reference is unloaded)
    with the reference's top objects parented under it. The group sits at the origin, so their world positions
    stay."""
    empty = bpy.data.objects.new(name, None)
    context.scene.collection.objects.link(empty)
    for ob in group.all_objects:
        if ob.parent is None and ob.library is None:
            ob.parent = empty
    return empty


class ALLSET_OT_create_reference(bpy.types.Operator):
    """Reference another scene: its objects come in linked and editable (library override), names prefixed
    with the namespace (Maya File > Create Reference; .blend files only)"""
    bl_idname = "allset.create_reference"
    bl_label = "Create Reference"
    bl_options = {'UNDO'}

    filepath: StringProperty(subtype='FILE_PATH')
    filter_glob: StringProperty(default="*.blend", options={'HIDDEN'})
    namespace: StringProperty(name="Namespace", description="Name prefix (ns:name); empty = the file name")
    editable: BoolProperty(name="Editable (Library Override)", default=True,
                           description="Make the referenced objects editable; off = linked only, like an "
                                       "unloaded reference you can't change")
    lock: BoolProperty(name="Lock", default=False, description="Lock the new reference: its nodes can't be edited")
    group: BoolProperty(name="Group", default=False,
                        description="Parent the reference's top objects under a new group (an Empty named "
                                    "<reference node>group, or the Group Name)")
    group_name: StringProperty(name="Group Name", description="Name of the group; empty = <reference node>group")
    load: EnumProperty(name="Load Settings", default='SAVED', items=LOAD_SETTINGS,
                       description="Load no references = the new reference comes in unloaded")

    def invoke(self, context, event):
        # Ctrl+R and the menu run with the Reference Options window's saved values (Maya)
        from . import option_windows
        stored = option_windows.saved("create_reference") or {}
        for prop, value in _reference_options(stored).items():
            if not self.properties.is_property_set(prop):
                setattr(self, prop, value)
        folder = scenes_dir(context)
        if folder and os.path.isdir(folder) and not self.filepath:
            self.filepath = os.path.join(folder, "")
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        path = bpy.path.abspath(self.filepath)
        if not path.lower().endswith(".blend") or not os.path.isfile(path):
            self.report({'ERROR'}, "Blender references .blend files only: use File > Import for .fbx / .obj / .abc / .usd (Maya .ma / .mb can't be read)")
            return {'CANCELLED'}
        if bpy.data.filepath and _norm(path) == _norm(bpy.data.filepath):
            self.report({'ERROR'}, "A scene can't reference itself")
            return {'CANCELLED'}
        ns = (self.namespace.strip() or os.path.splitext(os.path.basename(path))[0]).replace(":", "_")
        from . import references
        node = references.new_node_name(ns, context.scene)       # Maya: propRN, then propRN1
        order = references.next_order(context.scene)
        ns = unique_namespace(ns, context.scene)
        try:
            group = reference(path, ns, context, self.editable)
        except (OSError, ValueError, RuntimeError) as exc:
            self.report({'ERROR'}, f"Could not reference {path}: {exc}")
            return {'CANCELLED'}
        group[references.NODE], group[references.ORDER] = node, order
        if self.group:
            if not self.editable:
                self.report({'WARNING'}, "Group needs an editable reference: the linked objects can't be parented")
            else:
                make_group(group, self.group_name.strip() or f"{node}group", context)
        if self.lock:
            references.set_locked(group, True)
        if self.load == 'NONE':
            references.set_loaded(group, False, context.view_layer)
        if hasattr(context.window_manager, "allset_ref_current"):
            context.window_manager.allset_ref_current = group.name
        results.result(self, f"Referenced {os.path.basename(path)} as {group.name}: "
                              f"{len(group.all_objects)} object(s)")
        return {'FINISHED'}


classes = (ALLSET_OT_set_project, ALLSET_OT_project_window, ALLSET_OT_project_recent, ALLSET_MT_recent_projects,
           ALLSET_OT_open_scene, ALLSET_OT_save_scene_as, ALLSET_OT_save_scene, ALLSET_OT_create_reference)


def register_handlers():
    bpy.app.handlers.save_pre.append(_on_save_pre)
    bpy.app.handlers.load_post.append(_on_load_post)


def unregister_handlers():
    for lst, fn in ((bpy.app.handlers.save_pre, _on_save_pre), (bpy.app.handlers.load_post, _on_load_post)):
        if fn in lst:
            lst.remove(fn)
