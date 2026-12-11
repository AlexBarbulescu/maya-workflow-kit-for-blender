"""In a real UI (#624): the component-mode hilite wire is as thin as the object-mode selection wire.

A sphere in component mode: every steep front edge's hilite line is one line-pixel wide (Blender's edit edge width:
1 px at UI scale 1.0 - 1.5, 2 px at 2.0), as wide as the green object-mode wire, and Blender's own dark edit edge
does not show beside it (at most a faint shade of its antialiased side). A selected edge (edge mode) is drawn the same width in the selected-edge colour. With Smooth
Wireframe on the hilite line stays thin."""

import os
import sys
from importlib import import_module

import bmesh
import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, run, step, setup, screenshot, win, load_maya_layout, view3d, scale  # noqa: E402

SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
C = {}


def hexrgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)])


LEAD, HILITE, EDGE_SEL = hexrgb("#43ffa3"), hexrgb("#64dcff"), hexrgb("#e3ac79")


def redraw():
    for a in win().screen.areas:
        a.tag_redraw()


def shot(name):
    """Window screenshot as (h, w, 3) sRGB floats, row 0 = window bottom."""
    tag = f"{scale():.2f}".replace(".", "") + "_" + ".".join(map(str, bpy.app.version[:2]))
    path = os.path.join(SHOTS or bpy.app.tempdir, f"gui_issue624_{name}_{tag}.png")
    screenshot(path)
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(h, w, 4)[..., :3]


def to_window(world):
    from bpy_extras.view3d_utils import location_3d_to_region_2d
    area, region = view3d()
    p = location_3d_to_region_2d(region, area.spaces.active.region_3d, world)
    return None if p is None else (p.x + region.x, p.y + region.y)


def steep_edges(ob):
    """Midpoints (window px) of front edges running mostly up the screen and at least 24 px long."""
    rv3d = view3d()[0].spaces.active.region_3d
    eye = rv3d.view_matrix.inverted().translation
    mw = ob.matrix_world
    out = []
    for e in ob.data.edges:
        a, b = (mw @ ob.data.vertices[i].co for i in e.vertices)
        mid = (a + b) / 2
        normal = (mid - mw.translation).normalized()
        if normal.dot((eye - mid).normalized()) < 0.5:       # facing the camera, away from the silhouette
            continue
        pa, pb = to_window(a), to_window(b)
        if pa is None or pb is None:
            continue
        dx, dy = abs(pa[0] - pb[0]), abs(pa[1] - pb[1])
        if dy > 4 * dx and dy >= 24:
            out.append(((pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2, e.index))
    return out


def lum(c):
    return float(np.dot(c, (0.2126, 0.7152, 0.0722)))


def widths(px, points, colour, tol=0.09):
    """Per edge midpoint: (run of ``colour`` pixels on the row through it, darkest neighbour / surface brightness)."""
    res = []
    for x, y, _i in points:
        x, y = int(round(x)), int(round(y))
        row = px[y, x - 8:x + 9]
        on = np.abs(row - colour).max(axis=-1) < tol
        if not on.any():
            continue
        idx = np.flatnonzero(on)
        lo, hi = idx.min(), idx.max()
        if hi - lo + 1 != len(idx):        # two lines in the window (a crossing): not a clean sample
            continue
        side = [row[i] for i in (lo - 1, hi + 1) if 0 <= i < len(row)]
        far = [row[i] for i in (lo - 4, hi + 4) if 0 <= i < len(row)]
        if not side or not far:
            continue
        res.append((len(idx), min(lum(c) for c in side) / max(1e-3, max(lum(c) for c in far))))
    return res


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_scene():
    bpy.ops.allset.keymap_activate()
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.allset.create(kind='SPHERE')
        ob = bpy.context.view_layer.objects.active
        bpy.ops.view3d.view_selected()
    C["ob"] = ob.name
    C["pixel"] = bpy.context.preferences.system.pixel_size
    ev('MOUSEMOVE', 'NOTHING', x=region.x + 12, y=region.y + 12)
    redraw()


@step
def s_object():
    ob = bpy.data.objects[C["ob"]]
    C["edges"] = steep_edges(ob)
    w = widths(shot("object"), C["edges"], LEAD)
    C["object_w"] = max((n for n, _d in w), default=0)
    check(f"object mode: green wire sampled on {len(w)} steep edges, widest {C['object_w']} px", len(w) >= 6)
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.context.tool_settings.mesh_select_mode = (False, True, False)
        bpy.ops.mesh.select_all(action='DESELECT')
    redraw()


def _thin(name, px, colour, label):
    w = widths(px, C["edges"], colour)
    pixel = C["pixel"]
    wide = [n for n, _d in w if n > pixel]
    dark = [round(d, 2) for _n, d in w if d < 0.6]
    check(f"{label}: {len(w)} steep edges sampled, line widths {sorted({n for n, _d in w})} "
          f"(line pixel size {pixel}; wider: {len(wide)})", len(w) >= 6 and len(wide) <= len(w) // 10)
    # Blender's own antialiased edit edge under the line (its core is about 0.2 of the surface brightness) may leave
    # a faint shade where it straddles two pixels, never its dark core
    check(f"{label}: no dark Blender edit edge beside the line (neighbours under 0.6 of the surface: {dark})",
          len(dark) <= len(w) // 10)
    return w


@step
def s_edit():
    px = shot("edit")
    _thin("edit", px, HILITE, "component mode hilite wire")
    ob = bpy.data.objects[C["ob"]]
    _area, region = view3d()
    cx, cy = region.x + region.width / 2, region.y + region.height / 2
    near_centre = sorted(C["edges"], key=lambda e: (e[0] - cx) ** 2 + (e[1] - cy) ** 2)
    picked = [i for _x, _y, i in near_centre][:4]
    bm = bmesh.from_edit_mesh(ob.data)
    bm.edges.ensure_lookup_table()
    for i in picked:
        bm.edges[i].select_set(True)
    bmesh.update_edit_mesh(ob.data)
    C["picked"] = set(picked)
    redraw()


@step
def s_edge_selected():
    px = shot("edge_sel")
    edges = C["edges"]
    C["edges"] = [e for e in edges if e[2] in C["picked"]]
    w = widths(px, C["edges"], EDGE_SEL)
    pixel = C["pixel"]
    # a sample where the line crosses between two pixel rows reads one pixel wider (as in the hilite check above)
    check(f"edge mode: selected edges {len(w)}/{len(C['picked'])} drawn {sorted({n for n, _d in w})} px wide "
          f"(line pixel size {pixel})", len(w) >= 3 and all(n <= pixel + 1 for n, _d in w)
          and sum(n > pixel for n, _d in w) <= 1)
    C["edges"] = edges
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.mesh.select_all(action='DESELECT')
        import_module(MODULE + ".ui.selection_wire_show").toggle_antialiasing(bpy.context)
    redraw()


@step
def s_smooth():
    px = shot("edit_smooth")
    # antialiased: the line's core keeps the hilite colour, its sides blend into the surface
    w = widths(px, C["edges"], HILITE, tol=0.12)
    check(f"Smooth Wireframe: hilite core on {len(w)} steep edges, {sorted({n for n, _d in w})} px wide",
          len(w) >= 6 and sorted(n for n, _d in w)[len(w) // 2] <= C["pixel"])


run()
