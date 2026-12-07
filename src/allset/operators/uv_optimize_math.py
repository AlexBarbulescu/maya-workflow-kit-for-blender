# SPDX-License-Identifier: GPL-3.0-or-later
"""Maya UV Editor > Modify > Optimize, the maths (numpy, no bpy): relax the distortion of one UV shell against its 3D
surface.

What Optimize does (like Maya):
- Every UV that is not held moves; held UVs (pinned ones, and the UVs outside the selection) stay where they are, so
  a partly selected shell relaxes only its selected part against the rest. The shell border is not held: it moves
  like any other UV.
- A shell with no held UV keeps its UV area and one of its UVs stays exactly where it was: the first UV of the order
  Maya visits the shell in (``visit_order``). The shell is then turned back by the mean change of the directions
  between the UVs that follow each other in that order, so it keeps its place and direction.
- Quads are split along their shorter 3D diagonal (``quad_split``), like Maya.
- Each iteration takes every triangle's current UV shape, finds the nearest undistorted copy of its 3D shape (turned,
  at the shell's UV scale) and moves the UVs so that all triangles get as close to those copies as possible at once
  (a local / global "as rigid as possible" step). A shell that is evenly squashed or stretched comes back undistorted
  in one iteration; uneven distortion halves roughly with each iteration.
- Surfangle (0-1) weighs keeping the 3D surface area of each triangle (1) against keeping only its angles (0).
- Prevent triangle flips: a step that would leave more triangles turned over than before is shortened until it
  does not.
- Iterations 0, or Power below 100, leave the UVs as they are.

Legacy (relax), the other method: every free UV moves toward the weighted average of its neighbours (``relax``).
Pin UV border (on by default) keeps the shell borders, Pin UVs keeps the selected or the unselected UVs; Edge
weights Uniform (default) or World space (the 3D shape: cotangent weights); Maximum iterations (default 5) = the solver
steps, the result after many steps is the fully relaxed layout.

Unfold, Method Legacy (``conformal``): the free UVs move so that every triangle keeps its 3D angles as closely as
possible (least-squares conformal maps, solved to the end); with nothing else held a shell keeps two of its UVs
(``legacy_anchor_pins``), which fixes its place, size and direction. Rescale (``rescale_to_3d``) then sizes it.
"""

import math

import numpy as np

_CG_STEPS = 400          # conjugate-gradient steps of one global solve (warm started, stops at the tolerance)
_CG_TOL = 1e-10
_WEIGHT_MIN, _WEIGHT_MAX = 1e-2, 1e2   # cotangent weights kept positive (obtuse / degenerate triangles)
_FLIP_HALVINGS = 10


def _frames(P, T):
    """Each triangle's 3D corners in its own plane (corner 0 at the origin, corner 1 on +x): (m, 3, 2), areas (m,)."""
    a, b, c = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
    e1, e2 = b - a, c - a
    l1 = np.linalg.norm(e1, axis=1)
    n = np.cross(e1, e2)
    area2 = np.linalg.norm(n, axis=1)
    ok = (l1 > 1e-12) & (area2 > 1e-18)
    x = np.zeros((len(T), 3, 2))
    l1s = np.where(ok, l1, 1.0)
    ex = e1 / l1s[:, None]
    ny = np.cross(n / np.where(ok, area2, 1.0)[:, None], ex)
    x[:, 1, 0] = l1
    x[:, 2, 0] = np.einsum("ij,ij->i", e2, ex)
    x[:, 2, 1] = np.einsum("ij,ij->i", e2, ny)
    return x, area2 / 2, ok


def _uv_signed_areas(U, T):
    a, b, c = U[T[:, 0]], U[T[:, 1]], U[T[:, 2]]
    e1, e2 = b - a, c - a
    return (e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]) / 2


# edge k of a triangle runs from corner _EI[k] to corner _EJ[k], opposite corner k
_EI = np.array([1, 2, 0])
_EJ = np.array([2, 0, 1])


