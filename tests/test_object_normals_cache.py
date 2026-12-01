"""Face / Vertex Normals display: the 3D View finds the meshes whose normals are shown without a pass over every
object on each redraw, and still finds every one of them. A switch set from Python or the Attribute Editor, a
duplicate, a rename, a delete, a new file and an undo are all seen; moving objects keeps what was found."""

from importlib import import_module

import bpy

import kit

on = import_module(kit.MODULE + ".ui.object_normals")


def _fresh():
    bpy.ops.wm.read_homefile(use_empty=True)
    for i in range(5):
        bpy.ops.mesh.primitive_cube_add(location=(i * 3.0, 0.0, 0.0))
    bpy.context.view_layer.update()


def _found():
    vl = bpy.context.view_layer
    return sorted(ob.name for ob in on.meshes_on(vl, bpy.context.scene))


def test_switch_from_python_is_seen():
    _fresh()
    assert _found() == []
    bpy.data.objects["Cube.002"].allset_face_normals = True
    assert _found() == ["Cube.002"], _found()
    bpy.data.objects["Cube.002"].allset_face_normals = False
    bpy.data.objects["Cube.003"].allset_vertex_normals = True
    assert _found() == ["Cube.003"], _found()


def test_moves_keep_what_was_found():
    _fresh()
    bpy.data.objects["Cube"].allset_face_normals = True
    assert _found() == ["Cube"]
    key = (bpy.context.scene.name, bpy.context.view_layer.name)
    bpy.context.view_layer.update()      # the switch's own update of that mesh comes first
    assert _found() == ["Cube"]
    kept = on._on[key]
    for ob in bpy.data.objects:
        ob.location.z += 1.0
    bpy.context.view_layer.update()
    assert on._on.get(key) is kept, "a move made the meshes be looked for again"
    assert _found() == ["Cube"]


def test_duplicate_rename_delete_are_seen():
    _fresh()
    ob = bpy.data.objects["Cube.001"]
    ob.allset_face_normals = True
    assert _found() == ["Cube.001"]
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.duplicate()
    bpy.context.view_layer.update()
    assert _found() == ["Cube.001", "Cube.005"], _found()
    bpy.data.objects["Cube.005"].name = "copy"
    assert _found() in (["Cube.001"], ["Cube.001", "copy"]), _found()      # a rename is found again next time
    assert _found() == ["Cube.001", "copy"], _found()
    bpy.data.objects.remove(bpy.data.objects["copy"])
    bpy.context.view_layer.update()
    assert _found() == ["Cube.001"], _found()


def test_new_file_is_seen():
    _fresh()
    bpy.data.objects["Cube"].allset_face_normals = True
    assert _found() == ["Cube"]
    _fresh()
    assert _found() == [], _found()


def test_display_watches_loads_and_undo():
    names = [h for name in ("load_post", "undo_post", "redo_post", "depsgraph_update_post")
             for h in getattr(bpy.app.handlers, name) if getattr(h, "__module__", "").endswith("object_normals")]
    assert names, "the display watches no handler"
