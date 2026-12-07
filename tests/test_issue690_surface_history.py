"""#690: Surfaces > Revolve / Loft / Extrude / Birail 1 / Boundary keep construction history like Maya: moving a CV
of an input curve (in Object or Edit Mode) or the curve itself reshapes the surface; points moved on the result keep
their offset; a result moved away stays where it was put; deleting an input curve ends the history and leaves the
surface; a copy has no history."""

import json
from importlib import import_module

import bpy
from mathutils import Matrix, Vector

import kit

smaya = import_module(kit.MODULE + ".operators.surfaces_maya")
cmaya = import_module(kit.MODULE + ".operators.curves_maya")


def _fresh():
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    for d in list(bpy.data.curves):
        bpy.data.curves.remove(d)
    smaya._pending.clear()


def _curve(name, pts, degree=3):
    n = len(pts)
    if degree == 1:
        knots = [float(i) for i in range(n)]
    else:
        knots = [0.0] * 3 + [float(i) for i in range(1, n - 3)] + [float(n - 3)] * 3
    mc = cmaya.MCurve([tuple(p) for p in pts], knots, degree, None, False)
    data_ = bpy.data.curves.new(name, 'CURVE')
    data_.dimensions = '3D'
    cmaya.write_spline(data_, mc)
    ob = bpy.data.objects.new(name, data_)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _select(obs):
    for o in bpy.context.scene.objects:
        o.select_set(False)
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[-1]


def _result(prefix):
    obs = [o for o in bpy.data.objects if o.type == 'SURFACE' and o.name.startswith(prefix)]
    assert len(obs) == 1, [o.name for o in bpy.data.objects]
    return obs[0]


def _expected(ob):
    """The points a fresh build from the current curves gives (object space of the result)."""
    rec = smaya.surface_history(ob)
    curves = [bpy.data.objects[n] for n in rec["curves"]]
    s = smaya._clamp_degrees(smaya.BUILDERS[rec["op"]](curves, rec["opts"]))
    return [Vector(p) for row in smaya.sm.blender_grid(s)["rows"] for p in row]


def _points(ob):
    return [Vector(p.co[:3]) for p in ob.data.splines[0].points]


def _err(ob):
    exp, got = _expected(ob), _points(ob)
    assert len(exp) == len(got), (len(exp), len(got))
    return max((a - b).length for a, b in zip(exp, got))


def _move_cv(curve, i, d):
    sp = curve.data.splines[0]
    p = sp.points[i]
    p.co = (*(Vector(p.co[:3]) + Vector(d)), p.co[3])
    curve.data.update_tag()


def _settle(name):
    bpy.context.view_layer.update()
    assert name in smaya._pending, smaya._pending       # the depsgraph handler noticed the input curve
    smaya._tick()


PROFILE = [(1.0, 0.0, 0.0), (2.0, 0.0, 1.0), (1.5, 0.0, 2.0), (1.0, 0.0, 3.0), (2.0, 0.0, 4.0)]


def _revolve():
    _fresh()
    c = _curve("profile", PROFILE)
    _select([c])
    assert bpy.ops.allset.revolve() == {'FINISHED'}
    s = _result("revolvedSurface")
    assert smaya.surface_history(s)["curves"] == ["profile"]
    return c, s


def test_revolve_follows_a_cv_move():
    c, s = _revolve()
    before = _points(s)
    _move_cv(c, 1, (1.0, 0.0, 0.0))
    _settle("profile")
    moved = max((a - b).length for a, b in zip(before, _points(s)))
    assert moved > 0.5, moved
    assert _err(s) < 1e-5, _err(s)
    # the kit record follows too: later Surfaces commands read the rebuilt surface
    rec = json.loads(s.data[smaya.KEY])
    assert rec["sig"] == smaya._signature(s.data.splines[0])