def _cotangents(x, exact=False):
    """(m, 3) cotangent of each corner's angle (the weight of the opposite edge). Kept positive unless ``exact``:
    then right and obtuse corners keep their zero / negative weight, so every triangle counts by its area."""
    out = np.empty(x.shape[:2])
    for k in range(3):
        u = x[:, _EI[k]] - x[:, k]
        v = x[:, _EJ[k]] - x[:, k]
        cross = np.abs(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0])
        out[:, k] = np.einsum("ij,ij->i", u, v) / np.maximum(cross, 1e-18)
    if exact:
        return np.clip(out / 2, -_WEIGHT_MAX, _WEIGHT_MAX)
    return np.clip(out / 2, _WEIGHT_MIN, _WEIGHT_MAX)


class _System:
    """The global step's linear system over the free UVs (a weighted graph Laplacian, matrix-free)."""

    def __init__(self, T, w, free, n):
        ii = T[:, _EI].ravel()
        jj = T[:, _EJ].ravel()
        ww = w.ravel()
        self.n = n
        self.free = free
        diag = np.bincount(ii, ww, n) + np.bincount(jj, ww, n)
        self.diag = np.maximum(diag, 1e-18)
        # an edge shared by two triangles once, with both weights (the Laplacian only needs each point pair once)
        key, inv = np.unique(np.minimum(ii, jj) * n + np.maximum(ii, jj), return_inverse=True)
        self.ii, self.jj = key // n, key % n
        self.ww = np.bincount(inv.ravel(), ww, len(key))
        # both UV columns summed in one bincount: entry 2 * point + column
        self.both = np.concatenate([2 * self.ii, 2 * self.ii + 1, 2 * self.jj, 2 * self.jj + 1])

    def apply(self, X):
        """Laplacian @ X for (n, 2) X."""
        d = (X[self.ii] - X[self.jj]) * self.ww[:, None]
        w = np.concatenate([d[:, 0], d[:, 1], -d[:, 0], -d[:, 1]])
        return np.bincount(self.both, w, 2 * self.n).reshape(self.n, 2)

    def solve(self, B, X0, steps=_CG_STEPS):
        """Laplacian @ X = B on the free UVs, the held ones fixed at X0 (Jacobi-preconditioned conjugate gradient)."""
        free = self.free
        X = X0.copy()
        R = B - self.apply(X)
        R[~free] = 0.0
        if not free.any():
            return X
        if free.all():
            R -= R.mean(axis=0)       # no held UV: the system only knows the shape, not where it sits
        Z = R / self.diag[:, None]
        Pd = Z.copy()
        rz = np.einsum("ij,ij->j", R, Z)
        ref = max(float(np.einsum("ij,ij->", B, B)), 1e-30)
        for _ in range(steps):
            if float(np.einsum("ij,ij->", R, R)) <= _CG_TOL * ref:
                break
            AP = self.apply(Pd)
            AP[~free] = 0.0
            denom = np.einsum("ij,ij->j", Pd, AP)
            alpha = np.where(np.abs(denom) > 1e-30, rz / np.where(np.abs(denom) > 1e-30, denom, 1.0), 0.0)
            X += Pd * alpha
            R -= AP * alpha
            if free.all():
                R -= R.mean(axis=0)
            Z = R / self.diag[:, None]
            rz_new = np.einsum("ij,ij->j", R, Z)
            beta = np.where(rz > 1e-30, rz_new / np.where(rz > 1e-30, rz, 1.0), 0.0)
            Pd = Z + Pd * beta
            rz = rz_new
        return X


def _targets(U, T, x, w, surfangle):
    """Local step: per triangle the 2x2 map (a turn, scaled toward the triangle's own size as Surfangle drops) that
    brings its 3D shape closest to its current UV shape."""
    J = np.zeros((len(T), 2, 2))
    norm = np.zeros(len(T))
    for k in range(3):
        du = U[T[:, _EI[k]]] - U[T[:, _EJ[k]]]
        dx = x[:, _EI[k]] - x[:, _EJ[k]]
        J += w[:, k, None, None] * du[:, :, None] * dx[:, None, :]
        norm += w[:, k] * np.einsum("ij,ij->i", dx, dx)
    a = J[:, 0, 0] + J[:, 1, 1]
    b = J[:, 1, 0] - J[:, 0, 1]
    r = np.hypot(a, b)
    rs = np.where(r > 1e-30, r, 1.0)
    cos, sin = np.where(r > 1e-30, a / rs, 1.0), np.where(r > 1e-30, b / rs, 0.0)
    scale = np.ones(len(T))
    if surfangle < 1.0:
        s = r / np.maximum(norm, 1e-30)            # the triangle's best-fit size against its 3D shape
        scale = np.where(s > 1e-12, s, 1.0) ** (1.0 - surfangle)
    L = np.empty((len(T), 2, 2))
    L[:, 0, 0], L[:, 0, 1] = cos * scale, -sin * scale
    L[:, 1, 0], L[:, 1, 1] = sin * scale, cos * scale
    return L


