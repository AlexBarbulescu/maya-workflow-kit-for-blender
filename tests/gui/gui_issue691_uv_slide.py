"""#691: Ctrl+Shift + drag on the UV Editor's Move manipulator (handle or middle drag) slides the selected UVs along
their own UV edges, like Maya's edge transform constraint.

A single UV goes along the UV edge that points most along the drag, by the drag's length along that edge, and stops
at the edge's far end; a drag away from every edge leaves it where it is. Several UVs all go the same fraction of
their own edges. The slide is one undo step, and the same drag without Ctrl+Shift still moves freely."""

import os
import sys
from importlib import import_module

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, run, setup, step, load_maya_layout  # noqa: E402

GUI_TIMEOUT = 600
C = {}
STEPS = 6
# the picked inner vertex is pulled off the grid, so its four UV edges point different ways and differ in length
OFF = (-0.07, -0.09)


def mod(name):
    return import_module(MODULE + name)


def um():
    return mod(".ui.uv_manipulator")


def uv_window():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == 'IMAGE_EDITOR' and a.ui_type == 'UV':
                return w, a, next(r for r in a.regions if r.type == 'WINDOW')
    return None, None, None


def in_uv(fn):
    w, a, r = uv_window()
    with bpy.context.temp_override(window=w, area=a, region=r):
        return fn()


def grid():
    return bpy.data.objects[C["grid"]]


def bm():
    return bmesh.from_edit_mesh(grid().data)


def all_uvs():
    b = bm()
    lay = b.loops.layers.uv.active
    return [tuple(l[lay].uv) for f in b.faces for l in f.loops]


def set_all_uvs(vals):
    b = bm()
    lay = b.loops.layers.uv.active
    i = 0
    for f in b.faces:
        for l in f.loops:
            l[lay].uv = vals[i]
            i += 1
    bmesh.update_edit_mesh(grid().data)


def vert_uv(v):
    b = bm()
    lay = b.loops.layers.uv.active
    b.verts.ensure_lookup_table()
    return Vector(b.verts[v].link_loops[0][lay].uv)


def neighbours(v):
    """UVs at the other ends of vertex ``v``'s edges (one UV island: the grid has no seams)."""
    b = bm()
    b.verts.ensure_lookup_table()
    return {e.other_vert(b.verts[v]).index: vert_uv(e.other_vert(b.verts[v]).index) for e in b.verts[v].link_edges}


def pick(verts):
    b = bm()
    for el in (*b.verts, *b.edges, *b.faces):
        el.select = False
    b.verts.ensure_lookup_table()
    for v in verts:
        b.verts[v].select = True
    b.select_flush_mode()
    bmesh.update_edit_mesh(grid().data)


def handle_point(handle, frac=0.6):
    def get():
        b = um().selected_uv_bounds(bpy.context)
        cx, cy = um().center_px(bpy.context, b)
        return cx, cy, um().length_px(bpy.context)
    cx, cy, length = in_uv(get)
    _w, _a, r = uv_window()
    dx, dy = {'U': (length * frac, 0), 'V': (0, length * frac)}.get(handle, (0, 0))
    return r.x + cx + dx, r.y + cy + dy


def uv_per_px():
    _w, _a, r = uv_window()
    x0, _y = r.view2d.region_to_view(0, 0)
    x1, _y = r.view2d.region_to_view(100, 0)
    return (x1 - x0) / 100.0


def expected_one(p, nbs, d):
    """The kit's rule for one UV, worked out here: the edge with the largest d . e, by that much, at most its end."""
    best = None
    for q in nbs:
        e = q - p
        s = d.dot(e.normalized())
        if best is None or s > best[0]:
            best = (s, q, e.length)
    if best[0] <= 0:
        return p.copy()
    return p + (best[1] - p).normalized() * min(best[0], best[2])


# --- scene --------------------------------------------------------------------------------------------------------

