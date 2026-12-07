"""Reference Editor (Issue #116) — Maya reference commands on Blender links + library overrides
(operators/references.py, ui/reference_editor.py). Maya rules: reload
keeps edits and shows the source's other changes, unload / load keep edits, replace re-applies edits by node name,
import makes the nodes local with their ns: names, remove takes nodes and namespace, a second reference of a file is
prop1 / propRN1."""

import json
import os
import subprocess
from importlib import import_module
from pathlib import Path

import bpy

import kit

refs = import_module(kit.MODULE + ".operators.references")
project = import_module(kit.MODULE + ".operators.project")
menu_map = import_module(kit.MODULE + ".ui.menu_map")
editor_menu_data = import_module(kit.MODULE + ".ui.editor_menu_data")
reference_editor = import_module(kit.MODULE + ".ui.reference_editor")

TMP = Path(__file__).resolve().parents[1] / "tmp" / os.environ.get("ALLSET_SANDBOX", "test_env") / "refs209"
A, B = TMP / "srcA.blend", TMP / "srcB.blend"


def _mesh(name):
    me = bpy.data.meshes.new(name.replace("p", "p", 1) + "Shape")
    me.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)])
    return me


def _save_source(path, objects, group=True):
    bpy.ops.wm.read_homefile(use_empty=True)
    coll = bpy.data.collections.new("group1") if group else None
    if coll is not None:
        bpy.context.scene.collection.children.link(coll)
    for name, loc in objects:
        ob = bpy.data.objects.new(name, _mesh(name))
        (coll or bpy.context.scene.collection).objects.link(ob)
        ob.location = loc
    bpy.ops.wm.save_as_mainfile(filepath=str(path))


def _sources():
    TMP.mkdir(parents=True, exist_ok=True)
    _save_source(B, [("pCube1", (0, 0, 9)), ("pCone1", (0, 0, 0))])
    _save_source(A, [("pCube1", (0, 0, 0)), ("pSphere1", (0, 0, 0))])


def _change_source(path, code):
    """Edit a source .blend in another Blender (the test's own file stays open)."""
    env = dict(os.environ, ALLSET_NO_SLOTS="1")
    subprocess.run([bpy.app.binary_path, "-b", "--factory-startup", str(path), "--python-expr",
                    "import bpy\n" + code + "\nbpy.ops.wm.save_mainfile()"],
                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env,
                   check=True)


def _fresh():
    _sources()
    bpy.ops.wm.read_homefile(use_empty=True)
    bpy.context.window_manager.allset_ref_current = ""


def _reference(path=A, ns="prop"):
    r = bpy.ops.allset.create_reference(filepath=str(path), namespace=ns)
    assert r == {'FINISHED'}, r
    return refs.find(bpy.context.window_manager.allset_ref_current)


def _cmd(action, ref=None):
    r = bpy.ops.allset.reference_cmd(action=action, reference=ref.name if ref is not None else "")
    assert r == {'FINISHED'}, (action, r)


def _ob(name):
    return bpy.data.objects.get(name)


def _loc(name):
    return tuple(round(v, 5) for v in _ob(name).location)


def test_names_like_maya():
    _fresh()
    a = _reference()
    b = _reference()
    assert (a.name, refs.node_name(a)) == ("prop", "propRN"), (a.name, refs.node_name(a))
    assert (b.name, refs.node_name(b)) == ("prop1", "propRN1"), "Maya: namespace prop1, reference node propRN1"
    assert [r.name for r in refs.references()] == ["prop", "prop1"]
    assert {o.name for o in a.all_objects} == {"prop:pCube1", "prop:pSphere1"}
    assert all(o.override_library is not None for o in a.all_objects)
    assert refs.file_label(a) == "srcA.blend" and refs.is_loaded(a)


def test_reload_keeps_edits_and_shows_source_changes():
    _fresh()
    ref = _reference()
    _ob("prop:pCube1").location.z = 5.0
    _change_source(A, "bpy.data.objects['pSphere1'].location.y = 7; bpy.data.objects['pCube1'].location.x = 3")
    _cmd("RELOAD", ref)
    assert _loc("prop:pSphere1") == (0, 7, 0), "the source's change is seen"
    # Maya: the edit (whole translate) stays and hides the source's change of that attribute (0 5 0)
    assert _loc("prop:pCube1") == (0, 0, 5), _loc("prop:pCube1")