def _rhs(T, x, w, L, n):
    B = np.zeros((n, 2))
    for k in range(3):
        i, j = T[:, _EI[k]], T[:, _EJ[k]]
        dx = x[:, _EI[k]] - x[:, _EJ[k]]
        v = np.einsum("tab,tb->ta", L, dx) * w[:, k, None]
        for c in range(2):
            B[:, c] += np.bincount(i, v[:, c], n) - np.bincount(j, v[:, c], n)
    return B


def _flipped(U, T, sign, ok):
    return ok & (_uv_signed_areas(U, T) * sign <= 0)


def optimize(P, U, T, held, iterations=1, surfangle=1.0, prevent_flips=True, steps=1, keep_centre=False, order=None):
    """Relax one shell. ``P`` (n, 3) the 3D point of each UV, ``U`` (n, 2) the UVs, ``T`` (m, 3) triangles over UV
    indices, ``held`` (n,) bool = UVs that must not move. ``iterations`` = Maya's Iterations (``steps`` local / global
    steps each). ``keep_centre``: a shell with nothing held keeps the mean of its UVs in place instead of one UV.
    ``order`` (``visit_order``): a shell with nothing held keeps ``order[0]`` in place and turns back by the mean
    turn along that order (``_keep_turn``); without it the first UV stays and the turn of the solve is kept.
    Returns the new (n, 2) UVs."""
    P = np.asarray(P, float)
    U0 = np.asarray(U, float)
    T = np.asarray(T, int)
    held = np.asarray(held, bool)
    n = len(U0)
    if iterations <= 0 or n == 0 or len(T) == 0 or held.all():
        return U0.copy()
    x, area3, ok = _frames(P, T)
    T, x, area3, ok = T[ok], x[ok], area3[ok], np.ones(int(ok.sum()), bool)
    if not len(T):
        return U0.copy()
    used = np.zeros(n, bool)
    used[T.ravel()] = True
    held = held | ~used          # a UV on no usable triangle stays
    sa0 = _uv_signed_areas(U0, T)
    uv_area = float(np.abs(sa0).sum())
    total3 = float(area3.sum())
    if uv_area <= 1e-18 or total3 <= 1e-18:
        return U0.copy()
    x = x * math.sqrt(uv_area / total3)          # the 3D shapes at the shell's UV scale
    orient = 1.0 if float(sa0.sum()) >= 0 else -1.0
    if orient < 0:
        x = x.copy()
        x[:, :, 1] *= -1.0                       # a mirrored shell relaxes toward mirrored copies
    sign = orient                                # a triangle against the shell's own winding is turned over
    w = _cotangents(x)
    system = _System(T, w, ~held, n)
    U = U0.copy()
    for _ in range(max(1, int(iterations)) * max(1, int(steps))):
        L = _targets(U, T, x, w, surfangle)
        new = system.solve(_rhs(T, x, w, L, n), U)
        if prevent_flips:
            # no step may leave more triangles turned over than before it (on a clean shell: none at all)
            base = int(_flipped(U, T, sign, ok).sum())
            t = 1.0
            for _h in range(_FLIP_HALVINGS):
                trial = U + (new - U) * t
                if int(_flipped(trial, T, sign, ok).sum()) <= base:
                    new = trial
                    break
                t *= 0.5
            else:
                break
        U = new
    if not held.any():
        if keep_centre:
            U = _keep_centre(U0, U, T, used)
        elif order is not None and len(order):
            U = _keep_turn(U0, U, T, order)
        else:
            U = _keep_place(U0, U, T)
    U[held] = U0[held]
    return U


def _keep_centre(U0, U, T, used):
    """A shell with nothing held: its UV area as before, with the mean of its UVs back where it was."""
    a0 = float(np.abs(_uv_signed_areas(U0, T)).sum())
    a1 = float(np.abs(_uv_signed_areas(U, T)).sum())
    k = math.sqrt(a0 / a1) if a1 > 1e-18 else 1.0
    c0, c1 = U0[used].mean(0), U[used].mean(0)
    out = U.copy()
    out[used] = c0 + (U[used] - c1) * k
    return out


