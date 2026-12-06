"""#674: UV Editor View > UV Distortion (7) colours each face by its UV density against its shell's mean, like Maya:
white = fair, red = too little UV space (stretched), blue = too much (squeezed); in Object Mode too."""

from importlib import import_module

import bmesh
import bpy
import numpy as np

import kit

dist = import_module(kit.MODULE + ".ui.uv_distortion")
icons = import_module(kit.MODULE + ".ui.editor_icon_data")
menu_map = import_module(kit.MODULE + ".ui.editor_menu_map")
mapping = import_module(kit.MODULE + ".keymap.mapping")

WHITE = 235.0 / 255.0


def test_colour_ends():
    c = dist.colours([1.0, 1e-9, 1e9, 0.0])
    assert np.allclose(c[0], (WHITE, WHITE, WHITE, dist.ALPHA))
    assert np.allclose(c[1, :3], np.minimum(dist.RED, 1), atol=1e-3) and np.allclose(c[2, :3], dist.BLUE, atol=1e-3)
    assert np.allclose(c[3, :3], np.minimum(dist.RED, 1))      # no UV at all: fully red
    assert c[:, :3].max() <= 1.0
    # half and twice the fair size are tinted the same amount, red and blue
    half, double = dist.colours([0.5, 2.0])
    t = 1.0 - np.exp(-1.0 / 9.0)
    assert np.isclose(half[1], WHITE * (1 - t) + dist.RED[1] * t) and half[0] > WHITE
    assert np.isclose(double[0], WHITE * (1 - t) + dist.BLUE[0] * t)
    assert half[0] > half[1] and double[2] > double[0]


def _two_faces(wl, wr, h):
    """Two 1 x 1 quads side by side in one UV shell: UV widths ``wl`` / ``wr``, both ``h`` tall."""
    co = [(0, 0, 0), (1, 0, 0), (2, 0, 0), (0, 1, 0), (1, 1, 0), (2, 1, 0)]
    corner_vert = [0, 1, 4, 3, 1, 2, 5, 4]
    uv = [(0, 0), (wl, 0), (wl, h), (0, h), (wl, 0), (wl + wr, 0), (wl + wr, h), (wl, h)]
    return co, corner_vert, uv, [0, 4], [4, 4]


def test_stretch_of_a_rectangle():
    co, cv, uv, starts, totals = _two_faces(0.2, 0.6, 0.8)
    m, a3 = dist.stretch(co, cv, uv, starts, totals)
    assert np.allclose(a3, [1, 1]) and np.allclose(m, [0.2 ** 2 + 0.8 ** 2, 0.6 ** 2 + 0.8 ** 2])
    # a sheared triangle: m does not depend on which corner the fan starts from
    m1, _ = dist.stretch([(0, 0, 0), (2, 0, 0), (0.5, 1, 0)], [0, 1, 2], [(0, 0), (1, 0), (0.7, 0.3)], [0], [3])
    m2, _ = dist.stretch([(0, 0, 0), (2, 0, 0), (0.5, 1, 0)], [1, 2, 0], [(1, 0), (0.7, 0.3), (0, 0)], [0], [3])
    assert np.isclose(m1[0], m2[0])


def test_ratios_against_the_shell_mean():
    # the two faces of one shell (UV widths 0.2 / 0.6) get red / blue that fade as the shell gets taller in UV
    # space, and a shell of one face is white
    reds = []
    for h, want in ((0.2, (1 / 3, 5 / 3)), (0.8, (0.68 / 0.84, 1.0 / 0.84)), (3.2, None)):
        co, cv, uv, starts, totals = _two_faces(0.2, 0.6, h)
        m, a3 = dist.stretch(co, cv, uv, starts, totals)
        r = dist.ratios(m, a3, dist.shells(cv, uv, starts, totals))
        if want is not None:
            assert np.allclose(r, want), (h, r)
        reds.append(dist.colours(r)[0])
    assert reds[0][1] < reds[1][1] < reds[2][1] <= WHITE + 1e-9     # less red each time
    assert np.allclose(dist.colours(dist.ratios([3.0], [1.0], [0]))[0, :3], WHITE)
    # two shells of different density: each shell on its own is even, so every face is white
    assert np.allclose(dist.ratios([1, 1, 4, 4], [1, 1, 1, 1], [0, 0, 1, 1]), 1.0)
    # no surface area: left out of the mean, white
    assert np.allclose(dist.ratios([5, 1, 3], [0, 1, 1], [0, 0, 0]), [1.0, 0.5, 1.5])


