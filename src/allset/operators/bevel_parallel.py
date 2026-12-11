# SPDX-License-Identifier: GPL-3.0-or-later
"""Edit Mesh > Bevel, Force Parallel (polyBevel3): the two new points at each end of a bevelled edge on the same
side are put at the same distance from that edge, so the sides of the new band run parallel to the bevelled edge,
like Maya.

- The new points belong to the bevelled vertex they were made from (a joint). Joints are taken one at a time: the one
  with the fewest point sides not yet matched goes first (ties: the order the selected edges reach the joints,
  ascending edge id, ends by ascending vertex id). All of its points count as matched; across each of its bevelled
  edges the far end's points on the same side are scaled along their slide (from the old vertex) to the near
  end's distance and count as matched on that side. With Chamfer on, a point is only scaled when the two distances
  are within 10 times of each other.
- A point asked to move a second time (it sits between two bevelled edges): where those edges share a face it goes
  where the two parallel lines meet in that face, elsewhere the two scales are averaged.
- A matched point between this edge and a further bevelled edge at the far end carries the match on across that
  edge.
- A point where bands meet (Merge Vertices joins it to another new point) stays. The width itself stays the kit's
  (Fraction / Offset); only the distances of the band's sides change.
- Segments > 1 with Chamfer on: the profiles are made afterwards from the moved ends. Chamfer off (square profile):
  the profile points between a moved end and the old corner keep their share of that line.
"""

import math

from mathutils import kdtree

from .bevel_width import ZERO

RATIO = 10.0          # Chamfer on: distances more than this many times apart aren't matched


def record(edges, flay, ids=None):
    """Before the bevel: (info, joint order, joints, rings). info = {tag: (end a co, end b co, end a vertex index,
    end b vertex index, (face source id of side 0, side 1))} for every bevelled edge (tag = its place in ``edges`` +
    1, as on the bevel's edge layer); joints = {vertex index: (old position, number of its new points that sit
    beside no bevelled edge)}; rings = {vertex index: [(tag or None, far end position, source id of the face after
    it)]}, the joint's edges in turn (``_ring``)."""
    sel = set(edges)
    info = {}
    order = []
    seen = set()
    ranked = sorted(range(len(edges)), key=lambda i: ids.get(edges[i], edges[i].index) if ids else edges[i].index)
    for i in ranked:
        e = edges[i]
        a, b = sorted(e.verts, key=lambda v: v.index)
        for v in (a, b):
            if v.index not in seen:
                seen.add(v.index)
                order.append(v.index)
    hubs = {}
    for i, e in enumerate(edges):
        a, b = sorted(e.verts, key=lambda v: v.index)
        fs = [f[flay] for f in e.link_faces]
        if len(fs) != 2:
            continue
        info[i + 1] = (a.co.copy(), b.co.copy(), a.index, b.index, tuple(fs))
        for v in (a, b):
            if v.index not in hubs:
                k = sum(1 for x in v.link_edges if x in sel)
                # a chain end has a point on each of its other edges: those beyond the two beside the edge
                hubs[v.index] = (v.co.copy(), max(0, len(v.link_edges) - 3) if k == 1 else 0)
    tags = {e: i + 1 for i, e in enumerate(edges) if (i + 1) in info}
    rings = {}
    for e in edges:
        for v in e.verts:
            if v.index in hubs and v.index not in rings:
                rings[v.index] = _ring(v, tags, flay, ids)
    return info, order, hubs, rings


def _ring(v, tags, flay, ids):
    """The edges round ``v`` in turn, like Maya: from the edge with the highest edge id (on a border, the border edge
    that leaves ``v`` along its face), each next edge is the one that enters ``v`` in the face the current one leaves
    it by. Returns [(tag or None, far end position, source id of the face after the edge)], [] when the fan breaks."""
    def key(e):
        return ids.get(e, e.index) if ids else e.index

    border = [e for e in v.link_edges if len(e.link_faces) == 1]
    start = None
    for e in border:
        if any(lp.vert == v for lp in e.link_loops):
            start = e
            break
    if start is None:
        start = max(v.link_edges, key=key, default=None)
    out = []
    cur = start
    for _ in range(len(v.link_edges)):
        if cur is None:
            return []
        lp = next((x for x in cur.link_loops if x.vert == v), None)
        out.append((tags.get(cur), cur.other_vert(v).co.copy(), lp.face[flay] if lp is not None else None))
        if lp is None:
            break
        cur = lp.link_loop_prev.edge
        if cur is start:
            break
    return out


