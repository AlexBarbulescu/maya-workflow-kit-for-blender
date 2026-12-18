"""Select > Similar on components, like Maya: faces with the same area and perimeter, vertices with the same edge
lengths and angles between them, edges with the same length and similar ends; the Similarity Tolerance option."""
from importlib import import_module

import bmesh
import bpy

import kit

MODE = {"vtx": (True, False, False), "e": (False, True, False), "f": (False, False, True)}


def _grid(n=4, size=4.0):
    """An n x n quad grid of size x size on the ground (Maya's polyPlane 4 x 4 subdivisions by default)."""
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    step = size / n
    verts = [(-size / 2 + i * step, -size / 2 + j * step, 0.0) for j in range(n + 1) for i in range(n + 1)]
    faces = [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i)
             for j in range(n) for i in range(n)]
    me = bpy.data.meshes.new("grid")
    me.from_pydata(verts, [], faces)
    ob = bpy.data.objects.new("grid", me)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    return ob


def _run(ob, kind, pick, **kw):
    """Select the elements ``pick(bm)`` chooses, run Select > Similar, return the selected elements' indices."""
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.context.scene.tool_settings.mesh_select_mode = MODE[kind]
    bm = bmesh.from_edit_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    for el in (*bm.verts, *bm.edges, *bm.faces):
        el.select_set(False)
    for el in pick(bm):
        el.select_set(True)
    bmesh.update_edit_mesh(ob.data)
    if kw:
        bpy.ops.allset.select_similar(**kw)
    else:
        bpy.ops.allset.menu_item(item="Select/Similar")
    bm = bmesh.from_edit_mesh(ob.data)
    seq = bm.verts if kind == "vtx" else bm.edges if kind == "e" else bm.faces
    out = {el.index for el in seq if el.select}
    bpy.ops.object.mode_set(mode='OBJECT')
    return out


def _vert(x, y):
    return lambda bm: [min(bm.verts, key=lambda v: (v.co.x - x) ** 2 + (v.co.y - y) ** 2)]


def test_vertices_by_edges_around():
    ob = _grid()
    assert len(_run(ob, "vtx", _vert(0, 0))) == 9          # inner vertices (4 edges)
    assert len(_run(ob, "vtx", _vert(-2, -2))) == 4        # corners
    assert len(_run(ob, "vtx", _vert(-1, -2))) == 12       # border vertices off the corners
    assert len(_run(ob, "vtx", lambda bm: _vert(-2, -2)(bm) + _vert(0, 0)(bm))) == 13   # both kinds


def test_edges_by_length_and_ends():
    ob = _grid()

    def inner(bm):        # an edge between two inner vertices
        return [next(e for e in bm.edges if all(abs(v.co.x) < 1.5 and abs(v.co.y) < 1.5 for v in e.verts))]

    def corner(bm):       # a border edge at a corner
        return [next(e for e in bm.edges if any(abs(v.co.x) > 1.9 and abs(v.co.y) > 1.9 for v in e.verts))]

    assert len(_run(ob, "e", inner)) == 12
    assert len(_run(ob, "e", corner)) == 8


def test_faces_by_area_and_perimeter():
    ob = _grid()
    assert len(_run(ob, "f", lambda bm: [bm.faces[0]])) == 16     # every quad is the same size
    # stretch the last column: its faces are no longer the same
    for v in ob.data.vertices:
        if v.co.x > 1.9:
            v.co.x += 0.5
    assert len(_run(ob, "f", lambda bm: [bm.faces[0]])) == 12
    assert len(_run(ob, "f", lambda bm: [max(bm.faces, key=lambda f: f.calc_center_median().x)])) == 4


def test_tolerance():
    ob = _grid(n=2, size=2.0)
    for v in ob.data.vertices:            # the right column a little wider
        if v.co.x > 0.9:
            v.co.x += 0.002
    pick = lambda bm: [min(bm.faces, key=lambda f: f.calc_center_median().x)]
    assert len(_run(ob, "f", pick, tolerance=0.001)) == 2          # the window's start value: the wider faces differ
    assert len(_run(ob, "f", pick, tolerance=0.1)) == 4


def test_option_window():
    ow = import_module(kit.MODULE + ".operators.option_windows")
    w = ow.find_path("Select/Similar")
    assert w is not None and w.title == "Select Similar Options", w
    assert [(f.name, f.default) for f in w.fields] == [("tolerance", 0.001)]
    ob = _grid(n=2, size=2.0)
    for v in ob.data.vertices:
        if v.co.x > 0.9:
            v.co.x += 0.002
    pick = lambda bm: [min(bm.faces, key=lambda f: f.calc_center_median().x)]
    try:
        ow.store("select_similar", {"tolerance": 0.1})
        assert len(_run(ob, "f", pick)) == 4, "a plain menu click uses the saved tolerance"
    finally:
        ow.store("select_similar", None)
    assert len(_run(ob, "f", pick)) == 2

