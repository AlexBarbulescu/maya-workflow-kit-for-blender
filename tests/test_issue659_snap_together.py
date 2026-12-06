"""#659: Snap Together Tool picking rules, guide curve, snap maths, face centres and its option box."""

import math
from importlib import import_module

import bpy
from mathutils import Matrix, Vector

import kit

st = import_module(kit.MODULE + ".operators.snap_together")


def test_pick_rules():
    a, b, c = object(), object(), object()
    p = [None, None]
    p = st.pick(p, (a, 1))
    assert p == [(a, 1), None]
    p = st.pick(p, (a, 2))                     # the first object again: its point is picked again
    assert p == [(a, 2), None]
    p = st.pick(p, (b, 3))                     # another object: the target point
    assert p == [(a, 2), (b, 3)]
    p = st.pick(p, (b, 4))
    assert p == [(a, 2), (b, 4)]
    p = st.pick(p, (c, 5))                     # a third object: the target point again
    assert p == [(a, 2), (c, 5)]
    p = st.pick(p, (a, 6))
    assert p == [(a, 6), (c, 5)]


def test_matrix_moves_and_turns():
    p0, n0 = Vector((-3.0, 2.0, 0.0)), Vector((0.0, 1.0, 0.0))
    p1, n1 = Vector((2.0, 2.3, 1.7)), Vector((-0.44, 0.23, 0.87)).normalized()
    m = st.snap_together_matrix(p0, n0, p1, n1)
    assert (m @ p0 - p1).length < 1e-6
    assert ((m.to_3x3() @ n0) + n1).length < 1e-6            # the normals face each other
    # the shortest turn: the axis of the turn is perpendicular to both normals
    axis = m.to_quaternion().axis
    assert abs(axis.dot(n0)) < 1e-6 and abs(axis.dot(n1)) < 1e-6
    t = st.snap_together_matrix(p0, n0, p1, n1, orient=False)
    assert (t @ p0 - p1).length < 1e-6 and t.to_3x3() == Matrix.Identity(3)


def test_guide_curve_leaves_and_arrives_along_the_normals():
    p0, n0 = Vector((0.0, 0.0, 0.0)), Vector((0.0, 0.0, 1.0))
    p1, n1 = Vector((4.0, 0.0, 0.0)), Vector((0.0, -1.0, 0.0))
    pts = st.guide_curve(p0, n0, p1, n1)
    assert (pts[0] - p0).length < 1e-9 and (pts[-1] - p1).length < 1e-9
    assert (pts[1] - pts[0]).normalized().dot(n0) > 0.99
    assert (pts[-1] - pts[-2]).normalized().dot(-n1) > 0.99


def test_dashes_alternate():
    line = st._dashes([Vector((0.0, 0.0)), Vector((30.0, 0.0))])
    starts = [line[i].__getitem__(0) for i in range(0, len(line), 2)]
    assert len(line) % 2 == 0 and starts[:3] == [0.0, 2 * st.DASH_PX, 4 * st.DASH_PX], line


def test_face_centre_of_a_hit_face():
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(1.0, 2.0, 3.0))
    ob = bpy.context.active_object
    ob.rotation_euler = (0.0, 0.0, math.radians(30.0))
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ok, loc, normal, index, ob_eval, mw = bpy.context.scene.ray_cast(dg, Vector((1.3, 2.2, 10.0)),
                                                                     Vector((0.0, 0.0, -1.0)))
    assert ok and ob_eval.original == ob
    centre = st._face_centre(ob_eval, index, mw)
    assert (centre - Vector((1.0, 2.0, 4.0))).length < 1e-6, centre


def test_option_box_is_the_tool_settings():
    ow = import_module(kit.MODULE + ".operators.option_windows")
    w = ow.find_path("Modify/Snap Together Tool")
    assert w is not None and w.key == "snap_together_tool", w
    assert [f.name for f in w.fields] == ["mode", "snap_polygon_face"]
    assert w.defaults() == {"mode": "Move and rotate object(s)", "snap_polygon_face": False}
    assert hasattr(bpy.ops.allset, "opt_snap_together_tool")
    props = bpy.ops.allset.snap_together.get_rna_type().properties
    assert props["mode"].default == 'MOVE_ROTATE' and props["snap_polygon_face"].default is False
