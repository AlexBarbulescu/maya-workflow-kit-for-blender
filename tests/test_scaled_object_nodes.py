"""Modeling nodes on a scaled object take their lengths in world units, like Maya: Extrude (faces, edges), Duplicate
Face, Extract, Circularize, Transform Component and Extrude along a curve on an object scaled 2 (or 2 / 0.5 / 1.5 per
axis, also mirrored) and turned give the same mesh as on the same object with its transform applied. A drag's quick
preview gives the same points as the rebuild, and the manipulator's arrow stands on the world-shape normal with one
value unit = one world unit."""

from importlib import import_module

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

import kit

extrude = import_module(kit.MODULE + ".operators.extrude")
rebuild = import_module(kit.MODULE + ".operators.extrude_rebuild")
poly_nodes = import_module(kit.MODULE + ".operators.poly_nodes")
eev = import_module(kit.MODULE + ".operators.extrude_edge_vertex")
dup = import_module(kit.MODULE + ".operators.duplicate_face")
move = import_module(kit.MODULE + ".operators.move_component")
manip = import_module(kit.MODULE + ".ui.extrude_manipulator")
target = import_module(kit.MODULE + ".ui.in_view_target")

ROT = (0.35, 0.52, 0.17)


def _world(ob):
    mw = ob.matrix_world
    return [mw @ v.co for v in bmesh.from_edit_mesh(ob.data).verts]


def _gap(a, b):
    def one(x, y):
        return max(min((p - q).length for q in y) for p in x)
    return max(one(a, b), one(b, a))


def _make(scale, apply, mode):
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    bpy.ops.mesh.primitive_cube_add()
    ob = bpy.context.active_object
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.subdivide(number_cuts=2)
    bpy.ops.object.mode_set(mode='OBJECT')
    ob.scale, ob.rotation_euler = scale, ROT
    if apply:
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='DESELECT')
    bm = bmesh.from_edit_mesh(ob.data)
    back = (Matrix.LocRotScale(None, Euler(ROT), Vector(scale)).to_3x3().inverted() if apply
            else Matrix.Identity(3))
    picked = [f for f in bm.faces if (lambda c: c.z > 0.99 and c.x > -0.4 and c.y > -0.4)(back @ f.calc_center_median())]
    if mode == 'VERTEX':
        for v in {v for f in picked for v in f.verts}:
            v.select_set(True)
    elif mode == 'EDGE':
        for e in {e for f in picked for e in f.edges if sum(g in picked for g in e.link_faces) == 1}:
            e.select_set(True)
    else:
        for f in picked:
            f.select_set(True)
    bm.select_flush_mode()
    bpy.context.tool_settings.mesh_select_mode = (mode == 'VERTEX', mode == 'EDGE', mode == 'FACE')
    bmesh.update_edit_mesh(ob.data)
    return ob


def _node(kind, mode, values, scale, apply):
    ob = _make(scale, apply, mode)
    if kind == "FACE":
        assert bpy.ops.allset.extrude('EXEC_DEFAULT') == {'FINISHED'}
    else:
        spec = {"EDGE": eev.EDGE, "DUP": dup.SPEC, "EXTRACT": poly_nodes.EXTRACT,
                "CIRC": poly_nodes.CIRCULARIZE, "MOVE_F": move.SPECS['FACE'], "MOVE_E": move.SPECS['EDGE'],
                "MOVE_V": move.SPECS['VERTEX']}[kind]
        assert poly_nodes.record(bpy.context, spec, dict(spec.defaults), [ob])
    assert extrude.set_params(bpy.context, **values) == {'FINISHED'}
    return ob