def test_unload_load_keep_edits():
    _fresh()
    ref = _reference()
    _ob("prop:pCube1").location.z = 5.0
    _cmd("UNLOAD", ref)
    vl = bpy.context.view_layer
    vl.update()
    assert not refs.is_loaded(ref) and "prop:pCube1" not in vl.objects, "unloaded: the nodes are gone"
    _cmd("TOGGLE", ref)
    vl.update()
    assert refs.is_loaded(ref) and "prop:pCube1" in vl.objects and _loc("prop:pCube1") == (0, 0, 5)


def test_edits_list_offline_file_and_clean_up():
    _fresh()
    ref = _reference()
    _ob("prop:pCube1").location.z = 5.0
    rows = refs.edits(ref)
    assert ("pCube1", "Object", "location", [0.0, 0.0, 5.0]) in rows, rows
    path = TMP / "edits.json"
    assert bpy.ops.allset.reference_offline(mode="EXPORT", filepath=str(path)) == {'FINISHED'}
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["reference"] == "propRN" and data["edits"], data
    assert bpy.ops.allset.reference_cmd(action="CLEAN") == {'CANCELLED'}, "Maya cleans up unloaded references only"
    _cmd("UNLOAD", ref)
    _cmd("CLEAN", ref)
    _cmd("LOAD", ref)
    assert _loc("prop:pCube1") == (0, 0, 0), "edits removed"
    assert bpy.ops.allset.reference_offline(mode="ASSIGN", filepath=str(path)) == {'FINISHED'}
    assert _loc("prop:pCube1") == (0, 0, 5), "offline file applied"


def test_lock_and_read_only():
    _fresh()
    ref = _reference()
    _cmd("LOCK", ref)
    assert all(o.override_library.is_system_override for o in ref.all_objects) and refs.is_locked(ref)
    assert bpy.context.scene.allset_ref_read_only
    bpy.context.scene.allset_ref_read_only = False
    assert not refs.is_locked(ref) and not any(o.override_library.is_system_override for o in ref.all_objects)


def test_replace_reapplies_edits_by_name():
    _fresh()
    ref = _reference()
    _ob("prop:pCube1").location.z = 5.0
    assert bpy.ops.allset.reference_replace(filepath=str(B)) == {'FINISHED'}
    new = refs.find("prop")
    assert refs.node_name(new) == "propRN" and refs.file_label(new) == "srcB.blend"
    names = {o.name for o in new.all_objects}
    assert names == {"prop:pCube1", "prop:pCone1"}, names
    # Maya: the pCube1 edit (0 5 0) went onto B's pCube1 (0 0 9)
    assert _loc("prop:pCube1") == (0, 0, 5), _loc("prop:pCube1")
    assert list(new[refs.REPLACED]) == [str(A)], "Recently Replaced Files"
    assert bpy.ops.allset.reference_recent(filepath=str(A)) == {'FINISHED'}
    assert {o.name for o in refs.find("prop").all_objects} == {"prop:pCube1", "prop:pSphere1"}


def test_import_objects_makes_them_local():
    _fresh()
    ref = _reference()
    _ob("prop:pCube1").location.z = 5.0
    _cmd("IMPORT", ref)
    assert refs.references() == [], "the reference node goes"
    for name in ("prop:pCube1", "prop:pSphere1"):
        ob = _ob(name)
        assert ob is not None and ob.library is None and ob.override_library is None, name
        assert ob.data.library is None and ob.data.override_library is None, name
    assert _loc("prop:pCube1") == (0, 0, 5), "Maya: the edits are baked in"
    assert not bpy.data.libraries, [lib.name for lib in bpy.data.libraries]


def test_remove_and_duplicate():
    _fresh()
    a = _reference()
    _cmd("DUPLICATE", a)
    b = refs.find("prop1")
    assert b is not None and refs.node_name(b) == "propRN1" and len(b.all_objects) == 2
    _cmd("REMOVE", b)
    assert refs.find("prop1") is None and _ob("prop1:pCube1") is None
    assert bpy.data.libraries, "prop still uses the library"
    _cmd("REMOVE", a)
    assert refs.references() == [] and not [o for o in bpy.data.objects if o.name.startswith("prop")]
    assert not bpy.data.libraries, "the library goes with the last reference"