def _keep_turn(U0, U, T, order):
    """A shell with nothing held, like Maya: its UV area as before about the UV ``order[0]``, turned back by
    the mean change of the directions between the UVs ``order[i + 1]`` and ``order[i + 2]``, with ``order[0]``
    exactly where it was."""
    r = order[0]
    a0 = float(np.abs(_uv_signed_areas(U0, T)).sum())
    a1 = float(np.abs(_uv_signed_areas(U, T)).sum())
    k = math.sqrt(a0 / a1) if a1 > 1e-18 else 1.0
    V = (U - U[r]) * k
    if len(order) >= 3:
        p, q = np.asarray(order[1:-1]), np.asarray(order[2:])
        d0, d1 = U0[p] - U0[q], V[p] - V[q]
        turn = np.arctan2(d0[:, 1], d0[:, 0]) - np.arctan2(d1[:, 1], d1[:, 0])
        theta = float(np.mean((turn + math.pi) % (2 * math.pi) - math.pi))
        c, s = math.cos(theta), math.sin(theta)
        V = np.stack((c * V[:, 0] - s * V[:, 1], s * V[:, 0] + c * V[:, 1]), axis=1)
    return U0[r] + V


# --- the order Maya visits a shell in (decides which UV stays in place and the turn back) -----------------------------

def quad_split(P, quad):
    """The two triangles of a quad ``quad`` (4 UV indices in face order) like Maya: split along the shorter 3D
    diagonal (c1-c3 when the two are equally long), corners taken from that diagonal's first end."""
    c = list(quad)
    d0, d1 = P[c[0]] - P[c[2]], P[c[1]] - P[c[3]]
    x = 1 if math.sqrt(float(d0.dot(d0))) < math.sqrt(float(d1.dot(d1))) else 0
    c = c[x:] + c[:x]
    return (c[0], c[1], c[3]), (c[3], c[1], c[2])


_FNV_OFFSET, _FNV_PRIME, _MASK64 = 14695981039346656037, 1099511628211, (1 << 64) - 1   # 64-bit FNV-1a


def _fnv(x):
    h = _FNV_OFFSET
    for b in (int(x) % (1 << 32)).to_bytes(4, "little"):
        h = ((h ^ b) * _FNV_PRIME) & _MASK64
    return h


def _first_of_set(seq):
    """The first triangle of the shell's triangle set: the triangles go into hashed buckets (FNV-1a of the number,
    8 buckets to start, x8 while below 512 then x2 once there are more triangles than buckets); a triangle joins the
    front of its bucket's run, a new bucket's run goes to the end, and growing re-places the runs in list order."""
    nb, runs, keys = 8, {}, []

    def place(t):
        b = _fnv(t) & (nb - 1)
        run = runs.get(b)
        if run is None:
            runs[b] = [t]
            keys.append(b)
        else:
            run.insert(0, t)

    seen, count = set(), 0
    for t in seq:
        if t in seen:
            continue
        seen.add(t)
        place(t)
        count += 1
        if count > nb:
            old = [y for b in keys for y in runs[b]]
            nb = nb * 8 if nb < 512 else nb * 2
            runs, keys = {}, []
            for y in old:
                place(y)
    return runs[keys[0]][0] if keys else None


def _fan(T, inc, u):
    """The triangles around UV ``u`` in turning order, from its lowest-numbered triangle (an open fan: also back)."""
    ts = inc[u]

    def step(t, side):
        a = T[t]
        w = a[(a.index(u) + side) % 3]
        return next((s for s in ts if s != t and w in T[s]), None)

    r = min(ts)
    seq, seen = [r], {r}
    t = step(r, 1)
    while t is not None and t not in seen:
        seq.append(t)
        seen.add(t)
        t = step(t, 1)
    if t is None:
        back = []
        t = step(r, -1)
        while t is not None and t not in seen:
            back.append(t)
            seen.add(t)
            t = step(t, -1)
        seq = back[::-1] + seq
    return seq