def _dist(p, line_a, unit):
    off = p - line_a
    return (off - unit * off.dot(unit)).length


def _meet(p1, d1, p2, d2):
    """Where two lines come closest (the middle of their closest points); None when parallel."""
    w = p1 - p2
    a, b, c = d1.dot(d1), d1.dot(d2), d2.dot(d2)
    den = a * c - b * b
    if abs(den) <= 1e-12:
        return None
    d, e = d1.dot(w), d2.dot(w)
    s = (b * e - c * d) / den
    t = (a * e - b * d) / den
    return (p1 + d1 * s + p2 + d2 * t) * 0.5


def _tracks(j, ring, pair, info):
    """The joint's points and bevelled edges in turn, like Maya's: [('E', tag) | ('P', vertex or None)]. One
    bevelled edge: a point on every other edge (those beside the bevelled edge are its band's corners), from the
    ring's start; two or more: one point between each two bevelled edges, from the first bevelled edge."""
    n = len(ring)
    bev = [i for i, r in enumerate(ring) if r[0] is not None]

    def corner(tag, face):
        sides = info[tag][4]
        return pair.get((tag, j, sides.index(face))) if face in sides else None

    out = []
    if len(bev) == 1:
        b = bev[0]
        tag = ring[b][0]
        for i, (t, _far, face) in enumerate(ring):
            if t is not None:
                out.append(('E', t))
            elif i == (b + 1) % n:
                out.append(('P', corner(tag, ring[b][2])))
            elif i == (b - 1) % n:
                out.append(('P', corner(tag, face)))
            else:
                out.append(('P', None))
        return out
    first = bev[0]
    for k in range(n):
        i = (first + k) % n
        tag = ring[i][0]
        if tag is not None:
            out.append(('E', tag))
            out.append(('P', corner(tag, ring[i][2])))
    return out


def _angle(a, b):
    if a.length <= ZERO or b.length <= ZERO:
        return math.pi
    return a.angle(b)


def _closest(p, d, q, e):
    """The point on line (p, d) closest to line (q, e); None when parallel."""
    w = p - q
    a, b, c = d.dot(d), d.dot(e), e.dot(e)
    den = a * c - b * b
    if abs(den) <= 1e-12:
        return None
    return p + d * ((b * e.dot(w) - c * d.dot(w)) / den)


