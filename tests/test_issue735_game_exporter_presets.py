"""Issue #735: the Game Exporter's preset list, like Maya's.

Each tab lists its own presets: "Model Default" / "Anim Default" are made when the window opens; a preset holds every
setting of its tab (clips, Path and File Name too) and is saved with the scene. New Preset starts from a template
(the two defaults or a saved preset file) named "New <template>", names are made unique per tab (walk -> walk1),
deleting a tab's last preset makes a new default one, Save Preset writes a file into the kit's own user folder and
Load Preset adds the file as a new preset named after the file, on its own tab."""

import json
import os
import tempfile
from importlib import import_module

import bpy

import kit

ge = import_module(kit.MODULE + ".operators.game_exporter")


def _fresh():
    """A new scene whose Game Exporter was never opened."""
    sc = bpy.data.scenes.new("ge735")
    return sc, sc.allset_game_exporter


def _drop(sc):
    bpy.data.scenes.remove(sc)


def _names(s, kind):
    return [p.name for p in ge.presets_of(s, kind)]


def test_window_makes_the_two_default_presets():
    sc, s = _fresh()
    try:
        assert len(s.presets) == 0
        ge.ensure_presets(s)
        assert _names(s, 'MODEL') == ["Model Default"] and _names(s, 'ANIMATION') == ["Anim Default"]
        assert all(p.selected for p in s.presets)
        assert ge.active_preset(s, 'MODEL').name == "Model Default"
        ge.ensure_presets(s)                                    # opening again adds nothing
        assert len(s.presets) == 2
        # the operator that opens the window makes them too (headless: the window itself can't open)
        sc2, s2 = _fresh()
        try:
            with bpy.context.temp_override(scene=sc2):
                try:
                    bpy.ops.allset.game_exporter()
                except RuntimeError:
                    pass
            assert len(s2.presets) == 2
        finally:
            _drop(sc2)
    finally:
        _drop(sc)


def test_a_scene_keeps_its_settings_when_the_presets_are_made():
    sc, s = _fresh()
    try:
        s.export_filename, s.export_path, s.triangulate = "hero", "C:/out/", True
        ge.add_clip(sc).name = "walk"
        ge.ensure_presets(s)
        assert (s.export_filename, s.export_path, s.triangulate, len(s.clips)) == ("hero", "C:/out/", True, 1)
        s.export_type = 'ANIMATION'                             # the other tab starts from them too
        assert (s.export_filename, s.triangulate, [c.name for c in s.clips]) == ("hero", True, ["walk"])
    finally:
        _drop(sc)


def test_each_tab_shows_its_own_preset():
    sc, s = _fresh()
    try:
        ge.ensure_presets(s)
        s.export_filename, s.triangulate = "level", True
        s.export_type = 'ANIMATION'
        assert s.export_filename == "" and s.triangulate is False and s.live_kind == 'ANIMATION'
        s.export_filename = "hero_anim"
        ge.add_clip(sc).name = "run"
        s.export_type = 'MODEL'
        assert (s.export_filename, s.triangulate, len(s.clips)) == ("level", True, 0)
        s.export_type = 'MODEL'                                 # the same tab again changes nothing
        assert s.export_filename == "level"
        s.export_type = 'ANIMATION'
        assert s.export_filename == "hero_anim" and [c.name for c in s.clips] == ["run"]
        # Animation Clips values of a default preset: the Anim Default ones
        assert (s.anim_embed_media, s.anim_include_children, s.anim_include_cameras, s.file_split) == (
            True, False, False, 'PER_CLIP')
    finally:
        _drop(sc)


def test_new_preset_from_a_template_and_unique_names():
    sc, s = _fresh()
    try:
        ge.ensure_presets(s)
        s.export_filename = "level"
        p = ge.new_preset(s, "New Anim Default", 'ANIMATION', ge.default_values())
        assert p.kind == 'ANIMATION' and s.export_type == 'ANIMATION' and p.selected
        assert _names(s, 'ANIMATION') == ["Anim Default", "New Anim Default"]
        assert s.export_filename == ""                          # a template's values, not the model preset's
        ge.new_preset(s, "New Anim Default", 'ANIMATION', ge.default_values())
        assert _names(s, 'ANIMATION')[-1] == "New Anim Default1"
        ge.new_preset(s, "Model Default", 'MODEL', ge.default_values())
        assert _names(s, 'MODEL') == ["Model Default", "Model Default1"] and s.export_type == 'MODEL'
        # names are unique per tab only
        ge.rename_preset(s, ge.active_preset(s, 'MODEL'), "Anim Default")
        assert ge.active_preset(s, 'MODEL').name == "Anim Default"
        ge.rename_preset(s, ge.active_preset(s, 'MODEL'), "Model Default")
        assert ge.active_preset(s, 'MODEL').name == "Model Default1"
        # picking a preset brings its settings back
        first = ge.presets_of(s, 'MODEL')[0]
        ge.activate(s, first)
        assert s.export_filename == "level" and first.selected
    finally:
        _drop(sc)


def test_new_preset_operator_names_it_after_the_template():
    sc, s = _fresh()
    try:
        with bpy.context.temp_override(scene=sc):
            bpy.ops.allset.game_preset_new(preset_name="New Anim Default", template='ANIMATION')
        assert _names(s, 'ANIMATION') == ["Anim Default", "New Anim Default"]
        assert s.export_type == 'ANIMATION' and s.export_path          # a path like the window's first one
        assert ge.NEW_PREFIX + ge._template_name('MODEL') == "New Model Default"
        props = bpy.ops.allset.game_preset_new.get_rna_type().properties
        assert props["template"].name == "Template" and props["preset_name"].name == "Enter Name"
    finally:
        _drop(sc)


