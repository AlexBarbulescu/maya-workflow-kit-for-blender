"""#589 in the Maya layout: Create > Free Image Plane makes a plane with no image; its Attribute Editor has the
imagePlane tab with Image Name's folder button, which opens a file browser; the picked file shows on the plane."""

import os
import sys
from importlib import import_module

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, load_maya_layout, run, screenshot, setup, step, view3d, win  # noqa: E402

SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
TMP = os.environ.get("ALLSET_GUI_TMP", "") or bpy.app.tempdir
C = {}


def mod(name):
    return import_module(MODULE + name)


def _wait(n=4):
    for _ in range(n):
        step(lambda: None)


def _browsers():
    return [a for w in bpy.context.window_manager.windows for a in w.screen.areas if a.type == 'FILE_BROWSER']


def _red(path, area):
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    px = px.reshape(h, w, 4)
    cx, cy = area.x + area.width // 2, area.y + area.height // 2
    mid = px[cy - 20:cy + 20, cx - 20:cx + 20, :3]
    return float((mid[..., 0] - mid[..., 1]).mean())


@step
def s_setup():
    setup()
    load_maya_layout()


_wait()


@step
def s_create():
    for ob in list(bpy.context.scene.objects):
        bpy.data.objects.remove(ob)
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        mod(".marking.modal").run_action(bpy.context, mod(".ui.menu_map").MAP["Create/Free Image Plane"])
    C["plane"] = bpy.context.view_layer.objects.active
    try:
        bpy.ops.allset.dock_show(dock='ATTRIBUTE_EDITOR')
    except (RuntimeError, AttributeError):
        pass
    # a red reference image for the folder button
    img = bpy.data.images.new("ref589", 16, 16)
    img.pixels = [1.0, 0.0, 0.0, 1.0] * (16 * 16)
    C["path"] = os.path.join(TMP, "gui_issue589_ref.png")
    img.filepath_raw = C["path"]
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)


_wait()


@step
def s_tab():
    ob = C["plane"]
    nodes = mod(".ui.ae_nodes")
    tabs = nodes.tabs(ob) if ob is not None else []
    check(f"Free Image Plane: an image empty with no image ({ob and ob.name}, {ob and ob.data})",
          ob is not None and ob.type == 'EMPTY' and ob.empty_display_type == 'IMAGE' and ob.data is None)
    check(f"its Attribute Editor has the imagePlane tab ({tabs})",
          any(t[0] == "S" and t[2] == "imagePlane" for t in tabs))
    mod(".ui.ae_operators").set_tab(bpy.context, "S")
    if SHOTS:
        screenshot(os.path.join(SHOTS, "gui_issue589_no_image.png"))
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        C["invoke"] = bpy.ops.allset.image_plane_load('INVOKE_DEFAULT', name=ob.name)


_wait()


@step
def s_browser():
    got = _browsers()
    check(f"Image Name's folder button opens a file browser ({C['invoke']}, {len(got)} browser)",
          C["invoke"] == {'RUNNING_MODAL'} and len(got) == 1)
    for w in bpy.context.window_manager.windows:      # the file browser's own window
        if any(a.type == 'FILE_BROWSER' for a in w.screen.areas):
            w.event_simulate(type='ESC', value='PRESS', x=w.width // 2, y=w.height // 2)
            w.event_simulate(type='ESC', value='RELEASE', x=w.width // 2, y=w.height // 2)


_wait()


@step
def s_pick():
    check(f"Esc closes it and leaves the plane empty ({len(_browsers())} browser, {C['plane'].data})",
          not _browsers() and C["plane"].data is None)
    ob = C["plane"]
    C["pick"] = bpy.ops.allset.image_plane_load('EXEC_DEFAULT', name=ob.name, filepath=C["path"])
    area, region = view3d()
    area.spaces.active.overlay.show_floor = False
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.view3d.view_axis(type='FRONT')        # the plane faces the front camera
        bpy.ops.view3d.view_selected()
    ob.select_set(False)
    area.tag_redraw()


_wait()


@step
def s_check():
    ob = C["plane"]
    area, _region = view3d()
    path = os.path.join(TMP, "gui_issue589_with_image.png")
    screenshot(path)
    red = _red(path, area)
    check(f"the picked file is the plane's image ({C['pick']}, {ob.data and ob.data.name})",
          C["pick"] == {'FINISHED'} and ob.data is not None
          and os.path.normcase(bpy.path.abspath(ob.data.filepath)) == os.path.normcase(C["path"]))
    tabs = mod(".ui.ae_nodes").tabs(ob)
    check(f"the tab now names the image ({tabs})", any(t[0] == "S" and t[1] == ob.data.name for t in tabs))
    check(f"the view shows the red image on the plane (red - green {red:.2f})", red > 0.5)
    if SHOTS:
        screenshot(os.path.join(SHOTS, "gui_issue589_with_image.png"))


run()
