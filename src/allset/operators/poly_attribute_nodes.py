# SPDX-License-Identifier: GPL-3.0-or-later
"""Editable Bridge and Add Divisions nodes in the kit's persistent modeling history."""

import math

import bmesh
import bpy
from bpy.props import BoolProperty, FloatProperty, IntProperty, StringProperty
from mathutils import Vector

from .. import i18n
from . import bridge_curve, extrude, units


def _select_new_faces(bm, before):
    faces = [face for face in bm.faces if face not in before]
    for face in bm.faces:
        face.select_set(False)
    for face in faces:
        face.select_set(True)
    bm.select_flush_mode()
    bm.normal_update()
    return list({vertex for face in faces for vertex in face.verts})


def _border_groups(edges):
    adjacent = {}
    for edge in edges:
        for vertex in edge.verts:
            adjacent.setdefault(vertex, []).append(edge)
    if any(len(links) > 2 for links in adjacent.values()):
        return None
    groups = []
    remaining = set(adjacent)
    while remaining:
        pending = [min(remaining, key=lambda vertex: vertex.index)]
        group = set()
        while pending:
            vertex = pending.pop()
            if vertex in group:
                continue
            group.add(vertex)
            remaining.discard(vertex)
            pending.extend(edge.other_vert(vertex) for edge in adjacent[vertex])
        groups.append(group)
    if len(groups) != 2 or len(groups[0]) != len(groups[1]):
        return None
    closed = [all(len(adjacent[vertex]) == 2 for vertex in group) for group in groups]
    return groups if closed[0] == closed[1] else None


def _border_tangents(edges, excluded=()):
    """Outward surface co-normals provide the endpoint direction of the implied path."""
    tangents = {}
    for edge in edges:
        faces = [face for face in edge.link_faces if face not in excluded]
        if len(faces) != 1:
            continue
        face = faces[0]
        direction = face.normal.cross(edge.verts[1].co-edge.verts[0].co)
        outward = (edge.verts[0].co+edge.verts[1].co)*.5-face.calc_center_median()
        if direction.dot(outward) < 0:
            direction.negate()
        direction.normalize()
        for vertex in edge.verts:
            tangents[vertex] = tangents.get(vertex, Vector())+direction
    return {vertex: direction.normalized() for vertex, direction in tangents.items()}


def path_source(bm, params):
    faces = {face for face in bm.faces if face.select} if params.get('use_faces') else set()
    edges = ([edge for edge in bm.edges if edge.select] if not faces else
             list({edge for face in faces for edge in face.edges
                   if sum(other in faces for other in edge.link_faces) == 1}))
    bm.verts.index_update()
    groups = _border_groups(edges)
    if groups is None:
        return None
    a, b = [sum((v.co for v in group), Vector())/len(group) for group in groups]
    chord = b-a
    if chord.length_squared <= 1e-16:
        return None
    tangents = _border_tangents(edges, faces)
    start = sum((tangents.get(v, chord.normalized()) for v in groups[0]), Vector())
    end = -sum((tangents.get(v, -chord.normalized()) for v in groups[1]), Vector())
    if params.get('evaluation_version',0):
        directions = []
        for group, tangent, sign in zip(groups, (start,end), (1,-1)):
            if tangent.length_squared < 1e-10:
                neighbors = {face for vertex in group for face in vertex.link_faces if face not in faces}
                tangent = sum((face.normal for face in neighbors), Vector())*sign
            if tangent.length_squared < 1e-10:
                tangent = chord.copy()
            directions.append(tangent)
        start, end = directions
    return dict(a=a, b=b, start=start.normalized()*chord.length*1.25,
                end=end.normalized()*chord.length*1.25, rows=[])


