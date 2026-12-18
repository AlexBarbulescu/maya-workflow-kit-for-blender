"""#634: snap keys pressed or released during a UV Editor manipulator drag.

The UV Editor's Move / Rotate / Scale handles and the middle drag snap the moment X (grid), V (UV points) or J (step)
goes down during the drag and stop the moment it comes up, as often as the user likes, whichever came first, the
press of the button or of the key; only the manipulator is drawn (no axis line) and the drag is one undo step. Each
snapped turn and point-snapped move is the one Blender's own UV snapping gives for the same mouse path (Blender's
transform run with the same snap setting as a reference); X puts the manipulator on the UV grid every 0.05 nearest
where the unsnapped drag (the reference without snapping) takes it, like Maya (#740); a stepped scale is in whole
tenths. Cases: a UV of a grid (UV Sync), the U arrow, the centre square, the middle drag,
the ring and the U box; X / V / J on, off, on again; a key held before the press and let go during the drag; the grid
snap hold on another key (Hotkey Editor); UV Sync off with shared-location sticky selection; a whole UV shell; a
non-square image; the UV Editor in object mode."""

import math
import os
import sys
from importlib import import_module

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, run, setup, step, load_maya_layout, screenshot  # noqa: E402

GUI_TIMEOUT = 900
SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
C = {}
N = 4
STEPS = 8
VU0, VV0 = 0.5 + 0.0137, 0.5 + 0.0219        # the picked UV, off the grid


def mod(name):
    return import_module(MODULE + name)


def um():
    return mod(".ui.uv_manipulator")


def drag_mod():
    return mod(".operators.uv_manip_drag")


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


def vert_uvs(v):
    b = bm()
    lay = b.loops.layers.uv.active
    b.verts.ensure_lookup_table()
    return [tuple(l[lay].uv) for l in b.verts[v].link_loops]


def running():
    w = uv_window()[0]
    return [op.bl_idname for op in w.modal_operators]


def win_xy(u, v):
    _w, _a, r = uv_window()
    x, y = r.view2d.view_to_region(u, v, clip=False)
    return r.x + x, r.y + y


def handle_point(handle, frac=0.6):
    """Window pixels of a point on the manipulator's ``handle``: U / V ``frac`` of the handle length out, R on the
    ring, C the centre."""
    def get():
        b = um().selected_uv_bounds(bpy.context)
        cx, cy = um().center_px(bpy.context, b)
        return cx, cy, um().length_px(bpy.context)
    cx, cy, length = in_uv(get)
    _w, _a, r = uv_window()
    dx, dy = {'U': (length * frac, 0), 'V': (0, length * frac), 'R': (0, -length)}.get(handle, (0, 0))
    return r.x + cx + dx, r.y + cy + dy


def tool_set(idname):
    in_uv(lambda: bpy.ops.wm.tool_set_by_id(name=idname, space_type='IMAGE_EDITOR'))


def snap(elements):
    """UV snapping for Blender's own reference transform (on for every transform kind, as a held key has it)."""
    ts = bpy.context.scene.tool_settings
    ts.use_snap_uv = bool(elements)
    if elements:
        ts.snap_uv_element = set(elements)
        ts.use_snap_translate = ts.use_snap_rotate = ts.use_snap_scale = True


def grid_step():
    _w, a, r = uv_window()
    return drag_mod().grid_step(a.spaces.active, r)


X_STEP = 0.05        # X: the manipulator on the UV grid (the 0.1 lines and the halves between them)


def on_step(x, step, origin=0.0):
    k = (x - origin) / step
    return abs(k - round(k)) < 1e-4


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
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=N, y_subdivisions=N, size=2.0)
        C["grid"] = bpy.context.active_object.name
        bpy.ops.object.mode_set(mode='EDIT')
    sw = mod(".switch")
    C["ws"] = sw.append_workspace(bpy.context.window_manager.windows[0], "UV Editing")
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
    ts.snap_uv_element = {'INCREMENT'}
    ts.snap_target = 'CLOSEST'
    a.spaces.active.pivot_point = 'BOUNDING_BOX_CENTER'
    C["aspect"] = (1.0, 1.0)
    # the inner vertex nearest UV (0.5, 0.5) sits off the grid; it is the one picked
    b = bm()
    lay = b.loops.layers.uv.active
    from mathutils import Vector
    best = min(((lp.vert, lp) for f in b.faces for lp in f.loops),
               key=lambda p: (p[1][lay].uv - Vector((0.5, 0.5))).length)
    vert = best[0]
    for lp in vert.link_loops:
        lp[lay].uv = (VU0, VV0)
    C["vert"] = vert.index
    bmesh.update_edit_mesh(grid().data)
    C["uvs0"] = all_uvs()
    tool_set("builtin.move")