def visit_order(T, n):
    """The UVs of a shell (``T`` triangles over UV indices 0..n-1, numbered in face order) in the order Maya's
    Optimize visits them: the start triangle is the first of the triangle set (filled UV by UV, each UV's fan
    backwards), then a depth-first walk over edges shared by exactly two triangles; each UV counts where it first
    appears."""
    T = [tuple(int(v) for v in t) for t in T]
    if not T:
        return []
    inc = [[] for _ in range(n)]
    for t, tri in enumerate(T):
        for u in tri:
            if t not in inc[u]:
                inc[u].append(t)
    fill = []
    for u in range(n):
        if inc[u]:
            fill += _fan(T, inc, u)[::-1]
    start = _first_of_set(fill)
    edges, tri_edges = {}, []
    for t, (a, b, c) in enumerate(T):
        ks = [(min(p, q), max(p, q)) for p, q in ((a, b), (b, c), (c, a))]
        for k in ks:
            edges.setdefault(k, []).append(t)
        tri_edges.append(ks)
    seen, walk = set(), []
    for s in [start] + list(range(len(T))):
        if s in seen:
            continue
        stack = [s]
        seen.add(s)
        while stack:
            t = stack.pop()
            walk.append(t)
            for k in tri_edges[t]:
                ts = edges[k]
                if len(ts) != 2:
                    continue
                m = ts[1] if ts[0] == t else ts[0]
                if m not in seen:
                    stack.append(m)
                    seen.add(m)
    order, got = [], set()
    for t in walk:
        for u in T[t]:
            if u not in got:
                got.add(u)
                order.append(u)
    return order


def _keep_place(U0, U, T, anchor=0):
    """A shell with nothing held: its UV area as before, with the UV ``anchor`` back where it was (the shell keeps
    the turn the solve gave it)."""
    a0 = float(np.abs(_uv_signed_areas(U0, T)).sum())
    a1 = float(np.abs(_uv_signed_areas(U, T)).sum())
    k = math.sqrt(a0 / a1) if a1 > 1e-18 else 1.0
    return U0[anchor] + (U - U[anchor]) * k


# --- Legacy (relax) ------------------------------------------------------------------------------------------------

def relax_weights(P, faces, world_space):
    """{(i, j): weight} of the UV edges. Uniform: every edge of a face weighs 1. World space: each face is cut into
    a fan of triangles from its first corner and every triangle edge gets half the cotangent of the opposite 3D
    angle (summed over the triangles that share it)."""
    W = {}
    for f in faces:
        n = len(f)
        if not world_space:
            for k in range(n):
                a, b = f[k], f[(k + 1) % n]
                W[(a, b) if a < b else (b, a)] = 1.0
            continue
        for k in range(1, n - 1):
            tri = (f[0], f[k], f[k + 1])
            for c in range(3):
                o, a, b = tri[c], tri[(c + 1) % 3], tri[(c + 2) % 3]
                u, v = P[a] - P[o], P[b] - P[o]
                cross = float(np.linalg.norm(np.cross(u, v)))
                if cross < 1e-18:
                    continue
                key = (a, b) if a < b else (b, a)
                W[key] = W.get(key, 0.0) + float(np.dot(u, v)) / cross / 2
    return W


def relax(U, W, held, iterations=5):
    """Legacy (relax): ``iterations`` conjugate-gradient steps (u and v solved as one system) toward the weighted
    average of the neighbours, from the current UVs; ``held`` UVs stay. Returns the new (n, 2) UVs."""
    U0 = np.asarray(U, float)
    held = np.asarray(held, bool)
    out = U0.copy()
    free = np.flatnonzero(~held)
    if not len(free) or iterations <= 0 or not W:
        return out
    pos = -np.ones(len(U0), int)
    pos[free] = np.arange(len(free))
    m = len(free)
    diag = np.zeros(m)
    rows, cols, vals = [], [], []
    B = np.zeros((m, 2))
    for (a, b), w in W.items():
        for p, q in ((a, b), (b, a)):
            if pos[p] < 0:
                continue
            diag[pos[p]] += w
            if pos[q] >= 0:
                rows.append(pos[p])
                cols.append(pos[q])
                vals.append(-w)
            else:
                B[pos[p]] += w * U0[q]
    rows, cols, vals = np.array(rows, int), np.array(cols, int), np.array(vals, float)

    def apply(X):
        Y = X * diag[:, None]
        if len(vals):
            for c in range(2):
                Y[:, c] += np.bincount(rows, vals * X[cols, c], m)
        return Y

    X = U0[free].copy()
    R = B - apply(X)
    Pd = R.copy()
    rr = float((R * R).sum())
    for _ in range(int(iterations)):
        if rr < 1e-30:
            break
        AP = apply(Pd)
        denom = float((Pd * AP).sum())
        if abs(denom) < 1e-30:
            break
        alpha = rr / denom
        X += alpha * Pd
        R -= alpha * AP
        rr_new = float((R * R).sum())
        Pd = R + (rr_new / rr) * Pd
        rr = rr_new
    out[free] = X
    return out


