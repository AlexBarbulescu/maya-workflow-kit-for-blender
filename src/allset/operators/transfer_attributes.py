# SPDX-License-Identifier: GPL-3.0-or-later
"""Mesh > Transfer Attributes (#554), like Maya: the last selected mesh (Blender's active object) takes vertex
positions, vertex normals, UV sets and color sets from the other selected meshes. The transfer stays live as
construction history on the target: a Data Transfer modifier (normals, UVs, colors) and, for positions, a Geometry
Nodes modifier (closest surface point). They read a hidden source mesh: a Geometry Nodes object, kept by the target, that
joins the sources (each target point reads the closest of all of them), follows the target's transform and is mirrored / UV-flipped in the target's own axes:
- Mirroring X / Y / Z: the target reads the source mirrored across the target's local X / Y / Z plane (normals come
  out mirrored with it, so a mirrored half is shaded like its other half).
- Flip UVs U / V: transferred UVs become 1 - u / 1 - v.
- Sample space World compares the objects where they are; Local compares their own coordinates.

Sample space UV reads every attribute through the UVs (a target point takes what the source has at the same UV);
Component goes by component: every face corner takes the source corner at the same vertex of the face with the same
vertices (so a mirrored copy, whose faces run the other way round, gets its UVs right), points, normals and point
colors go by point number (only when both have as many points); Topology goes by point and corner number. Color
borders Ignore gives each target point one color (the source color at its closest point); Preserve keeps the source's
color borders. Where a point is read off a bent quad, the quad is split along its shorter diagonal, like Maya.

The Transfer Attributes Options window has Maya's rows and starts at Vertex position Off, Vertex normal Off,
UV Sets All, Color Sets All, Sample space World, Search method Closest to point. Transferred normals are one normal
per vertex, read from the source surface at the closest point (interpolated), so a hard-edged target takes the
source's smooth shading. Flip UVs is greyed while UV Sets is Off and Color borders while Color Sets is Off.
"""

import bpy
from bpy.props import BoolProperty, EnumProperty

from .. import results
from .deformers_205b import _B
from .modify_maya import selection_order

ERR_SELECT = "Transfer Attributes: Select at least one source surface, then the target surface."
ERR_UV_SPACE_UV = "Transfer Attributes: UV sample space matches points through UVs; {} has no UVs."

SOURCE_PROP = "allset_transfer_source"      # target ID property: keeps the hidden source mesh with the target
_MIRROR_SCALE = {'X': (-1.0, 1.0, 1.0), 'Y': (1.0, -1.0, 1.0), 'Z': (1.0, 1.0, -1.0)}

_ONOFF = (('OFF', "Off", ""), ('ON', "On", ""))
_SETS = (('OFF', "Off", ""), ('CURRENT', "Current", ""), ('ALL', "All", ""))


def _targets(context):
    """(sources, target): Maya's last selected mesh is the target, the others are sources."""
    obs = [o for o in selection_order(context) if o.type == 'MESH']
    if len(obs) < 2 or obs[-1] is not context.view_layer.objects.active:
        return [], None
    return obs[:-1], obs[-1]


def loop_mapping(sample_space, search_method):
    if sample_space in ('UV', 'COMPONENT', 'TOPOLOGY'):
        return 'TOPOLOGY'
    return 'POLYINTERP_LNORPROJ' if search_method == 'ALONG_NORMAL' else 'POLYINTERP_NEAREST'


def _new_group(name):
    ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    ng.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
    b = _B(ng)
    return ng, b, b.node("NodeGroupInput").outputs[0], b.node("NodeGroupOutput").inputs[0]


def _joined(b, sources, space):
    """The sources' meshes joined, brought in with Object Info (``space`` RELATIVE or ORIGINAL)."""
    join = b.node("GeometryNodeJoinGeometry")
    for src in sources:
        n = b.node("GeometryNodeObjectInfo", transform_space=space)
        n.inputs["Object"].default_value = src
        b.link(n.outputs["Geometry"], join.inputs[0])
    return join.outputs[0]


