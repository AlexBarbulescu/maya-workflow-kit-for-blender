"""Issue #596: Maya's panel arrangements (ui/four_view.py) and the image plane's Use Image Sequence.

Pure parts: which areas make which arrangement (by the sides of the whole each one touches), the split factors an
arrangement is made with and read back from, the arrangement history (Previous / Next Arrangement), the pane order
an arrangement starts with. The GUI parts: tests/gui/gui_issue596_layouts.py."""

import os
from importlib import import_module

import bpy

import kit

MOD = kit.MODULE


def fv():
    return import_module(f"{MOD}.ui.four_view")


class Area:
    def __init__(self, name, x, y, w, h):
        self.name, self.x, self.y, self.width, self.height = name, x, y, w, h

    def __repr__(self):
        return self.name


# pane rects (x0, y0, x1, y1; y up) of each arrangement in a 1000 x 600 block, 4 px borders
W, H, G = 1000, 600, 4
L, R, B, T = (0, 498), (502, 1000), (0, 298), (302, 600)
FULLX, FULLY = (0, 1000), (0, 600)
LAYOUTS = {
    "vertical2": [(L, FULLY), (R, FULLY)],
    "horizontal2": [(FULLX, T), (FULLX, B)],
    "top3": [(L, T), (R, T), (FULLX, B)],
    "left3": [(L, T), (R, FULLY), (L, B)],
    "bottom3": [(FULLX, T), (R, B), (L, B)],
    "right3": [(L, FULLY), (R, T), (R, B)],
    "quad": [(L, T), (R, T), (R, B), (L, B)],
}


def areas_of(cfg, dx=100, dy=50):
    return [Area(f"p{i + 1}", x[0] + dx, y[0] + dy, x[1] - x[0], y[1] - y[0])
            for i, (x, y) in enumerate(LAYOUTS[cfg])]


def test_each_arrangement_is_found_with_its_panes_in_order():
    for cfg in fv().CONFIGS:
        got = fv().shapes(areas_of(cfg), cfg, gap=6)
        assert len(got) == 1, (cfg, got)
        assert [got[0][i].name for i in range(fv().COUNT[cfg])] == [f"p{i + 1}" for i in range(fv().COUNT[cfg])], \
            (cfg, got)


def test_an_arrangement_is_not_taken_for_another_one():
    for cfg in fv().CONFIGS:
        for other in fv().CONFIGS:
            if other != cfg and fv().COUNT[other] == fv().COUNT[cfg]:
                assert not fv().shapes(areas_of(cfg), other, gap=6), (cfg, other)


def test_areas_that_leave_a_hole_are_no_arrangement():
    a = areas_of("quad")[:3]                     # three of the four panes: an L with a hole
    for cfg in ("top3", "left3", "bottom3", "right3"):
        assert not fv().shapes(a, cfg, gap=6), cfg


def test_an_extra_area_beside_the_arrangement_is_left_out():
    a = areas_of("vertical2") + [Area("outliner", 0, 50, 96, 600)]
    got = fv().shapes(a, "vertical2", gap=6)
    best = fv().best(got, (100, 50, 1100, 650))
    assert best and {v.name for v in best.values()} == {"p1", "p2"}, (got, best)


def test_even_factors_split_the_side_that_needs_no_more_splitting():
    """screen.area_split keeps the area on the far side of the new one: an even split puts the new area where no
    more split is needed, so the panel split again already has its size."""
    for cfg in fv().CONFIGS:
        st = {"config": cfg}
        fs = fv().factors(st)
        splits = fv()._inner(fv().TREES[cfg])
        assert len(fs) == len(splits), cfg
        root = splits[0]
        d, first, second = root
        if isinstance(first, int) != isinstance(second, int):
            f = fs[0]
            keeps_second = f > 0.5 if d == "H" else f < 0.5
            sub = second if keeps_second else first
            assert not isinstance(sub, int), (cfg, f)
        for f in fs:
            assert abs(f - 0.5) < 0.01 and f != 0.5, (cfg, fs)


def test_proportions_read_back_where_the_borders_are():
    for cfg in fv().CONFIGS:
        o = fv().FOUR_ORDER
        placed = {o[i]: a for i, a in enumerate(areas_of(cfg))}
        fs = fv().proportions(placed, cfg, o)
        assert len(fs) == len(fv()._inner(fv().TREES[cfg])), cfg
        assert all(0.45 < f < 0.55 for f in fs), (cfg, fs)


def test_the_four_view_keeps_its_places():
    """A record of an older kit (no arrangement, no order) is the four view: top | persp over front | side."""
    st = {}
    assert fv().config(st) == "quad" and fv().order(st) == ["top", "persp", "side", "front"]
    a = {s: Area(s, *xywh) for s, xywh in (("tl", (0, 302, 498, 298)), ("tr", (502, 302, 498, 298)),
                                           ("bl", (0, 0, 498, 298)), ("br", (502, 0, 498, 298)))}
    g = fv().grids(list(a.values()), gap=6)[0]
    roles = fv()._by_role(st, {0: g["top"], 1: g["persp"], 2: g["side"], 3: g["front"]})
    assert {r: v.name for r, v in roles.items()} == {"top": "tl", "persp": "tr", "side": "br", "front": "bl"}


