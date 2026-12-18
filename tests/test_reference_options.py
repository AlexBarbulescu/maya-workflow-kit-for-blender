"""File > Create Reference option box = Maya's Reference Options window (operators/option_windows_basic.py,
operators/project.py): Lock, Group (+ Group Name), Load Settings and the namespace string, like Maya's; a plain
Create Reference uses the saved values."""

import os
from importlib import import_module
from pathlib import Path

import bpy

import kit

refs = import_module(kit.MODULE + ".operators.references")
project = import_module(kit.MODULE + ".operators.project")
option_windows = import_module(kit.MODULE + ".operators.option_windows")
menu_option_box = import_module(kit.MODULE + ".ui.menu_option_box")

TMP = Path(__file__).resolve().parents[1] / "tmp" / os.environ.get("ALLSET_SANDBOX", "test_env") / "refopts"
SRC = TMP / "prop.blend"


def _fresh():
    TMP.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_homefile(use_empty=True)
    me = bpy.data.meshes.new("pCubeShape1")
    me.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)])
    top = bpy.data.objects.new("pCube1", me)
    bpy.context.scene.collection.objects.link(top)
    top.location = (2, 0, 0)
    kid = bpy.data.objects.new("pCube2", me)
    bpy.context.scene.collection.objects.link(kid)
    kid.parent = top
    bpy.ops.wm.save_as_mainfile(filepath=str(SRC))
    bpy.ops.wm.read_homefile(use_empty=True)


def _reference(**kw):
    r = bpy.ops.allset.create_reference(filepath=str(SRC), **kw)
    assert r == {'FINISHED'}, r
    return refs.find(bpy.context.window_manager.allset_ref_current)


def test_option_box_is_the_reference_options_window():
    w = option_windows.find_path("File/Create Reference...")
    assert w is not None and w.key == "create_reference" and w.title == "Reference Options", w
    assert menu_option_box.option_kind("File/Create Reference...") == "window"
    d = w.defaults()
    # Lock and Group off, load state as saved, namespace = the file name (like Maya)
    assert (d["lock"], d["group"], d["load"], d["namespace_from"]) == (
        False, False, "Load saved reference load state", "the file name"), d
    assert not w.enabled(d, "group_name") and w.enabled({**d, "group": True}, "group_name")
    assert not w.enabled(d, "namespace") and w.enabled({**d, "namespace_from": "this string:"}, "namespace")


def test_window_values_become_create_reference_options():
    opts = project._reference_options({"lock": True, "group": True, "group_name": "props_grp",
                                       "load": "Load no references", "namespace_from": "this string:",
                                       "namespace": "chair", "editable": True})
    assert opts == {"lock": True, "group": True, "group_name": "props_grp", "load": 'NONE', "namespace": "chair",
                    "editable": True}, opts
    # "the file name": the namespace string is not used
    assert "namespace" not in project._reference_options({"namespace_from": "the file name", "namespace": "chair"})


def test_plain_reference_is_loaded_unlocked_without_group():
    _fresh()
    ref = _reference()
    assert refs.is_loaded(ref) and not refs.is_locked(ref)
    assert "propRNgroup" not in bpy.data.objects
    assert bpy.data.objects["prop:pCube1"].parent is None


def test_lock():
    _fresh()
    ref = _reference(lock=True)
    assert refs.is_locked(ref) and all(o.override_library.is_system_override for o in ref.all_objects)


def test_load_no_references_comes_in_unloaded():
    _fresh()
    ref = _reference(load='NONE')
    vl = bpy.context.view_layer
    vl.update()
    assert not refs.is_loaded(ref) and "prop:pCube1" not in vl.objects
    for load in ('SAVED', 'ALL', 'TOP'):
        _fresh()
        assert refs.is_loaded(_reference(load=load)), load


def test_group_parents_the_top_objects_and_stays_when_unloaded():
    _fresh()
    ref = _reference(group=True)
    grp = bpy.data.objects.get("propRNgroup")      # Maya: <reference node>group, outside the namespace
    assert grp is not None and grp.type == 'EMPTY' and grp.library is None
    assert grp.name in bpy.context.scene.collection.objects and grp not in list(ref.all_objects)
    top, kid = bpy.data.objects["prop:pCube1"], bpy.data.objects["prop:pCube2"]
    assert top.parent == grp and kid.parent == top
    bpy.context.view_layer.update()
    world = tuple(round(v, 5) for v in top.matrix_world.translation)
    assert world == (2, 0, 0), ("world position kept", world, tuple(top.location))
    path = TMP / "scene.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(path))
    bpy.ops.wm.open_mainfile(filepath=str(path))
    top = bpy.data.objects["prop:pCube1"]
    assert top.parent is not None and top.parent.name == "propRNgroup", "the group survives saving"
    ref = refs.find("prop")
    assert bpy.ops.allset.reference_cmd(action="UNLOAD", reference=ref.name) == {'FINISHED'}
    bpy.context.view_layer.update()
    assert "propRNgroup" in bpy.context.view_layer.objects, "Maya: the group node stays when unloaded"


def test_group_name():
    _fresh()
    _reference(group=True, group_name="set_grp")
    assert bpy.data.objects["prop:pCube1"].parent.name == "set_grp"