def _nodes_modifier(target, name, ng):
    md = target.modifiers.new(name, 'NODES')
    md.node_group = ng
    return md


def _uv_names(sources):
    names = []
    for src in sources:
        names += [uv.name for uv in src.data.uv_layers if uv.name not in names]
    return names


_NORMAL_ATTR = "allset_transfer_normal"


def _triangulated(b, geo, keep_normals=False):
    """Quads split along their shorter diagonal, like Maya, when a point is read off a bent quad (``keep_normals``:
    the corners keep the normals the quads had)."""
    if keep_normals:
        n = b.node("GeometryNodeStoreNamedAttribute", data_type='FLOAT_VECTOR', domain='CORNER')
        b.link(geo, n.inputs["Geometry"])
        n.inputs["Name"].default_value = _NORMAL_ATTR
        b.link(b.node("GeometryNodeInputNormal").outputs[0], n.inputs["Value"])
        geo = n.outputs["Geometry"]
    n = b.node("GeometryNodeTriangulate")
    n.inputs["Quad Method"].default_value = 'Shortest Diagonal'
    b.link(geo, n.inputs["Mesh"])
    geo = n.outputs[0]
    if keep_normals:
        n = b.node("GeometryNodeSetMeshNormal", mode='FREE', domain='CORNER')
        b.link(geo, n.inputs["Mesh"])
        b.link(b.named(_NORMAL_ATTR), n.inputs["Custom Normal"])
        geo = n.outputs[0]
    return geo


def _closest_surface(b, src_obj, keep_normals=False):
    """``src_obj`` (the hidden source) in the target's coordinates, quads split like Maya's closest-point search."""
    info = b.node("GeometryNodeObjectInfo", transform_space='RELATIVE')
    info.inputs["Object"].default_value = src_obj
    return _triangulated(b, info.outputs["Geometry"], keep_normals)


def add_closest_positions(target, src_obj):
    """Vertex position (World / Local): every target point moves to the closest place on the source."""
    ng, b, geo, out = _new_group("Transfer Attributes Positions")
    n = b.node("GeometryNodeSampleNearestSurface", data_type='FLOAT_VECTOR')
    b.link(_closest_surface(b, src_obj), n.inputs["Mesh"])
    b.link(b.position(), n.inputs["Value"])
    sp = b.node("GeometryNodeSetPosition")
    b.link(geo, sp.inputs["Geometry"])
    b.link(n.outputs["Value"], sp.inputs["Position"])
    b.link(sp.outputs[0], out)
    return _nodes_modifier(target, "Transfer Attributes Positions", ng)


def make_source(target, sources, local, mirroring='OFF', flip_uvs='OFF'):
    """The hidden source mesh the target's modifiers read: the sources joined in the target's axes (it follows the
    target's transform), mirrored across a target plane and with flipped UVs as asked."""
    ng, b, geo, out = _new_group("Transfer Attributes Source")
    geo = _joined(b, sources, 'ORIGINAL' if local else 'RELATIVE')
    if mirroring != 'OFF':
        n = b.node("GeometryNodeTransform")
        b.link(geo, n.inputs["Geometry"])
        n.inputs["Scale"].default_value = _MIRROR_SCALE[mirroring]
        flip = b.node("GeometryNodeFlipFaces")          # a mirror turns the faces inside out; keep them facing out
        b.link(n.outputs[0], flip.inputs["Mesh"])
        geo = flip.outputs[0]
    if flip_uvs != 'OFF':
        for name in _uv_names(sources):
            sep = b.node("ShaderNodeSeparateXYZ")
            b.link(b.named(name), sep.inputs[0])
            comb = b.node("ShaderNodeCombineXYZ")
            flipped = 0 if flip_uvs == 'U' else 1
            for i in range(2):
                value = sep.outputs[i]
                b.link(b.math('SUBTRACT', 1.0, value) if i == flipped else value, comb.inputs[i])
            n = b.node("GeometryNodeStoreNamedAttribute", data_type='FLOAT2', domain='CORNER')
            b.link(geo, n.inputs["Geometry"])
            n.inputs["Name"].default_value = name
            b.link(comb.outputs[0], n.inputs["Value"])
            geo = n.outputs["Geometry"]
    b.link(geo, out)
    helper = bpy.data.objects.new(f"{target.name}_transferSource", bpy.data.meshes.new(f"{target.name}_transferSource"))
    _nodes_modifier(helper, "Transfer Attributes Source", ng)
    con = helper.constraints.new('COPY_TRANSFORMS')
    con.target = target
    key, i = SOURCE_PROP, 1
    while key in target.keys():
        i += 1
        key = f"{SOURCE_PROP}_{i}"
    target[key] = helper          # the target owns it: it is saved with the target and goes when the target goes
    return helper