def test_shells():
    # the second quad's UVs are cut off from the first (two shells); a third quad shares the first one's UVs along
    # an edge (same shell)
    starts, totals = [0, 4, 8], [4, 4, 4]
    corner_vert = [0, 1, 2, 3, 1, 4, 5, 2, 3, 2, 6, 7]
    uv = [(0, 0), (1, 0), (1, 1), (0, 1), (5, 0), (7, 0), (7, 1), (5, 1), (0, 1), (1, 1), (1, 3), (0, 3)]
    sh = dist.shells(corner_vert, uv, starts, totals)
    assert sh[0] == sh[2] and sh[0] != sh[1]


def _cube_with_square_faces():
    """A cube whose six faces each have the same UV area, as separate shells joined into one (cross layout)."""
    bpy.ops.mesh.primitive_cube_add()
    ob = bpy.context.active_object
    me = ob.data
    if not me.uv_layers:
        me.uv_layers.new()
    return ob


def test_object_mode_colours_follow_the_points_not_the_object_scale():
    ob = _cube_with_square_faces()
    me = ob.data
    dist._forget()
    pts, cols = dist.object_arrays(ob)
    assert len(pts) == 3 * 12 and len(cols) == len(pts)
    base = cols.copy()
    ob.scale = (3.0, 1.0, 1.0)                    # the object's scale: the colours stay (object space)
    dist._forget()
    assert np.allclose(dist.object_arrays(ob)[1], base)
    ob.scale = (1.0, 1.0, 1.0)
    for v in me.vertices:                         # the points themselves: faces along X become 3 times larger
        v.co.x *= 3.0
    me.update()
    dist._forget()
    _pts, cols = dist.object_arrays(ob)
    reds = cols[:, 0] > cols[:, 2] + 1e-3
    blues = cols[:, 2] > cols[:, 0] + 1e-3
    assert reds.any() and blues.any(), cols[::3]
    if np.allclose(base[:, :3], WHITE, atol=1e-3):    # (Blender's cube: every face the same UV area)
        assert reds.sum() == 3 * 8 and blues.sum() == 3 * 4
    bpy.data.objects.remove(ob)


def test_edit_mode_reads_the_shown_faces():
    ob = _cube_with_square_faces()
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        bpy.context.scene.tool_settings.use_uv_select_sync = True
        bm = bmesh.from_edit_mesh(ob.data)
        for f in bm.faces:
            f.hide_set(f.index == 0)
        bmesh.update_edit_mesh(ob.data)
        dist._forget()
        got = dist.edit_arrays(ob, True)
        assert got is not None
        pts, cols, arrays, _bm, _uv, shown = got
        assert shown.sum() == 5 and len(pts) == 3 * 10 and len(cols) == len(pts)
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')
        bpy.data.objects.remove(ob)


def test_icon_menu_and_key_switch_the_kit_display():
    assert "allset_uv_distortion" in bpy.types.WindowManager.bl_rna.properties
    row = next(i for i in icons.UV_ICONS if i != "|" and i[0] == "uv_distortion")
    assert row[2] == ("prop", "window_manager.allset_uv_distortion", {})
    assert menu_map.MAP[f"{menu_map.UV}/View/UV Distortion"] == ("prop", "window_manager.allset_uv_distortion", {})
    entry = mapping.ENTRIES["polyTexturePlacementPanel:ToggleUVDistortion"]
    assert "DISTORTION" in repr(entry)
    wm = bpy.context.window_manager
    assert wm.allset_uv_distortion is False
    wm.allset_uv_distortion = True
    wm.allset_uv_distortion = False
