# SPDX-License-Identifier: GPL-3.0-or-later
"""Maya Mesh > Remesh as real geometry on the selected meshes, kept as an editable ``polyRemesh`` history node
(Max Edge Length, Collapse Threshold, Smooth Strength in Channel Box INPUTS and the In-View Editor): ``REMESH`` is its
extrude_spec.Spec, ``allset.remesh`` records it, ``allset.remesh_edit`` changes its values. Imported through
poly_maya.py.

Like Maya's (Linear interpolation, borders split like the rest):
1. every face becomes triangles like Mesh > Triangulate: a quad on its corner 1 - corner 3 diagonal, a larger face by
   ``poly_smooth_linear.ear_triangles``;
2. edges longer than Max Edge Length are split at their middle, the longest first (of equal ones the newest first),
   the new point joined to the opposite corner of each triangle on the edge;
3. edges shorter than Collapse Threshold % of Max Edge Length are collapsed to their middle, the shortest first (of
   equal ones the oldest first); a collapse that would fold a triangle over, close the surface on itself or leave no
   triangle is skipped;
4. Smooth Strength moves every point that is not on a mesh border ``SMOOTH_RATE`` x Smooth Strength of the way to the
   mean of the points it shares an edge with.
Mesh > Remesh starts with Max Edge Length = the mean length of the mesh's edges. A new point takes the middle of the
edge's UVs in each triangle; a triangle keeps its face's material and shading; the halves of an edge keep its seam and
sharp marks. Loose vertices and edges are not kept. Splitting stops at ``MAX_TRIANGLES`` triangles.
"""

import heapq
import itertools
import math

import bmesh
import bpy

from .. import compat, i18n, undo_steps

SPLIT_TOLERANCE = 1e-5     # an edge is split when longer than Max Edge Length x (1 + this)
SMOOTH_RATE = 0.00857      # the share of the way to the neighbours' mean per unit of Smooth Strength
MAX_TRIANGLES = 1_000_000
MIN_LENGTH = 1e-4          # Max Edge Length's low end (Maya units)


def _key(a, b):
    return (a, b) if a < b else (b, a)


def _dist(p, q):
    return math.sqrt((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 + (p[2] - q[2]) ** 2)


def _mid(p, q):
    return [(p[i] + q[i]) * 0.5 for i in range(len(p))]


def _same_uv(p, q):
    return abs(p[0] - q[0]) < 1e-9 and abs(p[1] - q[1]) < 1e-9


def _normal(P, t):
    a, b, c = P[t[0]], P[t[1]], P[t[2]]
    u = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
    v = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
    return (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])


class _Tris:
    """A triangle mesh: points ``P``, triangles ``T`` (None when gone), per triangle its corner UVs per layer
    ``U[t][layer][corner]``, material ``M`` and shading ``S``; ``vf`` = the triangles at each point; ``flags`` =
    {edge key: (seam, sharp)} of edges that carry marks."""

    def __init__(self, P):
        self.P = [list(p) for p in P]
        self.T, self.U, self.M, self.S = [], [], [], []
        self.vf = [set() for _ in self.P]
        self.flags = {}
        self.alive = [True] * len(self.P)

    def add(self, t, uvs, mat, smooth):
        i = len(self.T)
        self.T.append(list(t))
        self.U.append(uvs)
        self.M.append(mat)
        self.S.append(smooth)
        for v in t:
            self.vf[v].add(i)
        return i

    def faces_of(self, e):
        return self.vf[e[0]] & self.vf[e[1]]

    def length(self, e):
        return _dist(self.P[e[0]], self.P[e[1]])

    def edges_of(self, i):
        t = self.T[i]
        return [_key(t[j], t[(j + 1) % 3]) for j in range(3)]


def _triangulate(bm, uv_layers):
    """The faces of ``bm`` as a ``_Tris`` (Maya's triangulation) and the old vertex of each point."""
    from .poly_smooth_linear import ear_triangles
    verts = list(bm.verts)
    index = {v: i for i, v in enumerate(verts)}
    m = _Tris([tuple(v.co) for v in verts])
    for f in bm.faces:
        loops = list(f.loops)
        ids = [index[lp.vert] for lp in loops]
        uvs = [[tuple(lp[layer].uv) for lp in loops] for layer in uv_layers]
        n = len(loops)
        if n == 3:
            corners = [(0, 1, 2)]
        elif n == 4:
            corners = [(0, 1, 3), (3, 1, 2)]
        else:
            corners = ear_triangles([lp.vert.co.copy() for lp in loops])
        for c in corners:
            m.add([ids[k] for k in c], [[layer[k] for k in c] for layer in uvs], f.material_index, f.smooth)
    for e in bm.edges:
        if e.seam or not e.smooth:
            m.flags[_key(index[e.verts[0]], index[e.verts[1]])] = (e.seam, not e.smooth)
    return m