def _shape_bridge(bm, connectors, groups, source, cuts, params, ob):
    """Track native longitudinal rows independently of their path and profile parameters."""
    pairs = []
    bm.verts.index_update()
    from . import history_references as references
    node_id = params.get('_history_id')
    handles = references.layers(bm) if node_id else None
    parent_ids = {}
    for edge in connectors:
        a, b = edge.verts
        if a not in groups[0]:
            a, b = b, a
        if (b.co-a.co).length <= 1e-12:
            raise ValueError('Bridge borders contain coincident matching vertices')
        pairs.append((a.index, b.index, a.co.copy(), b.co.copy()))
        if handles is not None:
            parent_ids[a.index, b.index] = references.identity(a, handles), references.identity(b, handles)
    result = bmesh.ops.subdivide_edges(bm, edges=connectors, cuts=cuts, use_grid_fill=True)
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    adjacent = {}
    for edge in result['geom_split']:
        if isinstance(edge, bmesh.types.BMEdge):
            a, b = edge.verts
            adjacent.setdefault(a, []).append(b)
            adjacent.setdefault(b, []).append(a)
    rows = {}
    for first_index, last_index, a, b in pairs:
        first, last = bm.verts[first_index], bm.verts[last_index]
        previous, vertex = None, first
        for row in range(1, cuts+1):
            following = [other for other in adjacent.get(vertex, ()) if other != previous]
            if len(following) != 1 or following[0] == last:
                raise ValueError('Unable to identify the Bridge subdivision path')
            previous, vertex = vertex, following[0]
            t = row/(cuts+1)
            rows.setdefault(row, []).append((vertex.index, a, b))
            if handles is not None:
                role = ('BRIDGE', parent_ids[first_index, last_index], references.fraction(t))
                references.assign(vertex, handles, references.generated(node_id, role))
        if last not in adjacent.get(vertex, ()):
            raise ValueError('Incomplete Bridge subdivision path')
    source['rows'] = [(row/(cuts+1), vertices) for row, vertices in sorted(rows.items())]
    bridge_curve.deform(bm.verts, source, params, ob)
    return source


def _smooth_bridge(mesh, cache, params):
    angle = math.radians(float(params.get('smoothing_angle', 180)))
    if isinstance(mesh, bmesh.types.BMesh):
        faces = cache.get('bm_faces')
        edges = cache.get('bm_edges')
        if faces is None or edges is None or not all(element.is_valid for element in faces+edges):
            mesh.faces.ensure_lookup_table()
            mesh.edges.ensure_lookup_table()
            faces = [mesh.faces[index] for index in cache['faces']]
            edges = [mesh.edges[index] for index, _faces in cache['edges']]
            cache['bm'], cache['bm_faces'], cache['bm_edges'] = mesh, faces, edges
        vertices = set()
        for face in faces:
            face.normal_update()
            face.smooth = True
            vertices.update(face.verts)
        for vertex in vertices:
            vertex.normal_update()
        for edge in edges:
            edge.smooth = edge.calc_face_angle(math.pi) <= angle+1e-7
    else:
        mesh.update()
        for index in cache['faces']:
            mesh.polygons[index].use_smooth = True
        for index, faces in cache['edges']:
            value = (mesh.polygons[faces[0]].normal.angle(mesh.polygons[faces[1]].normal, math.pi)
                     if len(faces) == 2 else math.pi)
            mesh.edges[index].use_edge_sharp = value > angle+1e-7


def _bridge_topology(params):
    return (params.get('evaluation_version',0), params['divisions'],
            params.get('bridge_offset', params.get('twist', 0)), bool(params.get('use_faces')))


def _preview_bridge(ob, record, params, unit):
    cache = record.preview_data
    if cache is None or cache['topology'] != _bridge_topology(params):
        return False
    if cache.get('matching') is not None and bridge_curve.match_offset(cache['matching'], params) != cache['match_offset']:
        return False
    bm = bmesh.from_edit_mesh(ob.data) if ob.mode == 'EDIT' else ob.data
    counts = ((len(bm.verts), len(bm.faces)) if ob.mode == 'EDIT'
              else (len(bm.vertices), len(bm.polygons)))
    if counts != cache['counts']:
        return False
    vertices = bm.verts if ob.mode == 'EDIT' else bm.vertices
    bridge_curve.deform(vertices, cache['profiles'], params, ob)
    _smooth_bridge(bm, cache, params)
    if ob.mode == 'EDIT':
        bmesh.update_edit_mesh(ob.data, loop_triangles=True, destructive=False)
    else:
        ob.data.update()
    record.params = dict(params)
    return True