def test_select_related_namespace_and_save():
    _fresh()
    ref = _reference()
    bpy.context.window_manager.allset_ref_current = ref.name
    _cmd("SELECT")
    assert {o.name for o in bpy.context.selected_objects} == {"prop:pCube1", "prop:pSphere1"}
    _cmd("UNLOAD_RELATED")
    assert not refs.is_loaded(ref)
    _cmd("LOAD", ref)
    bpy.context.scene.allset_ref_namespace = "hero"
    assert refs.find("hero") is ref and {o.name for o in ref.all_objects} == {"hero:pCube1", "hero:pSphere1"}
    assert refs.node_name(ref) == "propRN", "Maya keeps the reference node name"
    _ob("hero:pCube1").location.z = 2.0
    _cmd("UNLOAD", ref)
    shot = TMP / "shot.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(shot))
    bpy.ops.wm.open_mainfile(filepath=str(shot))
    ref = refs.find("hero")
    assert ref is not None and refs.node_name(ref) == "propRN" and not refs.is_loaded(ref), "saved with the file"
    _cmd("LOAD", ref)
    assert _loc("hero:pCube1") == (0, 0, 2)


def test_menus_mapped():
    items = dict(editor_menu_data.EDITORS["Reference Editor"])
    assert list(items) == ["File", "Reference", "Proxy", "View", "Help"], "Maya 2022's Reference Editor menu bar"
    for path in ("File/Reference Editor", "File/Export to Offline File...", "File/Assign Offline File..."):
        assert path in menu_map.MAP, path
    mapped = [p for p in menu_map.MAP if p.startswith("Reference Editor/")]
    assert len([p for p in mapped if p.startswith("Reference Editor/File/")]) == 8, mapped
    for path in mapped:
        value = menu_map.MAP[path]
        op = value if isinstance(value, str) else value[0]
        if op in ("menu", "url") or not isinstance(op, str) or "." not in op:
            continue
        mod, name = op.split(".", 1)
        assert hasattr(getattr(bpy.ops, mod), name), (path, op)
    assert bpy.ops.allset.reference_editor.poll() in (True, False)


def test_pane_flags_are_unique():
    """The window's area is recognised only as the Reference Editor (not the Maya dock, Tool Settings or Hypershade)."""
    maya_dock = import_module(kit.MODULE + ".ui.maya_dock")
    hypershade = import_module(kit.MODULE + ".ui.hypershade")
    assert set(reference_editor.MARK) & set(maya_dock.ROLE_FLAGS.values())
    assert set(reference_editor.MARK) != set(hypershade.MARK)


def test_import_leaves_a_second_reference_alone():
    _fresh()
    a = _reference()
    b = _reference()
    _cmd("IMPORT", a)
    assert refs.references() == [b] and all(o.override_library is not None for o in b.all_objects)
    assert all(o.data.library is not None for o in b.all_objects), "the other reference keeps its linked meshes"
    assert all(o.data.library is None for o in bpy.data.objects if o.name.startswith("prop:"))
    assert bpy.data.libraries, "still used by prop1"


def _rig_source(path, scale_length, controls=0):
    """A kit rig saved to ``path``: a cylinder bound to a 3-joint skeleton (Bind Skin: an Armature modifier, no
    parent) and ``controls`` empties under the skeleton plus cubes bound with their own Armature modifier, all in
    the scene's root collection (like a rig imported or built without collections)."""
    import json as _json
    create = import_module(kit.MODULE + ".operators.create")
    units = import_module(kit.MODULE + ".operators.units")
    bpy.ops.wm.read_homefile(use_empty=True)
    us = bpy.context.scene.unit_settings
    us.system, us.length_unit, us.scale_length = 'METRIC', 'CENTIMETERS', scale_length
    cyl = create.create(bpy.context, 'CYLINDER')
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    k = units.maya_unit()
    assert bpy.ops.allset.joint_tool(points=_json.dumps([(0, 0, z * k) for z in (-1.0, 0.0, 1.0)])) == {'FINISHED'}
    arm = bpy.context.active_object
    bpy.ops.object.mode_set(mode='OBJECT')
    for ob in bpy.context.selected_objects:
        ob.select_set(False)
    arm.select_set(True)
    cyl.select_set(True)
    bpy.context.view_layer.objects.active = arm
    assert bpy.ops.allset.bind_skin() == {'FINISHED'}
    for i in range(controls):
        e = bpy.data.objects.new(f"ctrl{i}", None)
        bpy.context.scene.collection.objects.link(e)
        e.parent = arm
        m = create.create(bpy.context, 'CUBE')
        if bpy.context.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        m.modifiers.new("Armature", 'ARMATURE').object = arm
    bpy.ops.wm.save_as_mainfile(filepath=str(path))
    return sorted(o.name for o in bpy.data.objects)