def pick_vert():
    b = bm()
    for el in (*b.verts, *b.edges, *b.faces):
        el.select = False
    b.verts.ensure_lookup_table()
    b.verts[C["vert"]].select = True
    b.select_flush_mode()
    bmesh.update_edit_mesh(grid().data)


def pick_face():
    """The four UVs of a face that has the picked vertex (Rotate / Scale need more than one UV)."""
    b = bm()
    for el in (*b.verts, *b.edges, *b.faces):
        el.select = False
    b.verts.ensure_lookup_table()
    f = b.verts[C["vert"]].link_faces[0]
    f.select = True
    for v in f.verts:
        v.select = True
    b.select_flush_mode()
    bmesh.update_edit_mesh(grid().data)
    C["face_verts"] = [v.index for v in f.verts]


@step
def s_wait_tool():
    pass


# --- one drag -----------------------------------------------------------------------------------------------------

def reset(select=pick_vert, tool="builtin.move", sync=True):
    def fn():
        bpy.context.scene.tool_settings.use_uv_select_sync = sync
        set_all_uvs(C["uvs0"])
        select()
        tool_set(tool)
        in_uv(lambda: bpy.ops.ed.undo_push(message="test start"))     # the state an undo of the drag goes back to
    return fn


def drag_case(name, handle, to, keys=None, button='LEFTMOUSE', before=None, select=pick_vert,
              tool="builtin.move", reference=None, look=None, sync=True, after=None):
    """Steps of one drag: ``handle`` (U / V / C / R, or None for a middle drag beside the manipulator) pressed,
    moved to ``to(start)`` in STEPS ticks with ``keys`` = {tick: [(key, value)]}, released. ``reference`` = snap
    elements: Blender's own transform first runs the same path with that snapping (its result kept as C[name+"_ref"]).
    ``look(i)`` = checks after tick i, ``after()`` = checks after the release."""
    keys = keys or {}
    box = C.setdefault(name, {})

    def aim():
        p = handle_point(handle) if handle else handle_point('C')
        if handle is None:
            p = (p[0] + 120, p[1] - 90)      # beside the manipulator: the middle drag needs no handle
        box["p"] = p
        box["to"] = to(p)
        ev('MOUSEMOVE', 'NOTHING', x=int(p[0]), y=int(p[1]))

    def ref_start():
        snap(reference)
        kind = {"builtin.move": "translate", "builtin.rotate": "rotate", "builtin.scale": "resize"}[tool]
        kw = {}
        if handle in ('U', 'V') and kind != "rotate":
            kw = {"constraint_axis": (handle == 'U', handle == 'V', False), "orient_type": 'GLOBAL'}
        in_uv(lambda: getattr(bpy.ops.transform, kind)('INVOKE_DEFAULT', **kw))

    def mover(i, ref=False):
        def move():
            p, q = box["p"], box["to"]
            x, y = p[0] + (q[0] - p[0]) * i / STEPS, p[1] + (q[1] - p[1]) * i / STEPS
            if not ref:
                for key, value in keys.get(i, ()):
                    ev(key, value, x=int(x), y=int(y))
            ev('MOUSEMOVE', 'NOTHING', x=int(x), y=int(y))
        return move

    def ref_end():
        ev('RET', 'PRESS')
        ev('RET', 'RELEASE')

    def ref_keep():
        box["ref"] = all_uvs()
        snap(())

    def press():
        x, y = int(box["p"][0]), int(box["p"][1])
        if before:
            ev(before, 'PRESS', x=x, y=y)
        ev(button, 'PRESS', x=x, y=y)
        box["start"] = all_uvs()

    def looker(i):
        def fn():
            ops = running()
            if i >= 2:      # (an LMB drag starts past the drag threshold)
                check(f"{name} @{i}: the kit drag runs, not Blender's transform with its axis line ({ops})",
                      "ALLSET_OT_uv_manip_drag" in ops and not any(o.startswith("TRANSFORM_OT_") for o in ops))
            if look is not None:
                look(i, box)
        return fn

    def release():
        q = box["to"]
        ev(button, 'RELEASE', x=int(q[0]), y=int(q[1]))
        for key in ('X', 'V', 'J', 'F7'):
            if key in _held():
                ev(key, 'RELEASE', x=int(q[0]), y=int(q[1]))

    def done():
        box["end"] = all_uvs()
        ts = bpy.context.scene.tool_settings
        check(f"{name}: UV snapping off again after the keys are let go", not ts.use_snap_uv)
        if after is not None:
            after(box)
        if SHOTS and name == "u_x_on_off_on":
            screenshot(os.path.join(SHOTS, "gui_issue634_" + name + ".png"))

    fns = [lambda: None, lambda: None, reset(select, tool, sync), lambda: None, aim]
    if reference is not None:
        # a handle drag starts where the mouse passes the drag threshold (the first move), as Blender's gizmo drags
        # do; the middle drag at the press
        first = 1 if button == 'LEFTMOUSE' else 0
        fns += ([mover(i, True) for i in range(1, first + 1)] + [ref_start]
                + [mover(i, True) for i in range(first + 1, STEPS + 1)]
                + [ref_end, ref_keep, reset(select, tool, sync), lambda: None, aim])
    fns.append(press)
    for i in range(1, STEPS + 1):
        fns += [mover(i), looker(i)]
    fns += [release, done]
    for fn in fns:
        step(fn)