def _color_pairs(target, sources, color_sets):
    """(source name, target name) of the color attributes the transfer writes (after the layers are made)."""
    if color_sets == 'ALL':
        names = []
        for src in sources:
            names += [a.name for a in src.data.color_attributes if a.name not in names]
        return [(n, n) for n in names if n in target.data.color_attributes]
    act = sources[0].data.color_attributes.active_color
    dst = target.data.color_attributes.active_color
    return [(act.name, dst.name)] if act is not None and dst is not None else []


def _store_colors(b, geo, target, pairs, sampled):
    for sname, dname in pairs:
        attr = target.data.color_attributes[dname]
        n = b.node("GeometryNodeStoreNamedAttribute", data_type=attr.data_type, domain=attr.domain)
        b.link(geo, n.inputs["Geometry"])
        n.inputs["Name"].default_value = dname
        b.link(sampled(b.named(sname, 'FLOAT_COLOR')), n.inputs["Value"])
        geo = n.outputs["Geometry"]
    return geo


_FACE_ATTR = "allset_transfer_face"
BORDER_WEIGHT = 0.5         # how much of the closest place's color comes from border corners before it counts


def _uv_pairs(target, sources, uv_sets):
    if uv_sets == 'ALL':
        return [(n, n) for n in _uv_names(sources) if n in target.data.uv_layers]
    act, dst = sources[0].data.uv_layers.active, target.data.uv_layers.active
    return [(act.name, dst.name)] if act is not None and dst is not None else []


def add_face_samples(target, src_obj, uv_pairs, color_pairs):
    """UV sets and color sets (Color borders Preserve) by the closest point: a UV point takes the source UVs at the
    closest place to its vertex. A color corner too, except where that place is at a source color border: then it
    reads the source face closest to the middle of its own face, so color borders stay where they are."""
    ng, b, geo, out = _new_group("Transfer Attributes")
    info = b.node("GeometryNodeObjectInfo", transform_space='RELATIVE')
    info.inputs["Object"].default_value = src_obj
    n = b.node("GeometryNodeStoreNamedAttribute", data_type='INT', domain='FACE')
    b.link(info.outputs["Geometry"], n.inputs["Geometry"])
    n.inputs["Name"].default_value = _FACE_ATTR
    b.link(b.index(), n.inputs["Value"])
    surface = _triangulated(b, n.outputs["Geometry"])

    def nearest(value, dtype, at=None, group=None):
        n = b.node("GeometryNodeSampleNearestSurface", data_type=dtype)
        b.link(surface, n.inputs["Mesh"])
        b.link(value, n.inputs["Value"])
        if at is not None:
            b.link(at, n.inputs["Sample Position"])
        if group is not None:
            b.link(b.named(_FACE_ATTR, 'INT'), n.inputs["Group ID"])
            b.link(group, n.inputs["Sample Group ID"])
        return n.outputs["Value"]

    face = b.named(_FACE_ATTR, 'INT')
    own = nearest(face, 'INT', at=b.on_domain(b.position(), 'FACE'))      # the source face for this target face
    other_face = b.compare('NOT_EQUAL', nearest(face, 'INT'), own)

    def preserved(value):
        # a source corner on a color border: its color differs from its point's mean color
        spread = b.vmath('DISTANCE', value, b.on_domain(value, 'POINT', 'FLOAT_COLOR'), out="Value")
        border = nearest(b.compare('GREATER_THAN', spread, 1e-4, dtype='FLOAT'), 'FLOAT')
        both = b.node("FunctionNodeBooleanMath", operation='AND')
        b.link(b.compare('GREATER_THAN', border, BORDER_WEIGHT, dtype='FLOAT'), both.inputs[0])
        b.link(other_face, both.inputs[1])
        return b.switch('RGBA', both.outputs[0], nearest(value, 'FLOAT_COLOR'),
                        nearest(value, 'FLOAT_COLOR', group=own))

    for sname, dname in uv_pairs:
        n = b.node("GeometryNodeStoreNamedAttribute", data_type='FLOAT2', domain='CORNER')
        b.link(geo, n.inputs["Geometry"])
        n.inputs["Name"].default_value = dname
        b.link(nearest(b.named(sname), 'FLOAT_VECTOR'), n.inputs["Value"])
        geo = n.outputs["Geometry"]
    b.link(_store_colors(b, geo, target, color_pairs, preserved), out)
    return _nodes_modifier(target, "Transfer Attributes", ng)


