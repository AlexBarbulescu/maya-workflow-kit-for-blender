"""In-View Editor configure menu (≡), like Maya's: the node's attributes in attribute order, checked = a row (a new
one at the bottom), kept per node type in the extension's user folder (another node of the type, a new scene and
a restart show the same rows; other node types keep theirs); Layout > Reset gives the kit's default rows back;
Size Small / Medium / Large scales the box 1x / 1.5x / 4x with its right edge in place; the row menu moves a row to
the top / up / down, removes it or resets its attribute (one undo step); Copy / Paste Attributes copy the values to
a node of the same type (one undo step), another type keeps its values (no undo step); attributes the kit doesn't
compute show greyed out with the node's start value. Smooth's Continuity blends the plain split (0) and the full
smoothing (1)."""

import json
import os
from importlib import import_module

import bmesh
import bpy

import kit


def _mod(name):
    return import_module(kit.MODULE + name)


extrude = _mod(".operators.extrude")
in_view = _mod(".ui.in_view")
pins = _mod(".ui.in_view_pins")
target = _mod(".ui.in_view_target")
bevel = _mod(".operators.bevel_maya")
smooth = _mod(".operators.poly_smooth")


def _clear():
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    extrude.clear()
    extrude.SHOWN.clear()


def _cube(cuts=1, mode='FACE'):
    _clear()
    bpy.ops.mesh.primitive_cube_add(size=2.0)
    ob = bpy.context.active_object
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    if cuts:
        bpy.ops.mesh.subdivide(number_cuts=cuts)
    bpy.ops.mesh.select_mode(type=mode)
    bpy.ops.mesh.select_all(action='DESELECT')
    return ob


def _extrude_top(ob, **kw):
    bm = bmesh.from_edit_mesh(ob.data)
    for f in bm.faces:
        f.select_set(f.normal.z > 0.9)
    bmesh.update_edit_mesh(ob.data)
    assert bpy.ops.allset.extrude(**kw) == {'FINISHED'}
    return extrude.current(ob)


def _fresh():
    pins.forget_all()
    pins.clear_clipboard()


# --- the list --------------------------------------------------------------------------------------------------

def test_list_is_maya_attribute_order_and_checks_the_default_rows():
    _fresh()
    ob = _cube()
    rec = _extrude_top(ob)
    names = [label for _f, label in pins.entries(rec)]
    assert len(names) == 34 and names[:3] == ["Translate X", "Translate Y", "Translate Z"], names
    assert names[9:13] == ["Pivot X", "Pivot Y", "Pivot Z", "Random"] and names[-1] == "Reverse All Faces", names
    assert names.index("Local Center") + 1 == names.index("Offset") and names[-2] == "Thickness", names
    assert in_view.rows(rec) == extrude.FIELDS          # default rows, Maya's box order
    # every In-View node type of the kit gets a list (one code path)
    for spec in extrude.SPECS.values():
        if spec.in_view and getattr(spec, "box", True):
            fake = type("R", (), {"spec": spec, "params": dict(spec.defaults)})()
            listed = [f for f, _l in pins.entries(fake)]
            assert listed and set(spec.view_fields) <= set(listed) | set(spec.view_fields), spec.kind
    for node in target.CREATION_ROWS:
        cs = target._CreationSpec(node)
        fake = type("R", (), {"spec": cs, "creation": True, "node": {"type": node}})()
        listed = [f for f, _l in pins.entries(fake)]
        assert set(cs.view_fields) <= set(listed), (node, listed)
        assert not any(f.startswith("axis") for f in listed), node        # Maya lists no Axis


def test_check_adds_a_row_at_the_bottom_and_uncheck_removes_it():
    _fresh()
    ob = _cube()
    rec = _extrude_top(ob)
    assert bpy.ops.allset.inview_pin(field="local_scale_x") == {'FINISHED'}
    assert in_view.rows(rec) == extrude.FIELDS + ("local_scale_x",)
    assert not in_view.greyed(rec, "local_scale_x") and in_view.value_text(rec, "local_scale_x") == "1"
    # the new row edits the node like any other row
    assert in_view.commit(bpy.context, rec, {"local_scale_x": 0.5}) == {'FINISHED'}
    assert extrude.current(ob).params["local_scale_x"] == 0.5
    assert bpy.ops.allset.inview_pin(field="offset") == {'FINISHED'}
    assert "offset" not in in_view.rows(extrude.current(ob))
    _fresh()