def _split(m, limit):
    """Split edges longer than ``limit`` at their middle, the longest first."""
    order = itertools.count()
    heap = []
    over = limit * (1.0 + SPLIT_TOLERANCE)

    def push(e):
        length = m.length(e)
        if length > over:
            heapq.heappush(heap, (-length, -next(order), e))

    seen = set()
    for i in range(len(m.T)):
        for e in m.edges_of(i):
            if e not in seen:
                seen.add(e)
                push(e)
    live = len(m.T)
    while heap and live < MAX_TRIANGLES:
        _l, _o, e = heapq.heappop(heap)
        faces = m.faces_of(e)
        if not faces:
            continue
        a, b = e
        k = len(m.P)
        m.P.append(_mid(m.P[a], m.P[b]))
        m.vf.append(set())
        m.alive.append(True)
        flag = m.flags.pop(e, None)
        if flag is not None:
            m.flags[_key(a, k)] = m.flags[_key(k, b)] = flag
        opposite = []
        for i in sorted(faces):
            t = m.T[i]
            j = next(j for j in range(3) if _key(t[j], t[(j + 1) % 3]) == e)
            u, v, w = t[j], t[(j + 1) % 3], t[(j + 2) % 3]
            uvs = m.U[i]
            mid_uv = [_mid(layer[j], layer[(j + 1) % 3]) for layer in uvs]
            new_t = [k, v, w]
            new_uv = [[mid_uv[n], layer[(j + 1) % 3], layer[(j + 2) % 3]] for n, layer in enumerate(uvs)]
            m.T[i] = [u, k, w]
            m.U[i] = [[layer[j], mid_uv[n], layer[(j + 2) % 3]] for n, layer in enumerate(uvs)]
            m.vf[v].discard(i)
            m.vf[k].add(i)
            m.add(new_t, new_uv, m.M[i], m.S[i])
            live += 1
            opposite.append(w)
        push(_key(a, k))
        push(_key(k, b))
        for w in opposite:
            push(_key(k, w))


def _collapse(m, limit):
    """Collapse edges shorter than ``limit`` to their middle, the shortest first."""
    if limit <= 0.0:
        return
    order = itertools.count()
    heap = []

    def push(e):
        length = m.length(e)
        if length < limit:
            heapq.heappush(heap, (length, next(order), e))

    seen = set()
    for i in range(len(m.T)):
        if m.T[i] is None:
            continue
        for e in m.edges_of(i):
            if e not in seen:
                seen.add(e)
                push(e)
    live = sum(t is not None for t in m.T)
    while heap:
        _l, _o, e = heapq.heappop(heap)
        a, b = e
        if not (m.alive[a] and m.alive[b]):
            continue
        dead = m.faces_of(e)
        if not dead or m.length(e) >= limit or live - len(dead) < 1:
            continue
        ring_a = {x for i in m.vf[a] for x in m.T[i]} - {a}
        ring_b = {x for i in m.vf[b] for x in m.T[i]} - {b}
        if ring_a & ring_b != {x for i in dead for x in m.T[i]} - {a, b}:
            continue                                         # the surface would close on itself
        mid = _mid(m.P[a], m.P[b])
        old_a = m.P[a]
        changed = {}
        folds = False
        for i in (m.vf[a] | m.vf[b]) - dead:
            t = [a if x == b else x for x in m.T[i]]
            before = _normal(m.P, m.T[i])
            m.P[a] = mid
            after = _normal(m.P, t)
            m.P[a] = old_a
            if before[0] * after[0] + before[1] * after[1] + before[2] * after[2] <= 0.0:
                folds = True
                break
            changed[i] = t
        if folds:
            continue
        # UVs: a corner at a or b in the same UV piece as a collapsed triangle takes the middle of the edge's UVs
        mids = []
        for i in dead:
            t = m.T[i]
            ia, ib = t.index(a), t.index(b)
            mids.append(([layer[ia] for layer in m.U[i]], [layer[ib] for layer in m.U[i]],
                         [_mid(layer[ia], layer[ib]) for layer in m.U[i]]))
        m.P[a] = mid
        m.alive[b] = False
        for i in dead:
            for x in m.T[i]:
                m.vf[x].discard(i)
            m.T[i] = None
            live -= 1
        for i, t in changed.items():
            for c, x in enumerate(m.T[i]):
                if x not in (a, b):
                    continue
                for n, layer in enumerate(m.U[i]):
                    for uv_a, uv_b, uv_m in mids:
                        if _same_uv(layer[c], uv_a[n]) or _same_uv(layer[c], uv_b[n]):
                            layer[c] = uv_m[n]
                            break
            if b in m.T[i]:
                m.vf[a].add(i)
            m.T[i] = t
        m.vf[b] = set()
        for (x, y), flag in list(m.flags.items()):
            if b in (x, y):
                del m.flags[(x, y)]
                other = y if x == b else x
                if other != a:
                    m.flags.setdefault(_key(a, other), flag)
        for i in m.vf[a]:
            for ne in m.edges_of(i):
                push(ne)


