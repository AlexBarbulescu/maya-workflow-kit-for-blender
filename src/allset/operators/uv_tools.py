# SPDX-License-Identifier: GPL-3.0-or-later
"""Maya UV workflow on Blender's UV Editor.

- Opening the UV Editor (Maya UV > UV Editor) enters edit mode with UV Sync Selection on, so the object's UVs show at
  once. Maya's UV / UV Shell components are UVs picked apart from the mesh
  vertices: Blender needs sync off for that (and then draws only the selected faces' UVs, so every face is selected).
- UV Shell = Blender UV island. Blender's island operators group UVs by shared coordinates and ignore seams
  (pack_islands / average_islands_scale), only unwrap reads seams. So Cut = seam + the smaller side moved
  2e-4 off the cut (a real split that still looks in place), Sew = seam cleared + the UVs on the edge joined half-way.
- Unfold = Blender Unwrap (Conformal) relaxed against the 3D surface on the chosen shells with their borders kept as
  seams, each shell put back where it was; Layout = operators/uv_layout.py (Pack Islands with the Layout options: by default the shells scaled to one
  texel density, packed together into 0-1 without turning, no padding);
  Texel Density = px per centimetre, whatever the scene's length unit (like Maya).

Code: uv_islands (shells, UV selection), uv_components (UV component mode, UV Editor), uv_projection (Automatic,
Contour Stretch, Cylindrical, Spherical); this module keeps the UV settings, Cut / Sew, Unfold / Layout, Texel Density and their operators,
the classes tuple and re-exports.
"""

import json
import math

import bmesh
import bpy
from bpy.props import BoolProperty, FloatProperty, IntProperty, PointerProperty, StringProperty
from mathutils import Vector

from .. import results
from .. import undo_steps
from . import units
from .uv_islands import (EPS, NUDGE, _edit_meshes, _island_loops, _picked_faces, _same, _uv_area,  # noqa: F401
                         _uv_at, _with_faces, islands, picked_anywhere, selected_edges, selected_faces, sync,
                         target_islands, uv_bounds, uv_centre)
from . import uv_components
from .uv_components import (COMPONENTS, UV_SELECT_MODES, _MESH_SELECTION, _UV_MODE,  # noqa: F401
                            ALLSET_OT_uv_component, _in_uv_editor, find_uv_editor, forget_mesh_selection,
                            forget_uv_mode, in_uv_mode, leave_uv_mode, mesh_selection_wanted, prepare,
                            remember_mesh_selection, set_component, match_sticky,
                            sync_off, sync_on)
from .uv_projection import (AUTOPROJ, PLANE_ITEMS, ALLSET_OT_uv_automatic,  # noqa: F401
                            ALLSET_OT_uv_automatic_edit, ALLSET_OT_uv_contour, ALLSET_OT_uv_cylindrical,
                            ALLSET_OT_uv_spherical, PROJ_EDIT_OPERATORS, auto_project, fit_unit,
                            note_object_state, object_state_ok)

MAYA_MAP_SIZE = 512
UNFOLD_STEPS = 10        # Blender Minimum Stretch iterations per Unfold iteration (a shell kept from crossing itself)
NOTICE_UNFOLD = "Unfold uses the kit's own flattening, not Unfold3D: shapes can differ from Maya."


class ALLSET_PG_uv(bpy.types.PropertyGroup):
    map_size: IntProperty(name="Map Size", default=MAYA_MAP_SIZE, min=1, soft_max=8192,
                          description="Texture size in pixels for Texel Density")
    texel_density: FloatProperty(name="Texel Density", default=32.0, min=0.0, precision=4,
                                 description="Pixels per centimetre, whatever the scene's length unit")


def settings(context):
    return context.scene.allset_uv


def register_props():
    bpy.utils.register_class(ALLSET_PG_uv)
    bpy.types.Scene.allset_uv = PointerProperty(type=ALLSET_PG_uv)
    uv_components.register_sticky_watch()


def unregister_props():
    uv_components.unregister_sticky_watch()
    del bpy.types.Scene.allset_uv
    bpy.utils.unregister_class(ALLSET_PG_uv)


