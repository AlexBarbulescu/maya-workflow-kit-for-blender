# SPDX-License-Identifier: GPL-3.0-or-later
"""Maya Mesh > Smooth with Method Linear (the ``polySmoothFace`` node's Subdivision Levels, Divisions Per Edge, Push
Strength and Roundness), like Maya's. ``smooth_linear(bm, faces, levels, divisions, push, roundness)`` is called by
poly_smooth.py's node build when Method is Linear.

One level, like Maya's:
1. faces with more than four corners are split into triangles like Mesh > Triangulate (ears cut at the smallest
   corner first; a regular n-gon becomes a fan from its last corner);
2. each smoothed face is split evenly into ``a x a`` pieces (``a`` = Divisions Per Edge + 1): quads into a grid,
   triangles into ``a * a`` triangles; a face next to them that isn't smoothed keeps its shape and takes the new
   points of the shared edges as extra corners;
3. the points of the whole mesh are smoothed on the split mesh, each pass reading the previous one:
   Divisions Per Edge 1: every point moves ``4 / n`` of the way to the mean of its faces' centres (``n`` its edge
   count; Catmull-Clark's result), a mesh-border point to the mean of the middles of its two border edges;
   even Divisions Per Edge ``2m``: two passes of the mean of the point and every point ``m`` steps away over shared
   faces (a mesh-border point steps along border edges only);
   odd Divisions Per Edge ``2m - 1`` (3, 5, ...): the first pass of the odd rule with face blocks ``m - 1`` faces
   wide, then one ``m - 1`` step mean pass;
4. Push Strength: each original point's pull ``V`` (its place before minus after the smoothing) is spread over the
   split like the points themselves and added times Push Strength; Roundness ``r`` keeps the direction of that
   offset and sets its length to ``(1 - r) |spread V| + r * spread |V|``.
Subdivision Levels repeats the level on the result. UVs follow the even split only (not smoothed).
"""

import bmesh
from mathutils import Vector

TINY = 1e-9
ZERO_PUSH = 1e-4        # a spread pull this much shorter than the spread pull lengths has no direction
ANGLE_TIE = 1e-4       # corners whose angles differ by less are equal (the first one in the face is cut first)


# --- n-gons into triangles ------------------------------------------------------------------------------------

def _newell(cos):
    n = Vector()
    for i, a in enumerate(cos):
        b = cos[(i + 1) % len(cos)]
        n.x += (a.y - b.y) * (a.z + b.z)
        n.y += (a.z - b.z) * (a.x + b.x)
        n.z += (a.x - b.x) * (a.y + b.y)
    return n.normalized() if n.length > TINY else Vector((0.0, 0.0, 1.0))


def _inside(p, a, b, c, normal):
    """``p`` in the triangle ``a b c`` (on its edges counts)."""
    return ((b - a).cross(p - a).dot(normal) >= -TINY and (c - b).cross(p - b).dot(normal) >= -TINY
            and (a - c).cross(p - c).dot(normal) >= -TINY)


def ear_triangles(cos):
    """Triangles (corner index triples, same winding) of the polygon ``cos``: the ear at the smallest corner angle
    is cut first, the angles taken again after each cut; equal angles: the corner that comes first."""
    normal = _newell(cos)
    idx = list(range(len(cos)))
    tris = []
    while len(idx) > 3:
        n = len(idx)
        best = None
        for k in range(n):
            p, c, q = idx[k - 1], idx[k], idx[(k + 1) % n]
            e1, e2 = cos[c] - cos[p], cos[q] - cos[c]
            if e1.cross(e2).dot(normal) <= TINY:
                continue                            # a reflex (or flat) corner is no ear
            if any(_inside(cos[o], cos[p], cos[c], cos[q], normal) for o in idx
                   if o not in (p, c, q) and (cos[o] - cos[p]).length > TINY and (cos[o] - cos[q]).length > TINY):
                continue
            a, b = cos[p] - cos[c], cos[q] - cos[c]
            angle = a.angle(b, 0.0) if a.length > TINY and b.length > TINY else 0.0
            if best is None or angle < best[0] - ANGLE_TIE:
                best = (angle, k)
        k = best[1] if best is not None else 0
        tris.append((idx[k - 1], idx[k], idx[(k + 1) % n]))
        del idx[k]
    tris.append(tuple(idx))
    return tris


def _triangulate(bm, faces, uv_layers):
    """Faces of ``faces`` with more than four corners split into triangles; returns the faces to smooth."""
    out = []
    gone = []
    for f in faces:
        if len(f.verts) <= 4:
            out.append(f)
            continue
        loops = list(f.loops)
        cos = [lp.vert.co.copy() for lp in loops]
        for tri in ear_triangles(cos):
            try:
                nf = bm.faces.new([loops[i].vert for i in tri], f)
            except ValueError:
                continue
            for lp, i in zip(nf.loops, tri):
                for layer in uv_layers:
                    lp[layer].uv = loops[i][layer].uv
            out.append(nf)
        gone.append(f)
    if gone:
        bmesh.ops.delete(bm, geom=gone, context='FACES_ONLY')
    return out