def _smooth(m, strength):
    """Move every point off the mesh border toward the mean of its neighbours (one pass, all read before)."""
    rate = SMOOTH_RATE * strength
    if rate == 0.0:
        return
    count = {}
    near = {}
    for t in m.T:
        if t is None:
            continue
        for j in range(3):
            a, b = t[j], t[(j + 1) % 3]
            k = _key(a, b)
            count[k] = count.get(k, 0) + 1
            near.setdefault(a, set()).add(b)
            near.setdefault(b, set()).add(a)
    border = {v for k, c in count.items() if c == 1 for v in k}
    new = {}
    for v, ns in near.items():
        if v in border:
            continue
        mean = [sum(m.P[n][i] for n in ns) / len(ns) for i in range(3)]
        new[v] = [m.P[v][i] + rate * (mean[i] - m.P[v][i]) for i in range(3)]
    for v, p in new.items():
        m.P[v] = p


def remesh(bm, max_length, collapse_threshold=20.0, smooth_strength=0.0):
    """Rebuild ``bm`` (all its faces) as Maya's Remesh does; ``max_length`` in Blender units. Returns its vertices."""
    uv_layers = list(bm.loops.layers.uv.values())
    names = [layer.name for layer in uv_layers]
    m = _triangulate(bm, uv_layers)
    limit = max(max_length, 1e-9)
    _split(m, limit)
    _collapse(m, collapse_threshold / 100.0 * limit)
    _smooth(m, smooth_strength)
    compat.clear_bmesh(bm)
    layers = [bm.loops.layers.uv.get(n) or bm.loops.layers.uv.new(n) for n in names]
    used = sorted({x for t in m.T if t is not None for x in t})
    verts = {}
    for i in used:
        verts[i] = bm.verts.new(m.P[i])
    for i, t in enumerate(m.T):
        if t is None:
            continue
        try:
            f = bm.faces.new([verts[x] for x in t])
        except ValueError:
            continue                                         # the same triangle twice
        f.material_index = m.M[i]
        f.smooth = m.S[i]
        for c, lp in enumerate(f.loops):
            for n, layer in enumerate(layers):
                lp[layer].uv = m.U[i][n][c]
    for (x, y), (seam, sharp) in m.flags.items():
        if x in verts and y in verts:
            e = bm.edges.get((verts[x], verts[y]))
            if e is not None:
                e.seam, e.smooth = seam, not sharp
    bm.normal_update()
    return list(bm.verts)


def mean_edge_length(bm):
    """The mean length of the mesh's edges (0 without edges)."""
    if not bm.edges:
        return 0.0
    return sum(e.calc_length() for e in bm.edges) / len(bm.edges)


# --- polyRemesh history node --------------------------------------------------------------------------------------

FIELDS = ("max_edge_length", "collapse_threshold", "smooth_strength")
LABELS = {"max_edge_length": i18n.mark("Max Edge Length"), "collapse_threshold": i18n.mark("Collapse Threshold"),
          "smooth_strength": i18n.mark("Smooth Strength")}
DEFAULTS = {"max_edge_length": 1.0, "collapse_threshold": 20.0, "smooth_strength": 0.0}
KINDS = {"max_edge_length": "NONE", "collapse_threshold": "NONE", "smooth_strength": "NONE"}


