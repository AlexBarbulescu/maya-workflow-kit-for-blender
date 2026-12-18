"""#655 polyExtrudeFace / polyExtrudeEdge / polyChipOff attributes that change the mesh, like Maya's: Pivot (what
Rotate / Scale turn and scale about, world space; the command starts it at the centre of the picked components),
Local Direction (what the local X axis follows; along the normal: Maya world Z, then Maya world Y), Smoothing
Angle (the extrusion's edges are hard where their faces meet at that angle or more), the edge extrusion's
Translate / Rotate / Scale and Local Translate / Rotate / Scale, and polyChipOff's Duplicate (off = the faces leave
the mesh, like Extract). Every one is a Channel Box row and an editable In-View row."""

import math
from importlib import import_module

import bmesh
import bpy
from mathutils import Euler, Vector

import kit


def _mod(name):
    return import_module(kit.MODULE + name)


extrude = _mod(".operators.extrude")
units = _mod(".operators.units")
in_view = _mod(".ui.in_view")
pins = _mod(".ui.in_view_pins")
cb_model_node = _mod(".ui.cb_model_node")


def _clear():
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    extrude.clear()
    extrude.SHOWN.clear()
    pins.forget_all()


def _cube(cuts=0, mode='FACE'):
    _clear()
    bpy.ops.mesh.primitive_cube_add(size=2.0)
    ob = bpy.context.active_object
    bpy.ops.object.mode_set(mode='EDIT')
    if cuts:
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.subdivide(number_cuts=cuts)
    bpy.ops.mesh.select_mode(type=mode)
    bpy.ops.mesh.select_all(action='DESELECT')
    return ob


def _pick_faces(ob, test):
    bm = bmesh.from_edit_mesh(ob.data)
    for f in bm.faces:
        f.select_set(bool(test(f)))
    bmesh.update_edit_mesh(ob.data)


def _extrude(ob, test, **kw):
    _pick_faces(ob, test)
    assert bpy.ops.allset.extrude(**kw) == {'FINISHED'}
    return extrude.current(ob)


def _points(ob):
    bm = bmesh.from_edit_mesh(ob.data)
    return [v.co.copy() for v in bm.verts]


def _caps(ob):
    bm = bmesh.from_edit_mesh(ob.data)
    return [v.co.copy() for f in bm.faces if f.select for v in f.verts]


def _u():
    return units.maya_unit(bpy.context.scene)


def _close(a, b, tol=1e-4):
    return (Vector(a) - Vector(b)).length < tol


def test_rows_edit_and_are_channel_box_rows():
    ob = _cube()
    rec = _extrude(ob, lambda f: f.normal.z > 0.9, local_translate_z=1.0)
    fields = ("pivot_x", "pivot_y", "pivot_z", "local_direction_x", "local_direction_y", "local_direction_z",
              "smoothing_angle")
    for field in fields:
        assert field in rec.params and field in rec.spec.fields, field
        assert pins.extra(rec, field) is None and not in_view.greyed(rec, field), field
        assert field in cb_model_node.ALL_FIELDS, field
    assert in_view.greyed(rec, "random"), "Random isn't computed: shown greyed"
    # the command's Pivot = the centre of the picked faces (world space, Maya units)
    assert _close([rec.params[f] for f in extrude.PIVOT], Vector((0.0, 0.0, 1.0)) / _u())
    assert rec.start_values == {f: rec.params[f] for f in extrude.PIVOT}