@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_grid():
    from sim import view3d
    area, r = view3d()
    with bpy.context.temp_override(window=bpy.context.window_manager.windows[0], area=area, region=r):
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=4, y_subdivisions=4, size=2.0)
        C["grid"] = bpy.context.active_object.name
        bpy.ops.object.mode_set(mode='EDIT')
    C["ws"] = mod(".switch").append_workspace(bpy.context.window_manager.windows[0], "UV Editing")
    check("Maya UV Editing workspace", C["ws"] is not None)


@step
def s_wait_ws():
    pass


@step
def s_frame():
    w, a, r = uv_window()
    check("a UV Editor", w is not None)
    in_uv(lambda: bpy.ops.image.view_all(fit_view=True))
    ts = bpy.context.scene.tool_settings
    ts.use_uv_select_sync = True
    ts.mesh_select_mode = (True, False, False)
    ts.use_snap_uv = False
    ts.use_proportional_edit = False
    a.spaces.active.pivot_point = 'BOUNDING_BOX_CENTER'
    b = bm()
    lay = b.loops.layers.uv.active
    b.verts.ensure_lookup_table()
    # the inner vertex nearest UV (0.5, 0.5) and its row neighbours along U
    centre = min(b.verts, key=lambda v: (Vector(v.link_loops[0][lay].uv) - Vector((0.5, 0.5))).length)
    C["vert"] = centre.index
    row = [e.other_vert(centre) for e in centre.link_edges]
    row = [v for v in row if abs(v.link_loops[0][lay].uv[1] - centre.link_loops[0][lay].uv[1]) < 1e-4]
    C["row"] = sorted([centre.index] + [v.index for v in row])
    for lp in centre.link_loops:
        lp[lay].uv = (lp[lay].uv[0] + OFF[0], lp[lay].uv[1] + OFF[1])
    bmesh.update_edit_mesh(grid().data)
    C["uvs0"] = all_uvs()
    in_uv(lambda: bpy.ops.wm.tool_set_by_id(name="builtin.move", space_type='IMAGE_EDITOR'))
    check(f"a row of three UVs ({C['row']})", len(C["row"]) == 3)


@step
def s_wait_tool():
    pass


# --- one drag -----------------------------------------------------------------------------------------------------

def drag_case(name, which, handle, dx_px, mods=True, button='LEFTMOUSE', after=None):
    box = C.setdefault(name, {})
    box["button"] = button
    verts = []
    kw = {"ctrl": True, "shift": True} if mods else {}

    def start():
        nonlocal verts
        verts = C["row"] if which == "row" else [C["vert"]]
        set_all_uvs(C["uvs0"])
        pick(verts)
        in_uv(lambda: bpy.ops.ed.undo_push(message="test start"))
        box["before"] = all_uvs()
        box["p"] = {v: vert_uv(v) for v in verts}
        box["nbs"] = {v: neighbours(v) for v in verts}

    def aim():
        p = handle_point(handle) if handle else handle_point('C')
        if handle is None:
            p = (p[0] + 120, p[1] - 90)        # the middle drag needs no handle
        box["xy"] = p
        ev('MOUSEMOVE', 'NOTHING', x=int(p[0]), y=int(p[1]))

    def press():
        x, y = box["xy"]
        if mods:
            ev('LEFT_CTRL', 'PRESS', x=int(x), y=int(y), ctrl=True)
            ev('LEFT_SHIFT', 'PRESS', x=int(x), y=int(y), ctrl=True, shift=True)
        ev(button, 'PRESS', x=int(x), y=int(y), **kw)

    def mover(i):
        def move():
            x, y = box["xy"]
            ev('MOUSEMOVE', 'NOTHING', x=int(x + dx_px * i / STEPS), y=int(y), **kw)
        return move

    def release():
        x, y = box["xy"]
        box["running"] = [op.bl_idname for op in uv_window()[0].modal_operators]
        ev(button, 'RELEASE', x=int(x + dx_px), y=int(y), **kw)
        if mods:
            ev('LEFT_SHIFT', 'RELEASE', x=int(x + dx_px), y=int(y), ctrl=True)
            ev('LEFT_CTRL', 'RELEASE', x=int(x + dx_px), y=int(y))

    def done():
        box["d"] = Vector((int(x_end()) - int(box["xy"][0]), 0)) * uv_per_px()
        check(f"{name}: the kit's drag ran ({box['running']})", "ALLSET_OT_uv_manip_drag" in box["running"])
        moved = [i for i, (a, b) in enumerate(zip(box["before"], all_uvs()))
                 if (Vector(a) - Vector(b)).length > 1e-6]
        others = {v for v in range(len(bm().verts)) if v not in verts}
        b = bm()
        lay = b.loops.layers.uv.active
        loops = [l for f in b.faces for l in f.loops]
        check(f"{name}: only the picked UVs move", all(loops[i].vert.index not in others for i in moved))
        if after:
            after(box)
        in_uv(lambda: bpy.ops.ed.undo())
        check(f"{name}: one undo puts every UV back", all((Vector(a) - Vector(b)).length < 1e-6
                                                       for a, b in zip(box["before"], all_uvs())))

    def x_end():
        return box["xy"][0] + dx_px

    for fn in [start, aim, press] + [mover(i) for i in range(1, STEPS + 1)] + [release, done]:
        step(fn)


