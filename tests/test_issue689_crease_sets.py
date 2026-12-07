"""#689: Crease Set Editor (ui/crease_sets.py). New = creaseSet<N> at 2.0 from the selected edges / vertices; a
component is in one set at most; the set's value creases every member; Remove / Delete set the crease back to 0;
Bake keeps the creases and drops the sets; Create Crease Sets from Mesh makes one set per crease value; one undo
takes a New back (set and creases)."""

from importlib import import_module

import bmesh
import bpy

import kit

cs = import_module(kit.MODULE + ".ui.crease_sets")
mesh_tools = import_module(kit.MODULE + ".operators.mesh_tools")
compat = import_module(kit.MODULE + ".compat")
mw = import_module(kit.MODULE + ".ui.marked_window")
emm = import_module(kit.MODULE + ".ui.editor_menu_map")
emd = import_module(kit.MODULE + ".ui.editor_menu_data")
mm = import_module(kit.MODULE + ".ui.menu_map")


def _ok(r):
    assert r == {'FINISHED'}, r


def _cube(name="pCube1"):
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    me = bpy.data.meshes.new(name + "Shape")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    for o in bpy.context.view_layer.objects:
        o.select_set(o == ob)
    bpy.context.view_layer.objects.active = ob
    return ob


def _fresh():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.wm.read_homefile(use_empty=True)
    bpy.context.window_manager.allset_cs_current = 0
    return _cube()