def test_rotate_turns_about_the_pivot():
    ob = _cube()
    _extrude(ob, lambda f: f.normal.z > 0.9)
    u = _u()
    before = sorted(_caps(ob), key=tuple)
    pivot = Vector((0.5, -0.25, 3.0))
    assert extrude.set_params(bpy.context, rotate_x=90.0, pivot_x=pivot.x, pivot_y=pivot.y,
                              pivot_z=pivot.z) == {'FINISHED'}
    turn = Euler((math.radians(90.0), 0.0, 0.0), 'XYZ').to_matrix()
    want = sorted((pivot * u + turn @ (p - pivot * u) for p in before), key=tuple)
    got = sorted(_caps(ob), key=tuple)
    assert all(_close(a, b) for a, b in zip(got, want)), (got, want)
    # Scale scales about it too
    assert extrude.set_params(bpy.context, rotate_x=0.0, scale_x=2.0) == {'FINISHED'}
    got = sorted(_caps(ob), key=tuple)
    want = sorted((Vector((pivot.x * u + (p.x - pivot.x * u) * 2.0, p.y, p.z)) for p in before), key=tuple)
    assert all(_close(a, b) for a, b in zip(got, want)), (got, want)
    # Reset Attribute gives Pivot the command's start value back
    rec = extrude.current(ob)
    assert pins.start_value(rec, "pivot_x") == rec.start_values["pivot_x"]


def test_local_direction_sets_the_local_x_axis():
    def moved(test, **values):
        ob = _cube()
        _extrude(ob, test)
        before = _caps(ob)
        assert extrude.set_params(bpy.context, local_translate_x=1.0, **values) == {'FINISHED'}
        after = _caps(ob)
        d = (sum(after, Vector()) - sum(before, Vector())) / len(before) / _u()
        return d
    top = lambda f: f.normal.z > 0.9          # noqa: E731
    front = lambda f: f.normal.y < -0.9       # noqa: E731
    assert _close(moved(top), (1, 0, 0))
    assert _close(moved(top, local_direction_x=0.0, local_direction_y=1.0), (0, 1, 0))
    assert _close(moved(top, local_direction_x=1.0, local_direction_y=1.0), (2 ** -0.5, 2 ** -0.5, 0))
    # along the normal: Maya world Z (Blender -Y) projected into the face
    assert _close(moved(top, local_direction_x=0.0, local_direction_z=1.0), (0, -1, 0))
    # Maya world Z along the normal too: Maya world Y (Blender Z)
    assert _close(moved(front, local_direction_x=0.0, local_direction_y=-1.0), (0, 0, 1))
    # no direction counts as world X
    assert _close(moved(top, local_direction_x=0.0), (1, 0, 0))


def _side_edges_hard(ob):
    bm = bmesh.from_edit_mesh(ob.data)
    sides = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 1e-4 and e.verts[0].co.z > 0.99 - 1e-4
             and e.verts[1].co.z > 0.99 - 1e-4]
    return sides, [not e.smooth for e in sides]


def test_smoothing_angle_sets_the_new_edges_hard_or_soft():
    ob = _cube()
    for e in bmesh.from_edit_mesh(ob.data).edges:
        e.smooth = True
    _extrude(ob, lambda f: f.normal.z > 0.9, local_translate_z=0.5)
    sides, hard = _side_edges_hard(ob)
    assert len(sides) == 4 and all(hard), "the sides meet at 90 degrees: hard at 30"
    bm = bmesh.from_edit_mesh(ob.data)
    caps = [e for e in bm.edges if all(v.co.z > 1.0 + 0.5 * _u() - 1e-4 for v in e.verts)]
    assert caps and all(not e.smooth for e in caps)
    assert extrude.set_params(bpy.context, smoothing_angle=120.0) == {'FINISHED'}
    sides, hard = _side_edges_hard(ob)
    assert len(sides) == 4 and not any(hard), "under 120 degrees: soft"
    # the old edges the extrusion starts from (the side faces go on flat from them) are soft at any angle
    bm = bmesh.from_edit_mesh(ob.data)
    ring = [e for e in bm.edges if all(abs(v.co.z - 1.0) < 1e-4 for v in e.verts)]
    assert len(ring) == 4 and all(e.smooth for e in ring)
    # a drag of Local Translate Z (vertices only) keeps the rule: zero length = faces of no area = hard
    rec = extrude.current(ob)
    assert in_view.commit(bpy.context, rec, {"local_translate_z": 0.0, "smoothing_angle": 30.0}) == {'FINISHED'}
    bm = bmesh.from_edit_mesh(ob.data)
    assert sum(1 for e in bm.edges if not e.smooth) >= 8