def test_revolve_follows_the_curve_object():
    c, s = _revolve()
    c.location = (0.0, 0.0, 2.0)
    c.rotation_euler = (0.0, 0.3, 0.0)
    _settle("profile")
    assert _err(s) < 1e-5, _err(s)
    zs = [p.z for p in _points(s)]
    assert min(zs) > 1.0, min(zs)


def test_revolve_follows_edit_mode_cv_moves():
    c, s = _revolve()
    bpy.context.view_layer.objects.active = c
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        p = c.data.splines[0].points[2]
        p.co = (p.co[0] + 1.0, p.co[1], p.co[2], p.co[3])
        c.data.update_tag()
        _settle("profile")
        assert c.mode == 'EDIT'
        assert _err(s) < 1e-5, _err(s)
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')


def test_result_moved_away_stays_put():
    c, s = _revolve()
    s.location = (10.0, 0.0, 0.0)
    bpy.context.view_layer.update()
    _move_cv(c, 1, (0.5, 0.0, 0.0))
    _settle("profile")
    assert tuple(s.location) == (10.0, 0.0, 0.0)
    assert _err(s) < 1e-5, _err(s)        # object-space points = the fresh build: the result keeps its offset


def test_points_moved_on_the_result_keep_their_offset():
    c, s = _revolve()
    sp = s.data.splines[0]
    sp.points[7].co = (sp.points[7].co[0], sp.points[7].co[1], sp.points[7].co[2] + 0.75, 1.0)
    _move_cv(c, 3, (0.5, 0.0, 0.0))
    _settle("profile")
    exp, got = _expected(s), _points(s)
    off = [(g - e) for e, g in zip(exp, got)]
    assert (off[7] - Vector((0.0, 0.0, 0.75))).length < 1e-4, off[7]
    assert max(o.length for i, o in enumerate(off) if i != 7) < 1e-5
    assert smaya.surface_history(s) is not None
    assert smaya.KEY not in s.data          # the points are no longer the kit's own: read back from the grid


def test_new_point_count_rebuilds_the_spline():
    c, s = _revolve()
    n0 = len(s.data.splines[0].points)
    sp = c.data.splines[0]
    pts = [tuple(p.co[:3]) for p in sp.points]
    c.data.splines.remove(sp)
    mc = cmaya.MCurve(pts + [(1.0, 0.0, 5.0)], [0.0] * 3 + [1.0, 2.0, 3.0] + [3.0] * 3, 3, None, False)
    cmaya.write_spline(c.data, mc)
    c.data.update_tag()
    _settle("profile")
    assert len(s.data.splines[0].points) > n0
    assert _err(s) < 1e-5, _err(s)


def test_deleting_the_curve_ends_the_history():
    c, s = _revolve()
    pts = _points(s)
    bpy.data.objects.remove(c)
    smaya.refresh_surfaces(bpy.context.scene, {"profile"})
    assert smaya.SURF_KEY not in s
    assert max((a - b).length for a, b in zip(pts, _points(s))) == 0.0


def test_duplicate_has_no_history():
    dup = import_module(kit.MODULE + ".operators.duplicate")
    _c, s = _revolve()
    copy = s.copy()
    bpy.context.scene.collection.objects.link(copy)
    dup._history_records(copy)
    assert smaya.SURF_KEY not in copy and smaya.SURF_KEY in s


