"""Disc, Gear and Super Shape inputs have Height Baseline like Maya: Gear and Super Shape move along Y by
-baseline x half their height (Super Shape: x Radius), the Disc moves along +Z by baseline x Radius; the UVs stay.
The Channel Box leaves out Helix Direction and Super Shape Shape (the Attribute Editor keeps them)."""

from importlib import import_module

import kit


def mod(name):
    return import_module(f"{kit.MODULE}.{name}")


def _box(mesh):
    vs = mesh.verts
    return [round(min(v[k] for v in vs), 4) for k in range(3)] + [round(max(v[k] for v in vs), 4) for k in range(3)]


def _uvs(mesh):
    return [[(round(u, 5), round(v, 5)) for u, v in f] for f in (mesh.uvs or [])]


def _shift(node, attrs, axis, expected):
    ps = mod("operators.prim_shapes")
    base = ps.build(node, dict(attrs))
    for hb, want in expected.items():
        moved = ps.build(node, {**attrs, "heightBaseline": hb})
        b0, b1 = _box(base), _box(moved)
        d = [round(b1[k] - b0[k], 4) for k in range(6)]
        assert d[axis] == d[axis + 3] == want, (node, attrs, hb, b0, b1)
        assert all(d[k] == 0 for k in range(6) if k % 3 != axis), (node, attrs, hb, d)
        assert _uvs(moved) == _uvs(base), (node, hb)
        assert len(moved.faces) == len(base.faces)


def test_height_baseline_rows():
    ps = mod("operators.prim_shapes")
    names = {n: [a[0] for a in ps.NODES[n]] for n in ("polyDisc", "polyGear", "polySuperShape")}
    assert names["polyDisc"][:5] == ["sides", "subdivisionMode", "subdivisions", "radius", "heightBaseline"]
    assert names["polyGear"][:6] == ["sides", "radius", "internalRadius", "height", "heightDivisions",
                                     "heightBaseline"]
    assert names["polySuperShape"][:2] == ["radius", "heightBaseline"]
    assert ps.defaults("polyGear")["heightBaseline"] == 0.0


def test_height_baseline_moves_the_shape():
    _shift("polyGear", {}, 1, {1.0: -0.5, -1.0: 0.5, 0.5: -0.25})
    _shift("polyGear", {"height": 3.0}, 1, {1.0: -1.5})
    _shift("polyGear", {"radius": 2.0, "taper": 0.5}, 1, {1.0: -0.5})
    _shift("polySuperShape", {}, 1, {1.0: -1.0, -1.0: 1.0, 0.5: -0.5})
    _shift("polySuperShape", {"radius": 2.0}, 1, {1.0: -2.0})
    _shift("polyDisc", {}, 2, {1.0: 1.0, -1.0: -1.0, 0.5: 0.5})
    _shift("polyDisc", {"radius": 2.0}, 2, {1.0: 2.0})


def test_channel_box_leaves_attribute_editor_rows_out():
    ci = mod("ui.creation_inputs")
    assert "direction" not in ci.cb_rows("polyHelix")
    assert "direction" in ci.node_rows("polyHelix")
    assert "shape" not in ci.cb_rows("polySuperShape")
    assert "shape" in ci.node_rows("polySuperShape")
    assert ci.cb_rows("polySuperShape")[:3] == ["radius", "heightBaseline", "ellipse0"]
    assert ci.cb_rows("polyHelix")[0] == "heightBaseline"