# --- Cut / Sew ---------------------------------------------------------------------------------------

def cut(bm, uv, edges):
    """Maya Cut UVs: seams on ``edges``; where that splits a shell, the smaller side moves NUDGE off the cut.
    Returns the number of edges that now separate two shells."""
    shown = [f for f in bm.faces if not f.hide]
    # faces already in different shells before the cut are left where they are (nothing to split there)
    was = {f: i for i, isl in enumerate(islands(bm, uv, shown)) for f in isl}
    for e in edges:
        e.seam = True
    groups = islands(bm, uv, shown, seams=True)
    owner = {f: i for i, isl in enumerate(groups) for f in isl}
    moved = set()
    split = 0
    centres = {}      # island -> UV centre, taken before its first nudge (each nudge is NUDGE)
    for e in edges:
        fs = [f for f in e.link_faces if f in owner]
        if len(fs) != 2 or owner[fs[0]] == owner[fs[1]] or was[fs[0]] != was[fs[1]]:
            continue
        split += 1
        small = min(fs, key=lambda f: len(groups[owner[f]]))
        side = owner[small]
        if side not in centres:
            centres[side] = uv_centre(groups[side], uv)
        centre = centres[side]
        for v in e.verts:
            key = (side, v.index)
            if key in moved:
                continue
            moved.add(key)
            c = _uv_at(small, v, uv).copy()
            d = centre - c
            d = d.normalized() * NUDGE if d.length > 1e-9 else Vector((NUDGE, 0.0))
            # the island's loops at v are v's own loops in that island: no scan of the whole island per vertex
            # (that made Cut UV Edges O(edges x island), 36 s on 48 k faces)
            for loop in v.link_loops:
                if owner.get(loop.face) == side and _same(loop[uv].uv, c):
                    loop[uv].uv = c + d
    return split


def weld_edge(e, a, b, uv):
    """Join the two UVs at each end of ``e`` (one from face ``a``, one from face ``b``) half-way; every UV of the
    vertex sitting on either of them follows (they are the same UV). Returns whether a UV moved."""
    moved = False
    for vert in e.verts:
        pa, pb = _uv_at(a, vert, uv).copy(), _uv_at(b, vert, uv).copy()
        if _same(pa, pb):
            continue
        moved = True
        mid = (pa + pb) / 2
        for loop in vert.link_loops:
            if not loop.face.hide and (_same(loop[uv].uv, pa) or _same(loop[uv].uv, pb)):
                loop[uv].uv = mid.copy()
    return moved


def sew(bm, uv, edges, move=False):
    """Maya Sew UVs: clear the seams and join the UVs on each edge, every pair meeting half-way; the shells stay
    where they are. ``move`` (the 3D Cut and Sew tool) first moves (rotates, scales) the smaller shell on the other
    side of an edge onto it. Returns the number of edges sewn."""
    for e in edges:
        e.seam = False
    sewn = 0
    groups = where = None
    for e in edges:
        fs = [f for f in e.link_faces if not f.hide]
        if len(fs) != 2:
            continue
        a, b = fs
        if not move:
            weld_edge(e, a, b, uv)
            sewn += 1
            continue
        if groups is None:     # islands change only when a shell moves onto another (once per edge was
            groups = islands(bm, uv, [f for f in bm.faces if not f.hide])      # O(edges x mesh))
            where = {f: i for i, isl in enumerate(groups) for f in isl}
        v, w = e.verts
        if where[a] == where[b]:
            weld_edge(e, a, b, uv)      # a slit inside one shell: weld the two sides half-way
            sewn += 1
            continue
        big, small = (a, b) if len(groups[where[a]]) >= len(groups[where[b]]) else (b, a)
        p_v, p_w = _uv_at(small, v, uv).copy(), _uv_at(small, w, uv).copy()
        q_v, q_w = _uv_at(big, v, uv).copy(), _uv_at(big, w, uv).copy()
        zp, zq = complex(*(p_w - p_v)), complex(*(q_w - q_v))
        k = zq / zp if abs(zp) > 1e-12 else 1.0
        for loop in _island_loops(groups[where[small]]):
            z = complex(*(loop[uv].uv - p_v)) * k
            loop[uv].uv = q_v + Vector((z.real, z.imag))
        moved_shell = set(groups[where[small]])
        for vert, q in ((v, q_v), (w, q_w)):
            for loop in vert.link_loops:
                if loop.face in moved_shell and (loop[uv].uv - q).length < 1e-4:
                    loop[uv].uv = q.copy()
        groups = None          # the two shells are one now
        sewn += 1
    return sewn