CASES = [("FACE", 'FACE', {"thickness": 0.3}), ("FACE", 'FACE', {"offset": 0.1}),
         ("FACE", 'FACE', {"local_translate_z": 0.3, "local_translate_x": 0.2}),
         ("FACE", 'FACE', {"local_scale_x": 1.5, "local_rotate_z": 20.0}),
         ("FACE", 'FACE', {"local_translate_z": 0.3, "divisions": 3}),
         ("EDGE", 'EDGE', {"local_translate_z": 0.3}), ("EDGE", 'EDGE', {"local_translate_x": 0.3}),
         ("EDGE", 'EDGE', {"thickness": 0.3}),
         ("DUP", 'FACE', {"local_translate_z": 0.3, "offset": 0.1}), ("EXTRACT", 'FACE', {"local_translate_x": 0.3}),
         ("CIRC", 'EDGE', {"radial_offset": 0.2}), ("CIRC", 'EDGE', {"normal_offset": 0.2}),
         ("MOVE_F", 'FACE', {"local_translate_z": 0.3}), ("MOVE_F", 'FACE', {"local_translate_x": 0.3}),
         ("MOVE_F", 'FACE', {"local_scale_x": 1.5}), ("MOVE_F", 'FACE', {"translate_x": 0.3}),
         ("MOVE_E", 'EDGE', {"local_translate_z": 0.3}), ("MOVE_E", 'EDGE', {"local_translate_x": 0.3}),
         ("MOVE_V", 'VERTEX', {"local_translate_z": 0.3}), ("MOVE_V", 'VERTEX', {"local_translate_x": 0.3})]


def test_same_as_applied_transform():
    for scale in ((2, 2, 2), (2, 0.5, 1.5), (-2, 0.5, 1.5)):
        for kind, mode, values in CASES:
            if scale[0] < 0 and any(k.startswith(("local_translate_x", "local_scale", "local_rotate")) for k in values):
                continue        # a mirrored object mirrors its local X / Y (like Maya): only lengths compare
            a = _world(_node(kind, mode, values, scale, False))
            b = _world(_node(kind, mode, values, scale, True))
            assert len(a) == len(b) and _gap(a, b) < 1e-4, (scale, kind, values, len(a), len(b), _gap(a, b))
    bpy.ops.object.mode_set(mode='OBJECT')


def test_preview_matches_rebuild():
    """A drag moves the extruded points without a rebuild; on a scaled object they land where the rebuild puts them."""
    from importlib import import_module as im
    units = im(kit.MODULE + ".operators.units")
    for scale in ((2, 2, 2), (2, 0.5, 1.5)):
        ob = _node("FACE", 'FACE', {"local_translate_z": 0.1}, scale, False)
        ob_, rec = extrude.active(bpy.context)
        unit = units.maya_unit(bpy.context.scene)
        params = dict(rec.params, local_translate_z=0.4, local_translate_x=0.15, thickness=0.05)
        rebuild.preview(ob, rec, params, unit)
        assert rec.fast_preview, "the drag took the quick path"
        quick = _world(ob)
        assert extrude.set_params(bpy.context, local_translate_z=0.4, local_translate_x=0.15,
                                  thickness=0.05) == {'FINISHED'}
        full = _world(ob)
        assert _gap(quick, full) < 1e-4, (scale, _gap(quick, full))
    bpy.ops.object.mode_set(mode='OBJECT')


def test_manipulator_world_units():
    ob = _node("FACE", 'FACE', {"local_translate_z": 0.3}, (2, 0.5, 1.5), False)
    _ob, rec = extrude.active(bpy.context)
    centre, axes, k = manip.manip_frame(ob, rec)
    assert all(abs(x - 1.0) < 1e-6 for x in k), k
    # the arrow stands on the extruded faces: perpendicular to their world edges
    bm = bmesh.from_edit_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    mw = ob.matrix_world
    f = bm.faces[rec.cap_faces[0]]
    z = axes.col[2]
    for e in f.edges:
        d = (mw @ e.verts[1].co - mw @ e.verts[0].co).normalized()
        assert abs(d.dot(z)) < 1e-4, d.dot(z)
    bpy.ops.object.mode_set(mode='OBJECT')


