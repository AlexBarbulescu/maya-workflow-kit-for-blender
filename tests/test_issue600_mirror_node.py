"""#600: Mesh > Mirror leaves an editable polyMirror node, shows its In-View Editor at once, and its values act:
merge / bridge / loose borders, the automatic and custom merge threshold, offset, smoothing angle on the merged seam,
flip UVs, Mirror Plane Rotate; changing a value rebuilds the mirror from the mesh before it; the manipulator sits at
the mirror plane centre."""

from importlib import import_module

import bmesh
import bpy
from mathutils import Vector

import kit

units = import_module(kit.MODULE + ".operators.units")
extrude = import_module(kit.MODULE + ".operators.extrude")
poly_mirror = import_module(kit.MODULE + ".operators.poly_mirror")


def k():
    return units.maya_unit(bpy.context.scene)


def _clear():
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    extrude.RECORDS.clear()


def _link(name, bm):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    for o in bpy.context.scene.objects:
        o.select_set(o is ob)
    bpy.context.view_layer.objects.active = ob
    return ob


def half_cube():
    """A 1-unit cube with 2 x 2 faces a side, only its +X half kept (x from 0 to 0.5), with UVs."""
    bm = bmesh.new()
    bm.loops.layers.uv.new("map1")
    bmesh.ops.create_cube(bm, size=1.0 * k(), calc_uvs=True)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().x < -1e-6], context='FACES')
    return _link("pCube1", bm)


def roof():
    """One quad rising from the YZ plane: the mirror seam edge lies at x = 0, the two halves meet at about 53 deg."""
    bm = bmesh.new()
    s = k()
    vs = [bm.verts.new(Vector(c) * s) for c in ((0, -1, 0), (1, -1, 0.5), (1, 1, 0.5), (0, 1, 0))]
    bm.faces.new(vs)
    return _link("pPlane1", bm)


def xs(ob):
    return sorted({round(v.co.x / k(), 4) for v in ob.data.vertices})


def mirror(**kw):
    assert bpy.ops.allset.mirror(**kw) == {'FINISHED'}


def test_default_merges_and_shows_the_node():
    _clear()
    ob = half_cube()
    mirror()
    assert (len(ob.data.vertices), len(ob.data.polygons)) == (26, 24)
    assert xs(ob) == [-0.5, 0.0, 0.5]
    rec = extrude.object_record(ob)
    assert rec is not None and rec.spec is poly_mirror.MIRROR and rec.name == "polyMirror1", rec
    assert extrude.SHOWN.get("ob") == ob.name, "the In-View Editor shows the new node at once"


def test_offset_merge_meets_on_the_plane():
    _clear()
    ob = half_cube()
    mirror(offset=-0.2)
    assert len(ob.data.vertices) == 26 and xs(ob) == [-0.9, -0.2, 0.5], xs(ob)


def test_automatic_threshold_is_the_border_box():
    _clear()
    ob = half_cube()                 # border box 1 x 1: limit 1.0 apart
    mirror(offset=-0.49)
    assert len(ob.data.vertices) == 26
    _clear()
    ob = half_cube()
    mirror(offset=-0.51)
    assert len(ob.data.vertices) == 34 and xs(ob) == [-1.52, -1.02, 0.0, 0.5], xs(ob)


def test_custom_threshold():
    for limit, count in ((0.81, 26), (0.79, 34)):
        _clear()
        ob = half_cube()
        mirror(offset=-0.4, auto_threshold=False, threshold=limit)
        assert len(ob.data.vertices) == count, (limit, len(ob.data.vertices))


def test_bridge_and_loose_borders():
    _clear()
    ob = half_cube()
    mirror(border='BRIDGE')
    assert (len(ob.data.vertices), len(ob.data.polygons)) == (34, 32)
    _clear()
    ob = half_cube()
    mirror(border='BRIDGE', offset=-0.2)
    assert (len(ob.data.vertices), len(ob.data.polygons)) == (34, 32) and xs(ob) == [-0.9, -0.4, 0.0, 0.5]
    _clear()
    ob = half_cube()
    mirror(border='NONE')
    assert (len(ob.data.vertices), len(ob.data.polygons)) == (34, 24)


def _seam_sharp(ob):
    me = ob.data
    attr = me.attributes.get("sharp_edge")
    for e in me.edges:
        a, b = (me.vertices[i].co for i in e.vertices)
        if abs(a.x) < 1e-6 and abs(b.x) < 1e-6:
            return bool(attr.data[e.index].value) if attr else False
    raise AssertionError("no seam edge")


def test_smoothing_angle_on_the_merged_seam():
    for angle, sharp in ((30.0, True), (60.0, False)):
        _clear()
        ob = roof()
        mirror(smoothing_angle=angle)
        assert len(ob.data.polygons) == 2 and len(ob.data.vertices) == 6
        assert _seam_sharp(ob) is sharp, (angle, sharp)


def _copy_uvs(ob):
    me = ob.data
    uv = me.uv_layers.active.data
    out = []
    for p in me.polygons:
        if sum(me.vertices[i].co.x for i in p.vertices) / len(p.vertices) < -1e-6:
            out += [uv[i].uv.copy() for i in p.loop_indices]
    return out


