"""Issue #723: the Game Exporter's Cameras / Lights boxes decide what the Model export writes.

Maya's Game Exporter (Model tab): Export All takes every top transform except the startup cameras persp / top /
front / side; Multiple Files writes one file per top transform (prefix + name); Cameras / Lights off leave the
cameras / lights out. The kit writes no file for a top object whose hierarchy has nothing left to write (a lone
camera or light with its box off)."""

import os
import re
import tempfile
from importlib import import_module

import bpy

import kit

ge = import_module(kit.MODULE + ".operators.game_exporter")
startup_cameras = import_module(kit.MODULE + ".operators.startup_cameras")


def _scene():
    sc, vl = bpy.context.scene, bpy.context.view_layer
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    me = bpy.data.meshes.new("boxShape")
    me.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)])
    for name, data in (("box", me), ("lamp", bpy.data.lights.new("lampShape", 'POINT')),
                       ("shot", bpy.data.cameras.new("shotShape"))):
        sc.collection.objects.link(bpy.data.objects.new(name, data))
    startup_cameras.ensure(sc, vl)
    vl.update()
    assert {o.name for o in startup_cameras.cameras(sc)} >= {"persp", "top"}
    s = sc.allset_game_exporter
    s.export_type, s.export_set = 'MODEL', 'ALL'
    s.export_path = tempfile.mkdtemp(prefix="allset723_")
    s.export_filename = ""
    s.embed_media = False
    return s


def _read(path):
    """{object name: type} of an FBX read into an empty scene (the test's own scene comes back afterwards)."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    got = {re.sub(r"\.\d{3}$", "", o.name): o.type for o in bpy.data.objects if o not in before}
    for o in [o for o in bpy.data.objects if o not in before]:
        bpy.data.objects.remove(o)
    return got


def _types(got):
    return {v for v in got.values()}


def test_single_file_cameras_lights_off():
    s = _scene()
    s.model_file_mode, s.export_filename = 'SINGLE', "all"
    s.include_cameras = s.include_lights = False
    done = ge.export(bpy.context, s)
    got = _read(done[0][0])
    assert "box" in got and got["box"] == 'MESH', got
    assert 'CAMERA' not in _types(got) and 'LIGHT' not in _types(got), got
    assert not set(got) & set(startup_cameras.NAMES), got


def test_single_file_cameras_lights_on_leaves_startup_cameras_out():
    s = _scene()
    s.model_file_mode, s.export_filename = 'SINGLE', "all"
    s.include_cameras = s.include_lights = True
    got = _read(ge.export(bpy.context, s)[0][0])
    assert got.get("shot") == 'CAMERA' and got.get("lamp") == 'LIGHT' and got.get("box") == 'MESH', got
    assert not set(got) & set(startup_cameras.NAMES), got


def test_multiple_files_cameras_lights_off():
    s = _scene()
    s.model_file_mode, s.export_filename = 'PER_ROOT', "pre_"
    s.include_cameras = s.include_lights = False
    done = ge.export(bpy.context, s)
    names = sorted(os.path.basename(p) for p, _t in done)
    files = sorted(os.listdir(bpy.path.abspath(s.export_path)))
    assert names == files, (names, files)
    # no startup camera files; no file for the camera (nothing left to write)
    assert not any(n[len("pre_"):-4] in startup_cameras.NAMES for n in files), files
    assert files == ["pre_box.fbx"], files
    for p, _t in done:
        got = _read(p)
        assert 'CAMERA' not in _types(got) and 'LIGHT' not in _types(got), (p, got)
    box = _read(os.path.join(bpy.path.abspath(s.export_path), "pre_box.fbx"))
    assert box == {"box": 'MESH'}, box


def test_multiple_files_cameras_lights_on():
    s = _scene()
    s.model_file_mode, s.export_filename = 'PER_ROOT', "pre_"
    s.include_cameras = s.include_lights = True
    ge.export(bpy.context, s)
    folder = bpy.path.abspath(s.export_path)
    files = sorted(os.listdir(folder))
    assert files == ["pre_box.fbx", "pre_lamp.fbx", "pre_shot.fbx"], files
    assert _read(os.path.join(folder, "pre_shot.fbx")) == {"shot": 'CAMERA'}
    assert _read(os.path.join(folder, "pre_lamp.fbx")) == {"lamp": 'LIGHT'}


def test_only_cameras_with_cameras_off_is_an_error():
    s = _scene()
    for o in [o for o in bpy.data.objects if o.name in ("box", "lamp")]:
        bpy.data.objects.remove(o)
    s.model_file_mode, s.export_filename = 'PER_ROOT', "pre_"
    s.include_cameras = False
    try:
        ge.export(bpy.context, s)
        raise AssertionError("exported a scene with nothing to write")
    except ValueError as ex:
        assert str(ex) == "No object to export", ex
    assert os.listdir(bpy.path.abspath(s.export_path)) == []


def test_startup_cameras_are_back_after_export():
    s = _scene()
    s.model_file_mode, s.export_filename = 'PER_ROOT', "pre_"
    ge.export(bpy.context, s)
    names = {o.name for o in bpy.context.scene.objects}
    assert set(startup_cameras.NAMES) <= names, names