def add_point_colors(target, src_obj, pairs):
    """Color borders Ignore: every corner of a target point takes the source color at the point's closest place."""
    ng, b, geo, out = _new_group("Transfer Attributes Colors")
    surface = _closest_surface(b, src_obj)

    def sampled(value):
        n = b.node("GeometryNodeSampleNearestSurface", data_type='FLOAT_COLOR')
        b.link(surface, n.inputs["Mesh"])
        b.link(value, n.inputs["Value"])
        return n.outputs["Value"]

    b.link(_store_colors(b, geo, target, pairs, sampled), out)
    return _nodes_modifier(target, "Transfer Attributes Colors", ng)


def add_uv_space(target, sources, positions, normals, uv_pairs, color_pairs):
    """Sample space UV: each target point takes the source's position / normal / UVs / colors at the same UV
    (the active UV sets); points whose UV is outside the source's UVs keep theirs."""
    src_uv = next((s.data.uv_layers.active.name for s in sources if s.data.uv_layers.active), None)
    dst_uv = target.data.uv_layers.active.name if target.data.uv_layers.active else None
    if src_uv is None or dst_uv is None:
        return None
    ng, b, geo, out = _new_group("Transfer Attributes UV")
    src = _triangulated(b, _joined(b, sources, 'ORIGINAL'), keep_normals=normals)
    valid = []

    def sampled(value, dtype='FLOAT_COLOR'):
        n = b.node("GeometryNodeSampleUVSurface", data_type=dtype)
        b.link(src, n.inputs["Mesh"])
        b.link(value, n.inputs["Value"])
        b.link(b.named(src_uv), n.inputs["UV Map"])
        b.link(b.named(dst_uv), n.inputs["Sample UV"])
        valid.append(n.outputs["Is Valid"])
        return n.outputs["Value"]

    for sname, dname in uv_pairs:
        value = sampled(b.named(sname), 'FLOAT_VECTOR')
        n = b.node("GeometryNodeStoreNamedAttribute", data_type='FLOAT2', domain='CORNER')
        b.link(geo, n.inputs["Geometry"])
        n.inputs["Name"].default_value = dname
        b.link(b.switch('VECTOR', valid[-1], b.named(dname), value), n.inputs["Value"])
        geo = n.outputs["Geometry"]
    geo = _store_colors(b, geo, target, color_pairs, sampled)
    if normals:
        normal = b.node("GeometryNodeInputNormal").outputs[0]
        value = sampled(normal, 'FLOAT_VECTOR')
        n = b.node("GeometryNodeSetMeshNormal", mode='FREE', domain='POINT')
        b.link(geo, n.inputs["Mesh"])
        b.link(b.switch('VECTOR', valid[-1], normal, value), n.inputs["Custom Normal"])
        geo = n.outputs[0]
    if positions:
        value = sampled(b.position(), 'FLOAT_VECTOR')
        n = b.node("GeometryNodeSetPosition")
        b.link(geo, n.inputs["Geometry"])
        b.link(valid[-1], n.inputs["Selection"])
        b.link(value, n.inputs["Position"])
        geo = n.outputs[0]
    b.link(geo, out)
    return _nodes_modifier(target, "Transfer Attributes UV", ng)


