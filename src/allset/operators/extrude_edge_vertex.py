# SPDX-License-Identifier: GPL-3.0-or-later
"""polyExtrudeEdge and polyExtrudeVertex on a bmesh (``extrude_edges``, ``extrude_vertices``: edges / vertices extrude
at once, no drag), the edge frame of an extruded edge (``edge_frame``), ``deselect_all`` and the specs ``EDGE`` /
``VERTEX``. Related: extrude_spec.py, extrude_face.py, extrude.py.
"""

import bmesh
from mathutils import Matrix, Vector

from .extrude_face import SMOOTHING_ANGLE, _offset_dir, apply_smoothing, bbox_centre, position, world_space
from .extrude_spec import DEFAULTS, DIRECTION, LABELS, MANIP_LABELS, MORE_LABELS, PIVOT, Spec, add_spec


# --- polyExtrudeEdge / polyExtrudeVertex ------------

def deselect_all(bm):
    for seq in (bm.faces, bm.edges, bm.verts):
        for el in seq:
            el.select = False


def _unit_or(vec, fallback):
    return vec.normalized() if vec.length > 1e-9 else Vector(fallback)


def edge_frame(e):
    """Maya's local frame of an extruded edge: X along the edge, Z = mean of the adjacent face normals (Local
    Translate Z / Thickness), Y = Z x X. A border edge (one face) runs against its face's winding, so Y points out
    of the face (Offset); an edge between faces runs a -> b (its vertex order)."""
    a, b = _edge_ends(e)
    x = _unit_or(b.co - a.co, (1.0, 0.0, 0.0))
    z = _unit_or(sum((f.normal for f in e.link_faces), Vector()), (0.0, 0.0, 1.0))
    y = _unit_or(z.cross(x), (0.0, 1.0, 0.0))
    return x, y, z


def _edge_ends(e):
    """(a, b) of an edge in Maya's X order: against the winding of its only face, else the vertex order."""
    if len(e.link_faces) == 1:
        loop = next(lp for lp in e.link_loops)
        return loop.link_loop_next.vert, loop.vert
    return e.verts[0], e.verts[1]


def _mean(vectors):
    return sum(vectors, Vector()) / len(vectors)