# --- Unfold / Layout (Blender operators with the selection set up) -----------------------------------

def mark_shell_borders(bm, uv, faces, every=None, cuts=None):
    """Seams on the borders of the shells of ``faces`` and on the cuts inside a shell (an edge whose two faces have
    different UVs there): an unwrap keeps all of them apart. ``every`` / ``cuts``: the islands of the visible faces
    and their cut edges (``islands``), when the caller has them already."""
    if every is None:
        cuts = set()
        every = islands(bm, uv, [f for f in bm.faces if not f.hide], cuts=cuts)
    where = {f: i for i, isl in enumerate(every) for f in isl}
    fs = set(faces)
    for e in {e for f in faces for e in f.edges}:
        linked = [l for l in e.link_loops if not l.face.hide]
        if len(linked) != 2:
            continue
        la, lb = linked
        a, b = la.face, lb.face
        if where[a] != where[b] or (a in fs) != (b in fs) or e in cuts:
            e.seam = True


def unfold(context, ob, fallback=True, iterations=1, no_flip=True, no_cross=True):
    """Maya Unfold on the target shells of ``ob``: one flattening (Blender Unwrap, Conformal) relaxed against the 3D
    surface (uv_optimize_math.optimize), each shell back in its place; in a shell selected only in part just the
    selected UVs move.
    ``iterations`` = the Unfold option (0 = the flattening alone, each more = one more relaxing pass),
    ``no_flip`` = Prevent triangle flips, ``no_cross`` = Prevent self border intersections."""
    from .uv_modify import all_points, selected_ids
    from .uv_shells import _index_loops
    bm = bmesh.from_edit_mesh(ob.data)
    uv = bm.loops.layers.uv.verify()
    bm.faces.index_update()
    synced = sync(context)
    cuts = set()
    every = islands(bm, uv, [f for f in bm.faces if not f.hide], cuts=cuts)
    shells = target_islands(bm, uv, synced, fallback=fallback, every=every)
    if not shells:
        return 0
    faces = [f for isl in shells for f in isl]
    # Like Maya, only the selected UVs move: in a shell that is selected only in part, the other UVs are pinned
    # for the unwrap (and keep where they are), the selected ones unfold against them.
    pinned = []         # (face index, corner, pin before)
    whole = shells
    if not fallback:
        _index_loops(bm)
        pts, where = all_points(bm, uv)
        chosen = set(selected_ids(bm, uv, synced, pts))
        whole = []
        for isl in shells:
            held = [l for f in isl for l in f.loops if where[l] not in chosen]
            if not held:
                whole.append(isl)
                continue
            pinned += [(f.index, i, l[uv].pin_uv) for f in isl for i, l in enumerate(f.loops)]
            for l in held:
                l[uv].pin_uv = True
    mark_shell_borders(bm, uv, faces, every, cuts)
    # Maya Unfold keeps each shell's UV area and the mean of its UVs, and a shell whose UVs were laid out facing
    # the right way keeps its direction; a mirrored or collapsed shell takes the direction the unfold gives it.
    # (A shell selected in part is held in place by its pinned UVs instead.)
    before, old_uvs, upright = [], [], []
    for isl in whole:
        mean, area, signed, uvs = _shell_uvs(isl, uv)
        before.append(([f.index for f in isl], mean, area))
        old_uvs.append(uvs)
        upright.append(area > 1e-12 and signed > 0.9 * area)    # facing the right way nearly everywhere
    bmesh.update_edit_mesh(ob.data)
    shell_faces = [[f.index for f in isl] for isl in shells]

    def flatten():
        # one flattening of the whole shell first (a flat or developable surface comes out in its true shape), then
        # each iteration relaxes the remaining stretch against the 3D surface
        bpy.ops.uv.unwrap(margin=0.0, method='CONFORMAL')
        if iterations <= 0:
            return
        bm = bmesh.from_edit_mesh(ob.data)
        uv = bm.loops.layers.uv.verify()
        crossed = set(_relax_unfolded(ob, bm, uv, shell_faces, iterations, no_flip, no_cross))
        if crossed:
            # Prevent self border intersections / triangle flips: such a shell unfolds from a layout that keeps
            # its border apart and every triangle facing the right way instead (only its faces selected)
            for f in bm.faces:
                f.select_set(False)
            for f in bm.faces:
                if f.index in crossed:
                    f.select_set(True)
        bmesh.update_edit_mesh(ob.data)
        if crossed:
            bpy.ops.uv.unwrap(margin=0.0, method='MINIMUM_STRETCH',
                              iterations=min(UNFOLD_STEPS * iterations, 10000), no_flip=no_flip)
    try:
        _with_faces(context, ob, faces, flatten)
    finally:
        bm = bmesh.from_edit_mesh(ob.data)
        uv = bm.loops.layers.uv.verify()
        bm.faces.ensure_lookup_table()
        for fi, i, on in pinned:
            bm.faces[fi].loops[i][uv].pin_uv = on
    # one factor for all unfolded shells: Maya's rule keeps the *total* area (one-shell cases), and a common
    # factor keeps the even texel density Blender's unwrap gives the shells (Unfold then Layout)
    area = sum(a for _i, _m, a in before)
    after = [_shell_uvs([bm.faces[i] for i in idx], uv) for idx, _m, _a in before]
    now = sum(a for _m, a, _s, _u in after)
    k = math.sqrt(area / now) if now > 1e-12 and area > 1e-12 else 1.0
    for (idx, mean, _area), old, keep_turn, (c, _a, _s, now_uvs) in zip(before, old_uvs, upright, after):
        isl = [bm.faces[i] for i in idx]
        cx, cy = c
        loops = _island_loops(isl)
        m = (_best_turn(old, now_uvs) if keep_turn else complex(1.0, 0.0)) * k
        for loop, (x, y) in zip(loops, now_uvs):
            z = complex(x - cx, y - cy) * m
            loop[uv].uv = (mean.x + z.real, mean.y + z.imag)
    bmesh.update_edit_mesh(ob.data)
    return len(shells)