def test_edge_extrude_transforms():
    ob = _cube(mode='EDGE')
    bm = bmesh.from_edit_mesh(ob.data)
    top_front = [e for e in bm.edges if all(v.co.z > 0.99 and v.co.y < -0.99 for v in e.verts)]
    assert len(top_front) == 1
    for e in bm.edges:
        e.select_set(e is top_front[0])
    bmesh.update_edit_mesh(ob.data)
    assert bpy.ops.allset.extrude() == {'FINISHED'}
    rec = extrude.current(ob)
    assert rec.spec.node == "polyExtrudeEdge"
    u = _u()
    fields = ("translate_x", "rotate_x", "scale_x", "pivot_x", "local_translate_x", "local_translate_y",
              "local_direction_x", "local_rotate_x", "local_scale_x", "smoothing_angle")
    for field in fields:
        assert field in rec.params and pins.extra(rec, field) is None and not in_view.greyed(rec, field), field
    # the command's Pivot = the centre of the edge
    assert _close([rec.params[f] for f in extrude.PIVOT], Vector((0.0, -1.0, 1.0)) / u)

    def new_points():
        bm = bmesh.from_edit_mesh(ob.data)
        return sorted((v.co.copy() for v in bm.verts if v.select), key=tuple)
    base = new_points()
    assert len(base) == 2
    assert extrude.set_params(bpy.context, translate_z=1.0) == {'FINISHED'}
    assert all(_close(a, b + Vector((0, 0, u))) for a, b in zip(new_points(), base))
    # Local Translate X runs along the edge, Local Scale X scales it about its middle
    assert extrude.set_params(bpy.context, translate_z=0.0, local_translate_x=0.5) == {'FINISHED'}
    moved = new_points()
    assert all(abs(abs(a.x - b.x) - 0.5 * u) < 1e-4 for a, b in zip(moved, base))
    assert extrude.set_params(bpy.context, local_translate_x=0.0, local_scale_x=2.0) == {'FINISHED'}
    xs = sorted(v.x for v in new_points())
    assert abs(xs[0] + 2.0) < 1e-4 and abs(xs[1] - 2.0) < 1e-4, xs
    # Local Rotate Z turns it about its middle in the plane of its normal
    assert extrude.set_params(bpy.context, local_scale_x=1.0, local_rotate_z=90.0) == {'FINISHED'}
    pts = new_points()
    assert abs(pts[0].x) < 1e-4 and abs(pts[1].x) < 1e-4 and abs((pts[0] - pts[1]).length - 2.0) < 1e-4
    # Rotate turns about the Pivot (world)
    assert extrude.set_params(bpy.context, local_rotate_z=0.0, rotate_z=90.0) == {'FINISHED'}
    pts = new_points()
    assert all(abs(p.x) < 1e-4 for p in pts) and abs(abs(pts[0].y - pts[1].y) - 2.0) < 1e-4, pts


