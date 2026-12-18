"""Mesh > Transfer Attributes (#554), like Maya: the last selected mesh takes vertex normals / positions / UV sets /
color sets from the other selected meshes, live. Start values: Vertex position Off, Vertex normal Off, UV Sets All,
Color Sets All, World, Closest to point. With Vertex normal On a hard-edged cube takes the smooth normals of a sphere
around it: one normal per vertex, the sphere's normal at the closest point."""

import bpy
from mathutils import Vector


def _scene():
    if bpy.context.active_object is not None and bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=20, radius=1.0)
    src = bpy.context.active_object
    src.name = "src"
    bpy.ops.object.shade_smooth()
    bpy.ops.mesh.primitive_cube_add(size=1.4)
    dst = bpy.context.active_object
    dst.name = "dst"
    bpy.ops.object.shade_flat()
    src.select_set(True)
    dst.select_set(True)
    bpy.context.view_layer.objects.active = dst
    return src, dst


def _corner_normals(ob):
    me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    out = {}
    for loop, n in zip(me.loops, me.corner_normals):
        out.setdefault(loop.vertex_index, []).append(Vector(n.vector))
    return out, me


def test_menu_item_runs_kit_operator():
    from bl_ext.user_default.allset.ui import menu_map
    assert menu_map.MAP["Mesh/Transfer Attributes"] == "allset.transfer_attributes"


def test_start_values_transfer_uvs_and_colors_not_normals():
    src, dst = _scene()
    assert bpy.ops.allset.transfer_attributes() == {'FINISHED'}
    mods = [m for m in dst.modifiers]
    assert [m.type for m in mods] == ['NODES'], [m.type for m in mods]
    hidden = dst["allset_transfer_source"]
    assert hidden is not src and hidden.name.endswith("_transferSource")
    assert hidden.name not in bpy.context.scene.objects        # not in the scene, kept by the target
    assert dst.data.uv_layers.keys() == src.data.uv_layers.keys()
    me = dst.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    assert any(abs(d.uv.x - 0.5) > 1e-3 for d in me.uv_layers.active.data)   # the sphere's UVs
    assert not src.modifiers
    # the selection stays as it was
    assert src.select_get() and dst.select_get() and bpy.context.view_layer.objects.active is dst


def test_normals_on_gives_smooth_vertex_normals():
    for method in ('CLOSEST_POINT', 'ALONG_NORMAL'):
        src, dst = _scene()
        before, _ = _corner_normals(dst)
        assert any(a.angle(b) > 1.0 for ns in before.values() for a in ns for b in ns)   # hard edges first
        assert bpy.ops.allset.transfer_attributes(normals='ON', uv_sets='OFF', color_sets='OFF',
                                                  search_method=method) == {'FINISHED'}
        after, me = _corner_normals(dst)
        for vi, ns in after.items():
            for n in ns:
                assert n.angle(ns[0]) < 1e-3, (method, vi, ns)      # one normal per vertex
            corner = me.vertices[vi].co.normalized()
            assert ns[0].angle(corner) < 0.06, (method, vi, ns[0], corner)   # the sphere's normal there


def test_positions_on_moves_points_onto_the_source():
    src, dst = _scene()
    assert bpy.ops.allset.transfer_attributes(positions='ON', uv_sets='OFF', color_sets='OFF') == {'FINISHED'}
    me = dst.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    for v in me.vertices:
        assert 0.95 < v.co.length <= 1.0 + 1e-4, v.co


def test_live_follows_the_source():
    src, dst = _scene()
    bpy.ops.allset.transfer_attributes(positions='ON', uv_sets='OFF', color_sets='OFF')
    src.location.x = 3.0
    bpy.context.view_layer.update()
    me = dst.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    assert all(v.co.x > 0.5 for v in me.vertices), [tuple(v.co) for v in me.vertices]


def test_one_mesh_selected_is_refused():
    src, dst = _scene()
    src.select_set(False)
    try:
        bpy.ops.allset.transfer_attributes(normals='ON')
    except RuntimeError as ex:
        assert "Select at least one source" in str(ex), ex
    else:
        raise AssertionError("ran with one mesh")
    assert not dst.modifiers


def _select(sources, target):
    for ob in bpy.context.scene.objects:
        ob.select_set(False)
    for ob in (*sources, target):
        ob.select_set(True)
    bpy.context.view_layer.objects.active = target