def test_rig_comes_in_once():
    """#667: a rig whose meshes, controls and skeleton sit in the scene's root collection comes in once: one
    editable copy of each object, the meshes bound to the referenced skeleton; also after saving and opening."""
    TMP.mkdir(parents=True, exist_ok=True)
    src = TMP / "rig.blend"
    names = _rig_source(src, 1.0, controls=4)
    bpy.ops.wm.read_homefile(use_empty=True)
    _reference(src, ns="rig")
    local = sorted(o.name for o in bpy.data.objects if o.library is None)
    assert local == [f"rig:{n}" for n in names], local
    arm = bpy.data.objects["rig:skeleton1"]
    for ob in bpy.data.objects:
        if ob.library is None and ob.type == 'MESH':
            assert [m.object for m in ob.modifiers if m.type == 'ARMATURE'] == [arm], ob.name
    group = bpy.data.collections["rig"]
    assert {o.name for o in group.all_objects} == set(local), "every copy under the reference"
    out = TMP / "uses_rig.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out))
    bpy.ops.wm.open_mainfile(filepath=str(out))
    again = sorted(o.name for o in bpy.data.objects if o.library is None)
    assert again == local, again


def test_referenced_joints_keep_their_size_next_to_the_mesh():
    """#667: a skeleton from a file with other units draws its joints at the same size next to its mesh as in that
    file (a Radius is centimetres of the file it comes from); same units = unchanged."""
    jt = import_module(kit.MODULE + ".operators.joint_tool")
    jd = import_module(kit.MODULE + ".operators.joint_display")
    TMP.mkdir(parents=True, exist_ok=True)
    for src_scale, here in ((1.0, 0.01), (0.01, 1.0), (1.0, 1.0)):
        src = TMP / f"rig_units_{src_scale}.blend"
        _rig_source(src, src_scale)
        arm0, cyl0 = bpy.data.objects["skeleton1"], bpy.data.objects["pCylinder1"]
        want = jt.joint_sphere_radius(arm0, arm0.data.bones[0]) / cyl0.dimensions.z
        want_home = jd.home(arm0, bpy.context.scene)
        bpy.ops.wm.read_homefile(use_empty=True)
        us = bpy.context.scene.unit_settings
        us.system, us.length_unit, us.scale_length = 'METRIC', 'CENTIMETERS', here
        _reference(src, ns="rig")
        arm, cyl = bpy.data.objects["rig:skeleton1"], bpy.data.objects["rig:pCylinder1"]
        got = jt.joint_sphere_radius(arm, arm.data.bones[0]) / cyl.dimensions.z
        assert abs(got - want) < 1e-6 * max(1.0, want), (src_scale, here, got, want)
        # the joints keep the units of the file they were made in, whatever the scene they are referenced into
        assert jd.home(arm, bpy.context.scene) == want_home, (src_scale, here, jd.home(arm, bpy.context.scene), want_home)


def test_rig_controls_stay_visible_and_drive_the_skeleton():
    """#667: a skeleton under a top group with an IK handle and pole beside it in the scene's root collection, its
    bound mesh and a mesh parented to it in a collection of their own, comes in with every object shown under the
    reference (none left hidden) and the same world positions, the skeleton posed by its IK as in the file."""
    TMP.mkdir(parents=True, exist_ok=True)
    src = TMP / "rig_ik.blend"
    _rig_source(src, 1.0)
    scene = bpy.context.scene
    arm = bpy.data.objects["skeleton1"]
    geo = bpy.data.collections.new("geo")
    scene.collection.children.link(geo)
    cyl = bpy.data.objects["pCylinder1"]
    geo.objects.link(cyl)
    scene.collection.objects.unlink(cyl)
    prop = bpy.data.objects.new("pCube1", _mesh("pCube1"))
    geo.objects.link(prop)
    prop.parent = arm
    top = bpy.data.objects.new("rigGroup", None)
    scene.collection.objects.link(top)
    arm.parent = top
    handle = bpy.data.objects.new("ikHandle1", None)
    scene.collection.objects.link(handle)
    handle.parent = top
    handle.location = (0.5, 0.0, 0.5)
    pole = bpy.data.objects.new("poleTarget1", None)
    scene.collection.objects.link(pole)
    pole.parent, pole.parent_type, pole.parent_bone = arm, 'BONE', arm.data.bones[0].name
    pole.location = (0.0, 0.0, -1.0)
    ik = arm.pose.bones[-1].constraints.new('IK')
    ik.target, ik.pole_target, ik.chain_count = handle, pole, 2
    bpy.context.view_layer.update()

    def state():
        dg = bpy.context.evaluated_depsgraph_get()
        out = {}
        for ob in bpy.context.scene.objects:
            ev = ob.evaluated_get(dg)
            out[ob.name.split(":", 1)[-1]] = [round(v, 4) for row in ev.matrix_world for v in row]
            if ob.type == 'ARMATURE':
                for pb in ev.pose.bones:
                    out[pb.name] = [round(v, 4) for v in ev.matrix_world @ pb.tail]
        return out

    want = state()
    names = sorted(f"rig:{o.name}" for o in bpy.data.objects)
    bpy.ops.wm.save_as_mainfile(filepath=str(src))
    bpy.ops.wm.read_homefile(use_empty=True)
    _reference(src, ns="rig")
    local = [o for o in bpy.data.objects if o.library is None]
    assert sorted(o.name for o in local) == names, sorted(o.name for o in local)
    for ob in local:
        assert ob.visible_get(), (ob.name, [c.name for c in ob.users_collection])
        home = "rig:geo" if ob.name in ("rig:pCylinder1", "rig:pCube1") else "rig"
        assert [c.name for c in ob.users_collection] == [home], (ob.name, [c.name for c in ob.users_collection])
    got = state()
    assert got == want, {k: (want[k], got.get(k)) for k in want if got.get(k) != want[k]}
    # a second reference of the same file gets its own copy of each object, bound to its own skeleton
    _reference(src, ns="rig")
    second = sorted(o.name for o in bpy.data.objects if o.library is None and o.name.startswith("rig1:"))
    assert second == [n.replace("rig:", "rig1:") for n in names], second
    assert [m.object.name for m in bpy.data.objects["rig1:pCylinder1"].modifiers if m.type == 'ARMATURE'] == \
        ["rig1:skeleton1"]
    assert sorted(o.name for o in bpy.data.collections["rig"].all_objects) == names