def test_flip_uvs():
    _clear()
    ob = half_cube()
    mirror(border='NONE')
    plain = _copy_uvs(ob)
    lo_u, hi_u = min(u.x for u in plain), max(u.x for u in plain)
    lo_v, hi_v = min(u.y for u in plain), max(u.y for u in plain)
    for direction, fn in (('LOCAL_U', lambda u: (lo_u + hi_u - u.x, u.y)), ('LOCAL_V', lambda u: (u.x, lo_v + hi_v - u.y)),
                          ('WORLD_U', lambda u: (-u.x, u.y)), ('WORLD_V', lambda u: (u.x, -u.y))):
        _clear()
        ob = half_cube()
        mirror(border='NONE', flip_uvs=True, flip_uv_direction=direction)
        got = _copy_uvs(ob)
        assert len(got) == len(plain)
        for a, b in zip(got, plain):
            want = fn(b)
            assert abs(a.x - want[0]) < 1e-5 and abs(a.y - want[1]) < 1e-5, (direction, tuple(a), want)


def test_edit_rebuilds_from_the_mesh_before():
    _clear()
    ob = half_cube()
    mirror()
    assert extrude.set_params(bpy.context, offset=-0.2) == {'FINISHED'}
    assert len(ob.data.vertices) == 26 and xs(ob) == [-0.9, -0.2, 0.5], xs(ob)
    assert extrude.set_params(bpy.context, merge_mode=3) == {'FINISHED'}
    assert len(ob.data.vertices) == 34 and xs(ob) == [-0.9, -0.4, 0.0, 0.5], xs(ob)
    rec = extrude.object_record(ob)
    assert (rec.name.startswith("polyMirror"), round(rec.params["offset"], 5), rec.params["merge_mode"]) == (
        True, -0.2, 3), (rec.name, rec.params["offset"], rec.params["merge_mode"])


def test_combine_off_keeps_a_separate_copy():
    _clear()
    ob = half_cube()
    mirror(combine=False)
    meshes = sorted(o.name for o in bpy.context.scene.objects if o.type == 'MESH')
    assert len(meshes) == 2 and extrude.object_record(ob) is None, meshes


# --- Mirror Plane Rotate, the manipulator's centre, the Automatic threshold kept as a value ---------------------

def _rec(ob):
    return extrude.object_record(ob)


def test_automatic_threshold_is_kept_as_the_node_value():
    _clear()
    ob = half_cube()
    mirror()
    rec = _rec(ob)
    assert rec.params["threshold_type"] == 1 and abs(rec.params["merge_threshold"] - 1.0) < 1e-6, rec.params


def test_plane_rotate_rows_are_channel_box_rows_only():
    spec = poly_mirror.MIRROR
    rows = ("plane_rotate_x", "plane_rotate_y", "plane_rotate_z")
    assert all(f in spec.fields for f in rows) and not any(f in spec.view_fields for f in rows)
    assert [spec.labels[f] for f in rows] == ["Mirror Plane Rotate X", "Mirror Plane Rotate Y", "Mirror Plane Rotate Z"]
    _clear()
    ob = half_cube()
    mirror()
    assert all(_rec(ob).params.get(f, 0.0) == 0.0 for f in rows)
    assert extrude.set_params(bpy.context, plane_rotate_z=30.0) == {'FINISHED'}
    hist = bpy.context.window_manager.allset_history       # the Channel Box INPUTS rows of polyMirror1
    texts = [getattr(hist, f + "_text") for f in rows]
    assert [float(t) for t in texts] == [0.0, 0.0, 30.0], texts


def _points(ob):
    return [v.co / k() for v in ob.data.vertices]


def test_plane_rotate_about_an_in_plane_axis_is_a_tilted_reflection():
    """Axis X turned 30 deg about Z: the mesh is cut by the turned plane and the copy is its reflection there."""
    _clear()
    ob = half_cube()
    mirror(border='NONE')
    assert extrude.set_params(bpy.context, plane_rotate_z=30.0) == {'FINISHED'}
    n = Vector((0.8660254, 0.5, 0.0))
    pts = _points(ob)
    kept = [p for p in pts if p.dot(n) >= -1e-5]
    assert kept and len(kept) < len(pts)
    for p in pts:
        q = p - 2.0 * p.dot(n) * n
        assert any((q - o).length < 1e-4 for o in pts), (tuple(p), "has no mirror image")
    assert all(p.dot(n) >= -1e-5 or (p - 2.0 * p.dot(n) * n).dot(n) >= -1e-5 for p in pts)