def _spread_all(joints, hubs, rings, info, pair, met, state, vec, point, request):
    """Chamfer off, like Maya: one point at a time. The joint with the fewest unmatched point sides marks its first
    point not matched on both sides and spreads: across the next bevelled edge a point between two bevelled edges
    takes the distance its neighbour has from the edge before (their lines meet on the edge between), then the
    match carries across the joint's bevelled edges without the 10 times limit."""
    tracks = {j: _tracks(j, rings[j], pair, info) for j in joints if rings.get(j)}
    joints = [j for j in joints if j in tracks]
    marks = {(j, i): [False, False] for j in joints for i, t in enumerate(tracks[j]) if t[0] == 'P'}
    edge_at = {(j, t[1]): i for j in joints for i, t in enumerate(tracks[j]) if t[0] == 'E'}

    def tr(j, i):
        ts = tracks[j]
        return ts[i % len(ts)]

    def far_of(j, tag):
        a_co, b_co, ia, _ib, _s = info[tag]
        return b_co if j == ia else a_co

    def other(j, tag):
        return info[tag][3] if j == info[tag][2] else info[tag][2]

    def match(dst_j, di, src_j, si, side, unit):
        dt, st_ = tr(dst_j, di), tr(src_j, si)
        if dt[0] != 'P' or st_[0] != 'P':
            return False
        dst, src = dt[1], st_[1]
        dm, sm = marks[(dst_j, di % len(tracks[dst_j]))], marks[(src_j, si % len(tracks[src_j]))]
        if side == 1 and not (sm[0] and not dm[1]):
            return False
        if side == 0 and not (sm[1] and not dm[0]):
            return False
        if dst is None or src is None or dst in met or dst not in state or src not in state:
            return False
        a_co = hubs[src_j][0]
        d_src = _dist(point(src), a_co, unit)
        d_dst = _dist(point(dst), a_co, unit)
        if d_dst <= ZERO:
            return False
        request(dst, d_src / d_dst, (point(src), unit))
        dm[1 if side == 1 else 0] = True
        spread(dst_j, di % len(tracks[dst_j]), 1)
        return True

    def carry_across(j2, j1, i, depth):
        tag = tr(j1, i)[1]
        k = edge_at.get((j2, tag))
        if k is None or depth > 4 * len(info) + 8:
            return
        unit = (hubs[j2][0] - hubs[j1][0])
        if unit.length <= ZERO:
            return
        unit.normalize()
        if match(j2, k - 1, j1, i + 1, 1, unit):
            carry_if_edge(j2, k - 2, depth + 1)
        if match(j2, k + 1, j1, i - 1, 0, unit):
            carry_if_edge(j2, k + 2, depth + 1)

    def carry_if_edge(j, i, depth):
        t = tr(j, i)
        if t[0] == 'E':
            carry_across(other(j, t[1]), j, i % len(tracks[j]), depth)

    def spread(j, i, mode, depth=0):
        if mode == 1:
            spread(j, i, 0, depth)
        st = 1 if mode == 1 else -1
        ea, em, eb, t1, t2 = tr(j, i - st), tr(j, i + st), tr(j, i + 3 * st), tr(j, i), tr(j, i + 2 * st)
        ok = ea[0] == em[0] == eb[0] == 'E' and t1[0] == t2[0] == 'P'
        if ok:
            m1, m2 = marks[(j, i % len(tracks[j]))], marks[(j, (i + 2 * st) % len(tracks[j]))]
            ok = (m1[1] and not m2[0]) if mode == 0 else (m1[0] and not m2[1])
        if ok and t1[1] in state and t2[1] in state and t2[1] not in met:
            c = hubs[j][0]
            va, vm, vb = far_of(j, ea[1]) - c, far_of(j, em[1]) - c, far_of(j, eb[1]) - c
            d1, d2 = vec(t1[1]), vec(t2[1])
            if (min(va.length, vm.length, vb.length) > ZERO
                    and _angle(vm, d1) + _angle(va, d1) <= 3.1415 and _angle(vm, d2) + _angle(vb, d2) <= 3.1415):
                q1 = _closest(point(t1[1]), va, c, vm)
                q2 = _closest(q1, vb, c, d2) if q1 is not None else None
                base = state[t2[1]][1].length
                if q2 is not None and base > ZERO and (q2 - c).length > ZERO:
                    request(t2[1], (q2 - c).length / base, (q1, vb.normalized()))
                    m2[0 if mode == 0 else 1] = True
        if mode == 1:
            for x, t in enumerate(tracks[j]):
                if t[0] == 'E':
                    carry_across(other(j, t[1]), j, x, depth)

    def count(j):
        return sum((not m[0]) + (not m[1]) for (jj, _i), m in marks.items() if jj == j)

    for _ in range(4 * len(marks) + 4):
        best = None
        for j in joints:
            n = count(j)
            if n and (best is None or n < best[0]):
                best = (n, j)
        if best is None:
            break
        j = best[1]
        i = next(i for i, t in enumerate(tracks[j]) if t[0] == 'P' and not all(marks[(j, i)]))
        marks[(j, i)][0] = marks[(j, i)][1] = True
        spread(j, i, 1)