def _relax_unfolded(ob, bm, uv, shell_faces, iterations, no_flip, no_cross):
    """Relax each flattened shell (face indices) ``iterations`` times against its 3D surface; pinned UVs stay.
    Returns the face indices of the shells left with a triangle turned over (``no_flip``) or a border crossing
    itself (``no_cross``)."""
    import numpy as np
    from . import uv_optimize_math
    from .uv_shells import _index_loops, uv_points
    bm.faces.ensure_lookup_table()
    bm.verts.index_update()
    _index_loops(bm)
    tris = None
    mw = ob.matrix_world

    def flipped(U, T):
        # Prevent triangle flips: a triangle turned over
        if not no_flip or not len(T):
            return False
        sa = uv_optimize_math._uv_signed_areas(U, T)
        return bool((sa * (1.0 if sa.sum() >= 0 else -1.0) < -1e-12).any())

    def spoiled(U, T, border):
        # ... or (Prevent self border intersections) the border crosses itself. Such a shell is done again by a
        # solver that keeps both from happening.
        return flipped(U, T) or (no_cross and _border_crosses(U, border))

    crossed = []
    for idx in shell_faces:
        faces = [bm.faces[i] for i in idx]
        if no_cross and _border_crosses(*_flat_border(faces, uv)):
            crossed += idx          # the flattening alone already crosses itself: relaxing it won't help
            continue
        # the shell's UVs (like uv_optimize._shell_problem, every UV free but the pinned ones)
        groups = uv_points(bm, uv, [l for f in faces for l in f.loops])
        index = {l: i for i, ls in enumerate(groups) for l in ls}
        U = np.array([tuple(ls[0][uv].uv) for ls in groups], float)
        border = _border_edges([[index[l] for l in f.loops] for f in faces]) if no_cross else None
        P = np.array([tuple(mw @ ls[0].vert.co) for ls in groups], float)
        T = []
        for f in sorted(faces, key=lambda f: f.index):      # face order, like uv_optimize._shell_problem
            if len(f.loops) == 4:
                T += uv_optimize_math.quad_split(P, [index[l] for l in f.loops])
            else:
                if tris is None:
                    tris = {}
                    for tri in bm.calc_loop_triangles():
                        tris.setdefault(tri[0].face, []).append(tri)
                T += [[index[l] for l in tri] for tri in tris.get(f, ())]
        T = np.array(T, int).reshape(-1, 3)
        if flipped(U, T):
            crossed += idx
            continue
        held = np.array([any(l[uv].pin_uv for l in ls) for ls in groups])
        new = np.asarray(uv_optimize_math.optimize(P, U, T, held, iterations=iterations, prevent_flips=no_flip,
                                                   keep_centre=True), float)
        # relaxing pressed two border parts (the sides of a cut) over each other: the step is shortened until they
        # only meet (at the shortest, the flattening stays as it is)
        t = 1.0
        while spoiled(new, T, border):
            t *= 0.5
            new = U + (new - U) * 0.5 if t >= 1.0 / 64 else U
        for ls, p in zip(groups, new):
            for l in ls:
                l[uv].uv = (float(p[0]), float(p[1]))
    return crossed


