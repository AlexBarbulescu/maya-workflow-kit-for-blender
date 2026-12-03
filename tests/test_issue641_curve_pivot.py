"""#641: D / Insert edit the component pivot of curve CVs, surface CVs and lattice points like mesh components: the
Move / Rotate / Scale tool stays, its handles move the pivot (the 3D cursor) and the points stay, the pivot stays for
the next Rotate / Scale, a new selection drops it and Move drags take it along. A click on a mesh places it; a click on
the CVs or on empty space changes nothing. GUI: tests/gui/gui_issue641_curve_pivot.py."""

from importlib import import_module

import bpy
from mathutils import Matrix, Vector

import kit

hold = import_module(kit.MODULE + ".operators.hold")
pivot_follow = import_module(kit.MODULE + ".operators.pivot_follow")
pivot_pick = import_module(kit.MODULE + ".operators.pivot_pick")
manip_frame = import_module(kit.MODULE + ".ui.manipulator_frame")


def _kmis(km, key):
    kc = kit.maya_kc()
    return [k for k in kc.keymaps[km].keymap_items if k.active and k.type == key and k.value == 'PRESS'
            and not (k.shift or k.ctrl or k.alt)]


def _clean():
    hold.unregister_cleanup()
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    sc = bpy.context.scene
    sc.cursor.matrix = Matrix.Identity(4)
    sc.tool_settings.transform_pivot_point = 'BOUNDING_BOX_CENTER'
    bpy.context.window_manager.allset_pin_pivot = False
    return sc


def _nurbs_curve():
    sc = _clean()
    data = bpy.data.curves.new("crv", 'CURVE')
    data.dimensions = '3D'
    spline = data.splines.new('NURBS')
    spline.points.add(3)
    for p, co in zip(spline.points, ((-3, 0, 0), (-1, 2, 0), (1, -2, 0), (3, 0, 0))):
        p.co = (*co, 1.0)
    ob = bpy.data.objects.new("crv", data)
    sc.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for i, p in enumerate(ob.data.splines[0].points):
        p.select = i in (1, 2)
    bpy.ops.wm.tool_set_by_id(name="builtin.move", space_type='VIEW_3D')
    return ob


def _points(ob):
    if ob.type == 'LATTICE':
        return [ob.matrix_world @ p.co_deform for p in ob.data.points]
    return [ob.matrix_world @ p.co.xyz for s in ob.data.splines for p in s.points]


def _lattice():
    sc = _clean()
    data = bpy.data.lattices.new("lat")
    data.points_u = data.points_v = data.points_w = 3
    ob = bpy.data.objects.new("lat", data)
    ob.scale = (2, 2, 2)
    sc.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for i, p in enumerate(ob.data.points):
        p.select = i in (25, 26)
    bpy.ops.wm.tool_set_by_id(name="builtin.move", space_type='VIEW_3D')
    return ob


def _surface():
    _clean()
    bpy.ops.surface.primitive_nurbs_surface_surface_add()
    ob = bpy.context.active_object
    if bpy.context.mode != 'EDIT_SURFACE':
        bpy.ops.object.mode_set(mode='EDIT')
    for s in ob.data.splines:
        for i, p in enumerate(s.points):
            p.select = i in (5, 6)
    bpy.ops.wm.tool_set_by_id(name="builtin.move", space_type='VIEW_3D')
    return ob


def test_d_and_insert_are_bound_for_curves_and_lattices():
    for km in ("Curve", "Lattice"):
        d = _kmis(km, "D")
        assert [k.idname for k in d] == ["allset.hold"], (km, [k.idname for k in d])
        assert d[0].properties.name == "component_pivot"
        assert [k.idname for k in _kmis(km, "INSERT")] == ["allset.pivot_toggle"], km