def test_rig_with_controls_and_a_mesh_collection_survives_saving():
    """#667: a skeleton in the scene's root collection driven by an IK handle with a locator under it, and its bound
    mesh in a collection of its own (only the skin points at the skeleton): each comes in once, in its place, and
    stays after the scene is saved and opened again and after a Reload."""
    TMP.mkdir(parents=True, exist_ok=True)
    src = TMP / "rig_loc.blend"
    _rig_source(src, 1.0)
    scene = bpy.context.scene
    arm = bpy.data.objects["skeleton1"]
    geo = bpy.data.collections.new("geo")
    scene.collection.children.link(geo)
    cyl = bpy.data.objects["pCylinder1"]
    geo.objects.link(cyl)
    scene.collection.objects.unlink(cyl)
    handle = bpy.data.objects.new("ikHandle1", None)
    scene.collection.objects.link(handle)
    handle.location = (0.5, 0.0, 0.5)
    loc = bpy.data.objects.new("locator1", None)
    scene.collection.objects.link(loc)
    loc.parent = handle
    loc.location = (0.0, 0.2, 0.0)
    ik = arm.pose.bones[-1].constraints.new('IK')
    ik.target, ik.chain_count = handle, 2
    bpy.context.view_layer.update()
    want = {o.name: [round(v, 4) for row in o.matrix_world for v in row] for o in scene.objects}
    bpy.ops.wm.save_as_mainfile(filepath=str(src))
    bpy.ops.wm.read_homefile(use_empty=True)
    ref_name = _reference(src, ns="rig").name
    homes = {"rig:pCylinder1": "rig:geo"}

    def check(when):
        local = [o for o in bpy.data.objects if o.library is None]
        assert sorted(o.name for o in local) == sorted(f"rig:{n}" for n in want), (when, sorted(o.name for o in local))
        for ob in local:
            assert [c.name for c in ob.users_collection] == [homes.get(ob.name, "rig")], (when, ob.name)
            got = [round(v, 4) for row in ob.matrix_world for v in row]
            assert got == want[ob.name.split(":", 1)[1]], (when, ob.name)
        skin = [m.object for m in bpy.data.objects["rig:pCylinder1"].modifiers if m.type == 'ARMATURE']
        assert skin == [bpy.data.objects["rig:skeleton1"]], when
        pb = bpy.data.objects["rig:skeleton1"].pose.bones[-1]
        assert [c.target for c in pb.constraints if c.type == 'IK'] == [bpy.data.objects["rig:ikHandle1"]], when
        assert bpy.data.objects["rig:locator1"].parent == bpy.data.objects["rig:ikHandle1"], when

    bpy.context.view_layer.update()
    check("referenced")
    path = TMP / "rig_loc_scene.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(path))
    bpy.ops.wm.open_mainfile(filepath=str(path))
    bpy.context.view_layer.update()
    check("opened again")
    _cmd("RELOAD", refs.find(ref_name))
    bpy.context.view_layer.update()
    check("reloaded")