def one_slid(box):
    v = C["vert"]
    p, nbs = box["p"][v], list(box["nbs"][v].values())
    got = vert_uv(v)
    want = expected_one(p, nbs, box["d"])
    on_edge = any(abs((got - p).cross(q - p)) < 1e-6 * max((q - p).length, 1e-9) for q in nbs)
    check(f"one UV slides along one of its UV edges ({tuple(p)} -> {tuple(got)})", on_edge)
    if box["button"] == 'MIDDLEMOUSE':
        check(f"by the drag's length along the edge that points most along it ({tuple(got)} vs {tuple(want)})",
              (got - want).length < 2e-3)
    else:
        # a handle drag counts from where it passes the drag threshold: the same edge, a little less far
        check(f"along the edge that points most along the drag ({tuple(got)} vs {tuple(want)})",
              abs((got - p).cross(want - p)) < 1e-6 and 0.7 < (got - p).length / (want - p).length <= 1.0 + 1e-6)


def one_far(box):
    v = C["vert"]
    got = vert_uv(v)
    nbs = list(box["nbs"][v].values())
    check(f"a long drag stops at the far end of the edge ({tuple(got)})",
          min((got - q).length for q in nbs) < 1e-5)


def one_back(box):
    v = C["vert"]
    got = vert_uv(v)
    p, nbs = box["p"][v], list(box["nbs"][v].values())
    check(f"a drag that slides it the other way stays on an edge ({tuple(p)} -> {tuple(got)})",
          (got - p).length > 1e-3 and any(abs((got - p).cross(q - p)) < 1e-6 for q in nbs))


def row_shared(box):
    fracs = []
    for v in C["row"]:
        p, got = box["p"][v], vert_uv(v)
        nbs = list(box["nbs"][v].values())
        hit = [q for q in nbs if abs((got - p).cross(q - p)) < 1e-6 and (got - p).dot(q - p) > 0]
        check(f"row UV {v} slides along one of its edges ({tuple(p)} -> {tuple(got)})", len(hit) >= 1)
        if hit:
            fracs.append((got - p).length / (hit[0] - p).length)
    check(f"every UV of the row goes the same fraction of its own edge ({fracs})",
          len(fracs) == 3 and max(fracs) - min(fracs) < 1e-4 and fracs[0] > 0.05)


def free_move(box):
    v = C["vert"]
    got = vert_uv(v)
    p = box["p"][v]
    check(f"without Ctrl+Shift the U handle moves along U only ({tuple(p)} -> {tuple(got)})",
          abs(got.y - p.y) < 1e-6 and got.x - p.x > 0.02)


drag_case("U handle", "one", 'U', 45, after=one_slid)
drag_case("U handle, long drag", "one", 'U', 400, after=one_far)
drag_case("U handle, to the left", "one", 'U', -45, after=one_back)
drag_case("middle drag", "one", None, 45, button='MIDDLEMOUSE', after=one_slid)
drag_case("row, U handle", "row", 'U', 45, after=row_shared)
drag_case("U handle without Ctrl+Shift", "one", 'U', 45, mods=False, after=free_move)


run()
