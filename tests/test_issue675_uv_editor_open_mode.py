"""UV > UV Editor leaves the selection mode as it is, like Maya (#675): from object mode the mesh stays in object
mode (the UV Editor shows the selected meshes' UVs there); from a mesh component mode UV Sync Selection goes on."""

import bpy

import kit


def _scene():
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    bpy.ops.mesh.primitive_cube_add()
    ob = bpy.context.active_object
    ob.select_set(True)
    # a UV Editor that is already open: the operator only prepares the mode, no new window (none headless)
    screen = bpy.context.window.screen
    screen.areas[0].ui_type = 'UV'
    return ob


def test_object_mode_stays():
    ob = _scene()
    assert bpy.ops.allset.open_editor(ui_type='UV') == {'FINISHED'}
    assert ob.mode == 'OBJECT' and bpy.context.mode == 'OBJECT', ob.mode
    assert ob.select_get()


def test_component_mode_turns_uv_sync_on():
    ob = _scene()
    bpy.ops.object.mode_set(mode='EDIT')
    ts = bpy.context.scene.tool_settings
    ts.use_uv_select_sync = False
    assert bpy.ops.allset.open_editor(ui_type='UV') == {'FINISHED'}
    assert ob.mode == 'EDIT' and ts.use_uv_select_sync


def test_manip_size_keeps_working_from_the_uv_editor():
    from importlib import import_module
    manipulator = import_module(kit.MODULE + ".ui.manipulator")
    _scene()
    area = bpy.context.window.screen.areas[0]
    region = next(r for r in area.regions if r.type == 'WINDOW')
    before = manipulator.SIZE[0]
    try:
        with bpy.context.temp_override(area=area, region=region):
            assert bpy.ops.allset.manip_size(factor=1.25) == {'FINISHED'}
        assert manipulator.SIZE[0] > before
    finally:
        manipulator.SIZE[0] = before
