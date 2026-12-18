"""Issue #748: UV > Planar / Cylindrical / Spherical leave an editable polyPlanarProj / polyCylProj / polySphProj node
in the Channel Box INPUTS, like Maya: its rows in Maya's order, start values from the selection, and a typed value
projects the same faces again."""

from importlib import import_module

import bpy

import kit

create = import_module(kit.MODULE + ".operators.create")
extrude = import_module(kit.MODULE + ".operators.extrude")
uvp = import_module(kit.MODULE + ".operators.uv_projection")
in_view = import_module(kit.MODULE + ".ui.in_view")


def _box():
    """A 4 x 1 x 2 box (scene X x Y x Z) at (1, -3, 2): selection centre (1, 2, 3) in Maya's Y-up axes."""
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for name in ("polyPlanarProj", "polyCylProj", "polySphProj"):
        bpy.context.scene["allset_" + name] = 0
    ob = create.create(bpy.context, 'CUBE')
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    ob.location = (1.0, -3.0, 2.0)
    ob.scale = (4.0, 1.0, 2.0)
    bpy.context.view_layer.update()
    for o in bpy.context.view_layer.objects:
        o.select_set(o == ob)
    bpy.context.view_layer.objects.active = ob
    return ob


def _uvs(ob):
    layer = ob.data.uv_layers.active
    return [tuple(d.uv) for d in layer.data]


def _close(a, b, eps=1e-5):
    return abs(a - b) < eps


def test_planar_rows_and_start_values():
    ob = _box()
    assert bpy.ops.allset.menu_item(item="UV/Planar") == {'FINISHED'}
    assert bpy.context.mode == 'OBJECT'
    rec = in_view.cb_record(bpy.context, ob)
    assert rec is not None and rec.name == "polyPlanarProj1", rec
    assert rec.spec.fields == (
        "projection_center_x", "projection_center_y", "projection_center_z", "image_center_x", "image_center_y",
        "rotate_x", "rotate_y", "rotate_z", "projection_width", "projection_height", "image_scale_u",
        "image_scale_v", "rotation_angle"), rec.spec.fields
    assert [rec.spec.labels[f] for f in rec.spec.fields[:5]] == [
        "Projection Center X", "Projection Center Y", "Projection Center Z", "Image Center X", "Image Center Y"]
    # the projection manipulator shows (T), not the In-View Editor box
    assert rec.spec.in_view and not rec.spec.box
    p = rec.params
    # X axis: centre of the selection, projection turned a quarter about Y, the longer side (2) both ways
    for k, v in (("projection_center_x", 1.0), ("projection_center_y", 2.0), ("projection_center_z", 3.0),
                 ("rotate_x", 0.0), ("rotate_y", 90.0), ("rotate_z", 0.0), ("projection_width", 2.0),
                 ("projection_height", 2.0), ("image_center_x", 0.5), ("image_center_y", 0.5),
                 ("image_scale_u", 1.0), ("image_scale_v", 1.0), ("rotation_angle", 0.0)):
        assert _close(p[k], v), (k, p[k], v)
    us = [u for u, _v in _uvs(ob)]
    vs = [v for _u, v in _uvs(ob)]
    assert _close(min(us), 0.25) and _close(max(us), 0.75), (min(us), max(us))     # the 1 deep side, centred
    assert _close(min(vs), 0.0) and _close(max(vs), 1.0), (min(vs), max(vs))


