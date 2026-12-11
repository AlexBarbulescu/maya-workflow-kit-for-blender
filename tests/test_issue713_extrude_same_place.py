"""#713: extruding faces whose vertices share places with others (an extrusion of distance 0 before) moves every
selected face, with Keep Faces Together on."""
from importlib import import_module

import bmesh
import bpy

import kit

ex = import_module(kit.MODULE + ".operators.extrude")


def _setup():
    if bpy.context.active_object is not None and bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    ex.clear()
    assert bpy.ops.allset.create(kind='PLANE') == {'FINISHED'}
    ob = bpy.context.active_object
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.context.tool_settings.mesh_select_mode = (False, False, True)
    bm = bmesh.from_edit_mesh(ob.data)
    for f in bm.faces:
        f.select_set(True)
    bm.select_flush_mode()
    bmesh.update_edit_mesh(ob.data)
    return ob


def _report(ob, tag):
    bm = bmesh.from_edit_mesh(ob.data)
    sel = [f for f in bm.faces if f.select]
    zs = sorted({round(v.co.z, 4) for f in sel for v in f.verts})
    wire = sum(1 for e in bm.edges if not e.link_faces)
    print(f"ISSUE713 {tag}: verts={len(bm.verts)} faces={len(bm.faces)} sel={len(sel)} sel_z={zs} wire={wire}")
    return zs


def test_zero_then_move():
    ob = _setup()
    # first extrude, distance 0 (like an extrude whose manipulator was not dragged)
    assert bpy.ops.allset.extrude(local_translate_z=0.0) == {'FINISHED'}
    _report(ob, "after zero extrude")
    ex.clear()
    # second extrude of the same (still selected) faces, down by 3
    assert bpy.ops.allset.extrude(local_translate_z=-0.3) == {'FINISHED'}
    zs = _report(ob, "after second extrude")
    assert len(zs) == 1, f"selected faces not moved together: {zs}"


def test_apart_zero_then_together_move():
    """Faces apart, distance 0 (every face its own vertices), then Keep Faces Together on, LTZ -0.3."""
    ob = _setup()
    bm = bmesh.from_edit_mesh(ob.data)
    for f in bm.faces:
        f.select_set(f.index in set(range(33, 67)))
    bm.select_flush_mode()
    bmesh.update_edit_mesh(ob.data)
    assert bpy.ops.allset.extrude(local_translate_z=0.0, keep_faces_together=False) == {'FINISHED'}
    _report(ob, "after apart zero extrude")
    ex.clear()
    assert bpy.ops.allset.extrude(local_translate_z=-0.3) == {'FINISHED'}
    zs = _report(ob, "after together extrude")
    assert len(zs) == 1, f"selected faces not moved together: {zs}"
