"""Issue #488: UV > Automatic with 3, 4, 5, 6, 8 and 12 planes.

Like Maya, 3 planes = the three axes (a face and its back share a plane), 4 = a tetrahedron with
one plane to the front, 5 = front and back plus three around the front-back axis, 6 = the six axis sides, 8 = an
octahedron, 12 = a dodecahedron. A face takes the plane closest to its polygon normal (ties: the plane pointing
most along X), faces on one plane that share an edge form a shell, and the shells are packed into 0-1."""

import math
from importlib import import_module

import bpy

import kit

al = import_module(kit.MODULE + ".operators.autoproj_layout")
create = import_module(kit.MODULE + ".operators.create")


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _cube_faces():
    pts = [(x, y, z) for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (-0.5, 0.5)]
    i = {p: k for k, p in enumerate(pts)}
    q = lambda *c: [i[p] for p in c]  # noqa: E731
    faces = [q((-.5, -.5, .5), (.5, -.5, .5), (.5, .5, .5), (-.5, .5, .5)),       # +Z
             q((-.5, .5, -.5), (.5, .5, -.5), (.5, -.5, -.5), (-.5, -.5, -.5)),   # -Z
             q((-.5, .5, .5), (.5, .5, .5), (.5, .5, -.5), (-.5, .5, -.5)),       # +Y
             q((-.5, -.5, -.5), (.5, -.5, -.5), (.5, -.5, .5), (-.5, -.5, .5)),   # -Y
             q((.5, -.5, .5), (.5, -.5, -.5), (.5, .5, -.5), (.5, .5, .5)),       # +X
             q((-.5, -.5, -.5), (-.5, -.5, .5), (-.5, .5, .5), (-.5, .5, -.5))]   # -X
    return pts, faces


def test_frames_are_unit_right_handed_and_shaped_like_maya():
    want = {3: 3, 4: 4, 5: 5, 6: 6, 8: 8, 12: 12}
    for count, ps in al.PLANE_SETS.items():
        assert len(ps.frames) == want[count], count
        for n, u, v in ps.frames:
            assert abs(_dot(u, u) - 1) < 1e-9 and abs(_dot(v, v) - 1) < 1e-9 and abs(_dot(u, v)) < 1e-9
            assert abs(_dot(n, n) - 1) < 1e-9
    normals = {c: [f[0] for f in ps.frames] for c, ps in al.PLANE_SETS.items()}
    assert all(any(abs(abs(n[k]) - 1) < 1e-6 for n in normals[3]) for k in range(3)), "3 = the three axes"
    assert sorted(round(n[2], 4) for n in normals[4]) == [-0.3333] * 3 + [1.0]
    assert sorted(round(n[2], 4) for n in normals[5]) == [-1.0, 0.0, 0.0, 0.0, 1.0]
    assert all(max(abs(c) for c in n) > 1 - 1e-6 for n in normals[6])
    assert all(all(abs(abs(c) - 1 / math.sqrt(3)) < 1e-5 for c in n) for n in normals[8])
    # dodecahedron: neighbouring face normals 63.43 degrees apart
    near = min(math.degrees(math.acos(max(-1, min(1, _dot(a, b))))) for a in normals[12] for b in normals[12] if a != b)
    assert abs(near - 63.435) < 0.01, near


def test_face_takes_the_closest_plane_ties_go_to_x():
    assert al.plane_of((0.6, 0.8, 0.0), 6) == next(i for i, f in enumerate(al.PLANE_SETS[6].frames) if f[0][1] > 0.99)
    tie = al.plane_of((-math.sqrt(0.5), math.sqrt(0.5), 0.0), 6)
    assert al.PLANE_SETS[6].frames[tie][0][0] < -0.99, "a tie goes to the plane along X"
    a = al.plane_of((0.0, 0.0, 1.0), 3)
    assert al.plane_of((0.0, 0.0, -1.0), 3) == a, "3 planes: a face and its back share a plane"


def test_cube_shells_per_plane_count():
    pts, faces = _cube_faces()
    for count, shells in ((3, 6), (6, 6)):
        got = al.assign_planes(pts, faces, planes=count)
        assert len(got) == shells, (count, got)
    for count in (4, 5, 8, 12):
        got = al.assign_planes(pts, faces, planes=count)
        assert sorted(f for _p, fs in got for f in fs) == list(range(6))
        for plane, fs in got:
            assert all(al.plane_of(al.face_normal(pts, faces[f]), count) == plane for f in fs)


def test_layout_packs_into_the_square_without_overlap():
    boxes = [(0, 0, 1, 2), (5, 5, 6, 5.5), (0, 0, 0.3, 0.3), (-2, -1, 1, 0), (0, 0, 0.5, 0.5)]
    lay = al.layout(boxes, 0.2)
    rects = [lay.bbox(i) for i in range(len(boxes))]
    for r in rects:
        assert -1e-9 <= r[0] <= r[2] <= 1 + 1e-9 and -1e-9 <= r[1] <= r[3] <= 1 + 1e-9, r
    for i, a in enumerate(rects):
        for b in rects[i + 1:]:
            assert a[2] <= b[0] + 1e-9 or b[2] <= a[0] + 1e-9 or a[3] <= b[1] + 1e-9 or b[3] <= a[1] + 1e-9, (a, b)
    k = (rects[0][2] - rects[0][0]) / 1.0
    assert abs((rects[3][2] - rects[3][0]) - 3 * k) < 1e-9, "one scale for every shell"
    assert abs(lay.transform(1, 5, 5)[0] - rects[1][0]) < 1e-12
    assert max(r[2] for r in rects) > 0.9 or max(r[3] for r in rects) > 0.9, "the square is filled to one side"
    assert al.layout([]).places == []


def _shell_count(ob):
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    uv = bm.loops.layers.uv.active
    parent = {f.index: f.index for f in bm.faces}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for e in bm.edges:
        a, b = (list(e.link_faces) + [None, None])[:2]
        if a is None or b is None:
            continue
        ua = {lp.vert: lp[uv].uv.copy() for lp in a.loops}
        ub = {lp.vert: lp[uv].uv.copy() for lp in b.loops}
        if all((ua[v] - ub[v]).length < 1e-6 for v in e.verts):
            parent[find(a.index)] = find(b.index)
    n = len({find(f.index) for f in bm.faces})
    bm.free()
    return n


def test_menu_automatic_on_a_sphere():
    """A sphere gets one shell per plane with 4, 5 and 12 planes and one per side of each axis with 3."""
    for planes, shells in ((3, 6), (4, 4), (5, 5), (6, 6), (12, 12)):
        for ob in list(bpy.data.objects):
            bpy.data.objects.remove(ob)
        ob = create.create(bpy.context, 'SPHERE')
        if bpy.context.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        for o in bpy.context.view_layer.objects:
            o.select_set(o == ob)
        bpy.context.view_layer.objects.active = ob
        assert bpy.ops.allset.menu_item(item="UV/Automatic") == {'FINISHED'}
        bpy.context.window_manager.allset_history.planes_text = str(planes)
        if bpy.context.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        assert _shell_count(ob) == shells, (planes, _shell_count(ob))