# --- the even split --------------------------------------------------------------------------------------------

def _split_edge(e, a):
    """New points along ``e`` at 1/a, 2/a, ... from ``e.verts[0]``: [vert]."""
    v0, v1 = e.verts
    prev, edge, made = v0, e, []
    for j in range(1, a):
        _ne, nv = bmesh.utils.edge_split(edge, prev, 1.0 / (a - j + 1))
        made.append(nv)
        edge = next(x for x in nv.link_edges if x.other_vert(nv) is v1)
        prev = nv
    return made


def _split(bm, faces, a, lin):
    """Each face of ``faces`` (quads and triangles) split into ``a x a`` pieces; ``lin`` (vert -> [(original vert,
    weight)]) gets the even-split weights of every new point. Returns the new faces."""
    uv_layers = list(bm.loops.layers.uv)
    plan = []
    for f in faces:
        loops = list(f.loops)
        plan.append((f, [lp.vert for lp in loops], [lp.edge for lp in loops],
                     [[lp[layer].uv.copy() for layer in uv_layers] for lp in loops]))
    along = {}
    for e in sorted({e for f in faces for e in f.edges}, key=lambda e: e.index):
        v0, v1 = e.verts
        pts = _split_edge(e, a)
        for j, nv in enumerate(pts, 1):
            t = j / a
            nv.co = v0.co.lerp(v1.co, t)
            lin[nv] = [(v0, 1.0 - t), (v1, t)]
        along[v0, v1] = pts
        along[v1, v0] = pts[::-1]

    def edge_pts(u, v):
        return along[u, v]

    new = []
    for f, corners, _edges, uvs in plan:
        nuv = len(uv_layers)
        if len(corners) == 4:
            p0, p1, p2, p3 = corners
            g = {(0, 0): p0, (a, 0): p1, (a, a): p2, (0, a): p3}
            for i in range(1, a):
                g[i, 0] = edge_pts(p0, p1)[i - 1]
                g[i, a] = edge_pts(p3, p2)[i - 1]
                g[0, i] = edge_pts(p0, p3)[i - 1]
                g[a, i] = edge_pts(p1, p2)[i - 1]
            w = {}
            for i in range(a + 1):
                for j in range(a + 1):
                    s, t = i / a, j / a
                    w[i, j] = ((1 - s) * (1 - t), s * (1 - t), s * t, (1 - s) * t)
                    if (i, j) in g:
                        continue
                    wt = w[i, j]
                    nv = bm.verts.new(p0.co * wt[0] + p1.co * wt[1] + p2.co * wt[2] + p3.co * wt[3])
                    g[i, j] = nv
                    lin[nv] = [(c, x) for c, x in zip(corners, wt)]
            cells = [((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)) for i in range(a) for j in range(a)]
        else:
            p0, p1, p2 = corners
            g = {(a, 0): p0, (0, a): p1, (0, 0): p2}
            w = {}
            for i in range(a + 1):
                for j in range(a + 1 - i):
                    k = a - i - j
                    w[i, j] = (i / a, j / a, k / a)
                    if (i, j) in g:
                        continue
                    if k == 0:
                        g[i, j] = edge_pts(p0, p1)[j - 1]
                    elif i == 0:
                        g[i, j] = edge_pts(p1, p2)[k - 1]
                    elif j == 0:
                        g[i, j] = edge_pts(p2, p0)[i - 1]
                    else:
                        wt = w[i, j]
                        nv = bm.verts.new(p0.co * wt[0] + p1.co * wt[1] + p2.co * wt[2])
                        g[i, j] = nv
                        lin[nv] = [(c, x) for c, x in zip(corners, wt)]
            cells = []
            for i in range(a):
                for j in range(a - i):
                    cells.append(((i + 1, j), (i, j + 1), (i, j)))
                    if i + j < a - 1:
                        cells.append(((i + 1, j), (i + 1, j + 1), (i, j + 1)))
        for cell in cells:
            nf = bm.faces.new([g[c] for c in cell], f)
            nf.select = True
            new.append(nf)
            for lp, c in zip(nf.loops, cell):
                wt = w[c]
                for k in range(nuv):
                    uv = Vector((0.0, 0.0))
                    for x, cuv in zip(wt, uvs):
                        uv += cuv[k] * x
                    lp[uv_layers[k]].uv = uv
    bmesh.ops.delete(bm, geom=[p[0] for p in plan], context='FACES_ONLY')
    return new


# --- smoothing passes on the split mesh ------------------------------------------------------------------------

