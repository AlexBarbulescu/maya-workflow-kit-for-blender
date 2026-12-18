"""Edits on referenced objects like Maya's reference edits (operators/references.py, operators/material.py):
List Reference Edits shows the moved / hidden values, the new parent, the keys and the assigned material; a material
assigned to a referenced object stays after saving and reloading the reference; a referenced mesh with no material
slot warns instead of failing."""

import os
from importlib import import_module
from pathlib import Path

import bpy

import kit

refs = import_module(kit.MODULE + ".operators.references")

TMP = Path(__file__).resolve().parents[1] / "tmp" / os.environ.get("ALLSET_SANDBOX", "test_env") / "refedits"
SRC = TMP / "prop.blend"


def _fresh(slot=True):
    TMP.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_homefile(use_empty=True)
    for name in ("box", "ball"):
        me = bpy.data.meshes.new(name + "Shape")
        me.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)])
        if slot:
            me.materials.append(bpy.data.materials.new(name + "_mat"))
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
    bpy.ops.wm.save_as_mainfile(filepath=str(SRC))
    bpy.ops.wm.read_homefile(use_empty=True)
    assert bpy.ops.allset.create_reference(filepath=str(SRC), namespace="prop") == {'FINISHED'}
    return refs.find("prop")


def _select(name):
    for o in bpy.context.view_layer.objects:
        o.select_set(o.name == name)
    bpy.context.view_layer.objects.active = bpy.data.objects[name]


def _save_reopen_reload():
    path = TMP / "scene.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(path))
    bpy.ops.wm.open_mainfile(filepath=str(path))
    assert bpy.ops.allset.reference_cmd(action="RELOAD", reference="prop") == {'FINISHED'}


def test_list_shows_values_parent_and_keys():
    ref = _fresh()
    box = bpy.data.objects["prop:box"]
    box.location = (3, 0, 0)
    grp = bpy.data.objects.new("grp", None)
    bpy.context.scene.collection.objects.link(grp)
    box.parent = grp
    box.keyframe_insert("location", index=0, frame=1)
    lines = refs.edit_lines(ref)
    assert "box.location = [3.0, 0.0, 0.0]" in lines, lines
    assert "box.parent = grp" in lines, lines
    assert any(line.startswith("box keys:") for line in lines), lines


def test_material_on_a_referenced_object_stays():
    _fresh()
    _select("prop:box")
    assert bpy.ops.allset.assign_new_material() == {'FINISHED'}
    box = bpy.data.objects["prop:box"]
    mat = box.material_slots[0].material
    assert mat is not None and mat.library is None and mat.name != "box_mat", mat
    assert any(mat.name in line for line in refs.edit_lines(refs.find("prop"))), refs.edit_lines(refs.find("prop"))
    name = mat.name
    _save_reopen_reload()
    box = bpy.data.objects["prop:box"]
    assert box.material_slots[0].material is not None and box.material_slots[0].material.name == name, \
        [s.material for s in box.material_slots]
    # the other referenced object and the source's material list are untouched
    assert bpy.data.objects["prop:ball"].material_slots[0].material.name.endswith("ball_mat")
    assert [m.name for m in box.data.materials] == ["box_mat"], [m.name for m in box.data.materials]


def test_existing_material_on_a_referenced_object():
    _fresh()
    red = bpy.data.materials.new("red")
    _select("prop:box")
    assert bpy.ops.allset.assign_material(material=red.name) == {'FINISHED'}
    assert bpy.data.objects["prop:box"].material_slots[0].material == red


def test_referenced_mesh_without_a_slot_warns():
    _fresh(slot=False)
    _select("prop:box")
    assert bpy.ops.allset.assign_new_material() == {'FINISHED'}     # a warning, no error
    assert not bpy.data.objects["prop:box"].material_slots


def test_added_attribute_stays_after_saving_and_reloading():
    """Maya keeps an attribute added to a referenced node (addAttr edit) with its value, limits and keys."""
    _fresh()
    _select("prop:box")
    assert bpy.ops.allset.add_attribute(long_name="health", use_min=True, minimum=0.0, use_max=True,
                                        maximum=10.0) == {'FINISHED'}
    box = bpy.data.objects["prop:box"]
    box["health"] = 5.0
    box.keyframe_insert('["health"]', frame=1)
    _save_reopen_reload()
    box = bpy.data.objects["prop:box"]
    assert box.get("health") == 5.0, dict(box.items())
    ui = box.id_properties_ui("health").as_dict()
    assert (ui["min"], ui["max"]) == (0.0, 10.0), ui
    compat = import_module(kit.MODULE + ".compat")
    assert '["health"]' in [fc.data_path for fc in compat.id_fcurves(box)], "the key on it stays"
    assert "health" not in bpy.data.objects["prop:ball"].keys()
    # saved again without changes: still there
    path = TMP / "scene2.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(path))
    bpy.ops.wm.open_mainfile(filepath=str(path))
    assert bpy.data.objects["prop:box"].get("health") == 5.0