def _connect_bridge(bm, edges, groups, source, params, old_edges):
    """Read native face winding once, then choose angular endpoint correspondence."""
    def connect(offset):
        result = bmesh.ops.bridge_loops(bm, edges=edges, use_pairs=False, twist_offset=offset)
        faces = list(result.get('faces', ()))
        pairs = {}
        for face in faces:
            for edge in face.edges:
                a,b = edge.verts
                if a in groups[1]:
                    a,b = b,a
                if a in groups[0] and b in groups[1]:
                    pairs[a] = b
        return faces, pairs
    def remove(faces):
        connectors = {edge for face in faces for edge in face.edges if edge not in old_edges}
        bmesh.ops.delete(bm, geom=faces, context='FACES_ONLY')
        if connectors:
            bmesh.ops.delete(bm, geom=list(connectors), context='EDGES')
    faces, first = connect(0)
    if len(first) != len(groups[0]):
        return faces, None, 0
    order = sorted(first, key=lambda vertex:vertex.index)
    targets = [first[vertex] for vertex in order]
    count = len(groups[0])
    lookup = {vertex:index for index,vertex in enumerate(targets)}
    # Native positive offsets step against the generated target border's face winding.
    previous = {loop.link_loop_next.vert:loop.vert for face in faces for loop in face.loops
                if loop.vert in groups[1] and loop.link_loop_next.vert in groups[1]}
    if set(previous) != set(targets):
        raise ValueError('Unable to identify the Bridge border winding')
    step = [lookup[previous[vertex]] for vertex in targets]
    matching = ([vertex.co-source['a'] for vertex in order],
                [vertex.co-source['b'] for vertex in targets], step, source)
    offset = bridge_curve.match_offset(matching, params)
    if offset:
        remove(faces)
        # Native zero bypasses list rotation, while a full turn addresses its last entry.
        native_offset = count if offset == 1 else offset-1
        faces, _pairs = connect(native_offset)
    return faces, matching, offset


def bridge(bm, params, unit, ob=None):
    profiles = None
    matching, match_offset = None, 0
    face_edges = None
    if params.get('use_faces'):
        faces = {face for face in bm.faces if face.select}
        face_edges = {edge for face in faces for edge in face.edges
                      if sum(other in faces for other in edge.link_faces) == 1}
    edges = [edge for edge in bm.edges if edge.select]
    if face_edges is not None:
        edges = list(face_edges)
    elif any(not (edge.is_boundary or edge.is_wire) for edge in edges):
        return []
    if not edges:
        return []
    bm.verts.index_update()
    groups = _border_groups(edges)
    if groups is None:
        return []
    source = path_source(bm, params)
    if source is None:
        return []
    bridge_curve.ramp_points(params.get('taper_curve', bridge_curve.RAMP_DEFAULT))
    offset = int(params.get('bridge_offset', params.get('twist', 0)))
    if offset and len(edges) != sum(map(len, groups)):
        raise ValueError('Bridge Offset requires two closed borders')
    if face_edges is not None:
        bmesh.ops.delete(bm, geom=list(faces), context='FACES_ONLY')
    bm.normal_update()
    before = set(bm.faces)
    old_edges = set(bm.edges)
    closed = len(edges) == sum(map(len, groups))
    if params.get('evaluation_version',0) and closed:
        faces, matching, match_offset = _connect_bridge(bm, edges, groups, source, params, old_edges)
    else:
        result = bmesh.ops.bridge_loops(bm, edges=edges, use_pairs=False, twist_offset=offset)
        faces = result.get('faces', ())
    if not faces:
        return []
    if params['divisions']:
        connectors = list({edge for face in faces for edge in face.edges if edge not in old_edges})
        profiles = _shape_bridge(bm, connectors, groups, source, int(params['divisions']), params, ob)
    tracked = _select_new_faces(bm, before)
    bm.edges.index_update()
    bm.faces.index_update()
    new_faces = [face for face in bm.faces if face not in before]
    touched = {edge for face in new_faces for edge in face.edges}
    cache = dict(topology=_bridge_topology(params), profiles=profiles, counts=(len(bm.verts), len(bm.faces)),
                 faces=[face.index for face in new_faces],
                 edges=[(edge.index, [face.index for face in edge.link_faces]) for edge in touched],
                 bm=bm, bm_faces=new_faces, bm_edges=list(touched), matching=matching, match_offset=match_offset)
    _smooth_bridge(bm, cache, params)
    return extrude.BuildResult(tracked, cache if profiles is not None else None)