def test_loft_extrude_birail_boundary_follow():
    cases = []
    _fresh()
    a = _curve("la", [(0, 0, 0), (1, 1, 0), (2, 0, 0), (3, 1, 0)])
    b = _curve("lb", [(0, 0, 2), (1, 1, 2), (2, 0, 2), (3, 1, 2)])
    _select([a, b])
    assert bpy.ops.allset.loft() == {'FINISHED'}
    cases.append((_result("loftedSurface"), b, 1))

    p = _curve("xp", [(0.3, 0, 0), (0, 0.3, 0), (-0.3, 0, 0), (0, -0.3, 0), (0.3, 0, 0)], degree=1)
    path = _curve("xpath", [(0, 0, 0), (0, 0, 1), (1, 0, 2), (2, 0, 3)])
    _select([p, path])
    assert bpy.ops.allset.surface_extrude() == {'FINISHED'}
    cases.append((_result("extrudedSurface"), path, 3))

    pr = _curve("bprof", [(0, 0, 0), (0, 0, 1)], degree=1)
    r1 = _curve("brail1", [(0, 0, 0), (1, 0, 0), (2, 0.5, 0), (3, 0, 0)])
    r2 = _curve("brail2", [(0, 0, 1), (1, 0, 1), (2, -0.5, 1), (3, 0, 1)])
    _select([pr, r1, r2])
    assert bpy.ops.allset.birail1() == {'FINISHED'}
    cases.append((_result("singleProfileBirailSurface"), r1, 2))

    e = [_curve("e0", [(0, 0, 0), (1, 0, 0)], 1), _curve("e1", [(1, 0, 0), (1, 1, 0)], 1),
         _curve("e2", [(1, 1, 0), (0, 1, 0)], 1), _curve("e3", [(0, 1, 0), (0, 0, 0)], 1)]
    _select(e)
    assert bpy.ops.allset.surface_boundary() == {'FINISHED'}
    cases.append((_result("boundarySurface"), e[1], None))

    for res, curve, cv in cases:
        before = _points(res)
        if cv is None:           # boundary: move the whole side curve (its ends stay on the corners' line)
            curve.location = (0.5, 0.0, 0.0)
        else:
            _move_cv(curve, cv, (0.0, 0.4, 0.3))
        _settle(curve.name)
        moved = max((x - y).length for x, y in zip(before, _points(res)))
        assert moved > 0.1, (res.name, moved)
        assert _err(res) < 1e-5, (res.name, _err(res))


def test_record_is_valid_json_with_world_options():
    c, s = _revolve()
    rec = json.loads(s[smaya.SURF_KEY])
    assert rec["op"] == "revolve" and len(rec["opts"]["pivot"]) == 3
    assert Matrix.Identity(4) == s.matrix_world


def test_planar_follows_points_and_transform():
    _fresh()
    bpy.ops.curve.primitive_bezier_circle_add(radius=1.0)
    c = bpy.context.active_object
    c.name = "pc"
    _select([c])
    assert bpy.ops.allset.surface_planar() == {'FINISHED'}
    r = next(o for o in bpy.data.objects if o.name.startswith("planarTrimmedSurface"))
    assert smaya.surface_history(r)["op"] == "planar"
    p = c.data.splines[0].bezier_points[0]
    p.co = (p.co[0] + 0.5, p.co[1], p.co[2])
    c.data.update_tag()
    _settle("pc")
    q = r.data.splines[0].bezier_points[0]
    assert (Vector(q.co) - Vector(p.co)).length < 1e-6, (tuple(q.co), tuple(p.co))
    c.location = (0.0, 0.0, 3.0)
    _settle("pc")
    assert (r.matrix_world.translation - Vector((0.0, 0.0, 3.0))).length < 1e-6
    r.location.x += 5.0              # the result moved away keeps its offset
    bpy.context.view_layer.update()
    c.location = (0.0, 0.0, 4.0)
    _settle("pc")
    assert (r.matrix_world.translation - Vector((5.0, 0.0, 4.0))).length < 1e-6, tuple(r.matrix_world.translation)


def test_renamed_curve_keeps_the_history():
    c, s = _revolve()
    c.name = "vaseProfile"
    _move_cv(c, 1, (0.7, 0.0, 0.0))
    _settle("vaseProfile")
    assert smaya.surface_history(s)["curves"] == ["vaseProfile"]
    assert _err(s) < 1e-5, _err(s)
    # a kit copy of the curve is a new input-less curve: moving it leaves the surface alone
    dup = import_module(kit.MODULE + ".operators.duplicate")
    copy = c.copy()
    copy.data = c.data.copy()
    bpy.context.scene.collection.objects.link(copy)
    dup._history_records(copy)
    assert smaya.INPUT_ID not in copy