# --- Unfold, Method Legacy -----------------------------------------------------------------------------------------

_CONFORMAL_STEPS = 20000      # preconditioned conjugate-gradient steps at most (stops at the tolerance)
_CONFORMAL_TOL = 1e-16
_COARSE_FROM = 500            # free UVs from which the solve adds a coarse correction (a big shell converges slowly)
_COARSE_GROUPS = 100          # coarse groups of neighbouring UVs at most (each moves with its own affine map)


def _groups(n, T, free, size):
    """Neighbouring free UVs gathered into groups of about ``size`` (breadth first over the triangle edges): the
    group of every UV (-1 for the others) and the number of groups."""
    adj = [[] for _ in range(n)]
    for a, b, c in T.tolist():
        adj[a] += (b, c)
        adj[b] += (a, c)
        adj[c] += (a, b)
    group = np.full(n, -1)
    k = 0
    for s in np.flatnonzero(free).tolist():
        if group[s] >= 0:
            continue
        group[s] = k
        todo, count = [s], 1
        while todo and count < size:
            nxt = []
            for v in todo:
                for w in adj[v]:
                    if group[w] < 0 and free[w] and count < size:
                        group[w] = k
                        count += 1
                        nxt.append(w)
            todo = nxt
        k += 1
    return group, k