def _held():
    import sim
    return set(sim._down)


def vuv():
    return vert_uvs(C["vert"])[0]


def same(a, b, tol=1e-5):
    return all(abs(x - y) < tol for p, q in zip(a, b) for x, y in zip(p, q))


def grid_end(box, handle):
    """Where X leaves the UVs: the unsnapped drag (``box["ref"]``, Blender's transform without snapping) moved on so
    that the manipulator (the moved UVs' bounding box centre, the view's pivot) is on the nearest 0.05 grid point;
    an arrow keeps the other axis."""
    start, ref = box["start"], box["ref"]
    moved = [i for i, (a, b) in enumerate(zip(start, ref)) if abs(a[0] - b[0]) > 1e-7 or abs(a[1] - b[1]) > 1e-7]
    us, vs = [ref[i][0] for i in moved], [ref[i][1] for i in moved]
    cu, cv = (min(us) + max(us)) / 2.0, (min(vs) + max(vs)) / 2.0
    du = round(cu / X_STEP) * X_STEP - cu if handle != 'V' else 0.0
    dv = round(cv / X_STEP) * X_STEP - cv if handle != 'U' else 0.0
    out = list(ref)
    for i in moved:
        out[i] = (ref[i][0] + du, ref[i][1] + dv)
    return out, len(moved)


# --- Move: the U arrow, X on / off / on ----------------------------------------------------------------------------

def u_x_look(i, box):
    u, v = vuv()
    st = (X_STEP, X_STEP)
    v0 = VV0
    if i == 2:
        check(f"u_x_on_off_on @2: no key yet, the UV follows the mouse off the grid ({u:.4f})", not on_step(u, st[0]))
    if i in (4, 8):
        check(f"u_x_on_off_on @{i}: X held, the UV on the UV grid along U ({u:.4f}, step {st[0]:.4f})",
              on_step(u, st[0]))
    if i == 6:
        check(f"u_x_on_off_on @6: X let go, the UV off the grid again ({u:.4f})", not on_step(u, st[0]))
    check(f"u_x_on_off_on @{i}: along U only ({v:.5f})", abs(v - v0) < 1e-6)


def u_x_after(box):
    want, n = grid_end(box, 'U')
    check(f"u_x_on_off_on: ends with the manipulator on the 0.05 grid nearest the unsnapped drag ({n} UVs)",
          n > 0 and same(box["end"], want))
    # one undo step takes the whole drag back
    w, a, r = uv_window()
    with bpy.context.temp_override(window=w, area=a, region=r):
        bpy.ops.ed.undo()
    check("u_x_on_off_on: one undo puts the UVs back where they were before the drag", same(all_uvs(), box["start"]))


def right(p, dx=170, dy=0):
    return (p[0] + dx, p[1] + dy)


X_ON_OFF_ON = {3: [('X', 'PRESS')], 5: [('X', 'RELEASE')], 7: [('X', 'PRESS')]}
# warm-up: the first manipulator drag of a simulated session keeps only part of its move
drag_case("warm", 'U', right)
drag_case("u_x_on_off_on", 'U', right, keys=X_ON_OFF_ON, reference=set(), look=u_x_look, after=u_x_after)