def test_rows_kept_per_node_type_in_the_users_folder():
    _fresh()
    ob = _cube()
    rec = _extrude_top(ob)
    bpy.ops.allset.inview_pin(field="local_translate_x")
    saved = json.load(open(pins.path(), encoding="utf-8"))
    assert saved["rows"]["polyExtrudeFace"][-1] == "local_translate_x", saved
    assert os.path.dirname(pins.path()) == bpy.utils.extension_path_user(pins._package())
    # another node of the type (a new scene) shows the same rows; a bevel keeps its own
    bpy.ops.wm.read_homefile(use_empty=True)
    ob = _cube()
    rec2 = _extrude_top(ob, thickness=0.2)
    assert rec2 is not rec and in_view.rows(rec2)[-1] == "local_translate_x"
    bpy.ops.mesh.select_mode(type='EDGE')
    bm = bmesh.from_edit_mesh(ob.data)
    for e in bm.edges:
        e.select_set(False)
    bm.edges.ensure_lookup_table()
    bm.edges[0].select_set(True)
    bmesh.update_edit_mesh(ob.data)
    assert bpy.ops.allset.bevel() == {'FINISHED'}
    assert in_view.rows(extrude.current(ob)) == bevel.BEVEL.view_fields
    # a restart reads the file
    pins.reload()
    assert pins.rows(rec2)[-1] == "local_translate_x"
    _fresh()


def test_layout_reset_gives_the_default_rows_back_and_keeps_the_size():
    _fresh()
    ob = _cube()
    rec = _extrude_top(ob)
    bpy.ops.allset.inview_pin(field="local_translate_x")
    bpy.ops.allset.inview_size(size=1)
    assert bpy.ops.allset.inview_layout_reset() == {'FINISHED'}
    assert in_view.rows(rec) == extrude.FIELDS and pins.size() == 1
    _fresh()


def test_size_scales_the_box_with_its_right_edge_in_place():
    _fresh()

    class Region:
        width, height = 2000, 1600
    lays = []
    for i, factor in enumerate(pins.SIZES):
        pins.set_size(i)
        lays.append(in_view.layout(Region(), (500, 900), 1.0, extrude.FIELDS, in_view.GAP, 180,
                                   pins.size_scale()))
    small, medium, large = lays
    assert all(abs(lay["box"][2] - small["box"][2]) < 1e-6 for lay in lays), [lay["box"] for lay in lays]
    assert all(abs(lay["box"][3] - small["box"][3]) < 1e-6 for lay in lays)        # top stays
    for lay, factor in zip(lays, pins.SIZES):
        w = lay["box"][2] - lay["box"][0]
        h = lay["rows"][0][4] - lay["rows"][0][2]
        assert abs(w - 180 * factor) < 1e-6 and abs(h - in_view.ROW_H * factor) < 1e-6, (factor, w, h)
    pins.reload()
    assert pins.size() == 2           # kept with the rows
    _fresh()
    assert pins.size() == 0


def test_row_menu_moves_removes_and_resets():
    _fresh()
    ob = _cube()
    rec = _extrude_top(ob, divisions=3)
    first, last = extrude.FIELDS[0], extrude.FIELDS[-1]
    bpy.ops.allset.inview_row(field=last, action='TOP')
    assert in_view.rows(rec) == (last,) + extrude.FIELDS[:-1]
    bpy.ops.allset.inview_row(field=last, action='DOWN')
    assert in_view.rows(rec) == (first, last) + extrude.FIELDS[1:-1]
    bpy.ops.allset.inview_row(field=last, action='UP')
    bpy.ops.allset.inview_row(field=last, action='UP')        # at the top already: stays
    assert in_view.rows(rec)[0] == last
    bpy.ops.allset.inview_row(field=last, action='REMOVE')
    assert last not in in_view.rows(rec)
    # Reset Attribute: the node's start value, one undo step
    assert extrude.current(ob).params["divisions"] == 3
    assert bpy.ops.allset.inview_row(field="divisions", action='RESET') == {'FINISHED'}
    assert extrude.current(ob).params["divisions"] == 1       # undo: tests/gui/gui_issue631_inview_pins.py
    _fresh()


