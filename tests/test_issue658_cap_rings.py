"""Capped Cone / Pyramid / Prism and round-capped Cylinder (#658 follow-up): with Subdivisions Caps >= 2 the points
start with the bottom cap's innermost ring and the faces go strip by strip from there, like the Cylinder's; round
cap rings are evenly spaced in UV; Round Cap Height Compensation keeps a side of at least 0.01 and shrinks the caps
when Height leaves no room for them."""
import math
from importlib import import_module

import kit  # noqa: F401  (test environment)

ps = import_module(kit.MODULE + ".operators.prim_shapes")


def _build(node_type, **kw):
    return ps.build(node_type, {**ps.defaults(node_type), **kw})


def _radius(p):
    return round(math.hypot(p[0], p[2]), 4)


def test_capped_shapes_start_with_the_innermost_cap_ring():
    for node_type, caps, sides in (("polyCone", "subdivisionsCap", "subdivisionsAxis"),
                                   ("polyPyramid", "subdivisionsCaps", "numberOfSides"),
                                   ("polyPrism", "subdivisionsCaps", "numberOfSides")):
        n = 6 if node_type == "polyCone" else (4 if node_type == "polyPyramid" else 3)
        kw = {caps: 2, sides: n, "axisX": 0.0, "axisY": 1.0, "axisZ": 0.0}
        m = _build(node_type, **kw)
        rim = max(_radius(p) for p in m.verts)
        first, second = {_radius(p) for p in m.verts[:n]}, {_radius(p) for p in m.verts[n:2 * n]}
        assert len(first) == 1 and abs(first.pop() - rim / 2) < 1e-3 and second == {rim}, (node_type, second, rim)
        f0 = list(m.faces[0])
        assert f0 == [0, 1, n + 1, n], (node_type, f0)             # the first strip: inner ring -> rim
        fans = [f for f in m.faces if len(f) == 3]
        centre = len(m.verts) - 2
        assert list(fans[0]) == [1, 0, centre], (node_type, fans[0])


def test_capped_shapes_keep_caps_one_layout():
    for node_type, caps in (("polyCone", "subdivisionsCap"), ("polyPyramid", "subdivisionsCaps"),
                            ("polyPrism", "subdivisionsCaps")):
        for c in (0, 1, 2, 3):
            m = _build(node_type, **{caps: c})
            assert len(m.uvs) == len(m.faces) and all(len(u) == len(f) for u, f in zip(m.uvs, m.faces))


def test_round_cap_rings_evenly_spaced_in_uv():
    for node_type, caps, centre_v, uv_r in (("polyCylinder", "subdivisionsCaps", 0.15625, 0.15625),
                                            ("polyCone", "subdivisionsCap", 0.25, 0.25)):
        m = _build(node_type, **{caps: 3, "roundCap": True})
        rings = set()
        for f, fu in zip(m.faces, m.uvs):
            for v, uv in zip(f, fu):
                p = m.verts[v]
                if p[1] < -0.5 and _radius(p) > 1e-6:      # bottom cap points off the centre
                    rings.add(round(math.hypot(uv[0] - 0.5, uv[1] - centre_v) / uv_r, 4))
        assert {0.3333, 0.6667, 1.0} <= rings, (node_type, sorted(rings))


def test_height_compensation_keeps_a_side_and_shrinks_the_caps():
    def heights(h, r):
        m = _build("polyCylinder", height=h, radius=r, subdivisionsCaps=1, roundCap=True,
                   roundCapHeightCompensation=True, axisX=0.0, axisY=1.0, axisZ=0.0)
        ys = sorted({round(p[1], 4) for p in m.verts})
        return ys, max(_radius(p) for p in m.verts)
    assert heights(3.0, 1.0) == ([-1.5, -0.5, 0.5, 1.5], 1.0)
    assert heights(2.0, 1.0) == ([-1.0, -0.005, 0.005, 1.0], 0.995)
    assert heights(0.5, 2.0) == ([-0.25, -0.005, 0.005, 0.25], 0.245)


def test_pipe_height_compensation_on_a_low_pipe():
    """A pipe lower than its round caps: walls 0.005 tall, the pipe gets thinner (at least 0.01) so the caps fit."""
    def shape(h, t):
        m = _build("polyPipe", height=h, radius=1.0, thickness=t, subdivisionsCaps=2, subdivisionsAxis=4,
                   roundCap=True, roundCapHeightCompensation=True)
        return sorted({round(p[1], 4) for p in m.verts}), round(min(_radius(p) for p in m.verts), 4)
    assert shape(2.0, 0.5) == ([-0.5, -0.25, 0.25, 0.5], 0.5)            # tall enough: as before
    assert shape(0.4, 0.5) == ([-0.1, -0.005, 0.005, 0.1], 0.81)
    assert shape(0.0, 0.5) == ([-0.0075, -0.0025, 0.0025, 0.0075], 0.99)