def _along(scale, apply, values, edges=False):
    ec = import_module(kit.MODULE + ".operators.extrude_curve")
    cmaya = import_module(kit.MODULE + ".operators.curves_maya")
    units = import_module(kit.MODULE + ".operators.units")
    ob = _make(scale, apply, 'EDGE' if edges else 'FACE')
    bpy.ops.object.mode_set(mode='OBJECT')
    curve = cmaya.make_cv_curve(bpy.context, [(0.3, 0.2, 1.5), (0.8, 0.6, 2.4), (1.4, 0.4, 3.0), (2.2, -0.2, 3.3)], 3)
    curve.select_set(True)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(ob.data)
    assert ec.run(bpy.context, ob, bm, curve, units.maya_unit(bpy.context.scene), edges=edges, **values)
    return ob


def test_extrude_along_curve_world_shape():
    """Extrude along a curve on a scaled object = on the same object with its transform applied, like Maya."""
    for scale in ((2, 2, 2), (2, 0.5, 1.5)):
        for edges in (False, True):
            for values in ({"divisions": 4}, {"divisions": 4, "taper": 0.5, "twist": 30.0},
                           {"divisions": 4, "local_translate_z": 0.3, "thickness": 0.2}):
                a = _world(_along(scale, False, values, edges))
                b = _world(_along(scale, True, values, edges))
                assert len(a) == len(b) and _gap(a, b) < 1e-4, (scale, edges, values, _gap(a, b))
    bpy.ops.object.mode_set(mode='OBJECT')


def test_insert_edge_loop_equal_distance_world():
    """Insert Edge Loop with Equal distance on an object scaled per axis cuts where it cuts the same object with its
    scale applied (world lengths, like Maya); Relative distance is the same either way."""
    el = import_module(kit.MODULE + ".operators.edge_loops")

    def cut(scale, apply, position):
        if bpy.context.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        for ob in list(bpy.data.objects):
            bpy.data.objects.remove(ob)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=8, ring_count=6)
        ob = bpy.context.active_object
        ob.scale, ob.rotation_euler = scale, ROT
        if apply:
            bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        bpy.ops.object.mode_set(mode='EDIT')
        bm = bmesh.from_edit_mesh(ob.data)
        bm.edges.ensure_lookup_table()
        # a meridian edge next to the equator: its ring runs round the sphere, its edges all point differently
        new = el.insert_loops(bm, bm.edges[key], 0.3, position, matrix=None if apply else ob.matrix_world.to_3x3())
        assert new
        bmesh.update_edit_mesh(ob.data)
        return _world(ob)

    bpy.ops.mesh.primitive_uv_sphere_add(segments=8, ring_count=6)
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(bpy.context.active_object.data)
    bm.edges.ensure_lookup_table()
    key = next(e.index for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 0.2
               and min(abs(e.verts[0].co.z), abs(e.verts[1].co.z)) < 0.2)
    for scale in ((2, 0.5, 1.5), (1, 3, 0.5)):
        for position in ('EQUAL', 'RELATIVE'):
            a, b = cut(scale, False, position), cut(scale, True, position)
            assert len(a) == len(b) and _gap(a, b) < 1e-4, (scale, position, _gap(a, b))
    bpy.ops.object.mode_set(mode='OBJECT')


def test_transform_component_manipulator_world_units():
    """Transform Component on an object scaled per axis: its arrow stands on the picked faces in the world and one
    value unit is one world unit."""
    ob = _node("MOVE_F", 'FACE', {"local_translate_z": 0.3}, (2, 0.5, 1.5), False)
    _ob, rec = extrude.active(bpy.context)
    frame = manip.manip_frame(ob, rec)
    assert frame is not None
    _centre, axes, k = frame
    assert all(abs(x - 1.0) < 1e-6 for x in k), k
    bm = bmesh.from_edit_mesh(ob.data)
    mw = ob.matrix_world
    z = axes.col[2]
    picked = [f for f in bm.faces if f.select]
    assert picked
    for f in picked:
        for e in f.edges:
            d = (mw @ e.verts[1].co - mw @ e.verts[0].co).normalized()
            assert abs(d.dot(z)) < 1e-4, d.dot(z)
    bpy.ops.object.mode_set(mode='OBJECT')
