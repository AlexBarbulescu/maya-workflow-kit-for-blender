"""Issue #596 in a real UI: an image plane with Use Image Sequence shows the numbered file of the frame (file
number = frame + Frame Offset) as the frames change; off, the Image Name file again."""

import os
import sys
import tempfile
from importlib import import_module

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, load_maya_layout, run, setup, step, view3d, win  # noqa: E402

FOLDER = tempfile.mkdtemp(prefix="gui596_")
C = {}


def shown(ob):
    """The file number Blender draws the plane with (the evaluated object's image user)."""
    return ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).image_user.frame_current


def redraw():
    for a in win().screen.areas:
        a.tag_redraw()


@step
def s_setup():
    setup()
    load_maya_layout()
    for i in range(1, 13):
        im = bpy.data.images.new(f"seq{i}", 8, 8)
        im.generated_color = (i / 12, 0.0, 0.0, 1.0)
        im.filepath_raw = os.path.join(FOLDER, "shot.%04d.png" % i)
        im.file_format = 'PNG'
        im.save()
    for im in [im for im in bpy.data.images if im.name.startswith("seq")]:
        bpy.data.images.remove(im)
    area, region = view3d()
    ip = import_module(MODULE + ".operators.image_plane")
    img = bpy.data.images.load(os.path.join(FOLDER, "shot.0001.png"))
    with bpy.context.temp_override(window=win(), area=area, region=region):
        target = {"kind": 'FREE', "camera": None, "loc": (0.0, 0.0, 0.0), "rot": (1.0, 0.0, 0.0, 0.0), "key": None}
        C["ob"] = ip.build(bpy.context, target, img)
    C["ob"].allset_use_image_sequence = True
    bpy.context.scene.frame_set(5)
    redraw()


for _i in range(3):
    step(redraw)


@step
def s_frame5():
    ob = C["ob"]
    check(f"frame 5 shows file 5 ({shown(ob)}, Image Number {ob.allset_image_number})",
          shown(ob) == 5 and ob.allset_image_number == 5)
    ob.allset_frame_offset = 3
    bpy.context.scene.frame_set(2)
    redraw()


for _i in range(3):
    step(redraw)


@step
def s_offset():
    ob = C["ob"]
    check(f"frame 2 + Frame Offset 3 shows file 5 ({shown(ob)})", shown(ob) == 5)
    ob.allset_use_image_sequence = False
    bpy.context.scene.frame_set(9)
    redraw()


for _i in range(3):
    step(redraw)


@step
def s_off():
    ob = C["ob"]
    check(f"off: the Image Name file ({ob.data.source}, {os.path.basename(ob.data.filepath)})",
          ob.data.source == 'FILE' and ob.data.filepath.endswith("shot.0001.png"))


run()