def _flat_border(faces, uv):
    """(UV points, border edges) of a shell just unwrapped (for ``_border_crosses``): an unwrap opens the shell
    along its seams and open edges only, and a vertex's border corners within EPS are one UV (``uv_points``)."""
    import numpy as np
    fs = set(faces)
    keys = {}           # vertex -> [(u, v, point id)]
    pts = []
    pairs = []

    def point(loop):
        x, y = loop[uv].uv
        ks = keys.setdefault(loop.vert, [])
        for kx, ky, i in ks:
            if math.hypot(x - kx, y - ky) <= EPS:
                return i
        ks.append((x, y, len(pts)))
        pts.append((x, y))
        return len(pts) - 1

    for e in {e for f in faces for e in f.edges}:
        ls = [l for l in e.link_loops if l.face in fs]
        if len(ls) == 2 and not e.seam:
            continue
        for l in ls:
            pairs.append((point(l), point(l.link_loop_next)))
    return np.array(pts, float).reshape(-1, 2), np.array(pairs, int).reshape(-1, 2)


def _border_edges(polys):
    """(k, 2) array: the border edges (point index pairs used by one polygon only) of ``polys``."""
    import numpy as np
    count = {}
    for poly in polys:
        for k, a in enumerate(poly):
            b = poly[(k + 1) % len(poly)]
            key = (a, b) if a < b else (b, a)
            count[key] = count.get(key, 0) + 1
    return np.array([k for k, n in count.items() if n == 1], int).reshape(-1, 2)


def _border_crosses(U, E, chunk=256):
    """True when two of the border edges ``E`` (``_border_edges``) cross each other at the UV points ``U``."""
    import numpy as np
    if len(E) < 4:
        return False
    A, B = U[E[:, 0]], U[E[:, 1]]
    lo, hi = np.minimum(A, B), np.maximum(A, B)

    def side(p, q, r):
        return (q[..., 0] - p[..., 0]) * (r[..., 1] - p[..., 1]) - (q[..., 1] - p[..., 1]) * (r[..., 0] - p[..., 0])
    for s in range(0, len(E), chunk):
        e = E[s:s + chunk]
        a, b = A[s:s + chunk, None], B[s:s + chunk, None]
        near = ((lo[s:s + chunk, None] <= hi[None]) & (hi[s:s + chunk, None] >= lo[None])).all(-1)
        shared = ((e[:, None, :, None] == E[None, :, None, :]).any(-1)).any(-1)
        c, d = A[None], B[None]
        hit = near & ~shared & (side(c, d, a) * side(c, d, b) < 0) & (side(a, b, c) * side(a, b, d) < 0)
        if hit.any():
            return True
    return False


