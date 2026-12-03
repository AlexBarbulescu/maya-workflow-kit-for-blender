"""#624: the component-mode hilite wire and selected edges are as wide as Blender's own edit edge (theme Edge Width x
line pixel size): one pixel at UI scale 1.0 - 1.5, like the object-mode selection wire, never 1.5 x UI scale."""

from importlib import import_module

import bpy

import kit


def _cc():
    return import_module(kit.MODULE + ".ui.component_colors")


def test_edge_width_follows_blender_edit_edge():
    cc = _cc()
    assert cc.edge_width(1, 1) == 1.0
    assert cc.edge_width(2, 1) == 2.0, "pixel size 2 (UI scale 2.0): Blender's edit edge is 2 px"
    assert cc.edge_width(1, 2) == 2.0, "theme Edge Width 2"
    assert cc.edge_width(0, 0) == 1.0, "never thinner than one pixel"
    assert cc.edge_width(1, "x") == 1.0


def test_line_width_reads_preferences():
    cc = _cc()
    ctx = bpy.context
    want = ctx.preferences.system.pixel_size * max(1, ctx.preferences.themes[0].view_3d.edge_width)
    assert cc.line_width(ctx) == want
    assert cc.LINE_PX == 1.0 and cc.EDGE_SEL_PX == 1.0


def test_shading_smooth_wireframe_toggles_wire_antialiasing():
    """Shading > Smooth Wireframe switches the view's antialiased Maya wires (the panel toolbar's anti-aliasing button)."""
    data = import_module(kit.MODULE + ".ui.panel_menu_data")
    notices = import_module(kit.MODULE + ".ui.notices")
    rows = []

    def walk(x):
        if isinstance(x, (list, tuple)):
            if len(x) == 3 and x[0] == "set" and x[2] == "Smooth Wireframe":
                rows.append(x)
            for y in x:
                walk(y)
        elif isinstance(x, dict):
            for y in x.values():
                walk(y)
    for name in dir(data):
        if not name.startswith("__"):
            walk(getattr(data, name))
    assert rows and all(r[1] == "SELECTION_WIRE_AA" for r in rows), rows
    assert not any(k.endswith("Shading/Smooth Wireframe") for k in notices.PANEL_MENU), "not a greyed item any more"