# X held before the press and let go during the drag: the snapping stops at once
def before_look(i, box):
    u, _v = vuv()
    st = (X_STEP, X_STEP)
    if i == 3:
        check(f"u_x_before_off @3: X held since before the press, on the grid ({u:.4f})", on_step(u, st[0]))
    if i in (5, 8):
        check(f"u_x_before_off @{i}: X let go at 4, off the grid ({u:.4f})", not on_step(u, st[0]))


drag_case("u_x_before_off", 'U', right, keys={4: [('X', 'RELEASE')]}, before='X', look=before_look)


# J during the U arrow drag: whole grid steps from where the UV was
def j_look(i, box):
    u, _v = vuv()
    u0 = VU0
    st = grid_step()
    if i in (5, 8):
        check(f"u_j_during @{i}: J held, the UV moved in whole steps ({u - u0:.4f}, step {st[0]:.4f})",
              on_step(u, st[0], u0) and abs(u - u0) > 1e-4)


drag_case("u_j_during", 'U', right, keys={4: [('J', 'PRESS')]}, look=j_look)


# --- Move: the centre square, V on / off / on (onto the UV point near the mouse) -----------------------------------

def to_neighbour(p):
    """Near the grid UV one step up and right of the picked UV, 6 px off it."""
    b = bm()
    lay = b.loops.layers.uv.active
    pts = sorted({(round(l[lay].uv[0], 5), round(l[lay].uv[1], 5)) for f in b.faces for l in f.loops})
    target = min((q for q in pts if q[0] > 0.6 and q[1] > 0.6), key=lambda q: q[0] + q[1])
    C["v_target"] = target
    x, y = win_xy(*target)
    return (x + 6, y - 5)


def v_look(i, box):
    u, v = vuv()
    t = C["v_target"]
    on = abs(u - t[0]) < 1e-5 and abs(v - t[1]) < 1e-5
    if i == 2:
        check(f"c_v_on_off_on @2: no key, the UV follows the mouse ({u:.4f}, {v:.4f})", not on)
    if i in (7, 8):
        check(f"c_v_on_off_on @{i}: V held, the UV on the UV point near the mouse ({u:.4f}, {v:.4f})", on)
    if i == 6:
        check(f"c_v_on_off_on @6: V let go, the UV follows the mouse again ({u:.4f}, {v:.4f})", not on)


def v_after(box):
    check("c_v_on_off_on: ends where Blender's own UV point snap puts it", same(box["end"], box["ref"]))


V_ON_OFF_ON = {3: [('V', 'PRESS')], 5: [('V', 'RELEASE')], 7: [('V', 'PRESS')]}
drag_case("c_v_on_off_on", 'C', to_neighbour, keys=V_ON_OFF_ON, reference={'VERTEX'}, look=v_look, after=v_after)


# --- the middle drag beside the manipulator (free move), X during it ---------------------------------------------

def mmb_after(box):
    u, v = vuv()
    check(f"mmb_x_during: both U and V on the 0.05 grid ({u:.4f}, {v:.4f})", on_step(u, X_STEP) and on_step(v, X_STEP))
    want, n = grid_end(box, None)
    check(f"mmb_x_during: the manipulator on the 0.05 grid nearest the unsnapped drag ({n} UVs)",
          n > 0 and same(box["end"], want))


drag_case("mmb_x_during", None, lambda p: (p[0] + 140, p[1] + 100), keys={3: [('X', 'PRESS')]},
          button='MIDDLEMOUSE', reference=set(), after=mmb_after)


# --- the grid snap hold on another key (Hotkey Editor) -------------------------------------------------------------

def rebind(key):
    def fn():
        km = bpy.context.window_manager.keyconfigs.user.keymaps["UV Editor"]
        for it in km.keymap_items:
            if it.idname == "allset.hold" and getattr(it.properties, "name", "") == "uv_grid":
                it.type = key
    return fn


def rebound_look(i, box):
    u, _v = vuv()
    st = (X_STEP, X_STEP)
    if i in (4, 8):
        check(f"u_rebound @{i}: the rebound key held, on the grid ({u:.4f})", on_step(u, st[0]))
    if i == 6:
        check(f"u_rebound @6: the rebound key let go, off the grid ({u:.4f})", not on_step(u, st[0]))


step(rebind('F7'))
drag_case("u_rebound", 'U', right, keys={3: [('F7', 'PRESS')], 5: [('F7', 'RELEASE')], 7: [('F7', 'PRESS')]},
          look=rebound_look)
step(rebind('X'))