def test_delete_and_the_last_preset_of_a_tab():
    sc, s = _fresh()
    try:
        ge.ensure_presets(s)
        ge.new_preset(s, "lod", 'MODEL', dict(ge.default_values(), export_filename="lod"))
        s.export_filename = "lod_edit"
        ge.delete_preset(s, ge.active_preset(s, 'MODEL'))
        assert _names(s, 'MODEL') == ["Model Default"] and s.export_filename == ""
        s.export_filename, s.triangulate = "keep_me_not", True
        ge.delete_preset(s, ge.active_preset(s, 'MODEL'))           # the last one: a new default one
        assert _names(s, 'MODEL') == ["Model Default"]
        assert s.export_filename == "" and s.triangulate is False
        assert _names(s, 'ANIMATION') == ["Anim Default"]
        with bpy.context.temp_override(scene=sc):
            bpy.ops.allset.game_preset_delete()                    # exec: no dialog
        assert _names(s, 'MODEL') == ["Model Default"]
    finally:
        _drop(sc)


def test_save_and_load_a_preset_file():
    sc, s = _fresh()
    folder = tempfile.mkdtemp(prefix="allset735_")
    try:
        ge.ensure_presets(s)
        s.export_type = 'ANIMATION'
        s.export_path, s.export_filename, s.file_split = folder, "hero", 'SINGLE'
        clip = ge.add_clip(sc)
        clip.name, clip.start, clip.end = "walk", 3.0, 20.0
        path = os.path.join(folder, "hero clips.json")
        with bpy.context.temp_override(scene=sc):
            bpy.ops.allset.game_preset_save(filepath=path)
        data = json.load(open(path, encoding="utf-8"))
        assert data["export_type"] == 'ANIMATION' and data["settings"]["export_filename"] == "hero"
        assert data["settings"]["clips"] == [{"name": "walk", "start": 3.0, "end": 20.0, "export": True}]
    finally:
        _drop(sc)
    sc, s = _fresh()                                           # another scene (another .blend)
    try:
        with bpy.context.temp_override(scene=sc):
            bpy.ops.allset.game_preset_load(filepath=path)
        assert s.export_type == 'ANIMATION' and _names(s, 'ANIMATION') == ["Anim Default", "hero clips"]
        assert (s.export_path, s.export_filename, s.file_split) == (folder, "hero", 'SINGLE')
        assert [(c.name, c.start, c.end) for c in s.clips] == [("walk", 3.0, 20.0)]
        with bpy.context.temp_override(scene=sc):
            bpy.ops.allset.game_preset_load(filepath=path)        # the same file again: a unique name
        assert _names(s, 'ANIMATION')[-1] == "hero clips1"
        bad = os.path.join(folder, "bad.json")
        with open(bad, "w", encoding="utf-8") as fh:
            fh.write("{}")
        try:
            ge.read_preset_file(bad)
            raise AssertionError("read a file that is no preset")
        except ValueError:
            pass
    finally:
        _drop(sc)


def test_saved_preset_files_are_templates_in_the_kit_folder():
    folder = ge.preset_folder(create=True)
    config = os.path.normcase(os.path.abspath(bpy.utils.user_resource('CONFIG')))
    assert os.path.normcase(os.path.abspath(folder)).find(os.sep + "tmp" + os.sep) >= 0, folder
    assert not os.path.normcase(os.path.abspath(folder)).startswith(config)
    sc, s = _fresh()
    try:
        ge.ensure_presets(s)
        s.export_filename, s.triangulate = "studio", True
        path = os.path.join(folder, "Studio Model.json")
        ge.write_preset_file(path, s, ge.active_preset(s, 'MODEL'))
        assert ("Studio Model", path) in ge.preset_files()
        items = [i[0] for i in ge._template_items(None, bpy.context)]
        assert items[:2] == ['MODEL', 'ANIMATION'] and "FILE:Studio Model" in items
        s.export_filename, s.triangulate = "", False
        with bpy.context.temp_override(scene=sc):
            bpy.ops.allset.game_preset_new(preset_name="New Studio Model", template="FILE:Studio Model")
        assert ge.active_preset(s, 'MODEL').name == "New Studio Model"
        assert s.export_filename == "studio" and s.triangulate is True
    finally:
        _drop(sc)
        os.remove(path)


def test_presets_are_kept_in_the_blend_file():
    folder = tempfile.mkdtemp(prefix="allset735b_")
    s = bpy.context.scene.allset_game_exporter
    ge.ensure_presets(s)
    ge.new_preset(s, "props", 'MODEL', dict(ge.default_values(), export_filename="props"))
    s.export_type = 'ANIMATION'
    s.export_filename = "anim_file"
    path = os.path.join(folder, "presets.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    bpy.ops.wm.open_mainfile(filepath=path)
    s = bpy.context.scene.allset_game_exporter
    assert s.export_type == 'ANIMATION' and s.export_filename == "anim_file"
    assert _names(s, 'MODEL') == ["Model Default", "props"]
    s.export_type = 'MODEL'
    assert ge.active_preset(s, 'MODEL').name == "props" and s.export_filename == "props"