def test_typed_values_project_again_in_object_mode():
    ob = _box()
    assert bpy.ops.allset.menu_item(item="UV/Planar") == {'FINISHED'}
    hist = bpy.context.window_manager.allset_history
    assert _close(float(hist.projection_width_text), 2.0), hist.projection_width_text
    hist.projection_width_text = "4"                     # typed in the Channel Box
    rec = in_view.cb_record(bpy.context, ob)
    assert rec is not None and _close(rec.params["projection_width"], 4.0), rec and rec.params
    us = [u for u, _v in _uvs(ob)]
    assert _close(min(us), 0.375) and _close(max(us), 0.625), (min(us), max(us))
    assert bpy.context.mode == 'OBJECT' and ob.select_get()
    hist.image_center_y_text = "0.2"
    vs = [v for _u, v in _uvs(ob)]
    assert _close(min(vs), -0.3) and _close(max(vs), 0.7), (min(vs), max(vs))
    hist.rotation_angle_text = "90"                      # counter-clockwise about the image centre
    rec = in_view.cb_record(bpy.context, ob)
    expect = uvp.planar_point_uvs([ob.matrix_world @ v.co for v in ob.data.vertices], rec.params)
    got = {(round(u, 5), round(v, 5)) for u, v in _uvs(ob)}
    assert got == {(round(u, 5), round(v, 5)) for u, v in expect}, (sorted(got), sorted(expect))
    # a second Planar is polyPlanarProj2 (numbered per scene)
    assert bpy.ops.allset.menu_item(item="UV/Planar") == {'FINISHED'}
    assert in_view.cb_record(bpy.context, ob).name == "polyPlanarProj2"
    # another UV edit: no longer this node's result
    ob.data.uv_layers.active.data[0].uv = (0.9, 0.9)
    assert in_view.cb_record(bpy.context, ob) is None


def test_cylindrical_and_spherical_nodes_in_edit_mode():
    ob = _box()
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_mode(type='FACE')
    bpy.ops.mesh.select_all(action='SELECT')
    assert bpy.ops.allset.menu_item(item="UV/Cylindrical") == {'FINISHED'}
    rec = in_view.cb_record(bpy.context, ob)
    assert rec is not None and rec.spec.node == "polyCylProj" and rec.name == "polyCylProj1", rec
    assert rec.spec.fields[8:10] == ("projection_horizontal_sweep", "projection_height"), rec.spec.fields
    assert _close(rec.params["projection_horizontal_sweep"], 180.0) and _close(rec.params["projection_height"], 2.0)
    bpy.ops.object.mode_set(mode='OBJECT')
    us0 = [u for u, _v in _uvs(ob)]
    bpy.ops.object.mode_set(mode='EDIT')
    assert extrude.set_params(bpy.context, projection_horizontal_sweep=360.0) == {'FINISHED'}
    rec = in_view.cb_record(bpy.context, ob)
    assert rec is not None and _close(rec.params["projection_horizontal_sweep"], 360.0)
    bpy.ops.object.mode_set(mode='OBJECT')
    us1 = [u for u, _v in _uvs(ob)]
    # a full turn per tile: every U half as far from the image centre
    assert all(_close(b - 0.5, (a - 0.5) / 2, 1e-4) for a, b in zip(us0, us1)), list(zip(us0, us1))[:6]

    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    assert bpy.ops.allset.menu_item(item="UV/Spherical") == {'FINISHED'}
    rec = in_view.cb_record(bpy.context, ob)
    assert rec is not None and rec.spec.node == "polySphProj", rec
    assert rec.spec.fields[8:10] == ("projection_horizontal_sweep", "projection_vertical_sweep"), rec.spec.fields
    assert _close(rec.params["projection_vertical_sweep"], 90.0)
    assert extrude.set_params(bpy.context, projection_vertical_sweep=180.0) == {'FINISHED'}
    assert _close(in_view.cb_record(bpy.context, ob).params["projection_vertical_sweep"], 180.0)
    bpy.ops.object.mode_set(mode='OBJECT')


def test_planar_axis_choices_keep_their_frame():
    """Planar Map Y / Z from the Mapping menu: the node's rotation is the frame the UVs were laid out in."""
    for axis, rot in (('Y', (0.0, 0.0, 0.0)), ('Z', (-90.0, 0.0, 0.0))):
        ob = _box()
        assert bpy.ops.allset.uv_planar(axis=axis) == {'FINISHED'}
        p = in_view.cb_record(bpy.context, ob).params
        got = (p["rotate_x"], p["rotate_y"], p["rotate_z"])
        assert all(_close(a, b) for a, b in zip(got, rot)), (axis, got)
        expect = uvp.planar_point_uvs([ob.matrix_world @ v.co for v in ob.data.vertices], p)
        assert {(round(u, 5), round(v, 5)) for u, v in _uvs(ob)} == {(round(u, 5), round(v, 5))
                                                                      for u, v in expect}, axis