def _edit_cycle(ob):
    sc = bpy.context.scene
    before = _points(ob)
    centre = hold.selection_center(bpy.context)
    assert centre is not None
    bpy.ops.allset.pivot_toggle()
    assert hold.COMPONENT.on, "Insert starts the pivot edit"
    assert sc.tool_settings.transform_pivot_point == 'CURSOR'
    assert (sc.cursor.location - centre).length < 1e-5, (tuple(sc.cursor.location), tuple(centre))
    assert manip_frame.pivot_edit(bpy.context), "the manipulator shows the pivot handles"
    got, _axes, _otype = manip_frame.pivot_frame(bpy.context, 'TRANSLATE')
    assert (got - centre).length < 1e-5, "the manipulator sits on the pivot"
    bpy.ops.allset.pivot_translate('EXEC_DEFAULT', value=(1.0, 0.5, 0.0))
    assert (sc.cursor.location - (centre + Vector((1.0, 0.5, 0.0)))).length < 1e-5, tuple(sc.cursor.location)
    assert all((a - b).length < 1e-6 for a, b in zip(before, _points(ob))), "the points stay where they are"
    bpy.ops.allset.pivot_toggle()
    assert not hold.COMPONENT.on and hold.COMPONENT.custom, "Insert again ends it; the placed pivot stays"
    assert sc.tool_settings.transform_pivot_point == 'CURSOR', "Rotate / Scale turn about the placed pivot"
    got, _axes, _otype = manip_frame.pivot_frame(bpy.context, 'ROTATE')
    assert (got - sc.cursor.location).length < 1e-5, "the Rotate manipulator sits on the placed pivot"
    return centre


def test_curve_cvs_pivot_edit():
    ob = _nurbs_curve()
    _edit_cycle(ob)
    # a new selection drops the pivot (Pin Component Pivot off)
    ob.data.splines[0].points[0].select = True
    hold.COMPONENT.tick(bpy.context)
    assert not hold.COMPONENT.custom
    assert bpy.context.scene.tool_settings.transform_pivot_point == 'BOUNDING_BOX_CENTER'


def test_surface_cvs_pivot_edit():
    _edit_cycle(_surface())


def test_lattice_points_pivot_edit():
    ob = _lattice()
    _edit_cycle(ob)
    ob.data.points[0].select = True
    hold.COMPONENT.tick(bpy.context)
    assert not hold.COMPONENT.custom, "a new lattice selection drops the pivot"


def test_placed_pivot_follows_a_move_of_the_cvs():
    for make in (_nurbs_curve, _lattice):
        ob = make()
        sc = bpy.context.scene
        _edit_cycle(ob)
        pivot_follow.snapshot(bpy.context)
        start = sc.cursor.location.copy()
        bpy.ops.transform.translate(value=(0.0, 0.0, 2.0))
        moved = pivot_follow.update(bpy.context, "TRANSFORM_OT_translate")
        assert moved is not None and (sc.cursor.location - (start + Vector((0, 0, 2)))).length < 1e-5, (
            make.__name__, tuple(sc.cursor.location))
        # a rotation about the pivot leaves it
        pivot_follow.snapshot(bpy.context)
        here = sc.cursor.location.copy()
        bpy.ops.transform.rotate(value=0.5, orient_axis='Z')
        pivot_follow.update(bpy.context, "TRANSFORM_OT_rotate")
        assert (sc.cursor.location - here).length < 1e-6


def test_select_tool_has_no_pivot_edit():
    _nurbs_curve()
    bpy.ops.wm.tool_set_by_id(name="builtin.select_box", space_type='VIEW_3D')
    bpy.ops.allset.pivot_toggle()
    assert not hold.COMPONENT.on, "like Maya: the Select tool has no pivot edit"


def test_mesh_pick_places_the_curve_pivot():
    ob = _nurbs_curve()
    sc = bpy.context.scene
    before = _points(ob)
    bpy.ops.allset.pivot_toggle()
    axes = Matrix.Rotation(0.4, 3, 'Z')
    pivot_pick.apply_component(bpy.context, Vector((0.5, 0.5, -3.5)), axes)
    assert (sc.cursor.location - Vector((0.5, 0.5, -3.5))).length < 1e-6
    assert not hold.turned(sc.cursor.matrix.to_3x3(), axes)
    assert hold.COMPONENT.picked_axes
    bpy.ops.allset.pivot_toggle()
    assert all((a - b).length < 1e-6 for a, b in zip(before, _points(ob)))
    assert hold.COMPONENT.custom


def test_leaving_curve_edit_mode_drops_the_pivot():
    ob = _nurbs_curve()
    _edit_cycle(ob)
    bpy.ops.object.mode_set(mode='OBJECT')
    hold.COMPONENT.tick(bpy.context)
    assert not hold.COMPONENT.custom
    assert bpy.context.scene.tool_settings.transform_pivot_point != 'CURSOR'