def _build(bm, params, unit):
    for el in (*bm.verts, *bm.edges, *bm.faces):
        el.select = False
    if not bm.faces:
        return []
    length = max(MIN_LENGTH, float(params["max_edge_length"])) * unit
    return remesh(bm, length, max(0.0, float(params["collapse_threshold"])),
                  max(0.0, float(params["smooth_strength"])))


def _start(bm, ob, unit):
    """Like Maya: a new node's Max Edge Length = the mean edge length of the mesh it starts from."""
    length = mean_edge_length(bm) / unit if unit else 0.0
    return {"max_edge_length": round(length, 6)} if length > 0.0 else {}


def _remesh_spec():
    from . import extrude
    return extrude.add_spec(extrude.Spec(
        'REMESH', "polyRemesh", FIELDS, LABELS, DEFAULTS, KINDS, None, "remesh_edit", _build, start=_start))


REMESH = _remesh_spec()


class ALLSET_OT_remesh(bpy.types.Operator):
    """Rebuild the selected meshes with even triangles (Maya Mesh > Remesh): edges longer than Max Edge Length are
    split, short ones collapsed; change its values in Channel Box INPUTS or the In-View Editor (polyRemesh)"""
    bl_idname = "allset.remesh"
    bl_label = "Remesh"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT'

    def execute(self, context):
        from . import extrude, maya_errors, units
        try:
            maya_errors.check_modifier(context, 'REMESH')      # Maya's error for a selection the command doesn't take
        except RuntimeError as ex:
            maya_errors.report_nested(self, ex)
            return {'CANCELLED'}
        unit = units.maya_unit(context.scene)
        done, made = set(), []
        for ob in context.selected_objects:
            if ob.type != 'MESH' or ob.data in done:
                continue
            done.add(ob.data)
            if extrude.record_object(context, ob, REMESH, dict(DEFAULTS), unit) is not None:
                made.append(ob)
        if made:      # like Maya: the new node's In-View Editor shows at once, still in object mode
            view_layer = context.view_layer
            if view_layer.objects.active not in made:
                view_layer.objects.active = made[-1]
            extrude.SHOWN.clear()
            extrude.SHOWN["ob"] = view_layer.objects.active.name
        return {'FINISHED'}


@undo_steps.no_redo_panel      # no Adjust Last Operation (Maya has none)
class ALLSET_OT_remesh_edit(bpy.types.Operator):
    """Change the last Remesh (Maya: edit the polyRemesh node). Blender keeps no history, so only the last one can be
    changed"""
    bl_idname = "allset.remesh_edit"
    bl_label = "polyRemesh"
    bl_options = {'REGISTER', 'UNDO'}

    max_edge_length: bpy.props.FloatProperty(
        name="Max Edge Length", default=1.0, min=MIN_LENGTH, options={'SKIP_SAVE'},
        description="Edges longer than this are split")
    collapse_threshold: bpy.props.FloatProperty(
        name="Collapse Threshold", default=20.0, min=0.0, max=100.0, options={'SKIP_SAVE'},
        description="Edges shorter than this percentage of Max Edge Length are collapsed")
    smooth_strength: bpy.props.FloatProperty(
        name="Smooth Strength", default=0.0, min=0.0, max=1.0, options={'SKIP_SAVE'},
        description="How far the points off the mesh border move toward their neighbours")

    @classmethod
    def poll(cls, context):
        return context.mode in {'EDIT_MESH', 'OBJECT'}

    def execute(self, context):
        from . import extrude, units
        params = {f: getattr(self, f) for f in FIELDS}
        if context.mode == 'OBJECT':
            ok = extrude.edit_from_object_mode(context, "remesh_edit", lambda _spec: params)
            return {'FINISHED'} if ok else {'CANCELLED'}
        unit = units.maya_unit(context.scene)
        done = 0
        for ob in context.objects_in_mode_unique_data:
            rec = extrude.RECORDS.get(ob.name)
            if rec is not None and rec.spec is REMESH and rec.pre is not None and (
                    rec.live or extrude.current(ob) is not None):
                done += bool(extrude.run(ob, rec, params, unit))
        return {'FINISHED'} if done else {'CANCELLED'}


classes = (ALLSET_OT_remesh, ALLSET_OT_remesh_edit)
