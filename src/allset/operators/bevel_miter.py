# SPDX-License-Identifier: GPL-3.0-or-later
"""Edit Mesh > Bevel, Mitering (polyBevel3): the shape where exactly two bevelled edges turn in one flat surface, with
one face on the inner side of the turn and two or more unbevelled edges on the outer side. Like Maya:

- Auto and Uniform: both corners sharp: the inner corner I and the outer corner O (W from both edges' lines), the
  profile between them a straight line (Blender's own bevel).
- Patch: the corner is the parallelogram I, P1, O, P3 (P1 = I + 2 W across the first edge, P3 across the second), cut
  into Segments x Segments quads. Each edge's strip ends on the side from I to its own point (P1 / P3); the outer
  faces get the two outer sides.
- Radial: the same two sides from I, then an arc of radius 2 W about I from P1 to P3 in Segments equal angle steps; O
  stays, with a face between the arc and O; the three-sided patch inside is filled like a corner patch.
- None: no outer corner: each edge's outer line ends where it meets the next unbevelled edge (Q1, Q3), each strip's
  end runs straight from I to it, and an arc about the old vertex joins Q1 and Q3; a three-sided patch fills it.

Everywhere else (three or more bevelled edges at a vertex, a turn on a bent surface) the modes give the same shape.
``turns`` reads the vertices before the bevel runs; ``apply`` rebuilds them afterwards in ``bevel_maya``.
"""

import math

from mathutils import Vector

from .. import i18n

from .bevel_corners import _fan
from .bevel_width import ZERO

AUTO, UNIFORM, PATCH, RADIAL, NONE = range(5)
MITERING = ("Auto", "Uniform", i18n.mark("Patch"), "Radial", "None")
MITER_ALONG = ("Auto", "Center", "Edge", i18n.mark("Hard Edge"))
FLAT = 1e-5        # face normals at the vertex this close count as one flat surface


def turns(edges):
    """Flat two-edge turns: [{v0, n, d1, d2, u1, u2, gap}] with ``d1`` / ``d2`` the unit directions of the two
    bevelled edges from the vertex, ``u1`` / ``u2`` the unbevelled edges next to them on the outer side and ``gap``
    the number of unbevelled edges there."""
    sel = set(edges)
    out = []
    for v in {x for e in edges for x in e.verts}:
        mine = [e for e in v.link_edges if e in sel]
        if len(mine) != 2:
            continue
        fan = _fan(v)
        if fan is None:
            continue
        normals = []
        for _e, f in fan:
            f.normal_update()
            normals.append(f.normal.copy())
        if any(n.dot(normals[0]) < 1.0 - FLAT for n in normals):
            continue
        k = len(fan)
        at = [i for i, (e, _f) in enumerate(fan) if e in sel]
        # the inner side: no unbevelled edge between the two (one face); the outer side: two or more
        a, b = at
        ab = (b - a) % k - 1           # unbevelled edges going from a to b
        ba = (a - b) % k - 1
        if ab == 0 and ba >= 2:
            first, second, outer = fan[b][0], fan[a][0], [fan[(b + 1 + i) % k][0] for i in range(ba)]
        elif ba == 0 and ab >= 2:
            first, second, outer = fan[a][0], fan[b][0], [fan[(a + 1 + i) % k][0] for i in range(ab)]
        else:
            continue
        d1 = first.other_vert(v).co - v.co
        d2 = second.other_vert(v).co - v.co
        u1 = outer[0].other_vert(v).co - v.co
        u2 = outer[-1].other_vert(v).co - v.co
        if min(d1.length, d2.length, u1.length, u2.length) <= ZERO:
            continue
        d1.normalize()
        d2.normalize()
        angle = d1.angle(d2, 0.0)
        if not 0.05 < angle < math.pi - 0.05:
            continue
        out.append({"v0": v.co.copy(), "n": normals[0], "d1": d1, "d2": d2, "u1": u1.normalized(),
                    "u2": u2.normalized(), "gap": len(outer)})
    return out


def _solve(v0, a, wa, b, wb):
    """The point p in the plane of unit in-plane vectors ``a`` and ``b`` (not parallel) with (p - v0).a = wa and
    (p - v0).b = wb."""
    ab = a.dot(b)
    den = 1.0 - ab * ab
    x = (wa - ab * wb) / den
    y = (wb - ab * wa) / den
    return v0 + a * x + b * y