def _ev(ob):
    bpy.context.view_layer.update()
    return ob.evaluated_get(bpy.context.evaluated_depsgraph_get())


def _world_points(ob):
    ev = _ev(ob)
    return [ev.matrix_world @ v.co for v in ev.data.vertices]


def _clear():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)


def _sphere(name, x):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=1.0, location=(x, 0, 0))
    ob = bpy.context.active_object
    ob.name = name
    return ob


def _grid(name, size=1.0, x=0.0, cuts=4):
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=cuts, y_subdivisions=cuts, size=size, location=(x, 0, 0))
    ob = bpy.context.active_object
    ob.name = name
    return ob


def test_two_sources_each_point_takes_the_closest():
    _clear()
    a, b = _sphere("a", -2.0), _sphere("b", 2.0)
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=12, y_subdivisions=2, size=1.0)
    dst = bpy.context.active_object
    dst.scale = (6.0, 1.0, 1.0)
    _select([a, b], dst)
    assert bpy.ops.allset.transfer_attributes(positions='ON', uv_sets='OFF', color_sets='OFF') == {'FINISHED'}
    assert [m.type for m in dst.modifiers] == ['NODES']
    for p in _world_points(dst):
        centre = Vector((-2.0 if p.x < 0 else 2.0, 0, 0))
        assert abs((p - centre).length - 1.0) < 0.02, p


def test_mirroring_reads_the_other_side():
    _clear()
    src = _sphere("src", 2.0)
    dst = _grid("dst", 1.0, 0.0)
    for v in dst.data.vertices:         # the target's own YZ plane is the mirror: keep its origin at x = 0
        v.co.x -= 2.0
    _select([src], dst)
    assert bpy.ops.allset.transfer_attributes(positions='ON', uv_sets='OFF', color_sets='OFF',
                                              mirroring='X') == {'FINISHED'}
    for p in _world_points(dst):     # onto the sphere mirrored to x = -2
        assert abs((p - Vector((-2.0, 0, 0))).length - 1.0) < 0.02, p


def test_mirroring_uses_the_target_axes():
    """World: the mirror plane is the target's own YZ plane; Local: both objects' own coordinates."""
    _clear()
    src = _sphere("src", 0.0)
    src.location.x = 4.0
    dst = _grid("dst", 1.0, 0.0)
    dst.location.x = 3.0                # across the target's plane (x = 3) the sphere sits at x = 2
    _select([src], dst)
    bpy.ops.allset.transfer_attributes(positions='ON', uv_sets='OFF', color_sets='OFF', mirroring='X')
    for p in _world_points(dst):
        assert abs((p - Vector((2.0, 0, 0))).length - 1.0) < 0.02, p
    _clear()
    src = _sphere("src", 0.0)
    src.location = (5.0, 0.0, 0.0)
    dst = _grid("dst", 1.0, 0.0)
    dst.location = (0.0, 7.0, 0.0)
    _select([src], dst)
    bpy.ops.allset.transfer_attributes(positions='ON', uv_sets='OFF', color_sets='OFF', sample_space='LOCAL')
    for v in _ev(dst).data.vertices:    # in its own coordinates the target sits on the sphere
        assert abs(v.co.length - 1.0) < 0.02, v.co


def test_flip_uvs():
    _clear()
    src = _grid("src", 2.0, 0.0)
    dst = _grid("dst", 2.0, 0.0)
    dst.location.z = 0.01
    uvs = {}
    for flip in ('OFF', 'U', 'V'):
        dst.modifiers.clear()
        _select([src], dst)
        assert bpy.ops.allset.transfer_attributes(uv_sets='ALL', color_sets='OFF', flip_uvs=flip) == {'FINISHED'}
        me = _ev(dst).data
        uvs[flip] = [tuple(d.uv) for d in me.uv_layers.active.data]
    for (u, v), (fu, fv), (gu, gv) in zip(uvs['OFF'], uvs['U'], uvs['V']):
        assert abs(fu - (1 - u)) < 1e-4 and abs(fv - v) < 1e-4, (u, v, fu, fv)
        assert abs(gu - u) < 1e-4 and abs(gv - (1 - v)) < 1e-4, (u, v, gu, gv)


def _two_color_grid(name):
    ob = _grid(name, 2.0, 0.0, cuts=3)
    me = ob.data
    attr = me.color_attributes.new("Col", 'FLOAT_COLOR', 'CORNER')
    me.color_attributes.active_color = attr
    for p in me.polygons:
        red = p.center.x < -0.3
        for li in p.loop_indices:
            attr.data[li].color = (1.0, 0.0, 0.0, 1.0) if red else (0.0, 0.0, 1.0, 1.0)
    return ob


