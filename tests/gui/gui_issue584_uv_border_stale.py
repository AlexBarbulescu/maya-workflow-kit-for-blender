"""#584: when something the UV Editor's border drawing kept from an earlier redraw has gone (the BMesh loops of the
border sides, e.g. after an undo), that redraw still draws the thick shell borders: it reads the mesh again rather
than leaving the borders out until the next redraw (they flickered on and off while the mouse moved).
Cube -> UV > UV Editor, UV Sync Selection off, texture borders on."""

import os
import sys
from importlib import import_module

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import check, run, setup, step, view3d, win  # noqa: E402

C = {"calls": []}


def mod(name):
    return import_module(sys.modules["sim"].MODULE + name)


def cube():
    return bpy.data.objects["Cube"]


def uv_window():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.ui_type == 'UV':
                return w, a, next(r for r in a.regions if r.type == 'WINDOW')
    return None, None, None


@step
def s_setup():
    setup()
    bpy.context.view_layer.objects.active = cube()
    cube().select_set(True)
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        import sim
        sim.uv_edit_mode()
        C["open"] = mod(".marking.modal").run_action(bpy.context, mod(".ui.menu_map").MAP["UV/UV Editor"])


@step
def s_wait_uv_window():
    import sim
    C.setdefault("wait_uv", 0)
    if uv_window()[1] is None and C["wait_uv"] < 15:
        C["wait_uv"] += 1
        sim._steps.insert(0, s_wait_uv_window)


@step
def s_prepare():
    w, a, r = uv_window()
    check(f"UV Editor window open ({C['open']})", a is not None and cube().mode == 'EDIT')
    if a is None:
        return
    bpy.context.scene.tool_settings.use_uv_select_sync = False
    bpy.context.window_manager.allset_uv_texture_borders = True
    with bpy.context.temp_override(window=w, area=a, region=r):
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.image.view_all(fit_view=True)
    ud = mod(".ui.uv_display")
    orig = ud.to_region

    def to_region(points, p0, p1):
        if not C.get("kit_points"):
            C["calls"].append(len(points))
        return orig(points, p0, p1)
    ud.to_region = to_region
    # the selected UV points and their edges (#686) are drawn with the same helper: leave them out of the count
    up = mod(".ui.uv_points")
    for name in ("draw_edges", "draw_points"):
        def wrapped(*args, _f=getattr(up, name), **kw):
            C["kit_points"] = True
            try:
                return _f(*args, **kw)
            finally:
                C["kit_points"] = False
        setattr(up, name, wrapped)
    a.tag_redraw()


@step
def s_poison():
    """Swap the kept border-side loops for loops of a BMesh that has been freed, then redraw once."""
    ud = mod(".ui.uv_display")
    key = (cube().as_pointer(), False)
    kept = ud._cache.get(("loops", key))
    C["kept"] = kept is not None and len(kept)
    if not kept:
        return
    bm = bmesh.new()
    bm.from_mesh(cube().data)
    bm.faces.ensure_lookup_table()
    gone = [bm.faces[0].loops[0]] * len(kept)
    bm.free()
    ud._cache[("loops", key)] = gone
    ud._cache[("edges", key)] = gone
    C["calls"].clear()
    uv_window()[1].tag_redraw()


@step
def s_check():
    ud = mod(".ui.uv_display")
    check(f"the border sides' loops were kept after the first redraw ({C.get('kept')})", bool(C.get("kept")))
    pts = ud._cache.get((cube().as_pointer(), False))
    check(f"the redraw after the kept loops went still drew the borders ({C['calls']} points per batch)",
          bool(C["calls"]) and pts is not None and len(pts) > 0 and C["calls"][0] == len(pts))


run()