def _meet(p, d, q, e):
    """Where the line p + t d meets the line q + s e (in their plane), or None."""
    m00, m01, m11 = d.dot(d), -d.dot(e), e.dot(e)
    r = q - p
    r0, r1 = d.dot(r), -e.dot(r)
    det = m00 * m11 - m01 * m01
    if abs(det) <= 1e-12:
        return None
    return p + d * ((r0 * m11 - m01 * r1) / det)


def _arc(centre, a, b, n):
    """``n`` - 1 points between ``a`` and ``b`` on the arc about ``centre`` (equal angle steps, the radius going over
    linearly)."""
    ua, ub = a - centre, b - centre
    ra, rb = ua.length, ub.length
    if ra <= ZERO or rb <= ZERO:
        return [a.lerp(b, k / n) for k in range(1, n)]
    ua, ub = ua / ra, ub / rb
    phi = ua.angle(ub, 0.0)
    out = []
    for k in range(1, n):
        t = k / n
        if phi <= 1e-9:
            u = ua
        else:
            u = (ua * math.sin((1 - t) * phi) + ub * math.sin(t * phi)) / math.sin(phi)
        out.append(centre + u.normalized() * (ra + (rb - ra) * t))
    return out


def _line(a, b, n):
    return [a.lerp(b, k / n) for k in range(1, n)]


def _nearest(verts, p, tol):
    best = min(verts, key=lambda x: (x.co - p).length_squared, default=None)
    return best if best is not None and (best.co - p).length <= tol else None


def _rebuild(bm, f, verts, interp=None):
    """Face ``f`` again with the vertex list ``verts`` (its loops' data kept for the vertices it had; new vertices
    get the data interpolated in ``interp`` (default ``f``)). Returns the new face; ``f`` is removed."""
    old = {lp.vert: lp for lp in f.loops}
    g = bm.faces.new(verts, f)
    for lp in g.loops:
        if lp.vert in old:
            lp.copy_from(old[lp.vert])
        else:
            lp.copy_from_face_interp(interp if interp is not None else f)
    bm.faces.remove(f)
    return g


def _new_face(bm, verts, example, normal, interp):
    if (verts[1].co - verts[0].co).cross(verts[2].co - verts[0].co).dot(normal) < 0.0:
        verts = list(reversed(verts))
    g = bm.faces.new(verts, example)
    for lp in g.loops:
        lp.copy_from_face_interp(interp)
    return g


def _tri_patch(bm, sides, n, example, normal, interp):
    """Fill the three-sided hole whose sides are vertex lists ``sides`` (each n + 1 long, side k ending where side
    k + 1 starts) with rings of quads (a triangle in the middle for an odd n, one inner vertex for an even one). The
    inner vertices are relaxed to the mean of their neighbours. Returns (new faces, new vertices)."""
    ring = [v for s in sides for v in s[:-1]]
    faces, made = [], []
    links = {}

    def link(a, b):
        links.setdefault(a, set()).add(b)
        links.setdefault(b, set()).add(a)

    m = n
    while m >= 1:
        if m == 1:
            faces.append(_new_face(bm, ring, example, normal, interp))
            break
        if m == 2:
            c = bm.verts.new(sum((v.co for v in ring), Vector()) / len(ring))
            made.append(c)
            for i in range(3):
                q = [ring[(2 * i - 1) % 6], ring[2 * i], ring[2 * i + 1], c]
                faces.append(_new_face(bm, q, example, normal, interp))
                link(c, ring[(2 * i - 1) % 6])
                link(c, ring[2 * i + 1])
            break
        # the next ring: one vertex per ring vertex except the two ends of each side
        inner_m = m - 2
        centre = sum((v.co for v in ring), Vector()) / len(ring)
        inner = []
        for i in range(3):
            for j in range(inner_m):
                src = ring[i * m + 1 + j] if j else ring[i * m]
                x = bm.verts.new(src.co.lerp(centre, 0.5))
                inner.append(x)
                made.append(x)
        for i in range(3):
            k0 = i * m                         # the corner on the outer ring
            ki = i * inner_m                   # its vertex on the inner ring
            q = [ring[(k0 - 1) % len(ring)], ring[k0], ring[k0 + 1], inner[ki]]
            faces.append(_new_face(bm, q, example, normal, interp))
            link(inner[ki], ring[(k0 - 1) % len(ring)])
            link(inner[ki], ring[k0 + 1])
            for j in range(1, m - 1):
                a, b = ring[k0 + j], ring[(k0 + j + 1) % len(ring)]
                ia, ib = inner[ki + j - 1], inner[(ki + j) % len(inner)]
                faces.append(_new_face(bm, [a, b, ib, ia], example, normal, interp))
                link(ia, a)
                link(ib, b)
        for i in range(len(inner)):
            link(inner[i], inner[(i + 1) % len(inner)])
        ring = inner
        m = inner_m
    for _ in range(200):
        moved = 0.0
        for v in made:
            nb = links.get(v)
            if nb:
                p = sum((x.co for x in nb), Vector()) / len(nb)
                moved = max(moved, (p - v.co).length)
                v.co = p
        if moved < 1e-9:
            break
    return faces, made


