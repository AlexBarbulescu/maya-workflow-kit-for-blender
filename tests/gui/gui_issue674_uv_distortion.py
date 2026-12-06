"""UV Editor UV Distortion in a real UI (#674): a plane of two faces in one UV shell, the left face with too little UV
space, the right one with too much -> 7 in the UV Editor: left red, right blue, in Edit Mode and in Object Mode;
7 again: no colour. The grid (#674) runs past 0-1: whole-tile lines, blue axes, numbers; the grid icon's
property switches it off."""

import os
import sys

import bmesh
import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import check, ev, run, screenshot, setup, step, win  # noqa: E402

SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
C = {}
LEFT, RIGHT, OUTSIDE = (0.2, 0.5), (0.6, 0.5), (0.5, 0.75)


def area():
    return C["area"]


def region():
    return next(r for r in area().regions if r.type == 'WINDOW')


def shot(name):
    path = os.path.join(SHOTS or bpy.app.tempdir, f"gui_issue674_uv_distortion_{name}.png")
    screenshot(path)
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(h, w, 4)[..., :3]


def colour_at(px, uv):
    r = region()
    x, y = r.view2d.view_to_region(*uv, clip=False)
    x, y = int(r.x + x), int(r.y + y)
    return px[y - 2:y + 3, x - 2:x + 3].reshape(-1, 3).mean(axis=0)


def key(name):
    r = region()
    ev('MOUSEMOVE', 'NOTHING', x=r.x + r.width // 2, y=r.y + r.height // 2)
    ev(name, 'PRESS')
    ev(name, 'RELEASE')


@step
def s_setup():
    setup()
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    me = bpy.data.meshes.new("uvplane")
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new()
    vs = [bm.verts.new(co) for co in ((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (2, 0, 0), (2, 1, 0))]
    a = bm.faces.new((vs[0], vs[1], vs[2], vs[3]))
    b = bm.faces.new((vs[1], vs[4], vs[5], vs[2]))
    for f, corners in ((a, ((0.1, 0.4), (0.3, 0.4), (0.3, 0.6), (0.1, 0.6))),       # 0.2 x 0.2
                       (b, ((0.3, 0.4), (0.9, 0.4), (0.9, 0.6), (0.3, 0.6)))):     # 0.6 x 0.2, same shell
        for loop, co in zip(f.loops, corners):
            loop[uv].uv = co
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("uvplane", me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    big = max(win().screen.areas, key=lambda a: a.width * a.height)
    C["area"] = big
    with bpy.context.temp_override(window=win(), area=big):
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
    big.ui_type = 'UV'
    bpy.context.scene.tool_settings.use_uv_select_sync = True


@step
def s_frame():
    with bpy.context.temp_override(window=win(), area=area(), region=region()):
        bpy.ops.image.view_all(fit_view=True)
    area().tag_redraw()


@step
def s_off_shot():
    C["off"] = shot("off")
    key('SEVEN')


@step
def s_wait():
    area().tag_redraw()


def _kit_colours():
    from importlib import import_module
    mod = next(m for m in __import__("sys").modules if m.endswith(".ui.uv_distortion"))
    dist = import_module(mod)
    return dist.colours([1 / 3, 5 / 3])[:, :3]     # r of the two faces (stretch 0.08 / 0.4, mean 0.24)


def _check(px, label):
    left, right, out = colour_at(px, LEFT), colour_at(px, RIGHT), colour_at(px, OUTSIDE)
    want_l, want_r = _kit_colours()
    check(f"{label}: the colours on screen are the drawn ones ({(left * 255).round()} ~ {(want_l * 255).round()}, "
          f"{(right * 255).round()} ~ {(want_r * 255).round()})",
          np.abs(left - want_l).max() < 4 / 255 and np.abs(right - want_r).max() < 4 / 255)
    check(f"{label}: the face with too little UV space is red ({(left * 255).round()})",
          left[0] > left[1] + 0.08 and abs(left[1] - left[2]) < 0.05)
    check(f"{label}: the face with too much is blue ({(right * 255).round()})",
          right[2] > right[0] + 0.03 and abs(right[0] - right[1]) < 0.05)
    check(f"{label}: outside the faces no colour ({(out * 255).round()})", abs(out[0] - out[2]) < 0.03)


@step
def s_check_edit():
    check("7 = UV Distortion on", bpy.context.window_manager.allset_uv_distortion)
    _check(shot("edit"), "Edit Mode")
    with bpy.context.temp_override(window=win()):
        bpy.ops.object.mode_set(mode='OBJECT')
    area().tag_redraw()


@step
def s_wait2():
    area().tag_redraw()


@step
def s_check_object():
    _check(shot("object"), "Object Mode")
    key('SEVEN')


@step
def s_wait3():
    area().tag_redraw()


@step
def s_check_off():
    check("7 again = off", not bpy.context.window_manager.allset_uv_distortion)
    px = shot("object_off")
    left = colour_at(px, LEFT)
    check(f"off: no colour on the faces ({(left * 255).round()})", abs(left[0] - left[2]) < 0.05)

def _grid():
    mod = next(m for m in sys.modules if m.endswith(".ui.uv_grid"))
    return sys.modules[mod]


@step
def s_grid_zoom_out():
    area().spaces.active.overlay.show_grid_background = True
    with bpy.context.temp_override(window=win(), area=area(), region=region()):
        for _ in range(14):
            bpy.ops.image.view_zoom_out(location=(0.5, 0.5))
    r = region()
    print("grid view", r.view2d.region_to_view(0, 0), r.view2d.region_to_view(r.width, r.height))
    area().tag_redraw()


@step
def s_grid_check():
    got = _grid().LAST.get(region().as_pointer())
    check(f"grid drawn past 0-1 ({got})", bool(got) and got["whole"] >= 8 and got["labels"] >= 3)
    px = shot("grid")
    r = region()
    x0, y0 = r.view2d.view_to_region(0.0, 0.0, clip=False)
    x2, _ = r.view2d.view_to_region(-2.0, 0.0, clip=False)
    _, yh = r.view2d.view_to_region(0.0, -1.5, clip=False)
    ax = px[int(r.y + yh), int(r.x + x0) - 1:int(r.x + x0) + 2].max(axis=0)
    check(f"V axis blue ({(ax * 255).round()})", ax[2] > ax[0] + 0.3 and ax[2] > ax[1] + 0.3)
    on = px[int(r.y + yh), int(r.x + x2) - 1:int(r.x + x2) + 2].min(axis=0)
    beside = px[int(r.y + yh), int(r.x + x2) + 6]
    check(f"whole line at u = -2 darker ({(on * 255).round()} < {(beside * 255).round()})", on.sum() < beside.sum() - 0.1)
    area().spaces.active.overlay.show_grid_background = False
    area().tag_redraw()


@step
def s_grid_off():
    check("grid off: not drawn", region().as_pointer() not in _grid().LAST)
    shot("grid_off")


run()
