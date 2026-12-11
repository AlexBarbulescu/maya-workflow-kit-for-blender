"""#719: Select Objects with Material selects the faces that use the material when it is on only some faces of a mesh
(Edit Mode, face selection), and whole objects when they use it on every face, like Maya."""
from importlib import import_module

import bpy

import kit

mops = import_module(kit.MODULE + ".operators.material")


def _scene():
    if bpy.context.active_object is not None and bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    mat = bpy.data.materials.new("mat719")
    other = bpy.data.materials.new("other719")
    bpy.ops.mesh.primitive_cube_add(location=(0, 0, 0))
    part = bpy.context.active_object
    part.name = "part"
    part.data.materials.append(other)
    part.data.materials.append(mat)
    for p in part.data.polygons:
        p.material_index = 1 if p.index in (1, 2) else 0
    bpy.ops.mesh.primitive_cube_add(location=(4, 0, 0))
    whole = bpy.context.active_object
    whole.name = "whole"
    whole.data.materials.append(mat)
    bpy.ops.mesh.primitive_cube_add(location=(8, 0, 0))
    none = bpy.context.active_object
    none.name = "none"
    none.data.materials.append(other)
    for ob in bpy.context.view_layer.objects:
        ob.select_set(False)
    return mat, other, part, whole, none


def _selected_faces(ob):
    ob.update_from_editmode()
    return sorted(p.index for p in ob.data.polygons if p.select)


def _check_partial(part, whole):
    assert bpy.context.mode == 'EDIT_MESH', bpy.context.mode
    assert tuple(bpy.context.tool_settings.mesh_select_mode) == (False, False, True)
    assert {o.name for o in bpy.context.objects_in_mode} == {"part", "whole"}, bpy.context.objects_in_mode
    assert _selected_faces(part) == [1, 2], _selected_faces(part)
    assert _selected_faces(whole) == list(range(6)), _selected_faces(whole)


def test_partial_material_selects_its_faces():
    mat, _other, part, whole, _none = _scene()
    hits = mops.select_users(bpy.context, mat)
    assert {o.name for o in hits} == {"part", "whole"}
    _check_partial(part, whole)


def test_whole_objects_stay_object_selection():
    _mat, other, _part, _whole, _none = _scene()
    hits = mops.select_users(bpy.context, other)
    # "part" uses ``other`` on faces 0, 3, 4, 5 only: faces; "none" uses it everywhere
    assert {o.name for o in hits} == {"part", "none"}
    assert bpy.context.mode == 'EDIT_MESH'
    assert _selected_faces(bpy.data.objects["part"]) == [0, 3, 4, 5]
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.data.objects["part"].data.materials[0] = None
    for p in bpy.data.objects["part"].data.polygons:
        p.material_index = 0
    hits = mops.select_users(bpy.context, other)
    assert [o.name for o in hits] == ["none"]
    assert bpy.context.mode == 'OBJECT'
    assert {o.name for o in bpy.context.selected_objects} == {"none"}


def test_swatch_menu_entry():
    mat, _other, part, whole, _none = _scene()
    assert bpy.ops.allset.hs_swatch_cmd(material=mat.name, action='SELECT_OBJECTS') == {'FINISHED'}
    _check_partial(part, whole)


def test_from_edit_mode():
    mat, _other, part, whole, none = _scene()
    none.select_set(True)
    bpy.context.view_layer.objects.active = none
    bpy.ops.object.mode_set(mode='EDIT')
    mops.select_users(bpy.context, mat)
    _check_partial(part, whole)


def test_hypershade_edit_menu_entry():
    mat, _other, part, whole, _none = _scene()
    bpy.context.window_manager.allset_hs_material = mat.name
    assert bpy.ops.allset.hs_edit(action='SELECT_OBJECTS') == {'FINISHED'}
    _check_partial(part, whole)