def apply(bm, found, mode, segments, w, made):
    """Rebuild each flat turn of ``found`` (``turns``) for Mitering ``mode`` after the bevel (width ``w``, Segments
    ``segments``). ``made`` = the vertices the bevel made. Returns (vertices removed, vertices added, faces added)."""
    if mode not in (PATCH, RADIAL, NONE) or not found or w <= 0.0:
        return set(), [], []
    n = max(1, int(segments))
    tol = 1e-4 + 1e-3 * w
    removed, added, new_faces = set(), [], []
    for t in found:
        if mode == NONE and t["gap"] != 2:
            continue
        pool = [v for v in made if v.is_valid and v not in removed]
        v0, normal, d1, d2 = t["v0"], t["n"], t["d1"], t["d2"]
        o1 = normal.cross(d1).normalized()
        if o1.dot(d2) > 0.0:
            o1.negate()
        o2 = normal.cross(d2).normalized()
        if o2.dot(d1) > 0.0:
            o2.negate()
        p_i = _solve(v0, o1, -w, o2, -w)
        p_o = _solve(v0, o1, w, o2, w)
        corner_i, corner_o = _nearest(pool, p_i, tol), _nearest(pool, p_o, tol)
        if corner_i is None or corner_o is None:
            continue
        chain = [corner_i] + [_nearest(pool, p, tol) for p in _line(p_i, p_o, n)] + [corner_o]
        if any(c is None for c in chain) or len(set(chain)) != len(chain):
            continue
        # the strip faces on each side of the profile I -> O
        side1, side2 = {}, {}
        ok = True
        for k in range(n):
            e = next((x for x in chain[k].link_edges if x.other_vert(chain[k]) is chain[k + 1]), None)
            if e is None or len(e.link_faces) != 2:
                ok = False
                break
            for f in e.link_faces:
                c = f.calc_center_median()
                (side1 if (c - v0).dot(d1 - d2) > 0.0 else side2)[k] = f
        if not ok or len(side1) != n or len(side2) != n:
            continue
        strip_faces = set(side1.values()) | set(side2.values())
        strip1 = {v for f in side1.values() for v in f.verts}
        strip2 = {v for f in side2.values() for v in f.verts}
        outer = [f for f in corner_o.link_faces if f not in strip_faces]
        fa = fc = None
        fb = []
        for f in outer:
            lp = next(x for x in f.loops if x.vert is corner_o)
            near = {lp.link_loop_prev.vert, lp.link_loop_next.vert}
            if near & (strip1 - set(chain)):
                fa = f
            elif near & (strip2 - set(chain)):
                fc = f
            else:
                fb.append(f)
        if fa is None or fc is None or (mode == NONE and len(fb) != 1):
            continue
        inner_face = next((f for f in corner_i.link_faces if f not in strip_faces), None)

        def vert(p):
            x = bm.verts.new(p)
            added.append(x)
            return x

        if mode == NONE:
            q1 = _meet(v0 + o1 * w, d1, v0, t["u1"])
            q3 = _meet(v0 + o2 * w, d2, v0, t["u2"])
            if q1 is None or q3 is None:
                continue
            end1, end3 = vert(q1), vert(q3)
        else:
            end1, end3 = vert(p_i + o1 * (2.0 * w)), vert(p_i + o2 * (2.0 * w))
        chain1 = [corner_i] + [vert(p) for p in _line(p_i, end1.co, n)] + [end1]
        chain2 = [corner_i] + [vert(p) for p in _line(p_i, end3.co, n)] + [end3]
        # the strips end on their own profile now
        for side, mine in ((side1, chain1), (side2, chain2)):
            swap = {chain[k]: mine[k] for k in range(1, n + 1)}
            for f in list(side.values()):
                new = _rebuild(bm, f, [swap.get(v, v) for v in f.verts])
                for k in list(side):
                    if side[k] is f:
                        side[k] = new
        example = next(iter(side1.values()))
        if inner_face is None:
            inner_face = example

        def splice(f, at, seq, anchor):
            """Face ``f`` with vertex ``at`` replaced by ``seq``, whose first vertex comes next to ``anchor``."""
            vs = list(f.verts)
            i = vs.index(at)
            if vs[i - 1] is not anchor:
                seq = list(reversed(seq))
            return _rebuild(bm, f, vs[:i] + list(seq) + vs[i + 1:])

        def beside(f, pick):
            lp = next(x for x in f.loops if x.vert is corner_o)
            return next((x for x in (lp.link_loop_prev.vert, lp.link_loop_next.vert) if pick(x)), None)

        r1 = beside(fa, lambda x: x in strip1)
        r3 = beside(fc, lambda x: x in strip2)
        far1 = beside(fa, lambda x: x not in strip1)
        wire = {e for v in chain for e in v.link_edges}
        if mode == PATCH:
            s1 = [vert(p) for p in _line(end1.co, p_o, n)]
            s3 = [vert(p) for p in _line(end3.co, p_o, n)]
            splice(fa, corner_o, [end1] + s1 + [corner_o], r1)
            splice(fc, corner_o, [end3] + s3 + [corner_o], r3)
            grid = [[None] * (n + 1) for _ in range(n + 1)]
            for i in range(n + 1):
                grid[i][0] = chain1[i]
                grid[0][i] = chain2[i]
                grid[n][i] = ([end1] + s1 + [corner_o])[i]
                grid[i][n] = ([end3] + s3 + [corner_o])[i]
            for i in range(1, n):
                for j in range(1, n):
                    grid[i][j] = vert(p_i + (end1.co - p_i) * (i / n) + (end3.co - p_i) * (j / n))
            for i in range(n):
                for j in range(n):
                    q = [grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]]
                    new_faces.append(_new_face(bm, q, example, normal, inner_face))
        elif mode == RADIAL:
            arc = [vert(p) for p in _arc(p_i, end1.co, end3.co, n)]
            splice(fa, corner_o, [end1, corner_o], r1)
            splice(fc, corner_o, [end3, corner_o], r3)
            new_faces.append(_new_face(bm, [corner_o, end1] + arc + [end3], example, normal, inner_face))
            faces, inner = _tri_patch(bm, [chain1, [end1] + arc + [end3], list(reversed(chain2))], n, example,
                                      normal, inner_face)
            new_faces += faces
            added += inner
        else:
            arc = [vert(p) for p in _arc(v0, end1.co, end3.co, n)]
            splice(fa, corner_o, [end1], r1)
            splice(fc, corner_o, [end3], r3)
            splice(fb[0], corner_o, [end1] + arc + [end3], far1)
            faces, inner = _tri_patch(bm, [chain1, [end1] + arc + [end3], list(reversed(chain2))], n, example,
                                      normal, inner_face)
            new_faces += faces
            added += inner
            removed.add(corner_o)
        removed.update(chain[1:-1])
        for e in wire:
            if e.is_valid and not e.link_faces:
                bm.edges.remove(e)
        for v in [v for v in removed if v.is_valid and not v.link_faces]:
            bm.verts.remove(v)
    for f in new_faces:
        if f.is_valid:
            f.normal_update()
    return removed, [v for v in added if v.is_valid], [f for f in new_faces if f.is_valid]