# --- UV Sync off, shared-location sticky selection: every UV of the point moves -------------------------------------

def pick_sticky():
    """UV Sync off: every face shown, the picked point's UVs selected by a click on it (sticky: shared location)."""
    b = bm()
    for f in b.faces:
        f.select = True
    for v in b.verts:
        v.select = True
    bmesh.update_edit_mesh(grid().data)
    ts = bpy.context.scene.tool_settings
    ts.uv_sticky_select_mode = 'SHARED_LOCATION'
    ts.uv_select_mode = 'VERTEX'
    in_uv(lambda: bpy.ops.uv.select_all(action='DESELECT'))
    in_uv(lambda: bpy.ops.uv.select(location=(VU0, VV0), deselect_all=True))


def sticky_after(box):
    uvs = vert_uvs(C["vert"])
    st = (X_STEP, X_STEP)
    check(f"sticky_x_during: every UV of the point moved together ({uvs})",
          len(uvs) > 1 and all(abs(p[0] - uvs[0][0]) < 1e-6 and abs(p[1] - uvs[0][1]) < 1e-6 for p in uvs))
    check(f"sticky_x_during: on the grid along U ({uvs[0][0]:.4f})", on_step(uvs[0][0], st[0]))
    want, n = grid_end(box, 'U')
    check(f"sticky_x_during: the manipulator on the 0.05 grid nearest the unsnapped drag ({n} UVs)",
          n > 0 and same(box["end"], want))


drag_case("sticky_x_during", 'U', right, keys={3: [('X', 'PRESS')]}, select=pick_sticky, sync=False,
          reference=set(), after=sticky_after)


# --- a whole UV shell (the UV Shell mask): X during the U arrow drag ------------------------------------------------

def pick_shell():
    pick_sticky()
    in_uv(lambda: bpy.ops.uv.select_linked())


def shell_after(box):
    moved = [i for i, (a, b) in enumerate(zip(box["start"], box["end"])) if abs(a[0] - b[0]) > 1e-6]
    check(f"shell_x_during: the whole shell moved ({len(moved)} of {len(box['end'])} UVs)",
          len(moved) == len(box["end"]))
    want, n = grid_end(box, 'U')
    check(f"shell_x_during: the manipulator on the 0.05 grid nearest the unsnapped drag ({n} UVs)",
          n > 0 and same(box["end"], want))


drag_case("shell_x_during", 'U', right, keys={3: [('X', 'PRESS')]}, select=pick_shell, sync=False,
          reference=set(), after=shell_after)


# --- Rotate: the ring, J during the drag ---------------------------------------------------------------------------

def turned(box):
    """Signed turn (degrees, counter-clockwise positive) of a face corner about the face's box centre."""
    s, e = box["start"], box["end"]
    moved = [i for i, (a, b) in enumerate(zip(s, e)) if abs(a[0] - b[0]) + abs(a[1] - b[1]) > 1e-6]
    us = [s[i][0] for i in moved]
    vs = [s[i][1] for i in moved]
    c = ((min(us) + max(us)) / 2, (min(vs) + max(vs)) / 2)
    i = moved[0]
    a0 = math.atan2(s[i][1] - c[1], s[i][0] - c[0])
    a1 = math.atan2(e[i][1] - c[1], e[i][0] - c[0])
    d = math.degrees(a1 - a0)
    return (d + 180) % 360 - 180


def ring_to(p):
    """A quarter turn counter-clockwise on screen around the manipulator centre."""
    cx, cy = handle_point('C')
    return (cx + (p[1] - cy) * -1, cy + (p[0] - cx))


def rot_after(box):
    d = turned(box)
    inc = math.degrees(bpy.context.scene.tool_settings.snap_angle_increment_2d)
    check(f"ring_j_during: turned counter-clockwise like the mouse ({d:.2f} deg)", d > 10)
    check(f"ring_j_during: in whole angle steps ({d:.3f} deg, step {inc:.1f})", on_step(d, inc))
    check(f"ring_j_during: Blender's own step snap gives the same turn ({turned({'start': box['start'], 'end': box['ref']}):.3f})",
          abs(d - turned({"start": box["start"], "end": box["ref"]})) < 1e-3)


drag_case("ring_j_during", 'R', ring_to, keys={3: [('J', 'PRESS')]}, select=pick_face, tool="builtin.rotate",
          reference={'INCREMENT'}, after=rot_after)


# --- Scale: the U box, J during the drag ---------------------------------------------------------------------------