class _Mesh:
    """Index topology of every face of ``bm``."""

    def __init__(self, bm):
        bm.verts.index_update()
        self.verts = list(bm.verts)
        nv = len(self.verts)
        self.faces = [[v.index for v in f.verts] for f in bm.faces]
        self.vf = [[] for _ in range(nv)]
        self.fa = [set() for _ in range(nv)]
        self.ba = [set() for _ in range(nv)]
        self.val = [0] * nv
        for fi, f in enumerate(self.faces):
            for v in f:
                self.vf[v].append(fi)
                self.fa[v].update(f)
        for e in bm.edges:
            n = len(e.link_faces)
            if not n:
                continue
            x, y = e.verts[0].index, e.verts[1].index
            self.val[x] += 1
            self.val[y] += 1
            if n == 1:
                self.ba[x].add(y)
                self.ba[y].add(x)

    def ring(self, v, m):
        """``v`` and the points ``m`` steps away (over shared faces, or along border edges from a border point)."""
        g = self.ba if self.ba[v] else self.fa
        s = {v}
        for _ in range(m):
            s = set().union(*[g[u] | {u} for u in s])
        return s


def _mean(X, ids):
    acc = Vector()
    for u in ids:
        acc += X[u]
    return acc / len(ids)


def _ring_pass(mesh, X, m, rings):
    out = list(X)
    for v in range(len(X)):
        if not mesh.vf[v]:
            continue
        s = rings.get(v)
        if s is None:
            s = rings[v] = mesh.ring(v, m)
        out[v] = _mean(X, s)
    return out


def _face_pass(mesh, X, m):
    """Divisions Per Edge 1 pass (``m`` = 1); wider face blocks for odd Divisions Per Edge above 1."""
    F, vf, ba = mesh.faces, mesh.vf, mesh.ba
    if m == 1:
        fb = [_mean(X, f) for f in F]
    else:
        fb = []
        for fi in range(len(F)):
            fs = {fi}
            for _ in range(m - 1):
                fs = {g for h in fs for v in F[h] for g in vf[v]}
            fb.append(_mean(X, {v for h in fs for v in F[h]}))
    out = list(X)
    for v in range(len(X)):
        if not vf[v]:
            continue
        if ba[v]:
            acc = Vector()
            for w in ba[v]:
                s = {v, w}
                for _ in range(m - 1):
                    s = set().union(*[ba[u] | {u} for u in s])
                acc += _mean(X, s)
            out[v] = acc / len(ba[v])
            continue
        t = 4.0 / mesh.val[v]
        out[v] = X[v] * (1.0 - t) + _mean(fb, vf[v]) * t
    return out


def _smoothed(mesh, X, d):
    if d == 1:
        return _face_pass(mesh, X, 1)
    if d % 2 == 0:
        rings = {}
        return _ring_pass(mesh, _ring_pass(mesh, X, d // 2, rings), d // 2, rings)
    m = (d + 1) // 2
    return _ring_pass(mesh, _face_pass(mesh, X, m), m - 1, {})


# --- one level -------------------------------------------------------------------------------------------------

def _level(bm, faces, d, push, roundness):
    uv_layers = list(bm.loops.layers.uv)
    faces = _triangulate(bm, faces, uv_layers)
    originals = list(bm.verts)
    before = {v: v.co.copy() for v in originals}
    lin = {}
    new = _split(bm, faces, d + 1, lin)
    mesh = _Mesh(bm)
    X = _smoothed(mesh, [v.co.copy() for v in mesh.verts], d)
    if push:
        pull = {v: before[v] - X[v.index] for v in originals}
        size = {v: p.length for v, p in pull.items()}
        for v in mesh.verts:
            parts = lin.get(v)
            if parts is None:
                if v not in pull:
                    continue
                parts = ((v, 1.0),)
            off = Vector()
            for c, x in parts:
                off += pull[c] * x
            if roundness:
                length = off.length
                spread = sum(size[c] * x for c, x in parts)
                if length > max(TINY, spread * ZERO_PUSH):
                    off *= (1.0 - roundness) + roundness * spread / length
                else:
                    off = Vector()          # the pulls cancel out: no direction to round along
            X[v.index] = X[v.index] + off * push
    for v, co in zip(mesh.verts, X):
        v.co = co
    return new


def smooth_linear(bm, faces, levels=1, divisions=1, push=0.1, roundness=1.0):
    """Maya Smooth, Method Linear, on ``faces`` (every point of the mesh is smoothed, like Maya's). Returns the new
    faces (selected). Divisions Per Edge 0 leaves the mesh as it is."""
    faces = [f for f in faces if f.is_valid]
    d = max(0, int(divisions))
    if d == 0:
        return faces
    for _ in range(max(0, int(levels))):
        if not faces:
            break
        faces = _level(bm, faces, d, float(push), float(roundness))
    bm.normal_update()
    return faces
