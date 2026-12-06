"""#661: the face marquee rules on screen polygons. Whole face picks every polygon a rectangle touches (a side across
it, a corner inside it, or the rectangle inside the polygon); Center picks the polygons whose mean corner is inside.
A lasso follows the same rule with its outline (like Maya's Lasso). Faces start at Whole face in the 3D View and the
UV Editor. The real drags: tests/gui/gui_issue661_face_marquee.py."""

from importlib import import_module

import numpy as np

import kit

fm = import_module(kit.MODULE + ".operators.face_marquee")


def _grid():
    """Four unit squares in a 2 x 2 block from (0, 0) to (2, 2): points r * 3 + c at (c, r)."""
    xy = np.array([(c, r) for r in range(3) for c in range(3)], float)
    quads = [(0, 1, 4, 3), (1, 2, 5, 4), (3, 4, 7, 6), (4, 5, 8, 7)]
    cv = np.array([v for q in quads for v in q])
    cn = np.array([q[(k + 1) % 4] for q in quads for k in range(4)])
    cf = np.repeat(np.arange(4), 4)
    return xy, cv, cn, cf


def test_whole_and_center():
    xy, cv, cn, cf = _grid()
    strip = (0.2, 0.9, 1.8, 1.1)               # across the middle line: touches all four, holds no centre
    assert fm.polygon_hits(xy, cv, cn, cf, 4, strip, True).tolist() == [True] * 4
    assert fm.polygon_hits(xy, cv, cn, cf, 4, strip, False).tolist() == [False] * 4
    inside = (0.4, 0.4, 0.6, 0.6)              # inside the first square, round its centre
    assert fm.polygon_hits(xy, cv, cn, cf, 4, inside, True).tolist() == [True, False, False, False]
    assert fm.polygon_hits(xy, cv, cn, cf, 4, inside, False).tolist() == [True, False, False, False]
    corner = (1.9, 1.9, 3.0, 3.0)              # holds one corner of the last square only
    assert fm.polygon_hits(xy, cv, cn, cf, 4, corner, True).tolist() == [False, False, False, True]
    away = (5.0, 5.0, 6.0, 6.0)
    assert not fm.polygon_hits(xy, cv, cn, cf, 4, away, True).any()


def _loop(x0, y0, x1, y1, per=6):
    """A lasso outline round the rectangle, as a pointer track (many points per side)."""
    c = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return np.array([(a[0] + (b[0] - a[0]) * k / per, a[1] + (b[1] - a[1]) * k / per)
                     for a, b in zip(c, c[1:] + c[:1]) for k in range(per)], float)


def test_lasso_whole_and_center():
    xy, cv, cn, cf = _grid()
    strip = _loop(0.2, 0.9, 1.8, 1.1)
    assert fm.lasso_hits(xy, cv, cn, cf, 4, strip, True).tolist() == [True] * 4
    assert fm.lasso_hits(xy, cv, cn, cf, 4, strip, False).tolist() == [False] * 4
    corner_only = _loop(0.1, 0.1, 0.35, 0.35)        # inside the first square, away from its centre
    assert fm.lasso_hits(xy, cv, cn, cf, 4, corner_only, True).tolist() == [True, False, False, False]
    assert not fm.lasso_hits(xy, cv, cn, cf, 4, corner_only, False).any()
    centre = _loop(0.4, 0.4, 0.6, 0.6)
    assert fm.lasso_hits(xy, cv, cn, cf, 4, centre, False).tolist() == [True, False, False, False]
    corner = _loop(1.9, 1.9, 3.0, 3.0)
    assert fm.lasso_hits(xy, cv, cn, cf, 4, corner, True).tolist() == [False, False, False, True]
    assert not fm.lasso_hits(xy, cv, cn, cf, 4, _loop(5.0, 5.0, 6.0, 6.0), True).any()
    # a thin diagonal outline from outside across the first square: no corner inside it, it starts outside
    thin = np.array([(-0.5, 0.45), (1.5, 0.45), (1.5, 0.55), (-0.5, 0.55)], float)
    assert fm.lasso_hits(xy, cv, cn, cf, 4, thin, True).tolist() == [True, True, False, False]
    # a concave outline (a U) whose notch holds the centre of the first square: not picked in Center mode
    u = np.array([(0.1, 0.1), (0.9, 0.1), (0.9, 0.9), (0.7, 0.9), (0.7, 0.3), (0.3, 0.3), (0.3, 0.9), (0.1, 0.9)])
    assert fm.lasso_hits(xy, cv, cn, cf, 4, u, False).tolist() == [False] * 4
    assert fm.lasso_hits(xy, cv, cn, cf, 4, u, True).tolist() == [True, False, False, False]
    # area_hits: a tuple is a marquee, an array a lasso
    assert fm.area_hits(xy, cv, cn, cf, 4, (0.2, 0.9, 1.8, 1.1), False).tolist() == [False] * 4
    assert fm.area_hits(xy, cv, cn, cf, 4, centre, False).tolist() == [True, False, False, False]