CORNER_ATTR = "allset_transfer_corner"


def corner_map(sources, target):
    """For every corner of ``target`` the corner of the joined ``sources`` at the same vertex of the face with the
    same vertices (-1 where no source face has them)."""
    def corners(me):
        verts = [0] * len(me.loops)
        me.loops.foreach_get("vertex_index", verts)
        return verts, [(p.loop_start, p.loop_total) for p in me.polygons]

    faces, offset = {}, 0
    for src in sources:
        verts, polys = corners(src.data)
        for start, total in polys:
            face = verts[start:start + total]
            faces.setdefault(frozenset(face), {v: offset + start + i for i, v in enumerate(face)})
        offset += len(verts)
    verts, polys = corners(target.data)
    out = [-1] * len(verts)
    for start, total in polys:
        face = verts[start:start + total]
        match = faces.get(frozenset(face))
        if match is not None:
            for i, v in enumerate(face):
                out[start + i] = match.get(v, -1)
    return out, offset


def add_by_component(target, sources, normals, uv_pairs, color_pairs):
    """Sample space Component: a face corner takes the source corner at the same vertex of the face with the same
    vertices (UVs and corner colors, also on a mirrored copy whose faces run the other way round); normals and point
    colors go by point number. The corner pairs are kept on the target as an integer corner attribute; the values
    stay live."""
    mapping, count = corner_map(sources, target)
    me = target.data
    name, i = CORNER_ATTR, 1
    while name in me.attributes:
        i += 1
        name = f"{CORNER_ATTR}_{i}"
    me.attributes.new(name, 'INT', 'CORNER').data.foreach_set("value", mapping)
    ng, b, geo, out = _new_group("Transfer Attributes Component")
    src = _joined(b, sources, 'ORIGINAL')
    sizes = [b.node("GeometryNodeAttributeDomainSize", component='MESH') for _ in range(2)]
    b.link(src, sizes[0].inputs[0])
    b.link(geo, sizes[1].inputs[0])
    same_points = b.compare('EQUAL', sizes[0].outputs["Point Count"], sizes[1].outputs["Point Count"])
    corner = b.named(name, 'INT')
    has = b.node("FunctionNodeBooleanMath", operation='AND')      # a source corner, and the source as it was
    b.link(b.compare('GREATER_EQUAL', corner, 0), has.inputs[0])
    b.link(b.compare('EQUAL', sizes[0].outputs["Face Corner Count"], count), has.inputs[1])
    has = has.outputs[0]

    def store(geo, dname, dtype, domain, value, kind):
        n = b.node("GeometryNodeStoreNamedAttribute", data_type=dtype, domain=domain)
        b.link(geo, n.inputs["Geometry"])
        n.inputs["Name"].default_value = dname
        sample_dtype = 'FLOAT_VECTOR' if kind == 'VECTOR' else 'FLOAT_COLOR'
        if domain == 'CORNER':
            got = b.sample(src, value, corner, sample_dtype, 'CORNER')
            cond = has
        else:
            got = b.sample(src, value, b.index(), sample_dtype, 'POINT')
            cond = same_points
        own = b.named(dname, sample_dtype)
        b.link(b.switch(kind, cond, own, got), n.inputs["Value"])
        return n.outputs["Geometry"]

    for sname, dname in uv_pairs:
        geo = store(geo, dname, 'FLOAT2', 'CORNER', b.named(sname), 'VECTOR')
    for sname, dname in color_pairs:
        attr = me.color_attributes[dname]
        geo = store(geo, dname, attr.data_type, attr.domain, b.named(sname, 'FLOAT_COLOR'), 'RGBA')
    if normals:
        normal = b.node("GeometryNodeInputNormal").outputs[0]
        value = b.sample(src, normal, b.index(), 'FLOAT_VECTOR', 'POINT')
        n = b.node("GeometryNodeSetMeshNormal", mode='FREE', domain='POINT')
        b.link(geo, n.inputs["Mesh"])
        b.link(b.switch('VECTOR', same_points, normal, value), n.inputs["Custom Normal"])
        geo = n.outputs[0]
    n = b.node("GeometryNodeRemoveAttribute")       # the pairs are not part of the result
    b.link(geo, n.inputs["Geometry"])
    n.inputs["Name"].default_value = name
    b.link(n.outputs[0], out)
    return _nodes_modifier(target, "Transfer Attributes Component", ng)


