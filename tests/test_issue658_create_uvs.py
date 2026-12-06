"""Create UVs choices of Cylinder / Prism / Helix / Pyramid / Cone / Sphere / Plane / Cube lay the UVs out per choice (#658): Normalization
Off, Normalize (Each Face Separately / Collectively for the cube) and the menu's Preserve Aspect Ratio; the Soccer
Ball keeps the menu's net whatever the value; Pyramid / Prism / Helix / Soccer Ball start with the Create menu's value."""
from importlib import import_module

import bpy

import kit

ps = import_module(kit.MODULE + ".operators.prim_shapes")
ph = import_module(kit.MODULE + ".operators.prim_history")

TUBES = ("polyCylinder", "polyPrism", "polyHelix")


def _uvs(node_type, value, **kw):
    return ps.build(node_type, {**ps.defaults(node_type), **kw, "createUVs": value}).uvs


def _box(faces):
    pts = [c for f in faces for c in f]
    return tuple(round(f(p[i] for p in pts), 4) for f in (min, max) for i in (0, 1))   # (u0, v0, u1, v1)


def _parts(node_type, value, **kw):
    """faces of the menu layout's bottom cap / side strip / top cap, in the layout of ``value``"""
    menu, other = _uvs(node_type, 3, **kw), _uvs(node_type, value, **kw)
    out = {"low": [], "side": [], "high": []}
    for f, g in zip(menu, other):
        v = sum(c[1] for c in f) / len(f)
        out["low" if v < 0.3125 else ("high" if v > 0.6875 else "side")].append(g)
    return out


def test_menu_values_and_choices():
    for node_type in ("polyPyramid", "polyPrism", "polyHelix", "polyCylinder"):
        labels, values = ph.enum_labels(node_type, "createUVs")
        assert len(labels) == 4, (node_type, labels)
        assert labels[values.index(ps.defaults(node_type)["createUVs"])] == "Normalize and Preserve Aspect Ratio"
    labels, values = ph.enum_labels("polyPrimitiveMisc", "createUVs")
    assert labels[values.index(ps.defaults("polyPrimitiveMisc")["createUVs"])] == \
        "Normalize Collectively and Preserve Aspect Ratio"


def test_tubes_off_and_normalize():
    for node_type in TUBES:
        for kw in ({}, {"subdivisionsCaps": 2}):
            off = _parts(node_type, 1, **kw)
            assert _box(off["side"]) == (0.0, 0.0, 1.0, 1.0), (node_type, kw, _box(off["side"]))
            lo, hi = _box(off["low"]), _box(off["high"])
            if node_type == "polyPrism":       # a triangle inside the cap's square
                assert -1.0 <= lo[1] and lo[3] <= 0.0 and 1.0 <= hi[1] and hi[3] <= 2.0, (lo, hi)
            else:                              # round caps fill a 1 x 1 square
                assert lo[1] == -1.0 and lo[3] == 0.0 and hi[1] == 1.0 and hi[3] == 2.0, (node_type, lo, hi)
                assert round(lo[2] - lo[0], 4) == 1.0 and round(hi[2] - hi[0], 4) == 1.0, (node_type, lo, hi)
            norm = _parts(node_type, 2, **kw)
            assert _box(norm["side"]) == (0.0, 0.25, 1.0, 0.75), (node_type, kw, _box(norm["side"]))
            lo, hi = _box(norm["low"]), _box(norm["high"])
            if node_type != "polyPrism":
                assert (lo[1], lo[3], hi[1], hi[3]) == (0.0, 0.25, 0.75, 1.0), (node_type, lo, hi)
                assert lo[0] == 0.0019 and lo[2] == 1.0019, (node_type, lo)       # caps moved a little right
            else:
                assert 0.0 <= lo[1] and lo[3] <= 0.25 and 0.75 <= hi[1] and hi[3] <= 1.0, (lo, hi)
    # the menu's own layout: side strip u 0.375..0.625, v 0.3125..0.6875
    menu = _parts("polyCylinder", 3)
    assert _box(menu["side"]) == (0.375, 0.3125, 0.625, 0.6875)
    assert _box(menu["low"]) == (0.3438, 0.0, 0.6562, 0.3125)


def test_cylinder_cap_centre_on_the_circle_centre():
    for value, centre in ((3, (0.5, 0.15625)), (1, (0.5, -0.5)), (2, (0.50188, 0.125))):
        m = ps.build("polyCylinder", {**ps.defaults("polyCylinder"), "subdivisionsCaps": 1, "createUVs": value})
        tris = [f for f, ff in zip(m.uvs, m.faces) if len(ff) == 3]
        corners = {tuple(round(x, 5) for x in c) for f in tris for c in f}
        assert tuple(round(x, 5) for x in centre) in corners, (value, sorted(corners)[:4])


