"""Display > Polygons is Maya's submenu (it opened Blender's edit-mode overlay popover). Its check items read
and set the overlays of the 3D View the menu acts on (the largest one when the menu is in the top bar); Face / Vertex
Normals turn the normals display kept on each mesh on or off, on every mesh or with Limit to Selected (a kept check
item) on the selected meshes; Normals Size...
is a small kit window whose slider is the overlay's Normal Size (live, open until OK); Reset Display is a kit
operator; the items without a Blender equivalent are greyed with a notice.
Kit: ui/menu_map.py, ui/status_line_buttons.view3d_space, ui/menu_item_ops.prop_owner, operators/poly_display.py,
ui/object_normals.py, ui/notices.py."""

import inspect
import types
from importlib import import_module

import bpy

import kit

menu_data = import_module(kit.MODULE + ".ui.menu_data")
menu_map = import_module(kit.MODULE + ".ui.menu_map")
menu_sets = import_module(kit.MODULE + ".ui.menu_sets")
notices = import_module(kit.MODULE + ".ui.notices")
status_line = import_module(kit.MODULE + ".ui.status_line")
poly_display = import_module(kit.MODULE + ".operators.poly_display")
marked_window = import_module(kit.MODULE + ".ui.marked_window")
window_places = import_module(kit.MODULE + ".ui.window_places")
object_normals = import_module(kit.MODULE + ".ui.object_normals")
preferences = import_module(kit.MODULE + ".preferences")

POLYGONS = "Display/Polygons"


def _view():
    space = status_line.view3d_space(bpy.context)
    assert space is not None and space.type == 'VIEW_3D'
    return space


def _top_bar_context():
    """The context of a menu drawn in the top bar: its space has no overlays."""
    return types.SimpleNamespace(space_data=None, screen=bpy.context.screen)


def _children():
    display = next(it for it in menu_data.MENUS["mainDisplayMenu"][3] if it[0] == "Polygons")
    return display[1]


def _leaves(items, prefix):
    for it in items:
        if it[0] == "-":
            continue
        path = f"{prefix}/{it[0]}"
        if len(it) > 1:
            yield from _leaves(it[1], path)
        else:
            yield path


class _Layout:
    """Records what an item draws."""

    def __init__(self):
        self.log = []
        self.icons = []

    def prop(self, owner, attr, text="", icon=None, **_kw):
        self.log.append(("prop", owner, attr, text))
        if icon is not None:
            self.icons.append(icon)

    def prop_enum(self, owner, attr, value, text=""):
        self.log.append(("prop_enum", owner, attr, text))

    def operator(self, idname, text="", icon=None, **_kw):
        props = types.SimpleNamespace()
        self.log.append(("op", idname, text, props))
        if icon is not None:
            self.icons.append(icon)
        return props

    def label(self, text="", **_kw):
        self.log.append(("label", text))


def test_polygons_is_a_submenu_in_maya_order():
    assert POLYGONS not in menu_map.MAP            # a submenu now, not a leaf
    labels = [it[0] for it in _children() if it[0] != "-"]
    assert labels[:2] == ["Backface Culling", "Culling Options"]
    i = labels.index("Face Normals")
    assert labels[i:i + 4] == ["Face Normals", "Vertex Normals", "Tangents", "Normals Size..."]
    assert labels[-3:] == ["Reset Display", "Limit to Selected", "Custom Polygon Display"]
    assert f"{POLYGONS}/Custom Polygon Display" in menu_sets.OPTION_BOXES
    paths = {p for p, _it in menu_sets.iter_items()}
    assert f"{POLYGONS}/Face Normals" in paths


def test_every_leaf_mapped_or_noticed():
    for path in _leaves(_children(), POLYGONS):
        if path in menu_map.MAP:
            continue
        substitute, line = notices.NOTICES[path]          # its own notice, not the Display category
        assert substitute and "Blender" in line, (path, line)


def _meshes(n=3):
    """``n`` fresh meshes (the scene's own objects removed), all selected, the first active, normals display off."""
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    obs = []
    for i in range(n):
        bpy.ops.mesh.primitive_cube_add(location=(3 * i, 0, 0))
        obs.append(bpy.context.object)
    for ob in obs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    return obs


def _limit(on):
    setattr(preferences.get(bpy.context), object_normals.LIMIT_PREF, on)


