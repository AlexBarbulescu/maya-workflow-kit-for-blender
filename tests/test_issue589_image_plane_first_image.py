"""#589: an image plane made with no image yet (Create > Free Image Plane) has its imagePlane tab in the Attribute
Editor, with Image Name's folder button; picking a file there gives the plane its image, like Maya."""

import os
from importlib import import_module

import bpy

import kit

ae_nodes = import_module(kit.MODULE + ".ui.ae_nodes")
ae_rows = import_module(kit.MODULE + ".ui.ae_rows")


class _Layout:
    """Records what the Image Name row draws."""

    def __init__(self, log):
        self.log, self.enabled = log, True

    def split(self, **_k):
        return self

    def row(self, **_k):
        return self

    def label(self, text=""):
        self.log.append(("label", text))

    def prop(self, owner, attr, text=""):
        self.log.append(("prop", attr, text))

    def operator(self, ident, text="", icon=""):
        self.log.append(("op", ident, icon))
        return type("Op", (), {})()


def _empty_plane():
    ob = bpy.data.objects.new("imagePlane1", None)
    ob.empty_display_type = 'IMAGE'
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    return ob


def test_tab_before_the_first_image():
    ob = _empty_plane()
    assert ob.data is None
    tab = next((t for t in ae_nodes.tabs(ob) if t[0] == "S"), None)
    assert tab is not None and tab[1] == "imagePlaneShape1" and tab[2] == "imagePlane", ae_nodes.tabs(ob)
    assert ae_nodes.tab_target(ob, "S") is ob
    sections, layout_id = ae_nodes.sections_for(ob, "S")
    assert layout_id == "image_plane" and sections[0].name == "Image Plane Attributes", (layout_id, sections)
    log = []
    ae_rows.draw_image_name(_Layout(log), bpy.context, ob)
    assert ("label", "Image Name") in log and ("op", "allset.image_plane_load", 'FILEBROWSER') in log, log


def test_folder_button_assigns_the_image():
    ob = _empty_plane()
    path = os.path.join(bpy.app.tempdir, "issue589_ref.png")
    img = bpy.data.images.new("ref589", 4, 2)
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)
    assert bpy.ops.allset.image_plane_load('EXEC_DEFAULT', name=ob.name, filepath=path) == {'FINISHED'}
    assert ob.data is not None and os.path.normcase(bpy.path.abspath(ob.data.filepath)) == os.path.normcase(path)
    tab = next(t for t in ae_nodes.tabs(ob) if t[0] == "S")
    assert tab[1] == ob.data.name and ae_nodes.tab_target(ob, "S") is ob.data, tab
    log = []
    ae_rows.draw_image_name(_Layout(log), bpy.context, ob)
    assert log == [("prop", "filepath", "Image Name")], log
    # a missing file leaves the plane as it was
    ob2 = _empty_plane()
    assert bpy.ops.allset.image_plane_load('EXEC_DEFAULT', name=ob2.name,
                                           filepath=path + ".missing.png") == {'CANCELLED'}
    assert ob2.data is None


def test_plain_locator_has_no_shape_tab():
    loc = bpy.data.objects.new("locator1", None)
    bpy.context.scene.collection.objects.link(loc)
    assert [t[0] for t in ae_nodes.tabs(loc)] == ["T"], ae_nodes.tabs(loc)