def subdivide(bm, params, unit):
    """polySubdEdge: every selected edge cut into Divisions + 1 even pieces; Size > 0 cuts it into pieces of at
    least that length instead (whole pieces, at most Divisions + 1), like Maya."""
    edges = [edge for edge in bm.edges if edge.select]
    if not edges:
        return []
    divisions = max(0, int(params['divisions']))
    size = float(params.get('size', 0.0)) * unit
    old_vertices = set(bm.verts)
    for edge in edges:
        pieces = divisions + 1
        if size > 0.0:
            pieces = max(1, min(pieces, int(edge.calc_length() / size + 1e-9)))
        a, b = edge.verts
        pa, pb = a.co.copy(), b.co.copy()
        cur, start = edge, a
        for k in range(1, pieces):
            target = pa.lerp(pb, k / pieces)
            span = (pb - start.co).length
            _new_edge, vert = bmesh.utils.edge_split(cur, start, (target - start.co).length / span if span else 0.5)
            vert.co = target
            cur, start = bm.edges.get((vert, b)), vert
            if cur is None:
                break
    bm.select_flush_mode()
    bm.normal_update()
    return [vertex for vertex in bm.verts if vertex not in old_vertices] or list({v for e in edges for v in e.verts})


def _perimeter_centre(face):
    """The middle of a face for Add Divisions: the centre of its outline (edge middles weighted by length)."""
    total, acc = 0.0, None
    for lp in face.loops:
        a, b = lp.vert.co, lp.link_loop_next.vert.co
        w = (b - a).length
        mid = (a + b) * (0.5 * w)
        acc = mid if acc is None else acc + mid
        total += w
    return acc / total if total > 1e-12 else face.calc_center_median()


def _fan(bm, face):
    """A fan of triangles from the face's middle (Maya's Triangles)."""
    corners = [lp.vert for lp in face.loops]
    centre = bm.verts.new(_perimeter_centre(face))
    n = len(corners)
    out = [bm.faces.new((corners[i], corners[(i + 1) % n], centre), face) for i in range(n)]
    bm.faces.remove(face)
    return out


def _linear_quad(bm, face, corners, nu, nv):
    """Linear: a quad cut into U x V by straight lines (U along its first edge, V along its second)."""
    a, b, c, d = corners
    pa, pb, pc, pd = a.co.copy(), b.co.copy(), c.co.copy(), d.co.copy()

    def at(i, j):
        u, v = i / nu, j / nv
        return pa * (1 - u) * (1 - v) + pb * u * (1 - v) + pc * u * v + pd * (1 - u) * v
    grid = {(0, 0): a, (nu, 0): b, (nu, nv): c, (0, nv): d}
    for side, (p, q, cells) in enumerate(((a, b, [(i, 0) for i in range(1, nu)]),
                                          (b, c, [(nu, j) for j in range(1, nv)]),
                                          (d, c, [(i, nv) for i in range(1, nu)]),
                                          (a, d, [(0, j) for j in range(1, nv)]))):
        for cell in cells:
            grid[cell] = _edge_point(bm, p, q, at(*cell))
    for i in range(1, nu):
        for j in range(1, nv):
            grid[i, j] = bm.verts.new(at(i, j))
    out = [bm.faces.new((grid[i, j], grid[i + 1, j], grid[i + 1, j + 1], grid[i, j + 1]), face)
           for i in range(nu) for j in range(nv)]
    bm.faces.remove(face)
    return out