def _shell_uvs(faces, uv):
    """One pass over a shell's UVs: (``_point_mean``, UV area, signed UV area (counter-clockwise > 0), the UV of
    every corner in face order)."""
    by_vert = {}
    tx = ty = 0.0
    n = 0
    area = signed = 0.0
    uvs = []
    for f in faces:
        a = 0.0
        first = len(uvs)
        for loop in f.loops:
            x, y = p = tuple(loop[uv].uv)
            uvs.append(p)
            seen = by_vert.get(loop.vert)
            if seen is None:
                by_vert[loop.vert] = [p]
            elif p in seen or any(abs(x - qx) <= EPS and abs(y - qy) <= EPS for qx, qy in seen):
                continue        # (the exact match first: most corners of a vertex share one UV)
            else:
                seen.append(p)
            tx += x
            ty += y
            n += 1
        px, py = uvs[-1]
        for x, y in uvs[first:]:
            a += px * y - x * py
            px, py = x, y
        signed += a
        area += abs(a)
    return Vector((tx / max(n, 1), ty / max(n, 1))), area / 2, signed / 2, uvs


def _best_turn(old, new):
    """Unit complex number that turns the ``new`` UV points (about their centre) closest onto the ``old`` ones."""
    import numpy as np
    if not len(old):
        return complex(1.0, 0.0)
    o = np.array(old, float)
    w = np.array(new, float)
    o = (o[:, 0] - o[:, 0].mean()) + 1j * (o[:, 1] - o[:, 1].mean())
    w = (w[:, 0] - w[:, 0].mean()) + 1j * (w[:, 1] - w[:, 1].mean())
    h = complex(np.sum(o * np.conj(w)))
    return h / abs(h) if abs(h) > 1e-18 else complex(1.0, 0.0)


def _point_mean(island, uv):
    """Mean of the shell's UV positions, each UV (vertex + coordinate) once. A vertex's UVs are compared only
    with that vertex's own UVs: comparing with every UV of the shell froze Blender for minutes on dense shells."""
    return _shell_uvs(island, uv)[0]


def layout_picks(context, fallback=True):
    """{object: indices of the faces of its target shells} for Layout (every shell of a mesh when ``fallback``)."""
    out = {}
    for ob in _edit_meshes(context):
        bm = bmesh.from_edit_mesh(ob.data)
        uv = bm.loops.layers.uv.verify()
        bm.faces.index_update()
        faces = [f.index for isl in target_islands(bm, uv, sync(context), fallback=fallback) for f in isl]
        if faces:
            out[ob] = faces
    return out


def layout(context, values=None, fallback=True):
    """Maya Layout on the target shells of every mesh in edit mode with the Layout option values (the saved ones
    when ``values`` is None; operators/uv_layout.py). Returns the number of meshes laid out."""
    from . import uv_layout
    values = values or option_values("uv_layout")
    return uv_layout.layout(context, layout_picks(context, fallback), values)


def unfold_with(context, ob, fallback, v):
    """Unfold ``ob`` with the Unfold option values ``v``: Method Unfold3D (``unfold``) or Legacy
    (uv_optimize.unfold_legacy_mesh). Returns the number of shells unfolded."""
    from . import uv_optimize
    if v.get("method") == uv_optimize.UNFOLD_LEGACY:
        return uv_optimize.unfold_legacy_mesh(context, ob, v, fallback)
    return unfold(context, ob, fallback, v["iterations"], v["prevent_flips"], v.get("prevent_border", True))


def option_values(key):
    """The Layout / Unfold option values a plain menu click, its hotkey and the UV Toolkit button use: the saved
    ones, defaults for the rest."""
    from . import option_windows
    return option_windows.current(key)


# --- Texel Density -----------------------------------------------------------------------------------

def _world_area(face, mw):
    pts = [mw @ v.co for v in face.verts]
    area = Vector()
    for i in range(1, len(pts) - 1):
        area += (pts[i] - pts[0]).cross(pts[i + 1] - pts[0])
    return area.length / 2


def density(faces, uv, mw, map_size, unit):
    """Pixels per centimetre of ``faces``: sqrt(UV area * map^2 / world area in cm^2); ``unit`` = BU per cm."""
    uva = sum(_uv_area(f, uv) for f in faces)
    wa = sum(_world_area(f, mw) for f in faces) / (unit * unit)
    return math.sqrt(uva * map_size * map_size / wa) if wa > 1e-12 and uva > 0 else 0.0