def extrude_edges(bm, edges, thickness=0.0, local_translate_z=0.0, offset=0.0, divisions=1, keep_faces_together=True,
                  unit=1.0, levels=None, matrix=None, smoothing_angle=SMOOTHING_ANGLE, **manip):
    """Maya polyExtrudeEdge: every edge gets ``divisions`` quads ``(a, b, b', a')``. Keep Faces Together on (like
    Maya's Edit Mesh > Extrude) = connected edges share their new vertices; off = every edge alone.
    Every edge has a local frame (``edge_frame``): Local Translate X / Y / Z move along its X / Y and the mean Z of
    a vertex's edges, Thickness along the unit mean Z, Offset out of the face (border edges only, mitred at a corner;
    an edge between two faces gets none); Local Scale and Local Rotate act in each edge's frame about its middle (a
    vertex on several edges takes the mean). Translate / Rotate / Scale (``manip``) act in world space about the
    node's Pivot, like polyExtrudeFace (``extrude_face.position``); a ring of a divided extrusion takes its share.
    Lengths in Maya units; ``matrix`` = the object's world matrix. Smoothing Angle sets the new edges hard / soft.
    The outer edges end up selected. Returns the new vertices; ``levels`` (a dict) gets {new vertex: (division,
    vertex it comes from)}."""
    bm.normal_update()
    edges = [e for e in edges if e.is_valid]
    k = max(1, int(divisions))
    plan = []
    for e in edges:
        a, b = _edge_ends(e)
        x, y, z = edge_frame(e)
        plan.append((e, a, b, y if len(e.link_faces) == 1 else None, (x, y, z), (a.co + b.co) / 2))

    def vectors(entries, p0):
        """(T, L, O, X, Y, SX, SY, SZ, turn) of a vertex at ``p0`` from its edges' (frame, middle, border Y)."""
        zs = [fr[2] for fr, _m, _y in entries]
        ys = [by for _fr, _m, by in entries if by is not None]
        mean_z = _mean(zs)
        turn = tuple((fr[0], fr[1], fr[2], p0 - mid) for fr, mid, _y in entries)
        xs = [fr[0] for fr, _m, _y in entries]
        yy = [fr[1] for fr, _m, _y in entries]
        sx = _mean([fr[0] * (p0 - mid).dot(fr[0]) for fr, mid, _y in entries])
        sy = _mean([fr[1] * (p0 - mid).dot(fr[1]) for fr, mid, _y in entries])
        sz = _mean([fr[2] * (p0 - mid).dot(fr[2]) for fr, mid, _y in entries])
        o = _offset_dir(ys) if ys else Vector()
        return (_unit_or(mean_z, zs[0]), mean_z, o, _mean(xs), _mean(yy), sx, sy, sz, turn)

    if keep_faces_together:
        per = {}
        for _e, a, b, by, fr, mid in plan:
            for v in (a, b):
                per.setdefault(v, []).append((fr, mid, by))
        sources = [(v, v, per[v]) for v in per]
    else:
        sources = []
        for e, a, b, by, fr, mid in plan:
            for v in (a, b):
                sources.append(((e, v), v, [(fr, mid, by)]))
    moved = []          # (column key, level, P0, vecs) like extrude_face.moved_vertices
    for key, v, entries in sources:
        t, l, o, x, y, sx, sy, sz, turn = vectors(entries, v.co.copy())
        for j in range(1, k + 1):
            frac = j / k
            f = frac * unit
            moved.append((key, j, v.co.copy(), (t * f, l * f, o * f, x * f, y * f, sx * frac, sy * frac, sz * frac,
                                                frac, turn)))
    params = dict(manip, thickness=thickness, local_translate_z=local_translate_z, offset=offset)
    world = world_space([(None, m[2]) for m in moved], matrix, params, unit)
    cols = {key: [v] for key, v, _entries in sources}
    new = []
    for key, j, p0, vecs in moved:
        nv = bm.verts.new(position(p0, vecs, params, world))
        cols[key].append(nv)
        new.append(nv)
        if levels is not None:
            levels[nv] = (j, cols[key][0])
    if keep_faces_together:
        ends = [(cols[a], cols[b], e) for e, a, b, _y, _fr, _m in plan]
    else:
        ends = [(cols[(e, a)], cols[(e, b)], e) for e, a, b, _y, _fr, _m in plan]
    outer, made = [], []
    for ca, cb, e in ends:
        example = e.link_faces[0] if e.link_faces else None
        for j in range(k):
            made.append(bm.faces.new((ca[j], cb[j], cb[j + 1], ca[j + 1]), example))
        outer.append(bm.edges.get((ca[k], cb[k])))
    deselect_all(bm)
    for e in outer:
        if e is not None:
            e.select_set(True)
    bm.select_flush_mode()
    bm.normal_update()
    apply_smoothing({e for f in made for e in f.edges}, smoothing_angle)
    return new


def _split_edges_at(bm, verts, width):
    """Split every edge of ``verts`` at ``width`` x its length from the vertex (Maya width = a fraction of each
    edge, on a 4 x 1 x 2 box). Returns {vertex: [base vertices]}."""
    vset = set(verts)
    base = {v: [] for v in verts}
    edges = sorted({e for v in verts for e in v.link_edges}, key=lambda e: e.index)
    plan = []
    for e in edges:
        a, b = e.verts
        plan.append((e, a, b, {x: x.co + (e.other_vert(x).co - x.co) * width for x in (a, b) if x in vset}))
    for e, a, b, targets in plan:
        cur = e
        if a in targets:
            _ne, nv = bmesh.utils.edge_split(cur, a, 0.5)
            nv.co = targets[a]
            base[a].append(nv)
            cur = bm.edges.get((nv, b))
        if b in targets and cur is not None:
            _ne, nv = bmesh.utils.edge_split(cur, b, 0.5)
            nv.co = targets[b]
            base[b].append(nv)
    return base


def _cut_corner(bm, v):
    """Cut every face around ``v`` between its two neighbours: ``v`` keeps only triangles (Maya's cone)."""
    for f in list(v.link_faces):
        if len(f.verts) <= 3:
            continue
        loop = next(lp for lp in f.loops if lp.vert is v)
        p, q = loop.link_loop_prev.vert, loop.link_loop_next.vert
        if bm.edges.get((p, q)) is None:
            bmesh.utils.face_split(f, p, q)


