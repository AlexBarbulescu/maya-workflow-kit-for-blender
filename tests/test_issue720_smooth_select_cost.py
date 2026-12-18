"""#720: after Mesh > Smooth the polySmoothFace node stays the mesh's last node, and the In-View Editor, the manipulator
and Channel Box INPUTS ask on every redraw whether the mesh is still its result. That check reads every point the
node made, so it runs once per change of the mesh, not once per redraw: picking vertices (any number of redraws)
checks again at most once, and a moved point is seen at the next redraw (the node leaves; moved back, it shows
again)."""

import time
from importlib import import_module

import bmesh
import bpy

import kit

extrude = import_module(kit.MODULE + ".operators.extrude")
er = import_module(kit.MODULE + ".operators.extrude_record")
in_view_target = import_module(kit.MODULE + ".ui.in_view_target")
cb_model_node = import_module(kit.MODULE + ".ui.cb_model_node")


def _cube():
    """A cube with 6 divisions on each axis, in component mode with every vertex picked."""
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    me = bpy.data.meshes.new("pCubeShape1")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=5, use_grid_fill=True)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("pCube1", me)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_mode(type='VERT')
    bpy.ops.mesh.select_all(action='SELECT')
    return ob


class _Count:
    def __enter__(self):
        self.calls = 0
        real = self.real = er._match

        def counted(*a):
            self.calls += 1
            return real(*a)
        er._match = counted
        return self

    def __exit__(self, *exc):
        er._match = self.real


def _redraws(n=20):
    """What one redraw of the 3D View and the Channel Box asks, ``n`` times."""
    ob = bpy.context.edit_object
    found = None
    for _ in range(n):
        found = in_view_target.target(bpy.context)[1]
        in_view_target.record(bpy.context)
        cb_model_node.cb_record(bpy.context, ob)
    return found


def _pick(index):
    bpy.ops.mesh.select_all(action='DESELECT')
    bm = bmesh.from_edit_mesh(bpy.context.edit_object.data)
    bm.verts.ensure_lookup_table()
    bm.verts[index].select_set(True)
    bm.select_flush_mode()
    bpy.ops.mesh.select_more()          # a selection operator, like a click
    bpy.ops.mesh.select_less()
    bpy.context.view_layer.update()


def test_redraws_after_smooth_check_the_mesh_once():
    ob = _cube()
    bpy.ops.allset.smooth()
    bpy.context.view_layer.update()
    rec = extrude.RECORDS.get(ob.name)
    assert rec is not None and rec.spec.node == "polySmoothFace", rec
    assert len(bmesh.from_edit_mesh(ob.data).verts) == 866
    with _Count() as c:
        assert _redraws() is rec
    assert c.calls <= 1, f"20 redraws checked the whole mesh {c.calls} times"
    with _Count() as c:
        for i in range(0, 600, 60):
            _pick(i)
            assert _redraws(5) is rec, "the node stays while only the selection changes"
    assert c.calls <= 1, f"10 vertex picks checked the whole mesh {c.calls} times"
    # the operators still check the mesh itself every time
    with _Count() as c:
        assert extrude.current(ob) is rec and extrude.current(ob) is rec
    assert c.calls == 2, c.calls


def test_moved_point_is_seen_at_the_next_redraw():
    ob = _cube()
    bpy.ops.allset.smooth()
    bpy.context.view_layer.update()
    rec = extrude.RECORDS.get(ob.name)
    assert _redraws(3) is rec
    bm = bmesh.from_edit_mesh(ob.data)
    bm.verts.ensure_lookup_table()
    bm.verts[10].co.z += 0.25
    bmesh.update_edit_mesh(ob.data)
    bpy.context.view_layer.update()
    assert _redraws(3) is None, "a moved point: the mesh is no longer the Smooth result"
    bm = bmesh.from_edit_mesh(ob.data)
    bm.verts.ensure_lookup_table()
    bm.verts[10].co.z -= 0.25
    bmesh.update_edit_mesh(ob.data)
    bpy.context.view_layer.update()
    assert _redraws(3) is rec, "moved back: the node shows again"


def test_redraw_cost_does_not_grow_with_the_smooth_result():
    """Two Smooth levels (3,458 points): 200 redraws take well under the time of one full check per redraw."""
    ob = _cube()
    bpy.ops.allset.smooth(divisions=2)
    bpy.context.view_layer.update()
    rec = extrude.RECORDS.get(ob.name)
    assert rec is not None and len(bmesh.from_edit_mesh(ob.data).verts) == 3458
    t0 = time.perf_counter()
    er.current(ob)
    one = time.perf_counter() - t0
    _redraws(1)
    t0 = time.perf_counter()
    _redraws(200)
    many = time.perf_counter() - t0
    print(f"one full check {one * 1000:.2f} ms, 200 redraws {many * 1000:.2f} ms")
    assert many < one * 200 / 5, (one, many)