def width(pts):
    return max(p[0] for p in pts) - min(p[0] for p in pts)


def scale_after(box):
    moved = [i for i, (a, b) in enumerate(zip(box["start"], box["end"])) if abs(a[0] - b[0]) > 1e-7]
    pts0 = [box["start"][i] for i in moved] or [(0, 0)]
    pts1 = [box["end"][i] for i in moved] or [(0, 0)]
    f = width(pts1) / width(pts0) if width(pts0) > 1e-9 else 0.0
    check(f"box_j_during: scaled along U ({f:.4f})", f > 1.05)
    check(f"box_j_during: by a whole tenth ({f:.4f})", on_step(f, 0.1))
    check("box_j_during: along U only", all(abs(a[1] - b[1]) < 1e-6 for a, b in zip(box["start"], box["end"])))


drag_case("box_j_during", 'U', lambda p: (p[0] + 120, p[1]), keys={3: [('J', 'PRESS')]}, select=pick_face,
          tool="builtin.scale", after=scale_after)


# --- a non-square image: the grid and the free move in its proportions --------------------------------------------

@step
def s_wide_image():
    img = bpy.data.images.new("wide634", 512, 256)
    _w, a, _r = uv_window()
    a.spaces.active.image = img
    C["aspect"] = (2.0, 1.0)
    in_uv(lambda: bpy.ops.image.view_all(fit_view=True))
    tool_set("builtin.move")


def wide_after(box):
    want, n = grid_end(box, None)
    check(f"wide_x_during: on a 2:1 image, the manipulator on the 0.05 grid nearest the unsnapped drag ({n} UVs)",
          n > 0 and same(box["end"], want))


drag_case("wide_x_during", 'C', lambda p: (p[0] + 150, p[1] + 70), keys={3: [('X', 'PRESS')]},
          reference=set(), after=wide_after)


def wide_rot_after(box):
    check("wide_ring_j_during: on a 2:1 image, Blender's own step snap gives the same turn",
          same(box["end"], box["ref"], 1e-4))


drag_case("wide_ring_j_during", 'R', ring_to, keys={3: [('J', 'PRESS')]}, select=pick_face, tool="builtin.rotate",
          reference={'INCREMENT'}, after=wide_rot_after)


@step
def s_square_again():
    _w, a, _r = uv_window()
    a.spaces.active.image = None
    C["aspect"] = (1.0, 1.0)
    in_uv(lambda: bpy.ops.image.view_all(fit_view=True))


# --- the UV Editor in object mode: the middle drag does nothing to the UVs ----------------------------------------

def mode_set(mode):
    from sim import view3d
    area, r = view3d()
    with bpy.context.temp_override(window=bpy.context.window_manager.windows[0], area=area, region=r):
        bpy.ops.object.mode_set(mode=mode)


@step
def s_object_mode():
    set_all_uvs(C["uvs0"])
    tool_set("builtin.move")
    mode_set('OBJECT')
    C["obj_uvs"] = [tuple(d.uv) for d in grid().data.uv_layers.active.data]
    _w, _a, r = uv_window()
    C["obj_p"] = (r.x + r.width // 2, r.y + r.height // 2)
    ev('MOUSEMOVE', 'NOTHING', x=C["obj_p"][0], y=C["obj_p"][1])


@step
def s_object_press():
    x, y = C["obj_p"]
    ev('MIDDLEMOUSE', 'PRESS', x=x, y=y)
    ev('MOUSEMOVE', 'NOTHING', x=x + 40, y=y + 20)


@step
def s_object_x():
    x, y = C["obj_p"]
    ev('X', 'PRESS', x=x + 40, y=y + 20)
    ev('MOUSEMOVE', 'NOTHING', x=x + 80, y=y + 30)


@step
def s_object_release():
    x, y = C["obj_p"]
    ev('MIDDLEMOUSE', 'RELEASE', x=x + 80, y=y + 30)
    ev('X', 'RELEASE', x=x + 80, y=y + 30)


@step
def s_object_check():
    uvs = [tuple(d.uv) for d in grid().data.uv_layers.active.data]
    check("object mode: the middle drag in the UV Editor leaves the UVs as they were", same(uvs, C["obj_uvs"]))
    check("object mode: still in object mode, no drag left running", bpy.context.mode == 'OBJECT'
          and not any(o.startswith(("ALLSET_OT_uv_manip", "TRANSFORM_OT")) for o in running()))
    mode_set('EDIT')


run()