def test_duplicate_switch():
    ob = _cube(cuts=1)
    _pick_faces(ob, lambda f: f.normal.z > 0.9 and f.calc_center_median().x > 0)
    count = len(bmesh.from_edit_mesh(ob.data).faces)
    assert bpy.ops.allset.duplicate_face(separate=False) == {'FINISHED'}
    rec = extrude.current(ob)
    assert rec.params["duplicate"] is True and not in_view.greyed(rec, "duplicate")
    assert len(bmesh.from_edit_mesh(ob.data).faces) == count + 2
    assert extrude.set_params(bpy.context, duplicate=False, local_translate_z=1.0) == {'FINISHED'}
    bm = bmesh.from_edit_mesh(ob.data)
    assert len(bm.faces) == count, "Duplicate off: the faces leave the mesh"
    assert extrude.set_params(bpy.context, duplicate=True) == {'FINISHED'}
    assert len(bmesh.from_edit_mesh(ob.data).faces) == count + 2
    # Extract's node starts with Duplicate off and switches the same way
    ob = _cube(cuts=1)
    _pick_faces(ob, lambda f: f.normal.z > 0.9 and f.calc_center_median().x > 0)
    assert bpy.ops.allset.extract(separate=False) == {'FINISHED'}
    rec = extrude.current(ob)
    assert rec.params["duplicate"] is False and not in_view.greyed(rec, "duplicate")
    assert extrude.set_params(bpy.context, duplicate=True) == {'FINISHED'}
    assert len(bmesh.from_edit_mesh(ob.data).faces) == count + 2


def test_extract_separate_selection_and_one_piece():
    """Like Maya: after Extract the rest of the mesh is selected with the extracted piece (the piece active); a mesh
    the cut leaves in one piece is not separated and stays in face mode with its faces selected."""
    ob = _cube()
    _pick_faces(ob, lambda f: f.normal.z > 0.9)
    assert bpy.ops.allset.extract() == {'FINISHED'}
    assert bpy.context.mode == 'OBJECT'
    act = bpy.context.view_layer.objects.active
    assert act is not None and len(act.data.polygons) == 1, "the extracted face is the active object"
    rest = [o for o in act.parent.children if o is not act]
    assert len(rest) == 1 and len(rest[0].data.polygons) == 5 and rest[0].select_get() and act.select_get()
    assert act.parent.type == 'EMPTY' and not act.parent.select_get()
    # every face picked: one piece, nothing separated
    ob = _cube()
    _pick_faces(ob, lambda f: True)
    assert bpy.ops.allset.extract() == {'FINISHED'}
    assert bpy.context.mode == 'EDIT_MESH' and bpy.context.object is ob
    bm = bmesh.from_edit_mesh(ob.data)
    assert len(bm.faces) == 6 and all(f.select for f in bm.faces)
    assert ob.parent is None and extrude.current(ob) is not None, "the Extract node is kept, like Maya"


def test_chip_pivot_and_direction():
    ob = _cube()
    _pick_faces(ob, lambda f: f.normal.z > 0.9)
    assert bpy.ops.allset.duplicate_face(separate=False) == {'FINISHED'}
    rec = extrude.current(ob)
    u = _u()
    assert _close([rec.params[f] for f in extrude.PIVOT], Vector((0.0, 0.0, 1.0)) / u)
    before = sorted(_caps(ob), key=tuple)
    assert extrude.set_params(bpy.context, local_direction_x=0.0, local_direction_y=1.0,
                              local_translate_x=1.0) == {'FINISHED'}
    assert all(_close(a, b + Vector((0, u, 0))) for a, b in zip(sorted(_caps(ob), key=tuple), before))
    assert extrude.set_params(bpy.context, local_translate_x=0.0, scale_x=2.0, pivot_x=1.0 / u) == {'FINISHED'}
    xs = sorted(p.x for p in _caps(ob))
    assert abs(xs[0] + 3.0) < 1e-4 and abs(xs[-1] - 1.0) < 1e-4, xs


def test_values_that_leave_the_mesh_stay_greyed():
    """Local Center, Twist / Taper without a curve, Reverse All Faces leave Maya's mesh as it is: they show their
    start value greyed out (a value that moves nothing couldn't be told apart after Ctrl+Z)."""
    ob = _cube()
    rec = _extrude(ob, lambda f: f.normal.z > 0.9, local_translate_z=1.0)
    for field in ("local_center", "twist", "taper", "reverse_all_faces", "random"):
        assert pins.extra(rec, field) is not None and in_view.greyed(rec, field), field