_CHAINS = {}       # original edge (its two end vertices) -> [(t, vertex)] cut into it so far, from the lower end


def _edge_point(bm, p, q, co):
    """The vertex at ``co`` on the original edge ``p`` - ``q``: one cut there before, or a new cut now."""
    lo, hi = (p, q) if p.index <= q.index else (q, p)
    seg = hi.co - lo.co
    t = (co - lo.co).dot(seg) / max(seg.length_squared, 1e-30)
    chain = _CHAINS.setdefault((lo, hi), [(0.0, lo), (1.0, hi)])
    for tv, v in chain:
        if abs(tv - t) < 1e-7:
            return v
    for (t0, v0), (t1, v1) in zip(chain, chain[1:]):
        if t0 < t < t1:
            e = bm.edges.get((v0, v1))
            if e is None:
                break
            _ne, nv = bmesh.utils.edge_split(e, v0, (t - t0) / (t1 - t0))
            nv.co = co
            chain.append((t, nv))
            chain.sort(key=lambda item: item[0])
            return nv
    return bm.verts.new(co)


def _linear_triangle(bm, face, corners, nv):
    """Linear on a triangle: each edge cut into V even pieces; V 3 also fills it with nine triangles round a middle
    vertex (Maya's)."""
    if nv < 2:
        return [face]
    sides = []
    for i in range(3):
        p, q = corners[i], corners[(i + 1) % 3]
        sides.append([p] + [_edge_point(bm, p, q, p.co.lerp(q.co, k / nv)) for k in range(1, nv)])
    if nv != 3:
        return [face]          # the cut edges only: the face keeps its outline
    (a, a1, a2), (b, b1, b2), (c, c1, c2) = sides
    m = bm.verts.new((a.co + b.co + c.co) / 3)
    tris = [(a, a1, c2), (b, b1, a2), (c, c1, b2),
            (a1, a2, m), (a2, b1, m), (b1, b2, m), (b2, c1, m), (c1, c2, m), (c2, a1, m)]
    out = [bm.faces.new(t, face) for t in tris]
    bm.faces.remove(face)
    return out


def subdivide_faces(bm, params, unit):
    """polySubdFace on the selected faces, like Maya's: Subd Method Exponential = Divisions levels, each level cuts
    every face into quads at its edges' middles and its middle (Mode Quads) or into a fan of triangles from its
    middle (Mode Triangles); Linear = a quad cut into Divisions U x Divisions V, a triangle's edges into Divisions V
    pieces, other faces as they are. The faces around get the new edge vertices."""
    faces = [f for f in bm.faces if f.select]
    if not faces:
        return []
    old_vertices = set(bm.verts)
    out = []
    if int(params.get('subd_method', 0)) == 1:
        bm.verts.index_update()
        _CHAINS.clear()
        nu, nv = max(1, int(params.get('divisions_u', 1))), max(1, int(params.get('divisions_v', 1)))
        for f, corners in [(f, [lp.vert for lp in f.loops]) for f in faces]:
            n = len(corners)
            if n == 4 and (nu > 1 or nv > 1):
                out += _linear_quad(bm, f, corners, nu, nv)
            elif n == 3:
                out += _linear_triangle(bm, f, corners, nv)
            else:
                out.append(f)
        _CHAINS.clear()
    else:
        from .poly_smooth import _smooth_once
        quads = int(params.get('mode', 0)) == 0
        out = faces
        for _level in range(max(0, int(params['divisions']))):
            if quads:       # each corner, its edges' middles and the face's middle: a smoothing split that moves nothing
                out = _smooth_once(bm, [f for f in out if f.is_valid], 0.0, centre=_perimeter_centre)
            else:
                out = [g for f in out if f.is_valid for g in _fan(bm, f)]
    for seq in (bm.verts, bm.edges, bm.faces):
        for el in seq:
            el.select = False
    for f in out:
        if f.is_valid:
            f.select_set(True)
    bm.select_flush_mode()
    bm.normal_update()
    new = [v for v in bm.verts if v not in old_vertices]
    return new or list({v for f in out if f.is_valid for v in f.verts})