class Screen(dict):
    pass


def test_history_walks_round_and_drops_what_came_after():
    s = Screen()
    f = fv()
    f._seed(s)
    st = f.state(s)
    assert [e[0] for e in st["hist"]] == ["single", "quad"] and st["hist_i"] == 0     # a new scene: then Four View
    for cfg in ("right3", "horizontal2", "top3"):
        st = f.state(s)
        st.update(on=True, config=cfg)
        f._save_state(s, st)
        f._push(s)
    st = f.state(s)
    assert [e[0] for e in st["hist"]] == ["single", "right3", "horizontal2", "top3"] and st["hist_i"] == 3
    st["hist_i"] = 1                                            # Previous twice
    f._save_state(s, st)
    st.update(config="left3")
    f._save_state(s, st)
    f._push(s)
    st = f.state(s)
    assert [e[0] for e in st["hist"]] == ["single", "right3", "left3"], st["hist"]
    for cfg in ("vertical2", "quad", "bottom3", "top3"):
        st = f.state(s)
        st.update(config=cfg)
        f._save_state(s, st)
        f._push(s)
    st = f.state(s)
    assert len(st["hist"]) == f.HISTORY and st["hist"][-1][0] == "top3" and st["hist_i"] == f.HISTORY - 1


def test_from_one_panel_an_arrangement_starts_with_it():
    assert fv()._swap_first(["persp", "side", "front", "top"], "front") == ["front", "side", "persp", "top"]
    assert fv()._swap_first(["top", "persp", "side", "front"], "persp") == ["persp", "top", "side", "front"]


def test_layouts_menu_rows():
    data = import_module(f"{MOD}.ui.panel_menu_data")
    keys = [r[1] for r in data.LAYOUTS if r[0] == "set"]
    assert set(keys) == set(data.ARRANGEMENTS), keys
    state = import_module(f"{MOD}.ui.panel_state")
    for k in keys + ["LAYOUT_SINGLE", "LAYOUT_FOUR"]:
        assert k in state.SET_KEYS, k
    assert all(k in state.TIPS for k in keys)


def test_layouts_do_nothing_headless():
    """Without a window the arrangements can't be made: the commands change nothing and say so."""
    area = next(a for a in bpy.context.screen.areas if a.type == 'VIEW_3D') if bpy.context.screen else None
    if area is None:
        raise kit.Skip("no screen in background mode")
    got = fv().set_arrangement(bpy.context, bpy.context.window, "vertical2", area)
    assert not fv().is_four(bpy.context.screen), got


def test_space_over_a_panel_keeps_the_arrangement_with_it_first():
    """Space over the side panel of left3: Previous shows left3, then left3 with the side panel in pane 1."""
    s = Screen()
    f = fv()
    o = ["top", "persp", "side", "front"]
    st = f.state(s)
    st.update(on=True, config="left3", order=o)
    f._save_state(s, st)
    f._seed(s)
    st = f.state(s)
    st.update(on=False, single="side")
    f._save_state(s, st)
    f._push_pop(s, "left3", o, "side")
    hist = f.state(s)["hist"]
    assert [e[:2] for e in hist[-3:]] == [["left3", ["side", "persp", "top", "front"]], ["left3", o],
                                          ["single", o]], hist
    assert f.state(s)["hist_i"] == len(hist) - 1


def test_space_over_pane_1_adds_nothing_else():
    s = Screen()
    f = fv()
    o = ["persp", "top", "side", "front"]
    st = f.state(s)
    st.update(on=True, config="quad", order=o)
    f._save_state(s, st)
    f._seed(s)
    st = f.state(s)
    st.update(on=False, single="persp")
    f._save_state(s, st)
    f._push_pop(s, "quad", o, "persp")
    assert [e[0] for e in f.state(s)["hist"]] == ["quad", "single"]


