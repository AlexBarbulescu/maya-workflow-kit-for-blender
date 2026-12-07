# SPDX-License-Identifier: GPL-3.0-or-later
"""Maya UV Editor > Modify > Optimize (``allset.uv_optimize``) on bmesh; the solver is uv_optimize_math.

Like Maya: the selected UVs (the UVs of the selected faces, or the selected UVs / vertices) relax against the 3D
surface; every other UV of their shells and every pinned UV stays where it is. Nothing selected = nothing to do.
A shell whose UVs are all selected keeps its UV area, one UV where it was (the first of the order Maya visits the
shell in) and its direction (uv_optimize_math.visit_order); quads split along their shorter 3D diagonal; with one
pinned UV alone the pin doesn't hold it and the mean of its UVs stays instead. Options (the
Optimize UVs Options window, operators/option_windows_uv.py): Iterations 1, Surfangle 1, Power 100 (below 100
nothing moves), Prevent triangle flips on. The menu item, the UV Toolkit button and the marking menu items run with
the saved values.

Method Legacy (relax): every shell touched by the selection relaxes as a whole (uv_optimize_math.relax) with the
Legacy options: Pin UV border (on), Pin UVs (off; selected or unselected), Edge weights (Uniform / World space) and
Maximum iterations (5). Blender's UV pins don't hold UVs there, like Maya.

Also Unfold's Method Legacy (``unfold_legacy_mesh``, run by allset.uv_unfold): a least-squares conformal unfold of
the selected UVs, with Pin UV border off, Pin unselected UVs, Unfold constraint None and Rescale off (Scale factor
0.02).
"""

import json

import bmesh
import bpy
import numpy as np
from bpy.props import StringProperty

from .. import undo_steps
from . import uv_optimize_math
from .uv_islands import _edit_meshes, islands, sync
from .uv_shells import selected_loops, uv_points


def _shell_problem(ob, bm, uv, faces, picked, tris):
    """(points, UVs, triangles, held, groups) of one shell: ``groups`` = the loops of each UV, ``tris`` = face ->
    its loop triangles."""
    groups = uv_points(bm, uv, [l for f in faces for l in f.loops])
    index = {l: i for i, ls in enumerate(groups) for l in ls}
    mw = ob.matrix_world
    P = np.array([tuple(mw @ ls[0].vert.co) for ls in groups], float)
    U = np.array([tuple(ls[0][uv].uv) for ls in groups], float)
    held = np.array([not any(l in picked for l in ls) or any(l[uv].pin_uv for l in ls) for ls in groups])
    T = []
    for f in sorted(faces, key=lambda f: f.index):      # triangles numbered in face order (Maya's visit order)
        if len(f.loops) == 4:
            T += uv_optimize_math.quad_split(P, [index[l] for l in f.loops])
        else:
            T += [[index[l] for l in tri] for tri in tris.get(f, ())]
    return P, U, np.array(T, int).reshape(-1, 3), held, groups


LEGACY = "Legacy (relax)"


def _relax_shell(ob, uv, faces, picked, values):
    """Legacy (relax) on one shell: (UV groups, new UVs)."""
    groups = uv_points(None, uv, [l for f in faces for l in f.loops])
    index = {l: i for i, ls in enumerate(groups) for l in ls}
    mw = ob.matrix_world
    P = np.array([tuple(mw @ ls[0].vert.co) for ls in groups], float)
    U = np.array([tuple(ls[0][uv].uv) for ls in groups], float)
    polys = [[index[l] for l in f.loops] for f in faces]
    count = {}
    for poly in polys:
        for k, a in enumerate(poly):
            b = poly[(k + 1) % len(poly)]
            key = (a, b) if a < b else (b, a)
            count[key] = count.get(key, 0) + 1
    held = np.zeros(len(groups), bool)
    if values["pin_border"]:
        for (a, b), n in count.items():
            if n == 1:
                held[a] = held[b] = True
    if values["pin_uvs"]:
        chosen = np.array([any(l in picked for l in ls) for ls in groups])
        held |= chosen if values["pin_which"] == PIN_WHICH[0] else ~chosen
    W = uv_optimize_math.relax_weights(P, polys, values["edge_weights"] == EDGE_WEIGHTS[1])
    return groups, uv_optimize_math.relax(U, W, held, int(values["max_iterations"]))


