"""#729: texture border edges in the 3D View. The UV shell borders are drawn thick and white over the edge wire,
from the UVs (a cube's own shell borders show at once, not only cut edges); the UV Editor's Texture Borders
switch shows them in the 3D View too while a UV Editor is open; Display > Polygons > Texture Border Edges shows them
without one, and Reset Display turns it off. GUI: tests/gui/gui_issue729_texture_borders_3d.py."""

import types
from importlib import import_module

import bmesh
import bpy
import numpy as np
from mathutils import Matrix

import kit

b3d = import_module(kit.MODULE + ".ui.uv_borders_3d")
uv_arrays = import_module(kit.MODULE + ".operators.uv_arrays")
uvt = import_module(kit.MODULE + ".operators.uv_tools")
cut_sew = import_module(kit.MODULE + ".operators.cut_sew")
menu_map = import_module(kit.MODULE + ".ui.menu_map")


def _cube():
    if bpy.context.object is not None and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    bpy.ops.mesh.primitive_cube_add()
    ob = bpy.context.object
    bpy.ops.object.mode_set(mode='EDIT')
    return ob


def _pairs(ob):
    bm = bmesh.from_edit_mesh(ob.data)
    uv = bm.loops.layers.uv.active
    a = uv_arrays.read(ob, bm, uv, bpy.context.evaluated_depsgraph_get())
    return bm, uv, {tuple(sorted(p)) for p in b3d.border_edges(a)[1].tolist()}


def test_a_new_cube_shows_its_own_shell_borders():
    ob = _cube()
    bm, uv, pairs = _pairs(ob)
    assert not any(e.seam for e in bm.edges), "no seams: the borders come from the UVs"
    want = {tuple(sorted(v.index for v in e.verts)) for e in cut_sew.border_edges(bm, uv)}
    assert len(pairs) == 7, f"the cube's unfolded cross has 7 cut edges: {len(pairs)}"
    assert pairs == want, "the same edges the UV Editor draws thick"
    pts, sel = b3d.world_lines(ob)
    assert pts.shape == (14, 3) and sel is None, pts.shape
    edges = b3d._cache[ob.as_pointer()][1]
    bm.edges.ensure_lookup_table()
    for el in (*bm.verts, *bm.edges, *bm.faces):
        el.select = False
    bm.edges[int(edges[2])].select_set(True)
    _pts, sel = b3d.world_lines(ob, edge_mode=True)
    assert sel.tolist() == [i == 2 for i in range(7)], "the selected border edge, read again without an update"


def test_a_cut_edge_shows_at_once():
    ob = _cube()
    bm, uv, before = _pairs(ob)
    bm.edges.ensure_lookup_table()
    inner = next(e for e in bm.edges if tuple(sorted(v.index for v in e.verts)) not in before)
    uvt.cut(bm, uv, [inner])
    bmesh.update_edit_mesh(ob.data)
    _bm, _uv, after = _pairs(ob)
    key = tuple(sorted(v.index for v in inner.verts))
    assert key in after and len(after) == len(before) + 1, (len(before), len(after))


def test_hidden_faces_drop_their_borders():
    ob = _cube()
    bm, _uv, before = _pairs(ob)
    for f in bm.faces:
        f.hide_set(True)
    bmesh.update_edit_mesh(ob.data)
    _bm, _uv, after = _pairs(ob)
    assert before and not after


def test_when_they_show():
    ctx = types.SimpleNamespace(mode='EDIT_MESH', window_manager=types.SimpleNamespace(
        windows=[], allset_texture_border_edges=False, allset_uv_texture_borders=True))
    orig = cut_sew.tool_active
    cut_sew.tool_active = lambda _c: False
    try:
        assert not b3d.shown(ctx), "Texture Borders on but no UV Editor open: not in the 3D View"
        ctx.window_manager.allset_texture_border_edges = True
        assert b3d.shown(ctx), "Display > Polygons > Texture Border Edges on"
        ctx.window_manager.allset_texture_border_edges = False
        area = types.SimpleNamespace(type='IMAGE_EDITOR', ui_type='UV')
        ctx.window_manager.windows = [types.SimpleNamespace(screen=types.SimpleNamespace(areas=[area]))]
        assert b3d.shown(ctx), "a UV Editor is open with Texture Borders on"
        ctx.window_manager.allset_uv_texture_borders = False
        assert not b3d.shown(ctx), "the UV Editor's switch takes them off in the 3D View too"
        area.ui_type = 'IMAGE_EDITOR'
        ctx.window_manager.allset_uv_texture_borders = True
        assert not b3d.shown(ctx), "an Image Editor is not a UV Editor"
        cut_sew.tool_active = lambda _c: True
        assert b3d.shown(ctx), "the 3D Cut and Sew UV Tool shows them"
    finally:
        cut_sew.tool_active = orig


def test_pulled_toward_the_eye_on_the_same_ray():
    pts = np.array(((1.0, 2.0, 3.0), (-1.0, 0.0, 0.5)))
    eye = np.array((0.0, -10.0, 0.0))
    view = Matrix.Translation(eye).inverted()
    persp = types.SimpleNamespace(view_matrix=view, is_perspective=True, view_distance=10.0)
    out = b3d.toward_eye(pts, persp)
    for p, q in zip(pts, out):
        a, b = p - eye, q - eye
        assert np.linalg.norm(b) < np.linalg.norm(a), "nearer the eye"
        assert np.allclose(np.cross(a, b), 0.0, atol=1e-9), "on the same ray: the same pixels"
    ortho = types.SimpleNamespace(view_matrix=Matrix.Identity(4), is_perspective=False, view_distance=10.0)
    out = b3d.toward_eye(pts, ortho)
    assert np.allclose(out[:, :2], pts[:, :2]) and np.all(out[:, 2] > pts[:, 2]), "ortho: along the view axis"


def test_menu_and_defaults():   # the toggle and Reset Display: tests/test_display_polygons.py
    assert menu_map.MAP["Display/Polygons/Texture Border Edges"] == (
        "prop", "window_manager.allset_texture_border_edges", {}), "the kit's thick borders, not Blender's seams"
    wm = bpy.context.window_manager
    assert wm.allset_texture_border_edges is False, "off by default"
    assert wm.allset_uv_texture_borders is True, "the UV Editor's Texture Borders on by default"
