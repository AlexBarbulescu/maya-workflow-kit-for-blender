"""#521 Unfold flattens a shell in its true shape: a flat strip bent in its own plane comes out bent the same way, with
every edge at one scale, like Maya. With Prevent self border intersections on (the default) a strip coiled past a
full turn keeps its border apart; with it off the strip unfolds in its true shape even where it overlaps itself."""

import json
import math
from importlib import import_module

import bmesh
import bpy

import kit

uvt = import_module(kit.MODULE + ".operators.uv_tools")


def _mesh(points, quads, uvs):
    if bpy.context.active_object is not None and bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    me = bpy.data.meshes.new("strip")
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    vs = [bm.verts.new(p) for p in points]
    for q in quads:
        f = bm.faces.new([vs[i] for i in q])
        for loop, i in zip(f.loops, q):
            loop[uv].uv = uvs[i]
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("strip", me)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.context.scene.tool_settings.use_uv_select_sync = True
    bpy.ops.mesh.select_all(action='SELECT')
    return ob


def _ring(angle_deg, length=10.0, width=0.3, n=40):
    """A flat strip bent in its own plane into an arc of ``angle_deg``; its UVs a straight band."""
    pts, uvs = [], []
    ang = math.radians(angle_deg)
    rad = length / ang
    for i in range(n + 1):
        t = ang * i / n - ang / 2
        for w in (-width / 2, width / 2):
            pts.append(((rad + w) * math.sin(t), (rad + w) * math.cos(t), 0.0))
            uvs.append((i / n, (w + width / 2) / length))
    return _mesh(pts, [[2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1] for i in range(n)], uvs)


def _coil(turns=1.5, r=1.0, R=2.0, pitch=0.3, per_turn=24):
    """A flat-ish ring strip rising slowly through ``turns`` turns (its true shape overlaps itself); UVs straight."""
    n = int(turns * per_turn)
    pts, uvs = [], []
    for i in range(n + 1):
        t = 2 * math.pi * i / per_turn
        for rad in (r, R):
            pts.append((rad * math.cos(t), rad * math.sin(t), pitch * t / (2 * math.pi)))
            uvs.append((i / n, (rad - r) / (R - r) * 0.05))
    return _mesh(pts, [[2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1] for i in range(n)], uvs)


def _scale_spread(ob):
    """Spread (std / mean) of UV edge length / 3D edge length over every face edge: 0 = the true shape."""
    bm = bmesh.from_edit_mesh(ob.data)
    uv = bm.loops.layers.uv.active
    r = []
    for f in bm.faces:
        ls = f.loops
        for i in range(len(ls)):
            a, b = ls[i], ls[(i + 1) % len(ls)]
            r.append((a[uv].uv - b[uv].uv).length / (a.vert.co - b.vert.co).length)
    m = sum(r) / len(r)
    return math.sqrt(sum((x - m) ** 2 for x in r) / len(r)) / m


def _border_crossings(ob):
    bm = bmesh.from_edit_mesh(ob.data)
    uv = bm.loops.layers.uv.active
    segs = [(tuple(l[uv].uv), tuple(l.link_loop_next[uv].uv), {l.vert.index, l.link_loop_next.vert.index})
            for e in bm.edges if e.is_boundary for l in e.link_loops]

    def side(p, q, s):
        return (q[0] - p[0]) * (s[1] - p[1]) - (q[1] - p[1]) * (s[0] - p[0])
    n = 0
    for i in range(len(segs)):
        for j in range(i + 1, len(segs)):
            (a, b, va), (c, d, vc) = segs[i], segs[j]
            if va & vc:
                continue
            if side(c, d, a) * side(c, d, b) < 0 and side(a, b, c) * side(a, b, d) < 0:
                n += 1
    return n


def _unfold(**changes):
    values = dict(uvt.option_values("uv_unfold"))
    values.update(changes)
    assert bpy.ops.allset.uv_unfold(options=json.dumps(values)) == {'FINISHED'}


def test_a_strip_bent_in_its_plane_unfolds_bent():
    for angle in (300, 340):
        ob = _ring(angle)
        assert _scale_spread(ob) > 0.03          # the straight UVs are stretched against the bent strip
        _unfold()
        spread = _scale_spread(ob)
        assert spread < 1e-3, (angle, spread)
        assert _border_crossings(ob) == 0


def test_unfold_iterations_0_also_gives_the_true_shape():
    ob = _ring(300)
    _unfold(iterations=0)
    assert _scale_spread(ob) < 1e-3


def test_prevent_self_border_intersections():
    ob = _coil()
    _unfold()
    assert _border_crossings(ob) == 0
    ob = _coil()
    _unfold(prevent_border=False)
    assert _border_crossings(ob) > 0             # the true shape of a strip coiled past a full turn overlaps itself
    assert _scale_spread(ob) < 1e-3