def test_normals_items_toggle_the_mesh_display():
    assert menu_map.spec(f"{POLYGONS}/Face Normals") == ("op", "allset.poly_normals_display", {"kind": 'FACE'})
    assert menu_map.spec(f"{POLYGONS}/Vertex Normals") == ("op", "allset.poly_normals_display", {"kind": 'VERTEX'})
    assert menu_map.spec(f"{POLYGONS}/Limit to Selected") == (
        "prop", f"addon_prefs.{object_normals.LIMIT_PREF}", {})
    assert f"{POLYGONS}/Limit to Selected" not in notices.NOTICES
    assert preferences.get(bpy.context).bl_rna.properties[object_normals.LIMIT_PREF].default is False


def test_normals_act_on_every_mesh_and_stay_after_deselecting():
    _limit(False)
    a, b, c = _meshes()
    bpy.ops.object.select_all(action='DESELECT')
    a.select_set(True)
    assert bpy.ops.allset.menu_item(item=f"{POLYGONS}/Face Normals") == {'FINISHED'}
    assert all(ob.allset_face_normals for ob in (a, b, c))           # every mesh, not only the selected one
    assert not any(ob.allset_vertex_normals for ob in (a, b, c))
    bpy.ops.object.select_all(action='DESELECT')
    assert all(ob.allset_face_normals for ob in (a, b, c))           # kept on the mesh
    bpy.ops.allset.menu_item(item=f"{POLYGONS}/Face Normals")       # nothing selected: still every mesh
    assert not any(ob.allset_face_normals for ob in (a, b, c))


def test_mixed_meshes_all_get_the_active_mesh_s_opposite():
    _limit(False)
    a, b, c = _meshes()
    b.allset_vertex_normals = True
    bpy.context.view_layer.objects.active = b
    bpy.ops.allset.poly_normals_display(kind='VERTEX')
    assert not any(ob.allset_vertex_normals for ob in (a, b, c))
    b.allset_vertex_normals = True
    bpy.context.view_layer.objects.active = a
    bpy.ops.allset.poly_normals_display(kind='VERTEX')
    assert all(ob.allset_vertex_normals for ob in (a, b, c))


def test_limit_to_selected_acts_on_the_selected_meshes_only():
    a, b, c = _meshes()
    _limit(True)
    try:
        bpy.ops.object.select_all(action='DESELECT')
        b.select_set(True)
        bpy.ops.allset.menu_item(item=f"{POLYGONS}/Vertex Normals")
        assert [ob.allset_vertex_normals for ob in (a, b, c)] == [False, True, False]
        bpy.ops.object.select_all(action='DESELECT')
        assert b.allset_vertex_normals                                   # kept after deselecting
        assert bpy.ops.allset.poly_normals_display(kind='VERTEX') == {'CANCELLED'}   # nothing selected: no change
        assert [ob.allset_vertex_normals for ob in (a, b, c)] == [False, True, False]
    finally:
        _limit(False)