def test_pyramid_choices():
    off = _box(_uvs("polyPyramid", 1))
    assert off == (0.0, -1.0, 1.0, 1.0), off
    norm = _uvs("polyPyramid", 2)
    base, sides = norm[0], norm[1:]
    assert _box(sides) == (0.0, 0.5, 1.0, 1.0)
    assert _box([base]) == (0.0019, 0.0, 1.0019, 0.5)
    capped = ps.build("polyPyramid", {**ps.defaults("polyPyramid"), "subdivisionsCaps": 1, "createUVs": 2})
    centre = {tuple(round(x, 5) for x in c) for f in capped.uvs[:4] for c in f}
    assert (0.5, 0.25) in centre and (0.50188, 0.25) not in centre, sorted(centre)


def test_cube_choices():
    assert _box(_uvs("polyCube", 1)) == (-1.0, 0.0, 2.0, 4.0)
    for kw in ({}, {"subdivisionsWidth": 2, "subdivisionsHeight": 3}):
        each = _uvs("polyCube", 2, **kw)
        assert len(each) == len(_uvs("polyCube", 4, **kw))
        assert _box(each) == (0.0, 0.0, 1.0, 1.0)
    one = _uvs("polyCube", 2)
    assert all(_box([f]) == (0.0, 0.0, 1.0, 1.0) for f in one), [_box([f]) for f in one]
    together = _uvs("polyCube", 3)
    assert _box(together) == (0.0, 0.0, 1.0, 1.0)
    us = sorted({round(c[0], 5) for f in together for c in f})
    assert us == [0.0, 0.33, 0.66333, 1.0], us
    assert _box(_uvs("polyCube", 4)) == (0.125, 0.0, 0.875, 1.0)


def test_soccer_ball_keeps_the_menu_net_for_every_value():
    first = _uvs("polyPrimitiveMisc", 4)
    assert _box(first) == (0.0, 0.2, 1.0, 0.7897), _box(first)
    for value in (0, 1, 2, 3):
        assert _uvs("polyPrimitiveMisc", value) == first


def _fresh(kind):
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    return ph.create_object(bpy.context, kind)


def _layer_box(ob):
    uv = ob.data.uv_layers.active.data
    return _box([[tuple(uv[i].uv) for i in p.loop_indices] for p in ob.data.polygons])


def test_changing_the_value_rebuilds_the_object_uvs():
    ob = _fresh('PRISM')
    assert ph.attrs(ph.owner_of(ob))["createUVs"] == 3
    menu = _layer_box(ob)
    ph.rebuild(bpy.context, ob, {"createUVs": 1})
    assert _layer_box(ob) == (0.0, -0.933, 1.0, 1.933), _layer_box(ob)
    ph.rebuild(bpy.context, ob, {"createUVs": 0})
    assert len(ob.data.uv_layers) == 0
    ph.rebuild(bpy.context, ob, {"createUVs": 3})
    assert _layer_box(ob) == menu
    ob = _fresh('CUBE')
    ph.rebuild(bpy.context, ob, {"createUVs": 2})
    assert _layer_box(ob) == (0.0, 0.0, 1.0, 1.0)


def test_cone_choices():
    """Cone: Normalization Off doubles the layout (sides v 0..1, base below them); Normalize doubles u only."""
    menu = _box(_uvs("polyCone", 3))
    off, norm = _box(_uvs("polyCone", 1)), _box(_uvs("polyCone", 2))
    assert off == (round(2 * menu[0] - 0.5, 4), round(2 * menu[1] - 1, 4), round(2 * menu[2] - 0.5, 4),
                   round(2 * menu[3] - 1, 4)), (menu, off)
    assert norm[1] == menu[1] and norm[3] == menu[3], (menu, norm)
    assert abs((norm[2] - norm[0]) - 2 * (menu[2] - menu[0])) < 0.005, (menu, norm)


def test_sphere_pinched_at_pole():
    """Pinched at pole: every pole corner at u 0.5; Sawtooth: each under the middle of its side."""
    pinched, saw = _uvs("polySphere", 1), _uvs("polySphere", 2)
    poles = [c for f in pinched for c in f if c[1] < 1e-9 or c[1] > 1 - 1e-9]
    assert poles and all(abs(c[0] - 0.5) < 1e-9 for c in poles)
    saw_poles = {round(c[0], 6) for f in saw for c in f if c[1] < 1e-9 or c[1] > 1 - 1e-9}
    assert len(saw_poles) == ps.defaults("polySphere")["subdivisionsAxis"], saw_poles
    for f, g in zip(pinched, saw):        # the rest stays
        for a, b in zip(f, g):
            if 1e-9 < b[1] < 1 - 1e-9:
                assert a == b


def test_plane_choices():
    """Plane 3 x 1: Normalize and Preserve Aspect Ratio = u 0..1, v 0..1/3; Normalization Off = 0..1 both ways."""
    kw = {"width": 3.0, "height": 1.0, "subdivisionsWidth": 3, "subdivisionsHeight": 2}
    assert _box(_uvs("polyPlane", 2, **kw)) == (0.0, 0.0, 1.0, 0.3333)
    assert _box(_uvs("polyPlane", 1, **kw)) == (0.0, 0.0, 1.0, 1.0)
    kw = {"width": 1.0, "height": 4.0}
    assert _box(_uvs("polyPlane", 2, **kw)) == (0.0, 0.0, 0.25, 1.0)
    assert _box(_uvs("polyPlane", 1, **kw)) == (0.0, 0.0, 1.0, 1.0)
