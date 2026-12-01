"""Display > Polygons > Face / Vertex Normals keep the normals display on the mesh: the kit draws the face normals in
Object Mode after the mesh is deselected, and the vertex normals in Edit Mode, in the theme's normal colours
(screenshot pixel counts); the view's draw handler keeps running (a draw error would be reported once)."""

import os
import sys
import tempfile
from importlib import import_module

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, run, step, setup, screenshot, win, load_maya_layout  # noqa: E402

SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
C = {}


def area3d():
    return max((a for a in win().screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)


def redraw():
    for a in win().screen.areas:
        a.tag_redraw()


def ink(name, colour):
    """Pixels of ``colour`` (the theme's normals colour) in the main 3D View (window pixels, like the screenshot)."""
    path = os.path.join(SHOTS or tempfile.gettempdir(), name)
    screenshot(path)
    img = bpy.data.images.load(path)
    w, _h = img.size
    px = img.pixels[:]
    bpy.data.images.remove(img)
    area = area3d()
    r, g, b = colour[:3]
    n = 0
    for y in range(area.y + 30, area.y + area.height - 30, 2):
        for x in range(area.x + 30, area.x + area.width - 30, 2):
            i = (y * w + x) * 4
            if abs(px[i] - r) < 0.1 and abs(px[i + 1] - g) < 0.1 and abs(px[i + 2] - b) < 0.1:
                n += 1
    return n


def theme():
    return bpy.context.preferences.themes[0].view_3d


def run_item(label):
    with bpy.context.temp_override(window=win(), area=area3d()):
        return bpy.ops.allset.menu_item(item=f"Display/Polygons/{label}")


@step
def s_setup():
    setup()
    load_maya_layout()
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    me = bpy.data.meshes.new("normals_cube")
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("normals_cube", me)
    bpy.context.scene.collection.objects.link(ob)
    area = area3d()
    space = area.spaces.active
    space.overlay.normals_length = 1.5
    space.region_3d.view_location = (0, 0, 0)
    space.region_3d.view_distance = 9.0
    redraw()


@step
def s_off_shot():
    C["off_face"] = ink("gui_object_normals_off.png", theme().normal)
    C["off_vertex"] = ink("gui_object_normals_off_v.png", theme().vertex_normal)
    ob = bpy.data.objects["normals_cube"]
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    C["face_run"] = run_item("Face Normals")
    ob.select_set(False)                         # Maya: the display stays on the mesh after deselecting
    redraw()


@step
def s_wait():
    redraw()


@step
def s_face_shot():
    ob = bpy.data.objects["normals_cube"]
    on = ink("gui_object_normals_face.png", theme().normal)
    check(f"Face Normals ran ({C['face_run']}) and stays on the deselected mesh ({ob.allset_face_normals})",
          C["face_run"] == {'FINISHED'} and ob.allset_face_normals and not ob.select_get())
    check(f"face normals drawn in Object Mode in the theme colour ({C['off_face']} -> {on} pixels)",
          on > C["off_face"] + 40)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    run_item("Face Normals")
    run_item("Vertex Normals")
    with bpy.context.temp_override(window=win(), area=area3d()):
        bpy.ops.object.mode_set(mode='EDIT')
    redraw()


@step
def s_wait2():
    redraw()


@step
def s_edit_shot():
    ob = bpy.data.objects["normals_cube"]
    face = ink("gui_object_normals_edit_f.png", theme().normal)
    vert = ink("gui_object_normals_edit_v.png", theme().vertex_normal)
    check(f"in Edit Mode ({ob.mode}) the vertex normals are drawn ({C['off_vertex']} -> {vert} pixels)",
          ob.mode == 'EDIT' and vert > C["off_vertex"] + 40)
    check(f"the face normals were turned off ({C['off_face']} ~ {face} pixels)", face < C["off_face"] + 40)
    on = import_module(MODULE + ".ui.object_normals")
    check(f"the normals draw handler is there and reported no error ({on._reported})",
          len(on._handle) == 1 and not on._reported)
    with bpy.context.temp_override(window=win(), area=area3d()):
        bpy.ops.object.mode_set(mode='OBJECT')


run()