def test_normals_display_undoes_and_is_saved_with_the_mesh():
    import os
    import tempfile
    _limit(False)
    a = _meshes(1)[0]
    name = a.name
    bpy.ops.ed.undo_push(message="before")
    bpy.ops.allset.poly_normals_display('EXEC_DEFAULT', True, kind='FACE')
    assert bpy.data.objects[name].allset_face_normals
    path = os.path.join(tempfile.mkdtemp(), "normals.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
    bpy.ops.ed.undo()
    assert not bpy.data.objects[name].allset_face_normals
    with bpy.data.libraries.load(path) as (_src, dst):
        dst.objects = [name]
    loaded = dst.objects[0]
    assert loaded.allset_face_normals
    bpy.data.objects.remove(loaded)


def test_ae_rows_are_the_mesh_s_own_switches():
    ae_layout = import_module(kit.MODULE + ".ui.ae_layout")
    rows = [r for sec in ae_layout.MESH for r in sec.rows if r[0] == "prop"]
    assert ("prop", "ob", "allset_face_normals", "Display Normals (Face)") in rows
    assert ("prop", "ob", "allset_vertex_normals", "Display Normals (Vertex)") in rows


def test_marking_menu_normals_items_toggle_the_mesh_display():
    menus = open(inspect.getsourcefile(import_module(kit.MODULE + ".marking.menus")), encoding="utf-8").read()
    for kind in ("FACE", "VERTEX"):
        assert menus.count(f"(\"allset.poly_normals_display\", {{\"kind\": '{kind}'}})") == 1, kind
    assert "show_face_normals" not in menus and "show_vertex_normals" not in menus


def test_edit_mode_mesh_gives_its_normals_lines():
    _limit(False)
    a = _meshes(1)[0]
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.transform.translate(value=(0, 0, 2))
        dg = bpy.context.evaluated_depsgraph_get()
        lines = object_normals.world_segments(a, "FACE", dg, 0.5)
        assert lines is not None and len(lines) == 12, lines
        assert abs(lines[0::2][:, 2].mean() - 2.0) < 1e-4            # the edited (moved) mesh, not the saved one
        assert len(object_normals.world_segments(a, "VERTEX", dg, 0.5)) == 16
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')


def test_the_menu_s_own_view_wins():
    space = _view()
    ctx = types.SimpleNamespace(space_data=space, screen=None)
    owner, _attr = menu_sets.prop_owner(ctx, "view3d.shading.show_backface_culling")
    assert owner == space.shading


def test_greyed_without_a_3d_view():
    no_view = types.SimpleNamespace(space_data=None, screen=types.SimpleNamespace(areas=()))
    assert menu_sets.prop_owner(no_view, "view3d.overlay.show_face_normals")[0] is None
    assert menu_sets.set_prop(no_view, "view3d.overlay.show_face_normals", {}) == {'CANCELLED'}


def test_menu_item_toggles_the_overlay():
    shading = _view().shading
    shading.show_backface_culling = False
    bpy.ops.allset.menu_item(item=f"{POLYGONS}/Backface Culling")
    assert shading.show_backface_culling is True
    shading.show_backface_culling = False


def test_standard_and_soft_hard_edges_are_a_radio_pair():
    overlay = _view().overlay
    bpy.ops.allset.menu_item(item=f"{POLYGONS}/Standard Edges")
    assert overlay.show_edge_sharp is False
    bpy.ops.allset.menu_item(item=f"{POLYGONS}/Soft/Hard Edges")
    assert overlay.show_edge_sharp is True
    lay = _Layout()
    menu_sets.draw_item(lay, f"{POLYGONS}/Soft/Hard Edges", "Soft/Hard Edges")
    assert lay.log[0][0] == "op" and lay.log[0][1] == "allset.menu_set_value", lay.log


def test_normals_size_is_a_window_until_ok():
    # Maya's window stays open while the slider is dragged: a kit window, not a popup a click outside closes
    assert poly_display.KIND in marked_window.KINDS
    marks = [frozenset(v) for v in marked_window.KINDS.values()]
    assert len(marks) == len(set(marks)), "two marked windows share a flag pair"
    src = inspect.getsource(poly_display.ALLSET_OT_normals_size)
    assert "invoke_props_dialog" not in src and "open_window" in src
    assert menu_map.spec(f"{POLYGONS}/Normals Size...") == ("op", "allset.normals_size", {})
    assert poly_display.ALLSET_PT_normals_size.bl_category == "Tool"


def test_normals_size_slider_is_the_overlay_property():
    # the slider is the 3D View's own property: the normals follow it while it is dragged; OK closes the window.
    # Drawn in the kit window, whose screen has no 3D View: the main window's view is found
    ctx = types.SimpleNamespace(space_data=None, screen=types.SimpleNamespace(areas=()),
                                window_manager=bpy.context.window_manager)
    assert status_line.view3d_space(ctx) == _view()
    lay = _Layout()
    poly_display.draw(lay, ctx)
    wm = bpy.context.window_manager
    assert ("prop", wm, poly_display.SIZE_PROP, "Normals Size") in lay.log, lay.log
    assert [e[1:3] for e in lay.log if e[0] == "op"] == [("allset.marked_window_close", "OK")]


def test_normals_size_slider_goes_down_to_0_001():
    # Blender's own slider stops at 0.01 (soft min, 2 decimals); the kit's slider is the same overlay length
    rna = bpy.types.WindowManager.bl_rna.properties[poly_display.SIZE_PROP]
    assert abs(rna.soft_min - 0.001) < 1e-9 and rna.precision == 3
    wm, overlay = bpy.context.window_manager, _view().overlay
    setattr(wm, poly_display.SIZE_PROP, 0.001)
    assert abs(overlay.normals_length - 0.001) < 1e-7
    overlay.normals_length = 0.25
    assert abs(getattr(wm, poly_display.SIZE_PROP) - 0.25) < 1e-6
    overlay.normals_length = 0.1


def test_normals_size_opens_small_the_first_time():
    # seeded under the name the kit window is remembered by (else the first window copies the whole 3D View)
    assert poly_display.PLACE == f"marked:{poly_display.KIND}"
    assert 'f"marked:{kind}"' in inspect.getsource(marked_window.open_window)
    rect = poly_display.first_place(bpy.context)
    assert rect is not None
    window = bpy.context.window
    area = max(window.screen.areas, key=lambda a: a.width * a.height)
    scale = bpy.context.preferences.system.ui_scale or 1.0      # 0 in background
    assert rect[2:] == (int(poly_display.WINDOW_PX[0] * scale), int(poly_display.WINDOW_PX[1] * scale))
    rel = (rect[0] - window.x, rect[1] - window.y, rect[2], rect[3])
    bounds = (area.x, area.y, area.width, area.height)
    room = 2 * poly_display.WINDOW_MARGIN_PX
    if area.width > rect[2] + room and area.height > rect[3] + room:
        assert window_places.fit(rel, bounds) == rel          # inside the area: carved as it is


def test_reset_display_back_to_factory():
    _limit(False)
    a, b, _c = _meshes()
    a.allset_face_normals = b.allset_vertex_normals = True
    bpy.ops.object.select_all(action='DESELECT')
    space = _view()
    space.overlay.show_face_normals = space.overlay.show_vertex_normals = True
    space.overlay.normals_length = 1.5
    space.overlay.show_edge_sharp = False
    space.shading.show_backface_culling = True
    wm = bpy.context.window_manager
    assert bpy.ops.allset.menu_item(item=f"{POLYGONS}/Texture Border Edges") == {'FINISHED'}
    assert wm.allset_texture_border_edges, "Texture Border Edges toggled on (#729)"
    assert bpy.ops.allset.menu_item(item=f"{POLYGONS}/Reset Display") == {'FINISHED'}
    assert not wm.allset_texture_border_edges, "Reset Display turns Texture Border Edges off (#729)"
    for owner, prop, value in poly_display.FACTORY:
        got = getattr(getattr(space, owner), prop)
        assert (abs(got - value) < 1e-6) if isinstance(value, float) else got == value, (prop, got)
    assert not (a.allset_face_normals or b.allset_vertex_normals)      # every mesh (Limit to Selected off)


def test_custom_polygon_display_is_the_overlay_popover():
    assert menu_map.spec(f"{POLYGONS}/Custom Polygon Display") == (
        "v3d", "wm.call_panel", {"name": "VIEW3D_PT_overlay_edit_mesh", "keep_open": True})
    assert hasattr(bpy.types, "VIEW3D_PT_overlay_edit_mesh")
    # vertex size / edge width are theme preferences: the items open them, they don't write them (#43)
    theme = bpy.context.preferences.themes[0].view_3d
    assert hasattr(theme, "vertex_size") and hasattr(theme, "edge_width")
    for label, name in (("Vertex Size...", "Vertex Size"), ("Edge Width...", "Edge Width")):
        assert menu_map.spec(f"{POLYGONS}/{label}") == ("op", "allset.theme_setting", {"name": name})
        assert notices.tooltip(f"{POLYGONS}/{label}", mapped=True)
    assert hasattr(bpy.types, "ALLSET_OT_theme_setting")
    # Blender 5.2 lists the theme sections folded: the Preferences window's search field finds the setting
    assert "search_filter" in bpy.types.SpacePreferences.bl_rna.properties


def test_torn_off_check_items_keep_their_check_mark():
    # the 3D View check items are a button that sets every 3D View (#731), its check mark the icon: the same in a
    # torn-off menu (menu emboss in a panel, where Blender drops a check box)
    maya_dock = import_module(kit.MODULE + ".ui.maya_dock")
    overlay = _view().overlay
    for torn in (False, True):
        for on in (True, False):
            overlay.show_face_center = on
            maya_dock._drawing_torn[0] = torn
            try:
                lay = _Layout()
                menu_sets.draw_item(lay, f"{POLYGONS}/Face Centers", "Face Centers")
            finally:
                maya_dock._drawing_torn[0] = False
            assert lay.log[0][:3] == ("op", "allset.menu_set_value", "Face Centers"), lay.log
            props = lay.log[0][3]
            assert (props.target, props.value) == ("view3d.overlay.show_face_center", repr(not on)), props
            assert lay.icons == ['CHECKBOX_HLT' if on else 'CHECKBOX_DEHLT'], lay.icons
    overlay.show_face_center = False


def test_a_place_cut_on_four_sides_still_counts_as_carved():
    # Blender 5.2: the 340 x 120 place carved with four splits came out 338 x 116, 3 px higher; the old
    # 3 px slack took that for a failed carve and the window copied the whole 3D View
    rect = (62, 1163, 340, 120)
    assert window_places.carved((62, 1166, 338, 116), rect)
    assert not window_places.carved((403, 122, 1699, 1221), rect)