def test_color_borders_preserve_and_ignore():
    for borders in ('PRESERVE', 'IGNORE'):
        _clear()
        src = _two_color_grid("src")
        dst = _grid("dst", 2.0, 0.0, cuts=3)
        dst.location.z = 0.01
        _select([src], dst)
        assert bpy.ops.allset.transfer_attributes(uv_sets='OFF', color_sets='ALL',
                                                  color_borders=borders) == {'FINISHED'}
        me = _ev(dst).data
        col = me.color_attributes["Col"]
        per = {}
        for loop in me.loops:
            per.setdefault(loop.vertex_index, set()).add(tuple(round(x, 3) for x in col.data[loop.index].color))
        split = [v for v, cs in per.items() if len(cs) > 1]
        if borders == 'PRESERVE':
            assert split, per           # the red | blue border stays a hard border
        else:
            assert not split, per       # one color per point


def test_uv_space_reads_through_uvs():
    _clear()
    src = _grid("src", 1.0, 0.0)
    for v in src.data.vertices:
        v.co.z = v.co.x                 # a slope
    for d in src.data.uv_layers.active.data:
        d.uv.x = 1.0 - d.uv.x           # UVs mirrored in U
    dst = _grid("dst", 1.0, 0.0)
    dst.location.y = 4.0
    _select([src], dst)
    assert bpy.ops.allset.transfer_attributes(positions='ON', uv_sets='OFF', color_sets='OFF',
                                              sample_space='UV') == {'FINISHED'}
    for v, rest in zip(_ev(dst).data.vertices, dst.data.vertices):   # the source point at the same UV
        assert abs(v.co.x + rest.co.x) < 1e-4 and abs(v.co.z - v.co.x) < 1e-4, (v.co, rest.co)
    src.data.uv_layers.remove(src.data.uv_layers[0])
    dst.modifiers.clear()
    _select([src], dst)
    try:
        bpy.ops.allset.transfer_attributes(positions='ON', sample_space='UV')
    except RuntimeError as ex:
        assert "has no UVs" in str(ex), ex
    else:
        raise AssertionError("UV sample space ran without UVs")



def _cube_and_copy(mirrored):
    """A cube and a copy of it (``mirrored``: scale X -1 applied, so its faces run the other way round) with the
    same point numbers; the copy's UVs all at 0, 0."""
    _clear()
    bpy.ops.mesh.primitive_cube_add(size=2.0)
    src = bpy.context.active_object
    src.name = "src"
    dst = src.copy()
    dst.data = src.data.copy()
    dst.name = "dst"
    bpy.context.collection.objects.link(dst)
    dst.location.x = 4.0
    if mirrored:
        dst.scale.x = -1.0
        _select([], dst)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for d in dst.data.uv_layers.active.data:
        d.uv = (0.0, 0.0)
    return src, dst


def _face_vertex_uvs(me):
    """(face's vertex set, vertex) -> UV."""
    uv = me.uv_layers.active.data
    return {(frozenset(p.vertices), me.loops[li].vertex_index): tuple(uv[li].uv)
            for p in me.polygons for li in p.loop_indices}


def test_component_uvs_by_face_and_vertex():
    """Component: every corner takes the source UV at the same vertex of the same face, on a plain copy and on a
    mirrored one (faces the other way round); the UVs stay live."""
    for mirrored in (False, True):
        src, dst = _cube_and_copy(mirrored)
        if mirrored:
            turned = [list(p.vertices) != list(q.vertices) for p, q in zip(src.data.polygons, dst.data.polygons)]
            assert all(turned), turned
        _select([src], dst)
        assert bpy.ops.allset.transfer_attributes(uv_sets='ALL', color_sets='OFF',
                                                  sample_space='COMPONENT') == {'FINISHED'}
        want = _face_vertex_uvs(src.data)
        me = _ev(dst).data
        got = _face_vertex_uvs(me)
        assert got.keys() == want.keys()
        wrong = [k for k in want if max(abs(a - b) for a, b in zip(got[k], want[k])) > 1e-6]
        assert not wrong, (mirrored, len(wrong))
        assert not any(a.name.startswith("allset_transfer_corner") for a in me.attributes)
        for d in src.data.uv_layers.active.data:       # live: the source's UVs move, the copy's follow
            d.uv.x += 0.25
        src.data.update()
        got = _face_vertex_uvs(_ev(dst).data)
        assert all(abs(got[k][0] - want[k][0] - 0.25) < 1e-6 for k in want), mirrored
    # Topology pairs corners by number: on the mirrored copy some corners take another vertex's UV
    src, dst = _cube_and_copy(True)
    _select([src], dst)
    bpy.ops.allset.transfer_attributes(uv_sets='ALL', color_sets='OFF', sample_space='TOPOLOGY')
    want, got = _face_vertex_uvs(src.data), _face_vertex_uvs(_ev(dst).data)
    assert any(max(abs(a - b) for a, b in zip(got[k], want[k])) > 1e-6 for k in want)


