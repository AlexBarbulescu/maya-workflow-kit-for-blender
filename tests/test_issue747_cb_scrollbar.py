"""#747: the Channel Box lists a creation node's rows like Maya (no Axis / Pivot rows; a curve node's Normal and
Center first; the Attribute Editor keeps them all) and shows a scroll bar while its lines don't all fit: the thumb
size and place, a page click and a thumb drag."""

from importlib import import_module

import bpy

import kit


def mod(name):
    return import_module(f"{kit.MODULE}.{name}")


def test_channel_box_rows_leave_axis_out():
    ci = mod("ui.creation_inputs")
    assert ci.cb_rows("polyCylinder") == ["heightBaseline", "radius", "height", "subdivisionsAxis",
                                          "subdivisionsHeight", "subdivisionsCaps", "createUVs", "roundCap",
                                          "roundCapHeightCompensation"]
    assert ci.cb_rows("polyCube") == ["heightBaseline", "width", "height", "depth", "subdivisionsWidth",
                                      "subdivisionsHeight", "subdivisionsDepth", "createUVs"]
    for node in ("polySphere", "polyCone", "polyTorus", "polyPlane", "polyPyramid", "polyPrism",
                 "makeNurbSphere", "makeNurbCylinder", "makeNurbCone", "makeNurbPlane", "makeNurbTorus"):
        rows = ci.cb_rows(node)
        assert not set(rows) & ci.AXIS_ATTRS, (node, rows)
    assert ci.cb_rows("makeNurbCircle") == ["normalX", "normalY", "normalZ", "centerX", "centerY", "centerZ",
                                            "radius", "sweep", "degree", "sections"]
    # the Attribute Editor still has the axis, last
    assert ci.node_rows("polyCylinder")[-3:] == ["axisX", "axisY", "axisZ"]


def test_channel_box_selection_follows_the_rows():
    bpy.ops.allset.create(kind='CYLINDER')
    ob = bpy.context.view_layer.objects.active
    cb = mod("ui.channel_box")
    node = mod("operators.prim_history").node_of(ob)[1]
    cb.set_open(ob, cb.history_node(node["name"]))
    prefix = cb.HISTORY_PREFIX
    hist = [k[len(prefix):] for k in mod("ui.cb_selection").history_keys(ob)]
    assert hist[5] == "subdivisionsCaps" and "axisX" not in hist, hist


def test_thumb():
    pane = mod("ui.cb_pane")
    assert pane.thumb(0, 10, 15) == (0, 15)             # everything fits: no bar is drawn
    assert pane.thumb(0, 23, 15) == (0, 10)             # 15 of 23 lines: a thumb of 10 cells at the top
    assert pane.thumb(8, 23, 15) == (5, 15)             # at the end: the thumb ends at the bottom
    a, b = pane.thumb(4, 23, 15)
    assert (a, b) == (3, 13)
    assert pane.bar_group(15) == 1 and pane.bar_group(32) == 1 and pane.bar_group(40) == 2


def test_scrollbar_property_is_read_only():
    props = bpy.context.scene.allset_cb
    assert len(props.scrollbar) == mod("ui.cb_pane").BAR_CELLS
    props.scrollbar[3] = True
    assert not any(props.scrollbar)


class _Area:
    def __init__(self, ptr):
        self.ptr = ptr

    def as_pointer(self):
        return self.ptr

    def tag_redraw(self):
        pass


class _Ctx:
    def __init__(self, area, window=None):
        self.area, self.window = area, window


def test_page_click_and_drag():
    pane = mod("ui.cb_pane")
    area = _Area(747747)
    ctx = _Ctx(area)
    pane._last[area.ptr] = (0, 23, 15)
    pane._scroll[area.ptr] = 0

    class Win:
        def as_pointer(self):
            return 1

        screen = None
    win = Win()
    # a click on the track under the thumb: one page down (as far as the end allows)
    pane._bar_hover[1] = (12, 1)
    assert pane.bar_press(ctx, win) == 'PAGE'
    assert pane._scroll[area.ptr] == 8
    # a press on the thumb (now cells 5..14) starts a drag from line 8; dragging up 2 cells of bar = 3 lines
    pane._last[area.ptr] = (8, 23, 15)
    pane._bar_hover[1] = (9, 1)
    got = pane.bar_press(ctx, win)
    assert got == (area.ptr, 8)
    pane.bar_drag(area.ptr, None, 8, -2 * 10.0, 10.0)
    assert pane._scroll[area.ptr] == 5
    pane.bar_drag(area.ptr, None, 8, -100 * 10.0, 10.0)
    assert pane._scroll[area.ptr] == 0
    # not over the bar: nothing
    pane._bar_hover.pop(1)
    assert pane.bar_press(ctx, win) is None
    pane._last.pop(area.ptr)
    pane._scroll.pop(area.ptr)