def add_topology_positions(target, sources):
    """Sample space Topology positions: point n takes the source's point n (in the objects' own coordinates), only
    when both have as many points."""
    ng, b, geo, out = _new_group("Transfer Attributes Positions")
    src = _joined(b, sources, 'ORIGINAL')
    value = b.sample(src, b.position(), b.index())
    counts = [b.node("GeometryNodeAttributeDomainSize", component='MESH') for _ in range(2)]
    b.link(src, counts[0].inputs[0])
    b.link(geo, counts[1].inputs[0])
    n = b.node("GeometryNodeSetPosition")
    b.link(geo, n.inputs["Geometry"])
    b.link(b.compare('EQUAL', counts[0].outputs["Point Count"], counts[1].outputs["Point Count"]),
           n.inputs["Selection"])
    b.link(value, n.inputs["Position"])
    b.link(n.outputs[0], out)
    return _nodes_modifier(target, "Transfer Attributes Positions", ng)


def _data_transfer(target, source, name, world):
    dt = target.modifiers.new(name, 'DATA_TRANSFER')
    dt.object = source
    dt.use_object_transform = world
    return dt


def _set_layers(dt, uv_sets, color_sets):
    for kind, mode in (("uv", uv_sets), ("vcol_loop", color_sets), ("vcol_vert", color_sets)):
        if mode == 'OFF':
            continue
        setattr(dt, f"layers_{kind}_select_src", 'ALL' if mode == 'ALL' else 'ACTIVE')
        setattr(dt, f"layers_{kind}_select_dst", 'NAME' if mode == 'ALL' else 'ACTIVE')


def _color_types(dt, color_sets, mapping):
    dt.use_vert_data = True
    dt.data_types_verts = {'COLOR_VERTEX'}
    dt.vert_mapping = 'TOPOLOGY' if mapping == 'TOPOLOGY' else 'POLYINTERP_NEAREST'


def _make_layers(context, target, dt):
    """The target gets the UV / color layers the source has (Maya makes the missing sets)."""
    context.view_layer.update()          # a hidden source mesh is evaluated only once a modifier reads it
    with context.temp_override(object=target, active_object=target, selected_objects=[target],
                               selected_editable_objects=[target]):
        try:
            bpy.ops.object.datalayout_transfer(modifier=dt.name)
        except RuntimeError:
            pass


