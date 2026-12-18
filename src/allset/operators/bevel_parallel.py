# SPDX-License-Identifier: GPL-3.0-or-later
"""Edit Mesh > Bevel, Force Parallel (polyBevel3): each side of a bevelled edge's new band runs parallel to that edge,
like Maya: the band's two side points at the edge's ends end up at the same distance from the edge.

- Each side takes the larger of its two end distances.
- A side point on one band side slides along its own bevel direction (from the old vertex) to that distance; a
  point on the sides of two bevelled edges goes where the two side lines meet.
- Everything is worked out from the plain bevel's positions in one pass, so the order of the edges doesn't matter.
- A point where bands meet (Merge Vertices joins it to another new point) stays. The width itself stays the kit's
  (Fraction / Offset); only the distances of the band's sides change.
- Chamfer off (square profile): the profile points between a moved end and the old corner keep their share of that
  line.
"""

from mathutils import kdtree

from .bevel_width import ZERO


def record(edges, flay):
    """Before the bevel: {tag: (end a position, end b position, end a vertex index, end b vertex index, (face source id
    of side 0, side 1))} for every bevelled edge between two faces (tag = its place in ``edges`` + 1, as on the
    bevel's edge layer)."""
    info = {}
    for i, e in enumerate(edges):
        fs = tuple(f[flay] for f in e.link_faces)
        if len(fs) != 2 or fs[0] == fs[1]:
            continue
        a, b = e.verts
        info[i + 1] = (a.co.copy(), b.co.copy(), a.index, b.index, fs)
    return info


def _off(p, origin, unit):
    """``p``'s offset from the line (origin, unit) at right angles to it."""
    o = p - origin
    return o - unit * o.dot(unit)


def _meet(p1, d1, p2, d2):
    """Where two lines come closest (the middle of their closest points); None when parallel."""
    w = p1 - p2
    a, b, c = d1.dot(d1), d1.dot(d2), d2.dot(d2)
    den = a * c - b * b
    if abs(den) <= 1e-12 * max(a * c, ZERO):
        return None
    d, e = d1.dot(w), d2.dot(w)
    s = (b * e - c * d) / den
    t = (a * e - b * d) / den
    return (p1 + d1 * s + p2 + d2 * t) * 0.5


def _sides(bm, elay, flay, strip, info):
    """{(tag, side): (point at end a, point at end b)} from each band's two outer edges (side 0 / 1 = the edge's face
    that the outer edge borders)."""
    out = {}
    for e in bm.edges:
        tag = e[elay]
        if not tag or tag not in info:
            continue
        a_co, b_co, _ia, _ib, faces = info[tag]
        outer = [f for f in e.link_faces if f not in strip]
        if len(outer) != 1 or outer[0][flay] not in faces:
            continue
        axis = b_co - a_co
        if axis.length <= ZERO:
            continue
        p, q = sorted(e.verts, key=lambda v: (v.co - a_co).dot(axis))
        if (q.co - p.co).dot(axis) <= 0.0:
            continue
        out[(tag, faces.index(outer[0][flay]))] = (p, q)
    return out


def apply(bm, elay, flay, strip, info, square_chains=None, made=(), meet=0.0):
    """Force Parallel on the bevel's result (``strip`` = the faces the bevel made; the bands' outer edges carry
    ``elay`` = tag). Moves the band side points; returns the moved vertices. A point within ``meet`` of another of the
    ``made`` vertices (where bands meet and Merge Vertices joins them) stays."""
    sides = _sides(bm, elay, flay, strip, info)
    if not sides:
        return []
    made = [v for v in made if v.is_valid]
    stay = set()
    if meet > 0.0 and made:
        tree = kdtree.KDTree(len(made))
        for i, v in enumerate(made):
            tree.insert(v.co, i)
        tree.balance()
        stay = {v for pq in sides.values() for v in pq if len(tree.find_range(v.co, meet)) > 1}
    # each side point: its old vertex and the side lines it lies on (point on the line, direction)
    hub = {}
    lines = {}
    for (tag, _side), (p, q) in sides.items():
        a_co, b_co, _ia, _ib, _faces = info[tag]
        unit = (b_co - a_co).normalized()
        op, oq = _off(p.co, a_co, unit), _off(q.co, a_co, unit)
        dist = max(op.length, oq.length)
        for v, o, h in ((p, op, a_co), (q, oq, b_co)):
            hub.setdefault(v, h)
            if o.length > ZERO:
                lines.setdefault(v, []).append((a_co + o.normalized() * dist, unit, dist / o.length))
    new = {}
    for v, ls in lines.items():
        if v in stay:
            continue
        if len(ls) == 1:
            # the old vertex is on the edge's line, so the distance grows with the slide: scale the slide
            new[v] = hub[v] + (v.co - hub[v]) * ls[0][2]
            continue
        (p1, d1, _s1), (p2, d2, _s2) = ls[0], ls[1]
        q = _meet(p1, d1, p2, d2)
        if q is not None:
            new[v] = q
    old = {}
    moved = []
    for v, co in new.items():
        if (co - v.co).length > 1e-7:
            old[v] = v.co.copy()
            v.co = co
            moved.append(v)
    for chain, corner in (square_chains or ()):
        end = chain[0]
        if end not in old:
            continue
        before = old[end] - corner
        if before.length <= ZERO:
            continue
        after = end.co - corner
        for v in chain[1:]:
            f = (v.co - corner).dot(before) / before.length_squared
            v.co = corner + after * f
    return moved
