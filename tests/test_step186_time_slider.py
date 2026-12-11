"""The Maya Time Slider ruler in the Maya Workflow Kit layout.


The step rule (frames between ticks / labels) against the steps Maya draws:
the cases the kit's model reproduces, and the few it doesn't (listed)."""

from importlib import import_module

from kit import MODULE


def _ts():
    return import_module(MODULE + ".ui.time_slider")


def test_ticks_and_rows():
    ts = _ts()
    assert ts.ruler_ticks(5, 0.3, 21.7) == [0, 5, 10, 15, 20]
    assert ts.ruler_ticks(1, 3.0, 5.0) == [2, 3, 4, 5, 6]
    y0, y1 = ts._rows("tick", 32.0)
    assert (y0, y1) == (32 - 28, 32 - 13), "Maya rows 13-27 of 32 (top-down) as region y (bottom-up)"
    y0, y1 = ts._rows("label", 64.0)
    assert (y0, y1) == (64 - 9, 64 - 1), "ruler stays at the top at its normal height"
    for name in ("label", "strip", "bookmark"):
        rows = ts.ROWS_BOOKMARKS if name in ("strip", "bookmark") else ts.ROWS
        h = 32 + ts.edge_px(rows)              # the bookmark ruler starts under the rows the top edge takes
        normal = ts._rows(name, h, rows)
        tall = ts._rows(name, 320, rows)
        assert tuple(320 - y for y in tall) == tuple(h - y for y in normal), name
    # #190, Maya: the current frame number stays at the bottom, ticks keep their bottom end and
    # grow into half the room under the frame numbers
    assert ts._rows("current_label", 320) == ts._rows("current_label", 32) == (8, 16)
    assert ts._rows("tick", 40) == (4, 4 + 15), "a little taller: the normal tick"
    y0, y1 = ts._rows("tick", 320)
    assert y0 == 4 and abs(y1 - ((320 - 9 + 4) / 2 - ts.TICK_HALF_PAD)) < 1e-9, (y0, y1)
    assert y1 < 320 / 2, "ticks never reach up to the frame numbers"
    y0, y1 = ts._rows("tick", 320, scale=2)
    assert y0 == 8 and abs(y1 - ((320 - 18 + 8) / 2 - 2 * ts.TICK_HALF_PAD)) < 1e-9, (y0, y1)
    y0, y1 = ts._rows("tick", 320, ts.ROWS_BOOKMARKS)
    assert y0 == 4 and abs(y1 - ((320 - 4 - 19 + 4) / 2 - ts.TICK_HALF_PAD)) < 1e-9, (y0, y1)
    assert ts._rows("band", 320) == (0, 3), "bottom band stays at the bottom"
    assert ts._rows("tick", 16) == (2, 9.5), "small regions still fit the ruler"
    assert ts.label_digits(-12) == 3 and ts.label_digits(1000) == 4


def test_bookmark_strip_under_the_top_edge():
    """The top rows of the Time Slider never get a click (the border with the area above takes them): with bookmarks
    the ruler starts under them, so every row of a bookmark's coloured bar takes clicks."""
    ts = _ts()
    assert ts.edge_px(ts.ROWS) == 0, "no bookmarks: the ruler keeps the top rows"
    assert ts.edge_px(ts.ROWS_BOOKMARKS) == 4 and ts.edge_px(ts.ROWS_BOOKMARKS, 1.25) == 5
    # the kit layout at UI scale 1.0: a 36 px Time Slider = the 32 ruler rows under the 4 edge rows
    assert ts._rows("strip", 36, ts.ROWS_BOOKMARKS) == (23, 32)
    assert ts._rows("bookmark", 36, ts.ROWS_BOOKMARKS) == (27, 32)
    assert ts._rows("label", 36, ts.ROWS_BOOKMARKS) == (13, 21)
    assert ts._rows("band", 36, ts.ROWS_BOOKMARKS) == (0, 3), "the bottom band stays at the bottom"
    for h, s in ((36, 1.0), (51, 1.25), (24, 1.0), (200, 2.0)):
        top = ts._rows("strip", h, ts.ROWS_BOOKMARKS, s)[1]
        assert top <= h - ts.edge_px(ts.ROWS_BOOKMARKS, s), (h, s, top)
        assert ts.label_font_size(h, s, ts.ROWS_BOOKMARKS) <= ts.label_font_size(h, s), (h, s)


def test_ruler_text_size_does_not_follow_height():
    from types import SimpleNamespace
    from unittest.mock import patch
    import blf
    import gpu
    import gpu_extras.batch

    ts = _ts()
    bookmarks = import_module(MODULE + ".operators.bookmarks")
    class View:
        def view_to_region(self, x, y, clip=False):
            return (x * 10, y)

        def region_to_view(self, x, y):
            return (x / 10, y)

    class Shader:
        def uniform_float(self, *args):
            pass

    scene = SimpleNamespace(use_preview_range=False, frame_start=1, frame_end=120, frame_current=123)
    scale = SimpleNamespace(ui_scale=1.0)
    context = SimpleNamespace(scene=scene, preferences=SimpleNamespace(system=scale))
    batch = SimpleNamespace(draw=lambda shader: None)
    with patch.object(bookmarks, "markers", return_value=[]), \
            patch.object(gpu.shader, "from_builtin", return_value=Shader()), \
            patch.object(gpu.state, "blend_set"), \
            patch.object(gpu_extras.batch, "batch_for_shader", return_value=batch), \
            patch.object(blf, "size") as size, patch.object(blf, "color"), \
            patch.object(blf, "position"), patch.object(blf, "draw"):
        for height in (32, 64, 320):
            ts._draw_ruler(context, SimpleNamespace(width=800, height=height, view2d=View()))
        assert [call.args[1] for call in size.call_args_list] == [ts.RULER_FONT_SIZE] * 3
        scale.ui_scale = 2.0
        ts._draw_ruler(context, SimpleNamespace(width=800, height=320, view2d=View()))
        assert size.call_args.args[1] == 2 * ts.RULER_FONT_SIZE


def test_playback_range():
    import bpy
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, 120
    sc.use_preview_range = False
    assert _ts().playback_range(sc) == (1, 120)
    sc.use_preview_range = True
    sc.frame_preview_start, sc.frame_preview_end = 10, 40
    try:
        assert _ts().playback_range(sc) == (10, 40)
    finally:
        sc.use_preview_range = False
