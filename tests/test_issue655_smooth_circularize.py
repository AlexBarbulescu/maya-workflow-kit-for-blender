"""#655 polySmoothFace Keep Hard Edge / Keep Selection Border and polyCircularize Smoothing Angle, like Maya's: Keep
Hard Edge keeps hard edges where they are (their middles and their vertices); Keep Selection Border off lets the
vertices on the border of the smoothed faces slide along it; Method (Linear) shows greyed out. Circularize sets the edges at its moved
vertices hard where their faces meet at Smoothing Angle or more."""

from importlib import import_module

import bmesh
import bpy

import kit


def _mod(name):
    return import_module(kit.MODULE + name)


extrude = _mod(".operators.extrude")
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


def _cube(cuts=0, hard=None):
    _clear()
    bpy.ops.mesh.primitive_cube_add(size=2.0)
    ob = bpy.context.active_object
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_mode(type='FACE')
    bpy.ops.mesh.select_all(action='SELECT')
    if cuts:
        bpy.ops.mesh.subdivide(number_cuts=cuts)
    bm = bmesh.from_edit_mesh(ob.data)
    for e in bm.edges:
        e.smooth = hard is None or not hard(e)
    bmesh.update_edit_mesh(ob.data)
    bpy.ops.mesh.select_all(action='DESELECT')
    return ob


def _verts(ob):
    return [v.co.copy() for v in bmesh.from_edit_mesh(ob.data).verts]


def test_keep_hard_edge_keeps_hard_edges_in_place():
    ob = _cube(hard=lambda e: all(v.co.z > 0.99 for v in e.verts))
    bpy.ops.mesh.select_all(action='SELECT')
    assert bpy.ops.allset.smooth() == {'FINISHED'}
    rec = extrude.current(ob)
    for field in ("keep_hard_edge", "keep_selection_border"):
        assert field in rec.params and not in_view.greyed(rec, field) and field in cb_model_node.ALL_FIELDS, field
    for field in ("method", "subdivision_levels", "divisions_per_edge", "push_strength", "smooth_uvs", "keep_border",
                  "keep_map_borders", "keep_tessellation"):
        assert in_view.greyed(rec, field), field
    on_top = sum(1 for p in _verts(ob) if p.z > 1.0 - 1e-5)
    assert on_top == 1, "smoothed: only the top face's middle stays on the old top"
    assert extrude.set_params(bpy.context, keep_hard_edge=True) == {'FINISHED'}
    pts = _verts(ob)
    assert sum(1 for p in pts if p.z > 1.0 - 1e-5) == 9, "the top's corners, its edge middles and its middle"
    corners = [p for p in pts if p.z > 1.0 - 1e-5 and abs(abs(p.x) - 1.0) < 1e-5 and abs(abs(p.y) - 1.0) < 1e-5]
    assert len(corners) == 4


def test_keep_selection_border_off_slides_the_border():
    def smooth(**values):
        ob = _cube(cuts=1)
        bm = bmesh.from_edit_mesh(ob.data)
        for f in bm.faces:
            f.select_set(f.normal.z > 0.9)
        bmesh.update_edit_mesh(ob.data)
        assert bpy.ops.allset.smooth() == {'FINISHED'}
        if values:
            assert extrude.set_params(bpy.context, **values) == {'FINISHED'}
        return sorted(tuple(round(c, 5) for c in p) for p in _verts(ob))
    kept, slid = smooth(), smooth(keep_selection_border=False)
    assert len(kept) == len(slid)
    # on: the top's border vertices stay; off: they slide along the border (3/4 of the vertex, 1/8 of each
    # neighbour on it): the top's corners round off inwards
    assert (1.0, 1.0, 1.0) in kept and (1.0, 1.0, 1.0) not in slid
    assert (0.875, 0.875, 1.0) in slid


def test_circularize_smoothing_angle():
    def run(angle):
        _clear()
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=5, y_subdivisions=5, size=4.0)
        ob = bpy.context.active_object
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_mode(type='FACE')
        bm = bmesh.from_edit_mesh(ob.data)
        for e in bm.edges:
            e.smooth = True
        for f in bm.faces:
            c = f.calc_center_median()
            f.select_set(abs(c.x) < 1.0 and abs(c.y) < 1.0)
        bmesh.update_edit_mesh(ob.data)
        assert bpy.ops.allset.circularize() == {'FINISHED'}
        assert extrude.set_params(bpy.context, normal_offset=0.5, smoothing_angle=angle) == {'FINISHED'}
        rec = extrude.current(ob)
        assert not in_view.greyed(rec, "smoothing_angle") and rec.params["smoothing_angle"] == angle
        return sum(1 for e in bmesh.from_edit_mesh(ob.data).edges if not e.smooth and len(e.link_faces) == 2)
    steep, gentle = run(5.0), run(179.0)
    assert steep > 0 and gentle == 0, (steep, gentle)