BRIDGE = extrude.add_spec(extrude.Spec(
    'BRIDGE', 'polyBridgeEdge', ('curve_type', 'divisions', 'twist_angle', 'taper', 'bridge_offset',
                               'direction', 'source_direction', 'target_direction', 'smoothing_angle'),
    {'curve_type': 'Bridge Type', 'divisions': 'Divisions', 'twist_angle': 'Twist',
     'taper': 'Taper', 'bridge_offset': 'Bridge Offset', 'direction': 'Direction',
     'source_direction': 'Source', 'target_direction': 'Target', 'smoothing_angle': 'Smoothing Angle'},
    {'curve_type': 0, 'divisions': 5, 'twist_angle': 0.0, 'taper': 1.0, 'bridge_offset': 0, 'use_faces': False,
     'direction': 0, 'source_direction': 0, 'target_direction': 0, 'smoothing_angle': 30.0,
     'input_curve': '', 'taper_curve': bridge_curve.RAMP_DEFAULT, 'evaluation_version': 1},
    {'curve_type': 'ENUM', 'divisions': 'INT', 'twist_angle': 'ROTATION', 'taper': 'NONE',
     'bridge_offset': 'INT', 'use_faces': 'BOOL', 'direction': 'ENUM', 'source_direction': 'ENUM',
     'target_direction': 'ENUM', 'smoothing_angle': 'ROTATION', 'input_curve': 'STRING', 'taper_curve': 'STRING',
     'evaluation_version': 'INT'},
    None, 'bridge_edit', bridge, hidden=('use_faces', 'input_curve', 'taper_curve', 'evaluation_version'),
    manip=('use_faces', 'input_curve', 'taper_curve', 'evaluation_version'),
    choices={'curve_type': (('Linear path', 'Smooth path', 'Smooth path + curve'), (0, 1, 2)),
             'direction': (('Automatic', 'Manual'), (0, 1)),
             'source_direction': (('Along normal', 'Opposite normal'), (0, 1)),
             'target_direction': (('Along normal', 'Opposite normal'), (0, 1))},
    enabled=lambda params, name: ((name not in {'twist_angle', 'taper'} or bool(params.get('curve_type', 0)))
                                  and (name not in {'source_direction', 'target_direction'}
                                       or bool(params.get('direction', 0)))),
    atomic=True, preview=_preview_bridge, with_object=True,
    # the In-View Editor's rows and names, in Maya's order
    view_fields=('divisions', 'taper', 'twist_angle', 'source_direction', 'target_direction', 'bridge_offset',
                 'curve_type'),
    view_labels={'source_direction': i18n.mark('Direction (Source)'),
                 'target_direction': i18n.mark('Direction (Target)'), 'curve_type': i18n.mark('Curve Type')},
    prepare=bridge_curve.prepare, cleanup=bridge_curve.cleanup))
# Add Divisions: polySubdFace on faces, polySubdEdge on edges (Maya names the node by what is selected)
SUBDIVIDE = extrude.add_spec(extrude.Spec(
    'SUBDIVIDE', 'polySubdFace', ('divisions', 'divisions_u', 'divisions_v', 'mode', 'subd_method'),
    {'divisions': 'Divisions', 'divisions_u': 'Divisions U', 'divisions_v': 'Divisions V', 'mode': 'Mode',
     'subd_method': 'Subd Method'},
    {'divisions': 1, 'divisions_u': 1, 'divisions_v': 1, 'mode': 0, 'subd_method': 0},
    {'divisions': 'INT', 'divisions_u': 'INT', 'divisions_v': 'INT', 'mode': 'ENUM', 'subd_method': 'ENUM'},
    None, 'subdivide_edit', subdivide_faces, view_fields=('divisions',),
    choices={'mode': (('Quads', 'Triangles'), (0, 1)), 'subd_method': (('Exponential', 'Linear'), (0, 1))}))