def test_component_points_normals_and_colors_by_number():
    src, dst = _cube_and_copy(True)
    for v in src.data.vertices:
        v.co.z += v.index * 0.1
    col = src.data.color_attributes.new("Col", 'FLOAT_COLOR', 'POINT')
    for i, c in enumerate(col.data):
        c.color = (i / 8.0, 0.0, 0.0, 1.0)
    _select([src], dst)
    assert bpy.ops.allset.transfer_attributes(positions='ON', normals='ON', uv_sets='OFF', color_sets='ALL',
                                              sample_space='COMPONENT') == {'FINISHED'}
    me = _ev(dst).data
    for v, s in zip(me.vertices, src.data.vertices):
        assert (v.co - s.co).length < 1e-5, (v.index, v.co, s.co)
    got = me.color_attributes["Col"]
    for loop in me.loops:
        c = got.data[loop.vertex_index if got.domain == 'POINT' else loop.index].color
        assert abs(c[0] - loop.vertex_index / 8.0) < 1e-5, (loop.vertex_index, tuple(c))
    for loop, n in zip(me.loops, me.corner_normals):
        assert Vector(n.vector).angle(src.data.vertices[loop.vertex_index].normal) < 1e-3, loop.vertex_index


def test_topology_positions_by_number():
    _clear()
    src = _grid("src", 1.0, 0.0)
    for v in src.data.vertices:
        v.co.z = v.index * 0.01
    src.location.x = 5.0
    dst = _grid("dst", 1.0, 0.0)
    _select([src], dst)
    assert bpy.ops.allset.transfer_attributes(positions='ON', uv_sets='OFF', color_sets='OFF',
                                              sample_space='TOPOLOGY') == {'FINISHED'}
    me = _ev(dst).data
    for v, s in zip(me.vertices, src.data.vertices):
        assert (v.co - s.co).length < 1e-5, (v.index, v.co, s.co)
    _clear()
    src = _grid("src", 1.0, 0.0, cuts=3)
    for v in src.data.vertices:
        v.co.z = 1.0
    dst = _grid("dst", 1.0, 0.0)
    _select([src], dst)
    bpy.ops.allset.transfer_attributes(positions='ON', uv_sets='OFF', color_sets='OFF', sample_space='TOPOLOGY')
    assert all(abs(v.co.z) < 1e-6 for v in _ev(dst).data.vertices)   # a different point count: unchanged


def test_bent_quads_split_along_the_shorter_diagonal():
    _clear()
    me = bpy.data.meshes.new("src")
    me.from_pydata([(-0.9, -0.9, 0), (0.5, -0.5, 0), (-0.5, 0.5, 0), (0.9, 0.9, 0.3)], [], [(0, 1, 3, 2)])
    src = bpy.data.objects.new("src", me)
    bpy.context.collection.objects.link(src)
    dst = _grid("dst", 0.2, 0.0, cuts=2)
    dst.location.z = 0.2
    _select([src], dst)
    bpy.ops.allset.transfer_attributes(positions='ON', uv_sets='OFF', color_sets='OFF')
    for p in _world_points(dst):        # split along the shorter 1-2 diagonal: flat half, then the 1-2-3 plane
        assert abs(p.z - max(0.0, (p.x + p.y) / 6.0)) < 1e-4, p


def test_hidden_source_goes_with_the_target():
    src, dst = _scene()
    bpy.ops.allset.transfer_attributes(positions='ON', uv_sets='OFF', color_sets='OFF')
    name = dst["allset_transfer_source"].name
    bpy.data.objects.remove(dst)
    bpy.data.orphans_purge(do_recursive=True)     # what saving and opening the file again does
    assert name not in bpy.data.objects