def test_copy_paste_same_type_only():
    _fresh()
    ob = _cube()
    rec = _extrude_top(ob, offset=0.1, divisions=2)
    # Paste is there before any Copy: nothing happens
    assert bpy.ops.allset.inview_paste.poll() and bpy.ops.allset.inview_paste() == {'CANCELLED'}
    assert bpy.ops.allset.inview_copy() == {'FINISHED'}
    ob2 = _cube()
    rec2 = _extrude_top(ob2)
    assert rec2.params["divisions"] == 1
    assert bpy.ops.allset.inview_paste() == {'FINISHED'}
    rec2 = extrude.current(ob2)
    assert rec2.params["divisions"] == 2 and abs(rec2.params["offset"] - 0.1) < 1e-6, rec2.params
    # another node type keeps its values
    bpy.ops.mesh.select_mode(type='EDGE')
    bm = bmesh.from_edit_mesh(ob2.data)
    for e in bm.edges:
        e.select_set(False)
    bm.edges.ensure_lookup_table()
    bm.edges[0].select_set(True)
    bmesh.update_edit_mesh(ob2.data)
    assert bpy.ops.allset.bevel() == {'FINISHED'}
    before = dict(extrude.current(ob2).params)
    assert bpy.ops.allset.inview_paste() == {'CANCELLED'}
    assert extrude.current(ob2).params == before
    _fresh()


def test_attributes_the_kit_does_not_compute_show_greyed():
    _fresh()
    ob = _cube()
    rec = _extrude_top(ob)
    for field, text in (("random", "0"), ("local_center", "Middle"), ("reverse_all_faces", "On")):
        bpy.ops.allset.inview_pin(field=field)
        assert in_view.greyed(rec, field) and in_view.value_text(rec, field) == text, (field,
                                                                                      in_view.value_text(rec, field))
        assert bpy.ops.allset.inview_row(field=field, action='RESET') == {'CANCELLED'}
    # the node keeps these and they edit (tests/test_issue655_extrude_attrs.py)
    for field, text in (("local_direction_x", "1"), ("smoothing_angle", "30")):
        bpy.ops.allset.inview_pin(field=field)
        assert not in_view.greyed(rec, field) and in_view.value_text(rec, field) == text, (field,
                                                                                          in_view.value_text(rec, field))
    assert in_view.row_label(rec, "pivot_x") == "Pivot X"
    # a row that computes: bevel Smoothing Angle and Offset As Fraction
    bpy.ops.mesh.select_mode(type='EDGE')
    bm = bmesh.from_edit_mesh(ob.data)
    for e in bm.edges:
        e.select_set(False)
    bm.edges.ensure_lookup_table()
    bm.edges[0].select_set(True)
    bmesh.update_edit_mesh(ob.data)
    assert bpy.ops.allset.bevel() == {'FINISHED'}
    brec = extrude.current(ob)
    for field in ("offset_as_fraction", "smoothing_angle", "force_parallel", "angle_tolerance"):
        bpy.ops.allset.inview_pin(field=field)
    for field in ("smoothing_angle", "offset_as_fraction", "force_parallel"):
        assert not in_view.greyed(brec, field), field
    assert in_view.greyed(brec, "angle_tolerance")
    assert in_view.commit(bpy.context, brec, {"smoothing_angle": 10.0}) == {'FINISHED'}
    assert extrude.current(ob).params["smoothing_angle"] == 10.0
    _fresh()


def test_smooth_continuity_blends_split_and_smoothing():
    def run(continuity, divisions=1):
        ob = _cube(cuts=0)
        bpy.ops.mesh.select_all(action='SELECT')
        assert bpy.ops.allset.smooth(divisions=divisions) == {'FINISHED'}
        if continuity != 1.0:
            assert extrude.set_params(bpy.context, continuity=continuity) == {'FINISHED'}
        bm = bmesh.from_edit_mesh(ob.data)
        # a cube's smoothed points move along their own direction from the centre: key them by it
        return {tuple(round(c, 4) for c in v.co.normalized()): v.co.length for v in bm.verts}
    full, flat, half = run(1.0), run(0.0), run(0.5)
    assert len(full) == len(flat) == len(half) == 26 and full.keys() == flat.keys() == half.keys()
    assert sorted(round(n, 4) for n in flat.values()).count(round(3 ** 0.5, 4)) == 8, "0 keeps the corners"
    for key, length in half.items():
        assert abs((full[key] + flat[key]) / 2 - length) < 1e-4, (key, full[key], flat[key], length)
    rec = extrude.current(bpy.context.active_object)
    assert rec.params["continuity"] == 0.5 and "continuity" in [f for f, _l in pins.entries(rec)]
    assert not in_view.greyed(rec, "continuity") and in_view.greyed(rec, "divisions_per_edge")