SUBDIVIDE_EDGE = extrude.add_spec(extrude.Spec(
    'SUBDIVIDE_EDGE', 'polySubdEdge', ('divisions', 'size'),
    {'divisions': 'Divisions', 'size': 'Size'}, {'divisions': 1, 'size': 0.0},
    {'divisions': 'INT', 'size': 'NONE'}, None, 'subdivide_edit', subdivide, view_fields=('divisions',)))


class _BridgeProperties:
    curve_type: IntProperty(name='Bridge Type', default=0, min=0, max=2)
    divisions: IntProperty(name='Divisions', default=5, min=0, soft_max=20, max=100)
    twist_angle: FloatProperty(name='Twist', default=0, soft_min=-360, soft_max=360,
                               description='Twist of the bridging region in degrees')
    taper: FloatProperty(name='Taper', default=1, min=0, soft_max=3)
    bridge_offset: IntProperty(name='Bridge Offset', default=0, min=-100, max=100)
    twist: IntProperty(name='Legacy Bridge Offset', default=0, min=-100, max=100, options={'HIDDEN', 'SKIP_SAVE'})
    use_faces: BoolProperty(name='Bridge Faces', default=False, options={'HIDDEN'})
    direction: IntProperty(name='Direction', default=0, min=0, max=1)
    source_direction: IntProperty(name='Source', default=0, min=0, max=1)
    target_direction: IntProperty(name='Target', default=0, min=0, max=1)
    smoothing_angle: FloatProperty(name='Smoothing Angle', default=30, min=0, max=180)
    input_curve: StringProperty(name='Path Curve', options={'SKIP_SAVE'})
    taper_curve: StringProperty(name='Taper Curve', default=bridge_curve.RAMP_DEFAULT, options={'SKIP_SAVE'})
    evaluation_version: IntProperty(default=1, min=0, max=1, options={'HIDDEN'})


class _SubdivideProperties:
    divisions: IntProperty(name='Divisions', default=1, min=0, soft_max=4, max=100)
    divisions_u: IntProperty(name='Divisions U', default=1, min=1, soft_max=10, max=100,
                             description='Pieces along a face\'s first edge (Subd Method Linear)')
    divisions_v: IntProperty(name='Divisions V', default=1, min=1, soft_max=10, max=100,
                             description='Pieces along a face\'s second edge (Subd Method Linear)')
    mode: IntProperty(name='Mode', default=0, min=0, max=1, description='Quads or Triangles')
    subd_method: IntProperty(name='Subd Method', default=0, min=0, max=1, description='Exponential or Linear')
    size: FloatProperty(name='Size', default=0.0, min=0.0,
                        description='Cut each edge into pieces at least this long (0: Divisions decides)')


def create(context, spec, params, skip=(), made=None):
    """Make ``spec``'s node on every object in edit mode (not in ``skip``); ``made`` collects their names."""
    done = 0
    for ob in context.objects_in_mode_unique_data:
        if ob.type != 'MESH' or ob.name in skip:
            continue
        bm = bmesh.from_edit_mesh(ob.data)
        values = dict(params)
        try:
            if spec.prepare is not None:
                values = spec.prepare(context, ob, None, values)
            record = extrude.record_new(context, ob, bm, spec, values, units.maya_unit(context.scene))
        except (ValueError, RuntimeError):
            if spec.cleanup is not None:
                spec.cleanup(ob, params, values)
            continue
        if record is None and spec.cleanup is not None:
            spec.cleanup(ob, params, values)
        if record is not None and spec is BRIDGE:
            from . import display
            display.ensure_maya_normals(ob)
        if record is not None and made is not None:
            made.add(ob.name)
        done += record is not None
    return {'FINISHED'} if done else {'CANCELLED'}


def _command_properties(mixin, **changes):
    """``mixin``'s properties for a command operator: nothing is remembered between calls (SKIP_SAVE), so a plain
    menu click runs with these defaults and the option window passes its saved values in. ``changes``: per-property
    keyword overrides."""
    out = {}
    for name, prop in mixin.__annotations__.items():
        keywords = dict(prop.keywords)
        keywords['options'] = set(keywords.get('options', ())) | {'SKIP_SAVE'}
        keywords.update(changes.get(name, {}))
        out[name] = prop.function(**keywords)
    return out