PIN_WHICH = ("Pin selected UVs", "Pin unselected UVs")
EDGE_WEIGHTS = ("Uniform", "World space")


def optimize_mesh(context, ob, values):
    """Optimize the selected UVs of ``ob`` with the option ``values``. Returns the number of shells changed."""
    legacy = values.get("method") == LEGACY
    if not legacy and (int(values["power"]) // 100 <= 0 or int(values["iterations"]) <= 0):
        return 0      # Power below 100 or no iterations: Maya leaves the UVs as they are
    bm = bmesh.from_edit_mesh(ob.data)
    uv = bm.loops.layers.uv.active
    if uv is None:
        return 0
    synced = sync(context)
    bm.faces.index_update()
    picked = selected_loops(bm, uv, synced)
    if not picked:
        return 0
    i = 0
    for f in bm.faces:            # uv_points orders the UVs by loop index
        for l in f.loops:
            l.index = i
            i += 1
    tris = {}
    for tri in bm.calc_loop_triangles():
        tris.setdefault(tri[0].face, []).append(tri)
    done = 0
    for isl in islands(bm, uv, [f for f in bm.faces if not f.hide]):
        if not any(l in picked for f in isl for l in f.loops):
            continue
        if legacy:      # the whole shell relaxes; the pins come from the Legacy options
            groups, new = _relax_shell(ob, uv, isl, picked, values)
        else:
            P, U, T, held, groups = _shell_problem(ob, bm, uv, isl, picked, tris)
            # a fully selected shell with one pinned UV: the pin alone doesn't hold it, the shell relaxes as a free
            # one and keeps the mean of its UVs in place, like Maya (two pins or more hold)
            centre = int(held.sum()) == 1 and all(l in picked for f in isl for l in f.loops)
            if centre:
                held[:] = False
            order = None if held.any() or centre else uv_optimize_math.visit_order(T, len(U))
            new = uv_optimize_math.optimize(P, U, T, held, iterations=int(values["iterations"]),
                                            surfangle=float(values["surfangle"]),
                                            prevent_flips=bool(values["prevent_flips"]), keep_centre=centre,
                                            order=order)
        moved = False
        for ls, p in zip(groups, new):
            if abs(ls[0][uv].uv.x - p[0]) > 1e-9 or abs(ls[0][uv].uv.y - p[1]) > 1e-9:
                moved = True
            for l in ls:
                l[uv].uv = (float(p[0]), float(p[1]))
        done += moved
    bmesh.update_edit_mesh(ob.data)
    return done


# --- Unfold, Method Legacy ------------------------------------------------------------------------------------------

UNFOLD_LEGACY = "Legacy"
UNFOLD_CONSTRAINTS = ("None", "Vertical", "Horizontal")      # Vertical: only V moves, Horizontal: only U moves


def unfold_legacy_mesh(context, ob, values, fallback):
    """Unfold with Method Legacy on ``ob`` (uv_optimize_math.conformal): the shells with a selected UV (every shell
    when ``fallback``, nothing selected anywhere) unfold so each triangle keeps its 3D angles. Held UVs: the
    unselected ones (Pin UVs off too), or the selected ones with Pin selected UVs; the shell borders with Pin UV
    border. A shell nothing else holds keeps its first UV and the neighbour across that UV's longest 3D edge; Unfold
    constraint Vertical / Horizontal moves only V / U. Rescale then sizes each shell to Scale factor x its 3D size.
    Blender's UV pins don't hold UVs here, like Maya. Returns the number of shells changed."""
    from . import units
    bm = bmesh.from_edit_mesh(ob.data)
    uv = bm.loops.layers.uv.active
    if uv is None:
        return 0
    shown = [f for f in bm.faces if not f.hide]
    picked = {l for f in shown for l in f.loops} if fallback else selected_loops(bm, uv, sync(context))
    if not picked:
        return 0
    i = 0
    for f in bm.faces:            # uv_points orders the UVs by loop index
        for l in f.loops:
            l.index = i
            i += 1
    tris = {}
    for tri in bm.calc_loop_triangles():
        tris.setdefault(tri[0].face, []).append(tri)
    k = units.maya_unit(context.scene)
    mw = ob.matrix_world
    axis = {UNFOLD_CONSTRAINTS[1]: 1, UNFOLD_CONSTRAINTS[2]: 0}.get(values.get("constraint"))
    pin_chosen = values.get("pin_uvs", True) and values.get("pin_which") == PIN_WHICH[0]
    done = 0
    for isl in islands(bm, uv, shown):
        if not any(l in picked for f in isl for l in f.loops):
            continue
        groups = uv_points(None, uv, [l for f in isl for l in f.loops])
        index = {l: n for n, ls in enumerate(groups) for l in ls}
        P = np.array([tuple(mw @ ls[0].vert.co) for ls in groups], float) / k
        U = np.array([tuple(ls[0][uv].uv) for ls in groups], float)
        faces = sorted(isl, key=lambda f: f.index)
        polys = [[index[l] for l in f.loops] for f in faces]
        T = []
        for f, poly in zip(faces, polys):
            if len(poly) == 4:
                T += uv_optimize_math.quad_split(P, poly)
            else:
                T += [[index[l] for l in tri] for tri in tris.get(f, ())]
        chosen = np.array([any(l in picked for l in ls) for ls in groups])
        held = chosen.copy() if pin_chosen else ~chosen
        if values.get("pin_border"):
            count = {}
            for poly in polys:
                for j, a in enumerate(poly):
                    b = poly[(j + 1) % len(poly)]
                    key = (a, b) if a < b else (b, a)
                    count[key] = count.get(key, 0) + 1
            for (a, b), n in count.items():
                if n == 1:
                    held[a] = held[b] = True
        if axis is None and held.sum() < 2:
            start = int(np.flatnonzero(held)[0]) if held.any() else 0
            held[uv_optimize_math.legacy_anchor_pins(P, U, polys, start)] = True
        new = uv_optimize_math.conformal(P, U, T, held, axis)
        if values.get("rescale"):
            new = uv_optimize_math.rescale_to_3d(P, new, polys, chosen, float(values.get("scale", 0.02)))
        moved = False
        for ls, p in zip(groups, new):
            if abs(ls[0][uv].uv.x - p[0]) > 1e-9 or abs(ls[0][uv].uv.y - p[1]) > 1e-9:
                moved = True
            for l in ls:
                l[uv].uv = (float(p[0]), float(p[1]))
        done += moved
    bmesh.update_edit_mesh(ob.data)
    return done


def option_values():
    from . import option_windows
    return option_windows.current("uv_optimize")


@undo_steps.no_redo_panel      # no Adjust Last Operation (Maya has none)
class ALLSET_OT_uv_optimize(bpy.types.Operator):
    """Even out the UV distortion of the selected UVs against the 3D surface, with the Optimize options (Maya
    Optimize): pinned and unselected UVs stay, a fully selected shell keeps its size"""
    bl_idname = "allset.uv_optimize"
    bl_label = "Optimize"
    bl_options = {'REGISTER', 'UNDO'}

    # the option values as JSON (Optimize UVs Options window); empty = the saved ones
    options: StringProperty(default="", options={'SKIP_SAVE', 'HIDDEN'})

    @classmethod
    def poll(cls, context):
        return context.mode == 'EDIT_MESH'

    def execute(self, context):
        v = {**option_values(), **(json.loads(self.options) if self.options else {})}
        obs = _edit_meshes(context)
        if not any(_has_pick(context, ob) for ob in obs):
            self.report({'WARNING'}, "Select UVs or faces to optimize")
            return {'CANCELLED'}
        for ob in obs:
            optimize_mesh(context, ob, v)
        return {'FINISHED'}


def _has_pick(context, ob):
    bm = bmesh.from_edit_mesh(ob.data)
    uv = bm.loops.layers.uv.active
    if uv is None:
        return False
    synced = sync(context)
    return bool(selected_loops(bm, uv, synced))


classes = (ALLSET_OT_uv_optimize,)