def test_saved_layouts_plans():
    f = fv()
    cfg, o, types, split = f.saved_plan("Front/Persp")
    assert cfg == "vertical2" and o[:2] == ["front", "persp"] and sorted(o) == sorted(f.FOUR_ORDER), o
    assert types == {"front": 'VIEW_3D', "persp": 'VIEW_3D'} and split is None
    cfg, o, types, split = f.saved_plan("Persp/Graph")
    assert cfg == "horizontal2" and o[:2] == ["persp", "top"] and types["top"] == 'FCURVES' and split == [0.539]
    cfg, o, types, split = f.saved_plan("Persp/Graph/Outliner")
    assert cfg == "bottom3" and [types[r] for r in o[:3]] == ['VIEW_3D', 'FCURVES', 'OUTLINER'], (o, types)
    assert f.saved_plan("Persp/Hypergraph") is None and f.saved_plan("Single Perspective View") is None
    # the Hypergraph / Hypershade / Render View are windows: the layout's panes, then those windows beside them
    assert f.WINDOWS["Persp/Hypergraph"] == ("allset.hypergraph",)
    assert f.WINDOWS["Hypershade/Render/Persp"] == ("allset.hypershade", "render.view_show")
    cfg, o, types, split = f.saved_plan("Persp/Graph/Hypergraph")
    assert cfg == "horizontal2" and [types[r] for r in o[:2]] == ['VIEW_3D', 'FCURVES'] and split == [0.5]
    cfg, o, types, split = f.saved_plan("Hypershade/Outliner/Persp")
    assert cfg == "vertical2" and [types[r] for r in o[:2]] == ['OUTLINER', 'VIEW_3D'], (o, types)
    cfg, o, types, split = f.saved_plan("Persp/Relationship Editor")       # Blender: sets live in the Outliner
    assert cfg == "horizontal2" and [types[r] for r in o[:2]] == ['VIEW_3D', 'OUTLINER'] and split == [0.39]
    for name, ops in f.WINDOWS.items():
        for idname in ops:
            mod, op = idname.split(".")
            assert hasattr(getattr(bpy.ops, mod), op), idname
    for name, (cfg, panes, split) in f.SAVED.items():
        assert cfg in f.CONFIGS and len(panes) == f.COUNT[cfg], name
        assert split is None or len(split) == len(f._inner(f.TREES[cfg])), name


def test_saved_layouts_menu_rows():
    data = import_module(f"{MOD}.ui.panel_menu_data")
    notices = import_module(f"{MOD}.ui.notices")
    rows = data.SAVED_LAYOUTS
    names = [r[1] for r in rows if r[0] in ("run", "grey")]
    assert names[:len(data.SAVED_LAYOUT_NAMES)] == list(data.SAVED_LAYOUT_NAMES) and names[-1] == "Edit Layouts..."
    for r in rows:
        if r[0] == "run":
            assert r[2] == "allset.saved_layout" and r[3]["name"] == r[1], r
            assert r[1] == "Single Perspective View" or fv().saved_plan(r[1]) is not None or r[1] in fv().WINDOWS, r
        elif r[0] == "grey":
            assert fv().saved_plan(r[1]) is None, r
            key = data.item_path("ALLSET_MT_panel_saved_layouts", r[1])
            assert key in notices.PANEL_MENU, key
    panels = [r for r in data.PANELS if r[0] == "menu" and r[1] == "Saved Layouts"]
    assert panels and panels[0][2] == "ALLSET_MT_panel_saved_layouts"


def test_saved_layout_and_front_persp_do_nothing_headless():
    """Without a window no layout can be made: Front/Persp (Tool Box) and a saved layout change nothing."""
    if bpy.context.screen is None or bpy.context.window is None:
        raise kit.Skip("no window in background mode")
    area = next(a for a in bpy.context.screen.areas if a.type == 'VIEW_3D')
    assert not fv().set_saved(bpy.context, bpy.context.window, "Front/Persp", area)
    assert not fv().is_four(bpy.context.screen)
    assert hasattr(bpy.ops.allset, "saved_layout")


# --- image plane: Use Image Sequence ---------------------------------------------------------------------------

def _sequence_plane():
    folder = os.path.join(bpy.app.tempdir, "seq596")
    os.makedirs(folder, exist_ok=True)
    for i in (1, 2, 3):
        im = bpy.data.images.new(f"s{i}", 4, 4)
        im.filepath_raw = os.path.join(folder, "shot.%04d.png" % i)
        im.file_format = 'PNG'
        im.save()
    img = bpy.data.images.load(os.path.join(folder, "shot.0001.png"))
    ob = bpy.data.objects.new("imagePlane596", None)
    ob.empty_display_type = 'IMAGE'
    ob.data = img
    bpy.context.scene.collection.objects.link(ob)
    return ob


def test_use_image_sequence_shows_the_file_of_the_frame():
    ob = _sequence_plane()
    assert ob.allset_use_image_sequence is False and ob.allset_image_number == 1
    ob.allset_use_image_sequence = True
    iu = ob.image_user
    assert ob.data.source == 'SEQUENCE' and iu.frame_start == 1 and iu.use_auto_refresh and not iu.use_cyclic
    assert iu.frame_duration >= 1000000, iu.frame_duration       # every file number, none held at the last one
    bpy.context.scene.frame_set(7)
    assert ob.allset_image_number == 7
    ob.allset_frame_offset = 3
    assert iu.frame_offset == 3 and ob.allset_frame_offset == 3
    ob.allset_use_image_sequence = False
    assert ob.data.source == 'FILE' and ob.allset_image_number == 1


def test_a_movie_plays_along_and_is_no_sequence():
    ob = _sequence_plane()
    ob.data.source = 'MOVIE'
    ob.allset_use_image_sequence = True
    assert ob.data.source == 'MOVIE'


def test_ae_rows():
    """Image Plane Attributes: Use Image Sequence, Image Number and Frame Offset under Image Name."""
    text = repr([sec.rows for sec in import_module(f"{MOD}.ui.ae_layout").IMAGE_PLANE])
    assert text.index("image_name") < text.index("image_sequence") < text.index("allset_alpha_gain"), text
    assert "image_sequence" in import_module(f"{MOD}.ui.ae_rows").DRAWERS