def apply(bm, elay, flay, strip, info, order, hubs, rings=None, chamfer=True, square_chains=None, made=(),
          meet=0.0):
    """Force Parallel on the bevel's result (``strip`` = the faces the bevel made, the strip's outer edges carry
    ``elay`` = tag). Moves the band side points; returns the moved vertices. A point within ``meet`` of another of
    the ``made`` vertices (where bands meet and Merge Vertices joins them) stays."""
    # pair points: (tag, joint, side) -> vertex, from each tag's two outer strip edges
    pair = {}
    for e in bm.edges:
        tag = e[elay]
        if not tag or tag not in info:
            continue
        a_co, b_co, ia, ib, sides = info[tag]
        outer = [f for f in e.link_faces if f not in strip]
        if len(outer) != 1 or outer[0][flay] not in sides:
            continue
        side = sides.index(outer[0][flay])
        if sides[0] == sides[1]:
            continue
        unit = b_co - a_co
        if unit.length <= ZERO:
            continue
        unit.normalize()
        # the outer edge's end nearer end a along the edge belongs to a (at Fraction 1 both can sit past the middle)
        va, vb = sorted(e.verts, key=lambda v: (v.co - a_co).dot(unit))
        run = vb.co - va.co
        if run.dot(unit) < 0.5 * run.length:
            continue        # an outer edge far off the edge's direction (bands overlapping at a large width)
        pair[(tag, ia, side)] = va
        pair[(tag, ib, side)] = vb
    if not pair:
        return []
    made = [v for v in made if v.is_valid]
    tree = kdtree.KDTree(len(made))
    for i, v in enumerate(made):
        tree.insert(v.co, i)
    tree.balance()
    met = {v for v in pair.values() if meet > 0.0 and len(tree.find_range(v.co, meet)) > 1}
    # each point's slots: the bevelled edges it sits beside at its joint (a point beside one edge: one more slot)
    slots = {}          # (joint, vertex) -> list of slot keys
    for (tag, j, _side), v in pair.items():
        slots.setdefault((j, v), []).append(tag)
    for key, s in slots.items():
        if len(s) == 1:
            s.append(None)
    marked = set()      # (joint, vertex, slot)
    done_extra = set()  # joints whose other points are matched
    state = {}          # vertex -> [hub co, base vector, scale, line (point, dir), tags]
    for (j, v), s in slots.items():
        state[v] = [hubs[j][0], v.co - hubs[j][0], 0.0, None, [x for x in s if x is not None]]

    def vec(v):
        st = state[v]
        return st[1] * (st[2] if st[2] else 1.0)

    def point(v):
        return state[v][0] + vec(v)

    def count(j):
        n = sum(1 for (jj, v), s in slots.items() if jj == j for x in s if (j, v, x) not in marked)
        return n + (0 if j in done_extra else 2 * hubs[j][1])

    def share_face(t1, t2):
        f1 = set(info[t1][4])
        return bool(f1 & set(info[t2][4]))

    def request(v, s, line):
        st = state[v]
        if not st[2]:
            st[2], st[3] = s, line
            return
        r = max(st[2] / s, s / st[2])
        if r < 1.001:
            return
        tags = st[4]
        if len(tags) == 2 and share_face(*tags):
            q = _meet(st[3][0], st[3][1], line[0], line[1])
            if q is not None and st[1].length > ZERO:
                d = q - st[0]
                st[1] = d.normalized() * st[1].length if d.length > ZERO else st[1]
                st[2] = d.length / st[1].length if d.length > ZERO else st[2]
                st[3] = line
            return
        st[2] = (st[2] + s) / 2.0

    def match(dst_j, dst, src_j, src, tag):
        if (dst is None or src is None or dst in met or (src_j, src, tag) not in marked
                or (dst_j, dst, tag) in marked):
            return False
        a_co, b_co = info[tag][0], info[tag][1]
        unit = (b_co - a_co).normalized()
        d_src = _dist(point(src), a_co, unit)
        d_dst = _dist(point(dst), a_co, unit)
        if d_dst <= ZERO:
            return False
        s = d_src / d_dst
        if chamfer and not (1.0 / RATIO < s < RATIO):
            return False
        request(dst, s, (point(src), unit))
        marked.add((dst_j, dst, tag))
        return True

    def carry(far, near, tag, depth=0):
        if depth > len(info) + 2:
            return
        for side in (0, 1):
            dst = pair.get((tag, far, side))
            if match(far, dst, near, pair.get((tag, near, side)), tag):
                for t2 in state[dst][4]:
                    if t2 != tag:
                        a2, b2 = info[t2][2], info[t2][3]
                        if far in (a2, b2):
                            carry(b2 if far == a2 else a2, far, t2, depth + 1)

    joints = [j for j in order if any(jj == j for jj, _v in slots)]
    if not chamfer and rings:
        _spread_all(joints, hubs, rings, info, pair, met, state, vec, point, request)
        joints = []
    while joints:
        best = None
        for j in joints:
            n = count(j)
            if n and (best is None or n < best[0]):
                best = (n, j)
        if best is None:
            break
        j = best[1]
        for (jj, v), s in slots.items():
            if jj == j:
                for x in s:
                    marked.add((j, v, x))
        done_extra.add(j)
        for tag in sorted(info):
            a, b = info[tag][2], info[tag][3]
            if j in (a, b):
                carry(b if j == a else a, j, tag)
    moved = []
    old = {}
    for v, st in state.items():
        new = st[0] + vec(v)
        if st[2] and (new - v.co).length > 1e-7:
            old[v] = v.co.copy()
            v.co = new
            moved.append(v)
    for chain, corner in (square_chains or ()):
        # Chamfer off: the points between the end and the old corner keep their share of that line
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