def add_transfer(context, sources, target, positions, normals, uv_sets, color_sets, sample_space, search_method,
                 mirroring='OFF', flip_uvs='OFF', color_borders='PRESERVE'):
    """Add the modifiers that carry the transfer to ``target``; returns their names."""
    if not isinstance(sources, (list, tuple)):
        sources = [sources]
    made = []
    if not (positions or normals or uv_sets != 'OFF' or color_sets != 'OFF'):
        return made
    # UV, Component and Topology compare the objects' own coordinates, unmirrored
    by_number = sample_space in ('UV', 'COMPONENT', 'TOPOLOGY')
    flip_uvs = flip_uvs if uv_sets != 'OFF' else 'OFF'
    if by_number:
        mirroring = flip_uvs = 'OFF'
    source = make_source(target, sources, sample_space == 'LOCAL' or by_number, mirroring, flip_uvs)
    world = True              # the hidden source already sits in the target's frame for Local
    if positions and not by_number:
        made.append(add_closest_positions(target, source).name)
    elif positions and sample_space in ('COMPONENT', 'TOPOLOGY'):
        made.append(add_topology_positions(target, sources).name)
    uv_space = sample_space == 'UV'
    component = sample_space == 'COMPONENT'
    nodes_read = uv_space or component       # these read UVs and colors in Geometry Nodes below
    mapping = loop_mapping(sample_space, search_method)
    if normals and not nodes_read:
        # one normal per vertex, read where the vertex is: Blender's projection along a normal would use each face
        # corner's own normal and split a hard-edged target's vertices
        dt = _data_transfer(target, source, "Transfer Attributes Normals", world)
        dt.use_loop_data = True
        dt.data_types_loops = {'CUSTOM_NORMAL'}
        dt.loop_mapping = 'TOPOLOGY' if mapping == 'TOPOLOGY' else 'POLYINTERP_NEAREST'
        made.append(dt.name)
    # UV space and Color borders Ignore read colors per point; by the closest point UVs and colors are read per
    # face (Geometry Nodes); along the normal and by point number a Data Transfer reads them
    per_point_colors = color_sets != 'OFF' and not component and (uv_space or color_borders == 'IGNORE')
    by_face = not by_number and search_method == 'CLOSEST_POINT'
    face_pairs = []
    if uv_sets != 'OFF' or color_sets != 'OFF':
        dt = _data_transfer(target, source, "Transfer Attributes", world)
        dt.use_loop_data = True
        dt.data_types_loops = ({'UV'} if uv_sets != 'OFF' else set()) | (
            {'COLOR_CORNER'} if color_sets != 'OFF' else set())
        dt.loop_mapping = mapping
        if color_sets != 'OFF':
            _color_types(dt, color_sets, mapping)
        _set_layers(dt, uv_sets, color_sets)
        _make_layers(context, target, dt)
        dt_uv = uv_sets != 'OFF' and not by_face and not nodes_read
        dt_colors = color_sets != 'OFF' and not by_face and not per_point_colors and not component
        if by_face:
            face_pairs = [_uv_pairs(target, sources, uv_sets) if uv_sets != 'OFF' else [],
                          _color_pairs(target, sources, color_sets)
                          if color_sets != 'OFF' and not per_point_colors else []]
        if not (dt_uv or dt_colors):
            target.modifiers.remove(dt)          # it only made the layers; the values come from the nodes below
        else:
            dt.data_types_loops = ({'UV'} if dt_uv else set()) | ({'COLOR_CORNER'} if dt_colors else set())
            dt.use_vert_data = dt_colors
            made.append(dt.name)
    if face_pairs and (face_pairs[0] or face_pairs[1]):
        made.append(add_face_samples(target, source, *face_pairs).name)
    uv_pairs = _uv_pairs(target, sources, uv_sets) if nodes_read and uv_sets != 'OFF' else []
    pairs = _color_pairs(target, sources, color_sets) if per_point_colors or (
        component and color_sets != 'OFF') else []
    if component and (normals or uv_pairs or pairs):
        made.append(add_by_component(target, sources, normals, uv_pairs, pairs).name)
    elif uv_space and (positions or normals or uv_pairs or pairs):
        md = add_uv_space(target, sources, positions, normals, uv_pairs, pairs)
        if md is not None:
            made.append(md.name)
    elif pairs:
        made.append(add_point_colors(target, source, pairs).name)
    return made