def _edit(ob, edges=(), verts=()):
    """Edit Mode on ``ob`` with exactly ``edges`` (or, in vertex mode, ``verts``) selected."""
    if ob.mode != 'EDIT':
        bpy.ops.object.mode_set(mode='EDIT')
    ts = bpy.context.tool_settings
    ts.mesh_select_mode = (bool(verts), not verts, False)
    bm = bmesh.from_edit_mesh(ob.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    for seq in (bm.faces, bm.edges, bm.verts):
        for el in seq:
            el.select = False
    for i in edges:
        bm.edges[i].select_set(True)
    for i in verts:
        bm.verts[i].select = True
    bmesh.update_edit_mesh(ob.data)


def _creases(ob, kind='EDGE'):
    """{index: Maya crease} of the creased edges (or vertices)."""
    me = ob.data
    if me.is_editmode:
        bm = bmesh.from_edit_mesh(me)
        seq = bm.verts if kind == 'VERT' else bm.edges
        lay = seq.layers.float.get("crease_vert" if kind == 'VERT' else "crease_edge")
        if lay is None:
            return {}
        return {el.index: round(mesh_tools.blender_to_maya_crease(el[lay]), 3) for el in seq if el[lay] > 0}
    attr = me.attributes.get("crease_vert" if kind == 'VERT' else "crease_edge")
    if attr is None:
        return {}
    return {i: round(mesh_tools.blender_to_maya_crease(d.value), 3) for i, d in enumerate(attr.data) if d.value > 0}


def _rows():
    scene = bpy.context.scene
    counts = cs.stats(scene)
    return [(s.name, round(s.value, 3), counts.get(s.set_id, (0, 0))) for s in cs.sets(scene)]


def test_registered_and_wired():
    for op in ("crease_set_editor", "crease_set_new", "crease_set_add", "crease_set_remove", "crease_set_select",
               "crease_set_delete", "crease_set_bake", "crease_set_from_mesh", "crease_set_from_selection",
               "crease_set_hardness", "crease_set_pick"):
        assert compat.has_op(bpy.ops.allset, op), op
    assert hasattr(bpy.types, "ALLSET_PT_crease_set_editor")
    assert mm.MAP["Windows/Modeling Editors/Crease Sets"] == ("allset.crease_set_editor", {})
    menus = [title for title, _items in emd.EDITORS["Crease Set Editor"]]
    assert menus == ["Edit", "Display", "Settings"], menus
    for label in ("Select Crease Sets From Selection", "Bake Crease Values to Mesh", "Create Crease Sets from Mesh",
                  "Set Edge Hardness from Crease Values"):
        assert f"Crease Set Editor/Edit/{label}" in emm.MAP, label
    marks = [frozenset(v) for v in mw.KINDS.values()]
    assert len(marks) == len(set(marks)), "two editor kinds share a flag pair"


def test_new_names_value_and_creases():
    ob = _fresh()
    _edit(ob, edges=(0, 1))
    _ok(bpy.ops.allset.crease_set_new())
    assert _rows() == [("creaseSet1", 2.0, (2, 2))], _rows()
    assert _creases(ob) == {0: 2.0, 1: 2.0}, _creases(ob)
    sel = [e.index for e in bmesh.from_edit_mesh(ob.data).edges if e.select]
    assert sel == [0, 1], sel                                       # the selection stays
    _edit(ob, verts=(5,))
    _ok(bpy.ops.allset.crease_set_new())
    assert [r[0] for r in _rows()] == ["creaseSet1", "creaseSet2"], _rows()
    assert _creases(ob, 'VERT') == {5: 2.0}, _creases(ob, 'VERT')
    cur = cs.current(bpy.context)
    assert cur is not None and cur.name == "creaseSet2"


def test_one_set_per_component_and_value_drives_members():
    ob = _fresh()
    _edit(ob, edges=(0, 1))
    _ok(bpy.ops.allset.crease_set_new())
    first = cs.current(bpy.context)
    _edit(ob, edges=(1, 2))
    _ok(bpy.ops.allset.crease_set_new())
    assert [r[2][0] for r in _rows()] == [1, 2], _rows()            # edge 1 moved to creaseSet2
    first.value = 3.5
    assert _creases(ob) == {0: 3.5, 1: 2.0, 2: 2.0}, _creases(ob)


def test_add_remove_select_members():
    ob = _fresh()
    _edit(ob, edges=(0,))
    _ok(bpy.ops.allset.crease_set_new())
    bpy.context.scene.allset_crease_sets[0].value = 3.5
    _edit(ob, edges=(3,))
    _ok(bpy.ops.allset.crease_set_add())
    assert _creases(ob) == {0: 3.5, 3: 3.5}, _creases(ob)
    assert _rows()[0][2] == (2, 1), _rows()
    _edit(ob, edges=(0,))
    _ok(bpy.ops.allset.crease_set_remove())
    assert _creases(ob) == {3: 3.5}, _creases(ob)
    _edit(ob, edges=(5, 6))
    _ok(bpy.ops.allset.crease_set_select())
    sel = [e.index for e in bmesh.from_edit_mesh(ob.data).edges if e.select]
    assert sel == [3], sel


def test_select_members_from_object_mode():
    ob = _fresh()
    _edit(ob, edges=(4,))
    _ok(bpy.ops.allset.crease_set_new())
    bpy.ops.object.mode_set(mode='OBJECT')
    _ok(bpy.ops.allset.crease_set_select())
    assert ob.mode == 'EDIT'
    sel = [e.index for e in bmesh.from_edit_mesh(ob.data).edges if e.select]
    assert sel == [4], sel


def test_delete_clears_creases():
    ob = _fresh()
    _edit(ob, edges=(0, 1))
    _ok(bpy.ops.allset.crease_set_new())
    _edit(ob, verts=(2,))
    _ok(bpy.ops.allset.crease_set_add())
    _ok(bpy.ops.allset.crease_set_delete())
    assert _rows() == [], _rows()
    assert _creases(ob) == {} and _creases(ob, 'VERT') == {}, (_creases(ob), _creases(ob, 'VERT'))
    bpy.ops.object.mode_set(mode='OBJECT')
    assert not [a.name for a in ob.data.attributes if a.name.startswith(cs.PREFIX)]


def test_bake_then_create_from_mesh():
    ob = _fresh()
    _edit(ob, edges=(0, 1))
    _ok(bpy.ops.allset.crease_set_new())
    cs.current(bpy.context).value = 3.5
    _edit(ob, edges=(5,))
    _ok(bpy.ops.allset.crease_set_new())
    _ok(bpy.ops.allset.crease_set_bake())
    assert _rows() == [], _rows()
    assert _creases(ob) == {0: 3.5, 1: 3.5, 5: 2.0}, _creases(ob)
    bpy.ops.object.mode_set(mode='OBJECT')
    _ok(bpy.ops.allset.crease_set_from_mesh())
    assert len(bpy.context.scene.allset_crease_sets) == 2           # the baked sets are forgotten outside Edit Mode
    assert _rows() == [("creaseSet1", 2.0, (1, 0)), ("creaseSet2", 3.5, (2, 0))], _rows()
    assert _creases(ob) == {0: 3.5, 1: 3.5, 5: 2.0}, _creases(ob)


def test_from_selection_and_hardness():
    ob = _fresh()
    _edit(ob, edges=(0,))
    _ok(bpy.ops.allset.crease_set_new())
    _edit(ob, edges=(7,))
    _ok(bpy.ops.allset.crease_set_new())
    _edit(ob, edges=(0,))
    _ok(bpy.ops.allset.crease_set_from_selection())
    assert cs.current(bpy.context).name == "creaseSet1"
    _ok(bpy.ops.allset.crease_set_hardness())
    hard = [e.index for e in bmesh.from_edit_mesh(ob.data).edges if not e.smooth]
    assert hard == [0, 7], hard


def test_new_undo_takes_back_set_and_creases():
    ob = _fresh()
    _edit(ob, edges=(0, 1))
    bpy.ops.ed.undo_push(message="selected")
    _ok(bpy.ops.allset.crease_set_new('EXEC_DEFAULT', True))
    assert _rows() == [("creaseSet1", 2.0, (2, 2))], _rows()
    bpy.ops.ed.undo()
    assert _rows() == [], _rows()
    assert _creases(ob) == {}, _creases(ob)
    bpy.ops.ed.redo()
    assert _rows() == [("creaseSet1", 2.0, (2, 2))], _rows()
    assert _creases(ob) == {0: 2.0, 1: 2.0}, _creases(ob)


def test_undo_reads_the_set_value_back():
    ob = _fresh()
    _edit(ob, edges=(0, 1))
    bpy.ops.ed.undo_push(message="selected")
    _ok(bpy.ops.allset.crease_set_new('EXEC_DEFAULT', True))
    cs.current(bpy.context).value = 3.5
    bpy.ops.ed.undo_push(message="value")
    assert _creases(ob) == {0: 3.5, 1: 3.5}, _creases(ob)
    bpy.ops.ed.undo()
    assert _creases(ob) == {0: 2.0, 1: 2.0}, _creases(ob)
    assert _rows()[0][1] == 2.0, _rows()            # the scene value follows the members back