def _rings(bm, v, k):
    """``k`` - 1 rings on the cone of ``v`` (Maya divisions: rings at j/k from the base ring to the tip)."""
    tris = [f for f in v.link_faces if len(f.verts) == 3]
    ring = {}

    def at(b, j):
        if j == 0:
            return b
        if j == k:
            return v
        key = (b, j)
        if key not in ring:
            ring[key] = bm.verts.new(b.co + (v.co - b.co) * (j / k))
        return ring[key]

    rebuild = []
    for f in tris:
        loop = next(lp for lp in f.loops if lp.vert is v)
        rebuild.append((loop.link_loop_next.vert, loop.link_loop_next.link_loop_next.vert, f))
    spokes = list(v.link_edges)
    for p, q, f in rebuild:
        for j in range(k - 1):
            bm.faces.new((at(p, j), at(q, j), at(q, j + 1), at(p, j + 1)), f)
        bm.faces.new((v, at(p, k - 1), at(q, k - 1)), f)
    bmesh.ops.delete(bm, geom=[f for _p, _q, f in rebuild], context='FACES_ONLY')
    bmesh.ops.delete(bm, geom=[e for e in spokes if e.is_valid and not e.link_faces], context='EDGES')
    return list(ring.values())


def extrude_vertices(bm, verts, width=0.5, length=1.0, divisions=1, unit=1.0, **_unused):
    """Maya polyExtrudeVertex: the vertex becomes the tip of a cone, ``length`` (Maya units) along the mean normal
    of its faces; the base ring sits at ``width`` x each edge from it; ``divisions`` rings in between. Like Maya,
    the tips and every new vertex (base ring and rings) end up selected. Returns the new / moved vertices."""
    bm.normal_update()
    verts = [v for v in verts if v.is_valid and v.link_faces]
    tips = {v: v.co + _unit_or(sum((f.normal for f in v.link_faces), Vector()), (0.0, 0.0, 1.0)) * (length * unit)
            for v in verts}
    base = _split_edges_at(bm, verts, width)
    k = max(1, int(divisions))
    out = []
    for v in verts:
        _cut_corner(bm, v)
    for v in verts:
        v.co = tips[v]
        out.append(v)
        out += base[v]
        if k > 1:
            out += _rings(bm, v, k)
    deselect_all(bm)
    for v in out:
        if v.is_valid:
            v.select_set(True)
    bm.select_flush_mode()
    bm.normal_update()
    return out


def _build_edges(bm, params, unit, ob=None):
    return extrude_edges(bm, [e for e in bm.edges if e.select], unit=unit,
                         matrix=ob.matrix_world if ob is not None else Matrix.Identity(4), **params)


def _edge_pivot(bm, ob, unit):
    """{pivot_x / y / z} a new polyExtrudeEdge starts with: the centre of the picked edges' bounding box (world,
    Maya units)."""
    mw = ob.matrix_world if ob is not None else Matrix.Identity(4)
    points = [mw @ v.co for e in bm.edges if e.select for v in e.verts]
    if not points:
        return {}
    c = bbox_centre(points) / (unit or 1.0)
    return dict(zip(PIVOT, (c.x, c.y, c.z)))


def _build_vertices(bm, params, unit):
    return extrude_vertices(bm, [v for v in bm.verts if v.select], unit=unit, **params)


EDGE_FIELDS = ("thickness", "local_translate_z", "offset", "divisions", "keep_faces_together")
# Channel Box rows in Maya's attribute order
EDGE_ROWS = (*(f"{t}_{a}" for t in ("translate", "rotate", "scale") for a in "xyz"), *PIVOT,
             *(f"local_translate_{a}" for a in "xyz"), *DIRECTION,
             *(f"local_{t}_{a}" for t in ("rotate", "scale") for a in "xyz"),
             "keep_faces_together", "divisions", "offset", "thickness", "smoothing_angle")
EDGE = add_spec(Spec('EDGE', "polyExtrudeEdge", EDGE_ROWS, dict(LABELS, **MANIP_LABELS, **MORE_LABELS),
                     {f: DEFAULTS[f] for f in EDGE_ROWS},
                     dict({f: "NONE" for f in EDGE_ROWS}, divisions="INT", keep_faces_together="BOOL"),
                     "local_translate_z", "extrude_edge_edit", _build_edges, view_fields=EDGE_FIELDS,
                     with_object=True, start=_edge_pivot, world_shape=True))
VERTEX = add_spec(Spec('VERTEX', "polyExtrudeVertex", ("width", "length", "divisions"),
                       {"width": "Width", "length": "Length", "divisions": "Divisions"},
                       {"width": 0.5, "length": 1.0, "divisions": 1},
                       {"width": "NONE", "length": "NONE", "divisions": "INT"},
                       "length", "extrude_vertex_edit", _build_vertices))