class ALLSET_OT_bridge(bpy.types.Operator):
    """Bridge two sets of border edges or faces with faces, as an editable polyBridgeEdge node; one closed loop of
    border edges is filled with a single face (Maya Edit Mesh > Bridge)"""
    bl_idname = 'allset.bridge'
    bl_label = 'Bridge'
    bl_options = {'REGISTER', 'UNDO'}
    # a plain click: no divisions (the option window's Divisions apply once its values are saved)
    __annotations__ = _command_properties(_BridgeProperties, divisions={'default': 0})

    @classmethod
    def poll(cls, context):
        return context.mode == 'EDIT_MESH'

    def execute(self, context):
        from . import fill_bridge
        params = {field: getattr(self, field) for field in BRIDGE.all_fields}
        if self.properties.is_property_set('twist'):
            params['bridge_offset'] = self.twist
        params['use_faces'] = bool(context.scene.tool_settings.mesh_select_mode[2])
        filled = fill_bridge.fill_single_loops(context)
        candidates = [ob for ob in context.objects_in_mode_unique_data
                      if ob.type == 'MESH' and ob.name not in filled
                      and any(e.select for e in bmesh.from_edit_mesh(ob.data).edges)]
        made = set()
        create(context, BRIDGE, params, skip=filled, made=made)
        # a selection the node does not take (borders already joined by faces, more than two loops, two loops
        # around the same centre ...): Blender's bridge, as before the node existed
        rest = [ob for ob in candidates if ob.name not in made]
        bridged = bool(made)
        if rest:
            others = [ob for ob in context.objects_in_mode_unique_data if ob.name in made or ob.name in filled]
            bridged |= fill_bridge.native_bridge(rest, others, params['divisions'], params['bridge_offset'])
        if not filled and not bridged:
            self.report({'WARNING'}, fill_bridge.BRIDGE_WARNING)
            return {'CANCELLED'}
        return {'FINISHED'}


class ALLSET_OT_subdivide(_SubdivideProperties, bpy.types.Operator):
    bl_idname = 'allset.subdivide'
    bl_label = 'Add Divisions'
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'EDIT_MESH'

    def execute(self, context):
        spec = SUBDIVIDE if context.tool_settings.mesh_select_mode[2] else SUBDIVIDE_EDGE
        return create(context, spec, {field: getattr(self, field) for field in spec.fields})


class ALLSET_OT_bridge_edit(_BridgeProperties, extrude._ExtrudeEdit, bpy.types.Operator):
    bl_idname = 'allset.bridge_edit'
    bl_label = 'polyBridgeEdge'
    _op = 'bridge_edit'

    def execute(self, context):
        if self.properties.is_property_set('twist'):
            self.bridge_offset = self.twist
        from ..ui.node_attributes import ModelingNode
        objects = context.objects_in_mode_unique_data if context.mode == 'EDIT_MESH' else [context.active_object]
        done = 0
        for ob in objects:
            rec = extrude.current(ob) if context.mode == 'EDIT_MESH' else extrude.object_record(ob)
            if rec is None or rec.spec is not BRIDGE:
                continue
            node = ModelingNode(ob, rec)
            try:
                node.commit(context, extrude._params(self, BRIDGE))
                node.finish()
                done += 1
            except (ValueError, RuntimeError) as error:
                self.report({'WARNING'}, str(error))
        return {'FINISHED'} if done else {'CANCELLED'}


class ALLSET_OT_subdivide_edit(_SubdivideProperties, extrude._ExtrudeEdit, bpy.types.Operator):
    bl_idname = 'allset.subdivide_edit'
    bl_label = 'polySubdFace'
    _op = 'subdivide_edit'


classes = (ALLSET_OT_bridge, ALLSET_OT_subdivide, ALLSET_OT_bridge_edit, ALLSET_OT_subdivide_edit)
