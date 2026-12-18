"""#721: with many objects and one selected, the 3D View's redraw in Solid, Wireframe and Wireframe on Shaded, with
Maya mode on and off (printed with the kit functions that take the time). The dormant wire of the unselected objects
in wireframe shading is drawn in a few instanced calls, and looks the same as drawn object by object."""
import cProfile
import io
import os
import pstats
import sys
import time
from importlib import import_module

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, run, step, setup, win, load_maya_layout, screenshot  # noqa: E402

GUI_TIMEOUT = 600
N = int(os.environ.get('ISSUE721_N', '400'))
C = {'rows': []}


def area3d():
    return max((a for a in win().screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)


def region3d():
    return next(r for r in area3d().regions if r.type == 'WINDOW')


def frame_ms(n=15, profile=False):
    with bpy.context.temp_override(window=win(), area=area3d(), region=region3d()):
        bpy.ops.wm.redraw_timer(type='DRAW', iterations=3)
        pr = cProfile.Profile() if profile else None
        if pr:
            pr.enable()
        t = time.perf_counter()
        bpy.ops.wm.redraw_timer(type='DRAW', iterations=n)
        ms = (time.perf_counter() - t) / n * 1000.0
        if pr:
            pr.disable()
            s = io.StringIO()
            pstats.Stats(pr, stream=s).sort_stats('tottime').print_stats(12)
            C.setdefault('prof', []).append(s.getvalue())
    return ms


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_scene():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=32, radius=0.4)   # ~1.5k faces
    src = bpy.context.object
    me0 = src.data
    bpy.data.objects.remove(src)
    coll = bpy.context.scene.collection
    side = int(N ** 0.5) + 1
    obs = []
    for i in range(N):
        ob = bpy.data.objects.new(f"o{i:04d}", me0.copy())
        coll.objects.link(ob)
        ob.location = (i % side - side / 2, i // side - side / 2, 0)
        obs.append(ob)
    bpy.context.view_layer.update()
    for ob in obs:
        ob.select_set(False)
    obs[N // 2].select_set(True)
    bpy.context.view_layer.objects.active = obs[N // 2]
    with bpy.context.temp_override(window=win(), area=area3d(), region=region3d()):
        bpy.ops.view3d.view_all()
    area3d().tag_redraw()


CONFIGS = (("solid", 'SOLID', False, None), ("wire", 'WIREFRAME', False, True),
           ("wire_noxray", 'WIREFRAME', False, False), ("wos", 'SOLID', True, None))


def set_config(cfg):
    _name, kind, wos, xray = cfg
    sp = area3d().spaces.active
    sp.shading.type = kind
    if xray is not None:
        sp.shading.show_xray_wireframe = xray
    sp.overlay.show_wireframes = wos
    area3d().tag_redraw()


def measure(label):
    for cfg in CONFIGS:
        set_config(cfg)
        ms = frame_ms()
        C['rows'].append((label, cfg[0], round(ms, 2)))


@step
def s_on():
    measure("maya_on")
    set_config(CONFIGS[3])
    frame_ms(10, profile=True)
    set_config(CONFIGS[1])
    frame_ms(10, profile=True)
    prefs = bpy.context.preferences.addons[MODULE].preferences
    prefs.maya_selection_wire = False
    measure("maya_on_no_selection_wire")
    prefs.maya_selection_wire = True


OUT = os.path.join(os.environ.get('ALLSET_GUI_OUT') or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tmp'), 'issue721_nav')


def view_px(path):
    a = area3d()
    img = bpy.data.images.load(path)
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[..., :3]
    bpy.data.images.remove(img)
    return px[a.y + 40:a.y + a.height - 60, a.x:a.x + a.width]


@step
def s_dormant_instanced():
    os.makedirs(OUT, exist_ok=True)
    set_config(CONFIGS[1])
    sw = import_module(MODULE + ".ui.selection_wire")
    C['calls'] = []
    real = sw._draw_many
    sw._draw_many = lambda *a, **k: C['calls'].append(len(a[1])) or real(*a, **k)
    try:
        frame_ms(2)
    finally:
        sw._draw_many = real
    C['a'] = os.path.join(OUT, 'instanced.png')
    screenshot(C['a'])
    C['from'] = sw.DORMANT_INSTANCE_FROM
    sw.DORMANT_INSTANCE_FROM = 10 ** 9           # object by object
    area3d().tag_redraw()


@step
def s_dormant_single():
    sw = import_module(MODULE + ".ui.selection_wire")
    C['b'] = os.path.join(OUT, 'single.png')
    screenshot(C['b'])
    sw.DORMANT_INSTANCE_FROM = C['from']
    a, b = view_px(C['a']), view_px(C['b'])
    r, g, bl = a[..., 0], a[..., 1], a[..., 2]
    blue = int(((bl > r + 0.05) & (bl > g + 0.05)).sum())
    diff = int((np.abs(a - b).max(axis=2) > 0.02).sum())
    check(f"the dormant wire goes through the instanced pass ({C['calls'][:4]})", N - 1 in C['calls'])
    check(f"dormant wire drawn ({blue} blue px) and the same as object by object ({diff} px differ)",
          blue > 1000 and diff < 50)


@step
def s_off():
    import_module(MODULE + ".switch").set_mode(False, layout=False)


@step
def s_off_measure():
    measure("maya_off")
    print("ISSUE721 NAV ROWS", C['rows'])
    for p in C.get('prof', []):
        print("ISSUE721 PROFILE\n" + p)
    check(f"redraw times {C['rows']}", True)


run()