def scale_island(island, uv, factor):
    """Scale a shell by ``factor`` about the centre of its UV bounding box (like Maya's Set Texel Density)."""
    lo, hi = uv_bounds(island, uv)
    c = (lo + hi) / 2
    for loop in _island_loops(island):
        loop[uv].uv = c + (loop[uv].uv - c) * factor


# --- operators ---------------------------------------------------------------------------------------

def _uv_poll(context):
    return context.mode == 'EDIT_MESH'


@undo_steps.no_redo_panel      # no Adjust Last Operation (Maya has none)
class ALLSET_OT_uv_cut(bpy.types.Operator):
    """Cut the UVs along the selected edges (Maya Cut UV Edges): a seam, and the shells separate in place"""
    bl_idname = "allset.uv_cut"
    bl_label = "Cut UV Edges"
    bl_options = {'REGISTER', 'UNDO'}

    # 3D Cut and Sew tool x: the edges selected in the 3D View, whatever the UV sync setting
    mesh_select: BoolProperty(name="3D View Edges", default=False, options={'SKIP_SAVE'})

    poll = classmethod(lambda cls, context: _uv_poll(context))

    def execute(self, context):
        done = 0
        mesh = self.mesh_select or mesh_selection_wanted(context)
        for ob in _edit_meshes(context):
            bm = bmesh.from_edit_mesh(ob.data)
            uv = bm.loops.layers.uv.verify()
            edges = selected_edges(bm, uv, mesh)
            if edges:
                cut(bm, uv, edges)
                bmesh.update_edit_mesh(ob.data)
                done += len(edges)
        if not done:
            self.report({'WARNING'}, "Select edges to cut")
            return {'CANCELLED'}
        return {'FINISHED'}


@undo_steps.no_redo_panel      # no Adjust Last Operation (Maya has none)
class ALLSET_OT_uv_sew(bpy.types.Operator):
    """Sew the UVs along the selected edges (Maya Sew UV Edges): the UVs on each edge meet half-way"""
    bl_idname = "allset.uv_sew"
    bl_label = "Sew UV Edges"
    bl_options = {'REGISTER', 'UNDO'}

    mesh_select: BoolProperty(name="3D View Edges", default=False, options={'SKIP_SAVE'})   # 3D Cut and Sew tool

    poll = classmethod(lambda cls, context: _uv_poll(context))

    def execute(self, context):
        done = 0
        mesh = self.mesh_select or mesh_selection_wanted(context)
        for ob in _edit_meshes(context):
            bm = bmesh.from_edit_mesh(ob.data)
            uv = bm.loops.layers.uv.verify()
            edges = selected_edges(bm, uv, mesh)
            if edges:
                done += sew(bm, uv, edges, move=self.mesh_select)
                bmesh.update_edit_mesh(ob.data)
        if not done:
            self.report({'WARNING'}, "Select edges between UV shells to sew")
            return {'CANCELLED'}
        return {'FINISHED'}


@undo_steps.no_redo_panel      # no Adjust Last Operation (Maya has none)
class ALLSET_OT_uv_unfold(bpy.types.Operator):
    """Unfold the selected UV shells (all when none are selected), keeping their borders and places, with the Unfold
    options (Method Unfold3D or Legacy); in a shell selected in part only the selected UVs move (Maya Unfold)"""
    bl_idname = "allset.uv_unfold"
    bl_label = "Unfold"
    bl_options = {'REGISTER', 'UNDO'}

    # the option values as JSON (Unfold Options window); empty = the saved ones
    options: StringProperty(default="", options={'SKIP_SAVE', 'HIDDEN'})

    poll = classmethod(lambda cls, context: _uv_poll(context))

    def execute(self, context):
        v = {**option_values("uv_unfold"), **(json.loads(self.options) if self.options else {})}
        fb = not picked_anywhere(context)
        n = sum(unfold_with(context, ob, fb, v) for ob in _edit_meshes(context))
        if not n:
            return {'CANCELLED'}
        if v["layout_uvs"]:
            layout(context, fallback=fb)      # Layout UVs: then Layout with its own option values
        results.result(self, NOTICE_UNFOLD)
        return {'FINISHED'}


