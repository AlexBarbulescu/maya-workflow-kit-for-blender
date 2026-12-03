"""UV Editor: Shift + middle drag with the Move or Scale tool moves or scales the selected UVs along U or V, whichever
the drag goes along first, like Maya (and like Shift + middle drag in the 3D View). X pressed during it snaps along
that axis, and only the manipulator is drawn."""

import os
import sys
from importlib import import_module

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, run, setup, step, load_maya_layout  # noqa: E402

GUI_TIMEOUT = 300
C = {}
N = 4
STEPS = 8
VU0, VV0 = 0.5 + 0.0137, 0.5 + 0.0219


def mod(name):
    return import_module(MODULE + name)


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


def running():
    return [op.bl_idname for op in uv_window()[0].modal_operators]


def tool_set(idname):
    in_uv(lambda: bpy.ops.wm.tool_set_by_id(name=idname, space_type='IMAGE_EDITOR'))


def centre_px():
    um = mod(".ui.uv_manipulator")

    def get():
        return um.center_px(bpy.context, um.selected_uv_bounds(bpy.context))
    cx, cy = in_uv(get)
    _w, _a, r = uv_window()
    return r.x + cx, r.y + cy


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
    C["ws"] = mod(".switch").append_workspace(bpy.context.window_manager.windows[0], "UV Editing")


@step
def s_wait():
    pass


@step
def s_frame():
    w, a, _r = uv_window()
    check("a UV Editor", w is not None)
    in_uv(lambda: bpy.ops.image.view_all(fit_view=True))
    ts = bpy.context.scene.tool_settings
    ts.use_uv_select_sync = True
    ts.mesh_select_mode = (True, False, False)
    ts.use_snap_uv = False
    a.spaces.active.pivot_point = 'BOUNDING_BOX_CENTER'
    b = bm()
    lay = b.loops.layers.uv.active
    from mathutils import Vector
    vert = min(((lp.vert, lp) for f in b.faces for lp in f.loops),
               key=lambda p: (p[1][lay].uv - Vector((0.5, 0.5))).length)[0]
    for lp in vert.link_loops:
        lp[lay].uv = (VU0, VV0)
    C["vert"] = vert.index
    bmesh.update_edit_mesh(grid().data)
    C["uvs0"] = all_uvs()


def pick(face):
    def fn():
        b = bm()
        for el in (*b.verts, *b.edges, *b.faces):
            el.select = False
        b.verts.ensure_lookup_table()
        v = b.verts[C["vert"]]
        if face:
            f = v.link_faces[0]
            f.select = True
            for fv in f.verts:
                fv.select = True
        else:
            v.select = True
        b.select_flush_mode()
        bmesh.update_edit_mesh(grid().data)
    return fn


def case(name, tool, face, d, keys=None, after=None):
    keys = keys or {}
    box = C.setdefault(name, {})

    def prepare():
        set_all_uvs(C["uvs0"])
        pick(face)()
        tool_set(tool)

    def aim():
        cx, cy = centre_px()
        box["p"] = p = (cx + 100, cy - 120)        # beside the manipulator
        box["to"] = (p[0] + d[0], p[1] + d[1])
        ev('MOUSEMOVE', 'NOTHING', x=int(p[0]), y=int(p[1]))

    def press():
        x, y = int(box["p"][0]), int(box["p"][1])
        box["start"] = all_uvs()
        ev('LEFT_SHIFT', 'PRESS', x=x, y=y, shift=True)
        ev('MIDDLEMOUSE', 'PRESS', x=x, y=y, shift=True)

    def mover(i):
        def fn():
            p, q = box["p"], box["to"]
            x, y = int(p[0] + (q[0] - p[0]) * i / STEPS), int(p[1] + (q[1] - p[1]) * i / STEPS)
            if i == 3:
                ev('LEFT_SHIFT', 'RELEASE', x=x, y=y)
            for key, value in keys.get(i, ()):
                ev(key, value, x=x, y=y)
            ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
        return fn

    def look():
        ops = running()
        check(f"{name}: the kit drag runs, no Blender transform with its axis line ({ops})",
              "ALLSET_OT_uv_manip_drag" in ops and not any(o.startswith("TRANSFORM_OT_") for o in ops))

    def release():
        q = box["to"]
        ev('MIDDLEMOUSE', 'RELEASE', x=int(q[0]), y=int(q[1]))
        for key, _v in [kv for ks in keys.values() for kv in ks]:
            ev(key, 'RELEASE', x=int(q[0]), y=int(q[1]))

    def done():
        box["end"] = all_uvs()
        after(box)

    fns = [lambda: None, lambda: None, prepare, lambda: None, aim, press]
    for i in range(1, STEPS + 1):
        fns.append(mover(i))
        if i == 5:
            fns.append(look)
    fns += [release, done]
    for fn in fns:
        step(fn)


def deltas(box):
    du = [b[0] - a[0] for a, b in zip(box["start"], box["end"])]
    dv = [b[1] - a[1] for a, b in zip(box["start"], box["end"])]
    return du, dv


def move_u(box):
    du, dv = deltas(box)
    check(f"Shift+MMB Move, drag mostly sideways: the UV moves along U ({max(du):.4f})", max(du) > 0.02)
    check(f"... and not along V ({max(abs(x) for x in dv):.6f})", max(abs(x) for x in dv) < 1e-6)


def move_v(box):
    du, dv = deltas(box)
    check(f"Shift+MMB Move, drag mostly up: the UV moves along V ({max(dv):.4f})", max(dv) > 0.02)
    check(f"... and not along U ({max(abs(x) for x in du):.6f})", max(abs(x) for x in du) < 1e-6)


def move_u_grid(box):
    move_u(box)
    st = in_uv(lambda: mod(".operators.uv_manip_drag").grid_step(bpy.context.space_data, bpy.context.region))
    u = max(b[0] for a, b in zip(box["start"], box["end"]) if b[0] != a[0])
    k = u / st[0]
    check(f"Shift+MMB Move with X pressed during it: on the UV grid along U ({u:.4f})", abs(k - round(k)) < 1e-4)


def scale_u(box):
    s, e = box["start"], box["end"]
    moved = [i for i in range(len(s)) if abs(s[i][0] - e[i][0]) > 1e-7]
    w0 = max(s[i][0] for i in moved) - min(s[i][0] for i in moved) if moved else 0
    w1 = max(e[i][0] for i in moved) - min(e[i][0] for i in moved) if moved else 0
    check(f"Shift+MMB Scale, drag mostly sideways: the UVs scale along U ({w0:.4f} -> {w1:.4f})", w1 > w0 + 1e-3)
    check("... and not along V", all(abs(a[1] - b[1]) < 1e-6 for a, b in zip(s, e)))


case("move_u", "builtin.move", False, (150, 30), after=move_u)
case("move_v", "builtin.move", False, (25, 140), after=move_v)
case("move_u_x", "builtin.move", False, (150, 30), keys={4: [('X', 'PRESS')]}, after=move_u_grid)
case("scale_u", "builtin.scale", True, (120, 20), after=scale_u)

run()