def test_lasso_large_mesh_in_chunks():
    """Many polygons and a long track: the chunked tests give the same answer as one square at a time."""
    k = 60
    xy = np.array([(c, r) for r in range(k + 1) for c in range(k + 1)], float)
    quads = [(r * (k + 1) + c, r * (k + 1) + c + 1, (r + 1) * (k + 1) + c + 1, (r + 1) * (k + 1) + c)
             for r in range(k) for c in range(k)]
    cv = np.array([v for q in quads for v in q])
    cn = np.array([q[(i + 1) % 4] for q in quads for i in range(4)])
    cf = np.repeat(np.arange(len(quads)), 4)
    t = np.linspace(0, 2 * np.pi, 700, endpoint=False)
    poly = np.stack([30 + 20.3 * np.cos(t), 30 + 20.3 * np.sin(t)], 1)
    whole = fm.lasso_hits(xy, cv, cn, cf, len(quads), poly, True)
    centre = fm.lasso_hits(xy, cv, cn, cf, len(quads), poly, False)
    r = np.hypot(xy[cv][:, 0] - 30, xy[cv][:, 1] - 30)
    inner, outer = np.zeros(len(quads), bool), np.zeros(len(quads), bool)
    np.logical_or.at(inner, cf, r < 20.2)           # a corner well inside the outline
    np.logical_or.at(outer, cf, r < 21.5)           # a corner near enough to touch it
    assert whole[inner].all() and outer[whole].all(), (int((~whole & inner).sum()), int((whole & ~outer).sum()))
    centres = np.stack([np.bincount(cf, weights=xy[cv][:, i]) / 4 for i in range(2)], 1)
    expect = np.hypot(centres[:, 0] - 30, centres[:, 1] - 30) < 20.3
    assert np.array_equal(centre, expect), int((centre != expect).sum())
    assert (whole | ~centre).all() and whole.sum() > centre.sum()


def test_points_behind_the_view_do_not_count():
    xy, cv, cn, cf = _grid()
    ok = np.ones(9, bool)
    ok[0] = False                              # the first square's corner is behind the camera
    hits = fm.polygon_hits(xy, cv, cn, cf, 4, (0.0, 0.0, 2.0, 2.0), True, ok)
    assert hits.tolist() == [False, True, True, True]


def test_start_values():
    prefs = import_module(kit.MODULE + ".preferences").get()
    assert prefs.select_faces_with == 'WHOLE' and prefs.uv_select_faces_with == 'WHOLE'
    assert fm.whole_3d() and fm.whole_uv()


def test_lasso_fast_paths_match_plain_tests():
    """The banded inside test and the grid-filtered crossing test give the plain answers (random points and segments,
    a wavy outline)."""
    rng = np.random.default_rng(7)
    t = np.linspace(0, 2 * np.pi, 300, endpoint=False)
    poly = np.stack([200 + 120 * np.cos(t) * (1 + 0.3 * np.sin(7 * t)), 200 + 90 * np.sin(t)], 1)
    pts = rng.uniform(0, 400, (5000, 2))
    a = rng.uniform(0, 400, (4000, 2))
    b = a + rng.normal(0, 6, (4000, 2))
    c, d = poly, np.roll(poly, -1, 0)

    def plain_inside(p):
        up = (c[:, 1] <= p[1]) != (d[:, 1] <= p[1])
        x = c[:, 0] + (p[1] - c[:, 1]) * (d[:, 0] - c[:, 0]) / np.where(up, d[:, 1] - c[:, 1], 1.0)
        return np.count_nonzero(up & (p[0] < x)) % 2 == 1

    def plain_cross(p, q):
        def cr(u, v):
            return u[..., 0] * v[..., 1] - u[..., 1] * v[..., 0]
        d1, d2 = cr(q - p, c - p), cr(q - p, d - p)
        d3, d4 = cr(d - c, p - c), cr(d - c, q - c)
        return bool(((d1 * d2 <= 0) & (d3 * d4 <= 0) & ~((d1 == 0) & (d2 == 0))).any())

    assert fm.in_lasso(pts, poly).tolist() == [plain_inside(p) for p in pts]
    assert fm.sides_cross(a, b, poly).tolist() == [plain_cross(p, q) for p, q in zip(a, b)]
