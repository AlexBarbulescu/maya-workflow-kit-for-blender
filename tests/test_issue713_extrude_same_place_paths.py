"""#713, the other extrude paths: ``cmds.polyExtrudeFacet`` and Extrude along a curve move every selected face with
Keep Faces Together on, also when their vertices share places with others (an extrusion of distance 0 before)."""
from importlib import import_module

import bmesh
import bpy

import kit

ex = import_module(kit.MODULE + ".operators.extrude")
cmaya = import_module(kit.MODULE + ".operators.curves_maya")

BAND = set(range(33, 67))


def _plane(curve_points=None):
    """A Maya plane in edit mode, its faces ``BAND`` extruded apart by 0 and selected (plus a curve to follow)."""
    if bpy.context.active_object is not None and bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    ex.clear()
    for k in [k for k in bpy.context.scene.keys() if k.startswith("allset_poly")]:
        del bpy.context.scene[k]
    curve = cmaya.make_cv_curve(bpy.context, curve_points, 1) if curve_points else None
    assert bpy.ops.allset.create(kind='PLANE') == {'FINISHED'}
    ob = bpy.context.active_object
    if curve is not None:
        curve.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.context.tool_settings.mesh_select_mode = (False, False, True)
    bm = bmesh.from_edit_mesh(ob.data)
    for f in bm.faces:
        f.select_set(f.index in BAND)
    bm.select_flush_mode()
    bmesh.update_edit_mesh(ob.data)
    assert bpy.ops.allset.extrude(local_translate_z=0.0, keep_faces_together=False) == {'FINISHED'}
    ex.clear()
    return ob, curve


def _selected_z(ob):
    bm = bmesh.from_edit_mesh(ob.data)
    return sorted({round(v.co.z, 4) for f in bm.faces if f.select for v in f.verts})


def test_cmds_poly_extrude_facet():
    ob, _curve = _plane()
    bm = bmesh.from_edit_mesh(ob.data)
    ids = sorted(f.index for f in bm.faces if f.select)
    cmds = import_module(kit.MODULE + ".command_line.cmds_shim")
    cmds.polyExtrudeFacet(*[f"{ob.name}.f[{i}]" for i in ids], localTranslateZ=-0.3, keepFacesTogether=True)
    if bpy.context.mode != 'EDIT_MESH':
        bpy.ops.object.mode_set(mode='EDIT')
    me = ob.data
    bm = bmesh.from_edit_mesh(me)
    bm.faces.ensure_lookup_table()
    zs = sorted({round(v.co.z, 4) for i in ids for v in bm.faces[i].verts})
    print("ISSUE713 cmds", zs)
    assert len(zs) == 1, f"the extruded faces did not move together: {zs}"


def test_extrude_along_curve():
    ob, curve = _plane([(0, 0, 0), (0, 0, -3)])
    curve.select_set(True)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    assert bpy.ops.allset.extrude(keep_faces_together=True) == {'FINISHED'}
    zs = _selected_z(ob)
    print("ISSUE713 curve", zs)
    assert len(zs) == 1, f"the extruded faces did not move together: {zs}"