@undo_steps.no_redo_panel      # no Adjust Last Operation (Maya has none)
class ALLSET_OT_uv_layout(bpy.types.Operator):
    """Lay the selected UV shells (all when none are selected) out with the Layout options (Maya Layout; Blender
    Pack Islands)"""
    bl_idname = "allset.uv_layout"
    bl_label = "Layout"
    bl_options = {'REGISTER', 'UNDO'}

    # the option values as JSON (Layout Options window); empty = the saved ones
    options: StringProperty(default="", options={'SKIP_SAVE', 'HIDDEN'})

    poll = classmethod(lambda cls, context: _uv_poll(context))

    def execute(self, context):
        v = json.loads(self.options) if self.options else None
        n = layout(context, v, not picked_anywhere(context))
        return {'FINISHED'} if n else {'CANCELLED'}


class ALLSET_OT_uv_texel_get(bpy.types.Operator):
    """Measure the texel density of the selected UV shells (all when none are selected): pixels per centimetre,
    whatever the scene's length unit, like Maya"""
    bl_idname = "allset.uv_texel_get"
    bl_label = "Get Texel Density"
    bl_options = {'REGISTER', 'INTERNAL'}

    poll = classmethod(lambda cls, context: _uv_poll(context))

    def execute(self, context):
        s = settings(context)
        unit = units.cm_unit(context.scene)       # Maya counts it per cm in every linear unit (a 2 m cube: px/cm)
        uva = wa = 0.0
        fb = not picked_anywhere(context)
        for ob in _edit_meshes(context):
            bm = bmesh.from_edit_mesh(ob.data)
            uv = bm.loops.layers.uv.verify()
            faces = [f for isl in target_islands(bm, uv, sync(context), fb) for f in isl]
            uva += sum(_uv_area(f, uv) for f in faces)
            wa += sum(_world_area(f, ob.matrix_world) for f in faces) / (unit * unit)
        if wa <= 1e-12:
            return {'CANCELLED'}
        s.texel_density = math.sqrt(uva * s.map_size ** 2 / wa)
        results.result(self, f"Texel density {s.texel_density:.3f} px per cm (map {s.map_size})")
        return {'FINISHED'}


class ALLSET_OT_uv_texel_set(bpy.types.Operator):
    """Scale the selected UV shells (all when none are selected) to the texel density (pixels per centimetre)"""
    bl_idname = "allset.uv_texel_set"
    bl_label = "Set Texel Density"
    bl_options = {'REGISTER', 'UNDO'}

    poll = classmethod(lambda cls, context: _uv_poll(context))

    def execute(self, context):
        s = settings(context)
        if s.texel_density <= 0:
            self.report({'WARNING'}, "Get a texel density first (or type one)")
            return {'CANCELLED'}
        unit = units.cm_unit(context.scene)
        done = 0
        fb = not picked_anywhere(context)
        for ob in _edit_meshes(context):
            bm = bmesh.from_edit_mesh(ob.data)
            uv = bm.loops.layers.uv.verify()
            for isl in target_islands(bm, uv, sync(context), fb):
                d = density(isl, uv, ob.matrix_world, s.map_size, unit)
                if d > 0:
                    scale_island(isl, uv, s.texel_density / d)
                    done += 1
            bmesh.update_edit_mesh(ob.data)
        return {'FINISHED'} if done else {'CANCELLED'}


classes = (ALLSET_OT_uv_cut, ALLSET_OT_uv_sew, ALLSET_OT_uv_unfold, ALLSET_OT_uv_layout, ALLSET_OT_uv_texel_get,
           ALLSET_OT_uv_texel_set, ALLSET_OT_uv_component, ALLSET_OT_uv_automatic, ALLSET_OT_uv_automatic_edit,
           ALLSET_OT_uv_contour, ALLSET_OT_uv_cylindrical, ALLSET_OT_uv_spherical, *PROJ_EDIT_OPERATORS)