def test_plane_rotate_x_on_axis_x_turns_the_copy_about_x():
    """Like Maya: with Axis X, Mirror Plane Rotate X turns the cut plane about Z (the other way) and spins the copy
    about X by twice the angle."""
    import math
    _clear()
    ob = half_cube()
    before = [p.copy() for p in _points(ob)]
    mirror(border='NONE', cut=False)
    assert extrude.set_params(bpy.context, plane_rotate_x=20.0) == {'FINISHED'}
    pts = _points(ob)
    assert len(pts) == 2 * 17, len(pts)
    c, s = math.cos(math.radians(40)), math.sin(math.radians(40))
    for p in before:
        q = Vector((-p.x, c * p.y - s * p.z, s * p.y + c * p.z))
        assert any((q - o).length < 1e-4 for o in pts), (tuple(p), tuple(q))
    _clear()
    ob = half_cube()
    mirror(border='NONE')
    assert extrude.set_params(bpy.context, plane_rotate_x=20.0) == {'FINISHED'}
    n = Vector((math.cos(math.radians(20)), -math.sin(math.radians(20)), 0.0))    # the kept side
    inv_y = Vector((0.0, c, s)), Vector((0.0, -s, c))       # turned back by 40 deg about X
    for p in _points(ob):
        back = Vector((-p.x, inv_y[0].dot(p), inv_y[1].dot(p)))     # the copy's own source point
        assert p.dot(n) >= -1e-5 or back.dot(n) >= -1e-5, tuple(p)


def test_merge_with_a_turned_plane_meets_half_way():
    """Border vertices closer to their turned copy than the threshold meet half way between them."""
    for limit, count in ((0.4, 30), (0.5, 26), (0.3, 34)):
        _clear()
        ob = half_cube()
        mirror(cut=False, auto_threshold=False, threshold=limit)
        assert extrude.set_params(bpy.context, plane_rotate_x=20.0) == {'FINISHED'}
        assert len(ob.data.vertices) == count, (limit, len(ob.data.vertices))
    _clear()
    ob = half_cube()
    mirror(cut=False, auto_threshold=False, threshold=0.4)
    extrude.set_params(bpy.context, plane_rotate_x=20.0)
    import math
    c, s = math.cos(math.radians(40)), math.sin(math.radians(40))
    p = Vector((0.0, 0.5, 0.0))                          # an edge middle of the open side
    q = Vector((0.0, c * 0.5, s * 0.5))
    mid = (p + q) / 2
    assert any((o - mid).length < 1e-4 for o in _points(ob)), tuple(mid)


def test_manipulator_sits_at_the_mirror_plane_centre():
    _clear()
    ob = half_cube()
    ob.location = (0.0, 2.0 * k(), 1.0 * k())
    mirror(offset=0.25)                 # World: the plane centre is on the X axis
    rec = _rec(ob)
    centre, axes, arrow = poly_mirror.ring_frame(ob, rec)
    assert (centre / k() - Vector((0.25, 0.0, 0.0))).length < 1e-5, tuple(centre)
    assert (arrow - Vector((1.0, 0.0, 0.0))).length < 1e-6
    _clear()
    ob = half_cube()
    mirror()
    assert extrude.set_params(bpy.context, plane_rotate_y=30.0) == {'FINISHED'}
    rec = _rec(ob)
    centre, axes, arrow = poly_mirror.ring_frame(ob, rec)
    assert (arrow - Vector((0.8660254, 0.0, -0.5))).length < 1e-5, tuple(arrow)        # turned with the plane
    _clear()
    ob = half_cube()
    ob.location = (0.0, 2.0 * k(), 1.0 * k())
    mirror(position='BOUNDING_BOX')     # the side of the box the copy goes to, the box's middle otherwise
    centre, _axes, _arrow = poly_mirror.ring_frame(ob, _rec(ob))
    assert (centre / k() - Vector((0.0, 2.0, 1.0))).length < 1e-5, tuple(centre)


def test_every_recorded_node_has_channel_box_rows():
    """Channel Box INPUTS shows a value field for every row of every kit node (polyMirror among them)."""
    hist = bpy.context.window_manager.allset_history
    names = {p.identifier for p in hist.bl_rna.properties}
    missing = {spec.node: [f for f in spec.fields if f + "_text" not in names] for spec in extrude.SPECS.values()}
    assert not any(missing.values()), {k: v for k, v in missing.items() if v}


def test_plane_center_moves_the_plane_along_its_axis_only():
    """Mirror Plane Center: its value on the mirror axis moves the plane like Offset; the other two don't move it."""
    _clear()
    ob = half_cube()
    mirror()
    rec = _rec(ob)
    assert all(rec.params.get(f, 0.0) == 0.0 for f in poly_mirror.CENTER), rec.params
    assert extrude.set_params(bpy.context, plane_center_x=-0.2) == {'FINISHED'}
    assert len(ob.data.vertices) == 26 and xs(ob) == [-0.9, -0.2, 0.5], xs(ob)
    before = sorted(tuple(round(c, 4) for c in p) for p in _points(ob))
    assert extrude.set_params(bpy.context, plane_center_y=0.7, plane_center_z=-0.3) == {'FINISHED'}
    assert sorted(tuple(round(c, 4) for c in p) for p in _points(ob)) == before
    hist = bpy.context.window_manager.allset_history
    assert [float(getattr(hist, f + "_text")) for f in poly_mirror.CENTER] == [-0.2, 0.7, -0.3]