class ALLSET_OT_transfer_attributes(bpy.types.Operator):
    """Maya Transfer Attributes: the last selected mesh takes vertex positions, normals, UV sets and color sets
    from the other selected meshes, live (press and hold the menu item for the Transfer Attributes Options)"""
    bl_idname = "allset.transfer_attributes"
    bl_label = "Transfer Attributes"
    bl_options = {'REGISTER', 'UNDO'}

    positions: EnumProperty(name="Vertex position", items=_ONOFF, default='OFF')
    normals: EnumProperty(name="Vertex normal", items=_ONOFF, default='OFF')
    uv_sets: EnumProperty(name="UV Sets", items=_SETS, default='ALL')
    color_sets: EnumProperty(name="Color Sets", items=_SETS, default='ALL')
    sample_space: EnumProperty(name="Sample space", default='WORLD',
                               items=(('WORLD', "World", ""), ('LOCAL', "Local", ""), ('UV', "UV", ""),
                                      ('COMPONENT', "Component", ""), ('TOPOLOGY', "Topology", "")))
    mirroring: EnumProperty(name="Mirroring", default='OFF',
                            items=(('OFF', "Off", ""), ('X', "X", ""), ('Y', "Y", ""), ('Z', "Z", "")))
    flip_uvs: EnumProperty(name="Flip UVs", default='OFF', items=(('OFF', "Off", ""), ('U', "U", ""), ('V', "V", "")))
    color_borders: EnumProperty(name="Color borders", default='PRESERVE',
                                items=(('IGNORE', "Ignore", ""), ('PRESERVE', "Preserve", "")))
    search_method: EnumProperty(name="Search method", default='CLOSEST_POINT',
                                items=(('ALONG_NORMAL', "Closest along normal", ""),
                                       ('CLOSEST_POINT', "Closest to point", "")))
    option_box: BoolProperty(options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT'

    def invoke(self, context, event):
        if self.option_box:   # Maya option box: the Transfer Attributes Options window
            return context.window_manager.invoke_props_dialog(self, title="Transfer Attributes Options",
                                                              confirm_text="Transfer", width=540)
        return self.execute(context)

    def draw(self, context):
        lay = self.layout
        lay.use_property_split = True
        lay.label(text="Attributes To Transfer")
        for name in ("positions", "normals", "uv_sets", "color_sets"):
            lay.row().prop(self, name, expand=True)
        lay.label(text="Attribute Settings")
        # two rows of radio buttons like Maya (World Local UV Component, then Topology), label | buttons by hand
        for i, items in enumerate((('WORLD', 'LOCAL', 'UV', 'COMPONENT'), ('TOPOLOGY',))):
            split = lay.split(factor=0.962).split(factor=0.395)     # line up with the property-split rows
            split.use_property_split = False
            left = split.row()
            left.alignment = 'RIGHT'
            left.label(text="Sample space" if i == 0 else "")
            right = split.row(align=True)
            for item in items:
                right.prop_enum(self, "sample_space", item)
            for _ in range(4 - len(items)):
                right.label(text="")
        lay.row().prop(self, "mirroring", expand=True)
        for name, on in (("flip_uvs", self.uv_sets != 'OFF'), ("color_borders", self.color_sets != 'OFF')):
            row = lay.row()
            row.enabled = on              # like Maya: greyed while that attribute is Off
            row.prop(self, name, expand=True)
        lay.row().prop(self, "search_method", expand=True)

    def execute(self, context):
        sources, target = _targets(context)
        if target is None:
            self.report({'ERROR'}, ERR_SELECT)
            return {'CANCELLED'}
        if self.sample_space == 'UV':
            bare = [ob.name for ob in (*sources, target) if not ob.data.uv_layers]
            if bare:
                self.report({'ERROR'}, ERR_UV_SPACE_UV.format(", ".join(bare)))
                return {'CANCELLED'}
        made = add_transfer(context, sources, target, self.positions == 'ON', self.normals == 'ON', self.uv_sets,
                            self.color_sets, self.sample_space, self.search_method, self.mirroring, self.flip_uvs,
                            self.color_borders)
        if not made:
            results.result(self, "Transfer Attributes: nothing to transfer (every attribute is Off)")
            return {'CANCELLED'}
        results.result(self, f"Transfer Attributes: {target.name} from {', '.join(s.name for s in sources)}")
        return {'FINISHED'}


classes = (ALLSET_OT_transfer_attributes,)
