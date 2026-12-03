"""#621: the kit draws the UV Editor's selected faces itself (all alike, face mode only) and keeps Blender's own face
fill off meanwhile; a saved file keeps the fill on."""

import os
import tempfile
from importlib import import_module

import bpy
import numpy as np

import kit

ufs = import_module(kit.MODULE + ".ui.uv_face_stipple")


def test_fan_triangles():
    face, loops = ufs.fan_triangles([0, 4, 7], [4, 3, 5])
    assert face.tolist() == [0, 0, 1, 2, 2, 2]
    assert loops.tolist() == [[0, 1, 2], [0, 2, 3], [4, 5, 6], [7, 8, 9], [7, 9, 10], [7, 10, 11]]
    face, loops = ufs.fan_triangles(np.zeros(0, np.int64), np.zeros(0, np.int64))
    assert len(face) == 0 and loops.shape == (0, 3)


def test_face_mode():
    ts = bpy.context.scene.tool_settings
    old = (ts.use_uv_select_sync, tuple(ts.mesh_select_mode), ts.uv_select_mode)
    try:
        ts.use_uv_select_sync = True
        ts.mesh_select_mode = (False, False, True)
        assert ufs.face_mode(ts)
        ts.mesh_select_mode = (True, False, False)
        assert not ufs.face_mode(ts), "vertex mode: no face is filled"
        ts.use_uv_select_sync = False
        ts.uv_select_mode = 'FACE'
        assert ufs.face_mode(ts)
        ts.uv_select_mode = 'VERTEX'
        assert not ufs.face_mode(ts)
    finally:
        ts.use_uv_select_sync, ts.mesh_select_mode, ts.uv_select_mode = old[0], old[1], old[2]


def _uv_space():
    area = bpy.context.screen.areas[0] if bpy.context.screen else None
    if area is None:
        raise kit.Skip("no screen area")
    area.ui_type = 'UV'
    return area, area.spaces.active


def test_switch_only_undoes_its_own_change_and_saved_file_keeps_the_fill():
    area, space = _uv_space()
    old = area.ui_type
    try:
        space.uv_editor.show_faces = True
        ufs.switch(space, True)
        ufs._apply_pending()
        assert not space.uv_editor.show_faces, "the kit draws the faces: Blender's fill off"
        seen = []

        def look(*_a):
            seen.append(space.uv_editor.show_faces)
        bpy.app.handlers.save_pre.append(look)
        try:
            path = os.path.join(tempfile.mkdtemp(), "i621.blend")
            bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
        finally:
            bpy.app.handlers.save_pre.remove(look)
        assert seen == [True], f"saved with Blender's face fill on: {seen}"
        assert not space.uv_editor.show_faces, "off again after the save"
        ufs.switch(space, False)
        ufs._apply_pending()
        assert space.uv_editor.show_faces, "the kit's switch undone"
        space.uv_editor.show_faces = False        # the user's own Wireframe: not the kit's to undo
        ufs.switch(space, True)
        ufs.switch(space, False)
        ufs._apply_pending()
        assert not space.uv_editor.show_faces
    finally:
        space.uv_editor.show_faces = True
        area.ui_type = old