def _coarse(P, T, a, b, mask):
    """The coarse part of the conformal solve's preconditioner: the free UVs in groups of neighbours, each group
    moving U and V by its own affine map of the group's flattened 3D positions, solved exactly (a Galerkin
    correction). Without it the solve needs more steps the bigger the shell is. Returns ``(basis, index, inverse)``:
    per UV the three mode values and the coarse slots of its U, and the inverse coarse matrix."""
    n = len(P)
    free = mask.any(1)
    group, k = _groups(n, T, free, max(64, -(-int(free.sum()) // _COARSE_GROUPS)))
    g = np.where(group >= 0, group, 0)
    fw = free.astype(float)
    cnt = np.maximum(np.bincount(g, fw, k), 1.0)
    centre = np.stack([np.bincount(g, P[:, c] * fw, k) for c in range(3)], 1) / cnt[:, None]
    Q = (P - centre[g]) * fw[:, None]
    C = np.zeros((k, 3, 3))
    np.add.at(C, g, Q[:, :, None] * Q[:, None, :])
    plane = np.linalg.eigh(C)[1][:, :, 1:]                  # each group's two widest 3D directions
    xi = np.einsum("ij,ijk->ik", Q, plane[g])
    size = np.sqrt(np.maximum(np.bincount(g, (xi * xi).sum(1) * fw, k) / cnt, 1e-30))
    xi /= size[g][:, None]
    basis = np.stack([np.ones(n), xi[:, 0], xi[:, 1]], 1) * fw[:, None]
    index = g[:, None] * 6 + np.arange(3)                    # U modes; V modes at index + 3
    mc = 6 * k
    A = np.zeros(mc * mc)
    for s in range(0, len(T), 4000):
        Ts = T[s:s + 4000]
        m = len(Ts)
        bu = basis[Ts] * mask[Ts, 0][:, :, None]
        bv = basis[Ts] * mask[Ts, 1][:, :, None]
        cols = np.concatenate([index[Ts].reshape(m, 9), (index[Ts] + 3).reshape(m, 9)], 1)
        pair = (cols[:, :, None] * mc + cols[:, None, :]).ravel()
        for cu, cv in ((a[s:s + 4000], -b[s:s + 4000]), (b[s:s + 4000], a[s:s + 4000])):
            vals = np.concatenate([(cu[:, :, None] * bu).reshape(m, 9), (cv[:, :, None] * bv).reshape(m, 9)], 1)
            A += np.bincount(pair, (vals[:, :, None] * vals[:, None, :]).ravel(), mc * mc)
    A = A.reshape(mc, mc)
    A += np.eye(mc) * (1e-10 * max(1e-30, float(np.diag(A).max())))
    return basis, index, np.linalg.inv(A)


def legacy_anchor_pins(P, U, polys, start=0):
    """The two UVs Unfold Legacy holds in a shell with nothing else holding it: ``start`` (the shell's first UV, or
    its one held UV) and the neighbour across its longest 3D edge whose UV is not on top of it (the first such
    neighbour of the polygon order when two are equally long)."""
    best, best_len = None, -1.0
    for poly in polys:
        n = len(poly)
        for k, a in enumerate(poly):
            if a != start:
                continue
            for b in (poly[(k + 1) % n], poly[k - 1]):
                if b == start or float(np.abs(U[b] - U[start]).max()) < 1e-12:
                    continue
                d = float(np.linalg.norm(P[b] - P[start]))
                if d > best_len + 1e-9:
                    best, best_len = b, d
    return [start] if best is None else [start, best]


def conformal(P, U, T, held, axis=None):
    """Unfold, Method Legacy: the UVs that are not ``held`` move so that every triangle keeps the angles of its 3D
    shape as closely as possible (least-squares conformal), solved to the end. ``axis`` 0 / 1 moves only U / V (the
    other coordinate stays); a shell with nothing held along that axis keeps the mean of the moving coordinate.
    Returns the new (n, 2) UVs."""
    P = np.asarray(P, float)
    U0 = np.asarray(U, float)
    T = np.asarray(T, int).reshape(-1, 3)
    held = np.asarray(held, bool)
    out = U0.copy()
    if not len(T) or held.all():
        return out
    x, area, ok = _frames(P, T)
    if not ok.any():
        return out
    T, x, area = T[ok], x[ok], area[ok]
    # each triangle's residual sum_j w_j (u_j + i v_j), w_j = (x_l - x_k) / sqrt(2 area) for corner j, (j, k, l) in turn
    xc = x[:, :, 0] + 1j * x[:, :, 1]
    w = (xc[:, _EJ] - xc[:, _EI]) / np.sqrt(2.0 * area)[:, None]
    a, b = w.real, w.imag
    n = len(U0)
    cols = (0, 1) if axis is None else (axis,)
    free = ~held
    mask = np.zeros((n, 2), bool)
    for c in cols:
        mask[:, c] = free

    def resid(Z):
        zu, zv = Z[T, 0], Z[T, 1]
        return (a * zu - b * zv).sum(1), (b * zu + a * zv).sum(1)

    def grad(re, im):
        G = np.zeros((n, 2))
        gu = a * re[:, None] + b * im[:, None]
        gv = -b * re[:, None] + a * im[:, None]
        G[:, 0] = np.bincount(T.ravel(), gu.ravel(), n)
        G[:, 1] = np.bincount(T.ravel(), gv.ravel(), n)
        return G

    def apply(Z):
        return grad(*resid(Z)) * mask

    diag = np.zeros((n, 2))
    d = np.bincount(T.ravel(), (a * a + b * b).ravel(), n)
    diag[:, 0] = diag[:, 1] = d
    diag = np.where(mask & (diag > 1e-30), diag, 1.0)
    coarse = _coarse(P, T, a, b, mask) if int(free.sum()) > _COARSE_FROM else None

    def precondition(R):
        Z = R / diag
        if coarse is not None:
            basis, index, inverse = coarse
            mc = len(inverse)
            rc = (np.bincount(index.ravel(), (basis * R[:, 0:1]).ravel(), mc)
                  + np.bincount((index + 3).ravel(), (basis * R[:, 1:2]).ravel(), mc))
            zc = inverse @ rc
            Z[:, 0] += (basis * zc[index]).sum(1)
            Z[:, 1] += (basis * zc[index + 3]).sum(1)
        return Z * mask

    fixed = np.where(mask, 0.0, U0)
    rhs = -apply(fixed)
    X = np.where(mask, U0, 0.0)
    R = rhs - apply(X)
    Zp = precondition(R)
    Pd = Zp.copy()
    rz = float((R * Zp).sum())
    tol = _CONFORMAL_TOL * max(1.0, float((rhs * rhs).sum()))
    for _ in range(_CONFORMAL_STEPS):
        if float((R * R).sum()) <= tol:
            break
        AP = apply(Pd)
        denom = float((Pd * AP).sum())
        if abs(denom) < 1e-30:
            break
        alpha = rz / denom
        X += alpha * Pd
        R -= alpha * AP
        Zp = precondition(R)
        rz_new = float((R * Zp).sum())
        Pd = Zp + (rz_new / rz) * Pd
        rz = rz_new
    out = np.where(mask, X, U0)
    if axis is not None and not held.any():      # nothing holds the shell along the axis: it keeps its mean there
        out[:, axis] += U0[:, axis].mean() - out[:, axis].mean()
    return out


def rescale_to_3d(P, U, polys, chosen, factor):
    """Unfold Legacy's Rescale: the whole shell is scaled about the middle of its UV bounding box so that its faces
    (``polys``, UV indices) with a ``chosen`` (selected) UV get ``factor`` times their 3D size (UV area = factor^2 x
    3D area; each face's area summed over the fan of triangles from its first corner)."""
    P = np.asarray(P, float)
    U = np.asarray(U, float)
    chosen = np.asarray(chosen, bool)
    fan = np.array([(f[0], f[k], f[k + 1]) for f in polys if chosen[list(f)].any() for k in range(1, len(f) - 1)],
                   int).reshape(-1, 3)
    if not len(fan):
        return U
    a3 = float(np.linalg.norm(np.cross(P[fan[:, 1]] - P[fan[:, 0]], P[fan[:, 2]] - P[fan[:, 0]]), axis=1).sum()) / 2
    a2 = float(np.abs(_uv_signed_areas(U, fan)).sum())
    if a2 < 1e-18 or a3 < 1e-18:
        return U
    k = float(factor) * math.sqrt(a3 / a2)
    c = (U.min(0) + U.max(0)) / 2
    return c + (U - c) * k


# --- Unfold Along U / V -----------------------------------------------------------------------------------------

_ALONG_STEPS = 5000


def unfold_along(P, U, T, k, free):
    """Unfold along one UV axis (``k`` 0 = U, 1 = V): the other coordinate of every UV stays, the free UVs move along
    ``k`` and the held ones stay. Each triangle wants to be an undistorted copy of its 3D shape at the scale its fixed
    coordinate already has there (a strip whose V spans its 3D height gets the full 3D width in U), turned the way
    the shell faces; the solve runs to the end, so a second run changes nothing. A shell with no held UV keeps its
    mean along ``k``. Returns the new coordinate ``k`` of every UV, or None when no triangle has a 3D shape."""
    P = np.asarray(P, float)
    U = np.asarray(U, float)
    T = np.asarray(T, int).reshape(-1, 3)
    free = np.asarray(free, bool)
    if not len(T) or not free.any():
        return None
    x, _area, ok = _frames(P, T)
    if not ok.any():
        return None
    T, x = T[ok], x[ok]
    o = 1 - k
    # gradient of the fixed coordinate in each triangle's plane
    f = U[T, o]
    d1, d2 = f[:, 1] - f[:, 0], f[:, 2] - f[:, 0]
    x1, x2x, x2y = x[:, 1, 0], x[:, 2, 0], x[:, 2, 1]
    gx = d1 / x1
    gy = (d2 - gx * x2x) / x2y
    sign = 1.0 if _uv_signed_areas(U, T).sum() >= 0.0 else -1.0
    # the moving coordinate's gradient: the fixed one turned a quarter (U from V: clockwise, V from U: counter)
    tx, ty = (gy, -gx) if k == 0 else (-gy, gx)
    tx, ty = tx * sign, ty * sign
    w = _cotangents(x, exact=True)
    n = len(U)
    B = np.zeros((n, 2))
    for e in range(3):
        dx = x[:, _EI[e]] - x[:, _EJ[e]]
        t = w[:, e] * (tx * dx[:, 0] + ty * dx[:, 1])
        B[:, 0] += np.bincount(T[:, _EI[e]], t, n) - np.bincount(T[:, _EJ[e]], t, n)
    X0 = np.zeros((n, 2))
    X0[:, 0] = U[:, k]
    X = _System(T, w, free, n).solve(B, X0, _ALONG_STEPS)
    out = X[:, 0]
    if free.all():
        out = out + (U[:, k].mean() - out.mean())
    return out
