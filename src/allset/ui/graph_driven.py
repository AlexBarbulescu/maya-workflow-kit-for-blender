# SPDX-License-Identifier: GPL-3.0-or-later
"""Driven-key curves in the Graph Editor.

Maya: a channel driven by a Set Driven Key is listed under its node like a keyed one, and its driven-key curve is
drawn in the graph with the driver's value along the horizontal axis (the time axis numbers) and the driven value up.
Its keys are picked and edited like keys of a time curve.
The kit's driven key is a Blender driver whose F-curve holds those keys (``operators/driven_key.py``); Blender's
Graph Editor draws and edits drivers only in its Drivers mode, so the kit draws the listed driven-key curves itself
(WINDOW POST_PIXEL, the channel's Maya colour, their keys at the kit's key size, selected keys in the selected-key
colour with their tangents ending in handle points, drawn as triangles and polylines so every GPU backend shows them), the same way as ``graph_layers`` draws other animation layers, and edits their keys
(``operators/graph_driven_keys.py``: click, marquee, drag, Delete, Copy / Paste; the key tools, tangents, infinity
and framing take the selected driven keys along). Which curves: those of the listed channels
(``graph_list.listed_nodes``); once rows are picked in the outliner only the picked rows' curves (a picked node row = all its curves), like the keyed curves. A summed
channel (two or more drivers, Maya blendWeighted) draws each driver's curve. Mapping like Blender's: rotations in
degrees, View > Normalize.
"""

import bpy
import gpu
from gpu_extras.batch import batch_for_shader

KEY_PX = 6.0           # key point size in pixels at UI scale 1 (the kit's Key Size preference when set)
PICK_PX = 10.0         # how close to a key a press picks it (x UI scale), like Blender's key pick distance


def _curves_of(fc):
    """[(curve to draw, curve whose unit and colour it has)] of one listed driver channel: its own keyed driver curve,
    or each input curve of a summed channel."""
    from ..operators import driven_key_channels as dkc
    if dkc.is_blend(fc):
        return [(inp, fc) for _var, inp in dkc._inputs(fc) if inp is not None and len(inp.keyframe_points)]
    return [(fc, fc)] if len(fc.keyframe_points) else []


def driven_curves(context, space):
    """[(curve, channel curve)] the editor draws for its listed driven channels (picked rows only, once picked)."""
    from .graph_channels import one_pass
    with one_pass():           # the list and its rows are built once
        return _driven_curves(context, space)


def _driven_curves(context, space):
    from . import graph_list, graph_outliner
    from .graph_channels import is_driver, node_key
    nodes = graph_list.listed_nodes(context, space)
    if not any(is_driver(fc) for _k, _n, curves in nodes for fc in curves):
        return []
    all_rows = graph_list.rows(context, space)
    picked = graph_outliner.picked_ids(context, all_rows)
    picked_curves = {r[2].as_pointer() for r in all_rows
                     if r[2] is not None and r[0] in ("ATTR", "UP_SDK") and graph_list.row_id(r) in picked}
    out, seen = [], set()
    for _kind, node, curves in nodes:
        whole = not picked or node_key(node) in picked
        for fc in curves:
            if not is_driver(fc) or not (whole or fc.as_pointer() in picked_curves):
                continue
            for cur, chan in _curves_of(fc):
                ptr = cur.as_pointer()
                if ptr not in seen:
                    seen.add(ptr)
                    out.append((cur, chan))
    return out


def editor_space(context):
    """The kit Graph Editor of ``context`` (F-Curves mode, Maya chrome on), else None."""
    from . import editor_chrome
    space = getattr(context, "space_data", None)
    try:
        if editor_chrome.is_graph(space) and editor_chrome.enabled(context):
            return space
    except (AttributeError, ReferenceError):
        pass
    return None


def editable(context):
    """[(curve, channel curve)] driven-key curves drawn in the Graph Editor of ``context`` whose keys can be edited
    (not locked); [] anywhere else."""
    space = editor_space(context)
    if space is None:
        return []
    try:
        return [(fc, chan) for fc, chan in driven_curves(context, space) if not fc.lock]
    except (AttributeError, ReferenceError, TypeError):
        return []


def mapping(context, fc, chan, space=None):
    """(offset, factor) of one drawn curve: display value = (stored value + offset) x factor (rotations in degrees,
    View > Normalize)."""
    from .graph_layers import normalization, value_factor
    space = space if space is not None else context.space_data
    if getattr(space, "use_normalization", False):
        return normalization(fc)
    return 0.0, value_factor(context.scene, chan)


def selected_keys(context):
    """[(curve, channel curve, [selected keyframe points])] of the editable driven-key curves."""
    out = []
    for fc, chan in editable(context):
        pts = [kp for kp in fc.keyframe_points if kp.select_control_point]
        if pts:
            out.append((fc, chan, pts))
    return out


def has_selection(context):
    return any(kp.select_control_point for fc, _chan in editable(context) for kp in fc.keyframe_points)


def deselect_all(context):
    """Deselect every key (and tangent) of the drawn driven-key curves; True when something was selected."""
    hit = False
    for fc, _chan in editable(context):
        for kp in fc.keyframe_points:
            if kp.select_control_point or kp.select_left_handle or kp.select_right_handle:
                kp.select_control_point = kp.select_left_handle = kp.select_right_handle = False
                hit = True
    return hit


def key_state(context):
    """{(curve pointer, key index)} of the selected driven keys."""
    return {(fc.as_pointer(), i) for fc, _chan in editable(context)
            for i, kp in enumerate(fc.keyframe_points) if kp.select_control_point}


def key_pixels(context, region, space=None):
    """[(curve, key index, x, y)] region pixels of every key of the editable driven-key curves."""
    v2d = region.view2d
    out = []
    for fc, chan in editable(context):
        off, k = mapping(context, fc, chan, space)
        for i, kp in enumerate(fc.keyframe_points):
            x, y = v2d.view_to_region(kp.co.x, (kp.co.y + off) * k, clip=False)
            out.append((fc, i, x, y))
    return out


def nearest(context, region, x, y, tol):
    """(curve, key index, distance) of the driven key nearest region pixel (x, y) within ``tol``, else None."""
    best = None
    for fc, i, kx, ky in key_pixels(context, region):
        d = ((kx - x) ** 2 + (ky - y) ** 2) ** 0.5
        if d <= tol and (best is None or d < best[2]):
            best = (fc, i, d)
    return best


def _ui(context):
    return context.preferences.system.ui_scale or 1.0


def _ends(region, kp, prev_bezier, off, k, length):
    """[(side, key pixel, end pixel)] of a key's shown tangents: a fixed length on screen along each handle."""
    v2d = region.view2d
    kx, ky = v2d.view_to_region(kp.co.x, (kp.co.y + off) * k, clip=False)
    out = []
    for side, h, show in ((0, kp.handle_left, prev_bezier), (1, kp.handle_right, kp.interpolation == 'BEZIER')):
        if not show:
            continue
        hx, hy = v2d.view_to_region(h.x, (h.y + off) * k, clip=False)
        dx, dy = hx - kx, hy - ky
        n = (dx * dx + dy * dy) ** 0.5
        if n < 1e-6:
            dx, dy, n = (-1.0 if side == 0 else 1.0), 0.0, 1.0
        out.append((side, (kx, ky), (kx + dx / n * length, ky + dy / n * length)))
    return out


def tangent_ends(context, region, space=None):
    """[(curve, channel curve, key index, side, key pixel, end pixel)] of the tangents the kit shows: those of the
    selected keys of the editable driven-key curves."""
    from .graph_handles import FIXED_PX
    length = FIXED_PX * _ui(context)
    out = []
    for fc, chan in editable(context):
        off, k = mapping(context, fc, chan, space)
        prev_bezier = False
        for i, kp in enumerate(fc.keyframe_points):
            if kp.select_control_point:
                out += [(fc, chan, i, side, key, end) for side, key, end in _ends(region, kp, prev_bezier, off, k,
                                                                                  length)]
            prev_bezier = kp.interpolation == 'BEZIER'
    return out


def lines(context, region, space):
    """[(rgba, points, keys, selected keys, tangent segments)] in view space: each driven curve sampled across the
    view, its unselected and selected key positions and the tangent lines of its selected keys."""
    from .graph_channels import attr_color
    from .graph_layers import polyline
    from .graph_handles import FIXED_PX
    v2d = region.view2d
    x0, _y = v2d.region_to_view(0, 0)
    x1, _y = v2d.region_to_view(region.width, 0)
    n = min(2000, max(16, region.width // 2))
    length = FIXED_PX * _ui(context)
    out = []
    for fc, chan in driven_curves(context, space):
        off, k = mapping(context, fc, chan, space)
        keys, sel, tangents = [], [], []
        prev_bezier = False
        for kp in fc.keyframe_points:
            co = (kp.co.x, (kp.co.y + off) * k)
            if kp.select_control_point:
                sel.append(co)
                for _side, _key, end in _ends(region, kp, prev_bezier, off, k, length):
                    tangents += [co, tuple(v2d.region_to_view(*end))]
            else:
                keys.append(co)
            prev_bezier = kp.interpolation == 'BEZIER'
        out.append((attr_color(chan), polyline(fc, x0, x1, n, k, off), keys, sel, tangents))
    return out


def _px(region, pts):
    import numpy as np
    from .graph_keys_draw import to_region
    return to_region(region, np.asarray(pts, dtype=np.float64).reshape(-1, 2)) if len(pts) else np.zeros((0, 2))


def draw_items(context, region, space):
    """What ``draw`` draws, in region pixels and drawing order: ('LINE_STRIP' / 'LINES', points, rgba, width) and
    ('DISCS', centres, rgba, (inner, outer) radius). Keys are discs at the kit's Key Size (Blender's key size when
    it is off), unselected in the theme's key colour, selected in its selected-key colour; a selected key's tangents
    are grey lines ending in a handle point, like the keyed curves' tangents."""
    from .graph_handles import LINE_RGBA
    from .graph_keys_draw import blender_handle_radii, handle_radii, key_size, radii
    items = lines(context, region, space)
    if not items:
        return []
    theme = context.preferences.themes[0].graph_editor
    curves = context.preferences.themes[0].common.curves
    size = key_size(context) or KEY_PX
    _r_in, r_out = radii(context, size)
    h_in, h_out = handle_radii(context, size)[:2] if key_size(context) else blender_handle_radii(context)
    ui = _ui(context)
    out = [('LINE_STRIP', _px(region, pts), rgba, 1.5 * ui) for rgba, pts, _k, _s, _t in items]
    for _rgba, _pts, _keys, _sel, tan in items:
        if tan:
            seg = _px(region, tan)
            out.append(('LINES', seg, LINE_RGBA, ui))
            out.append(('DISCS', seg[1::2], (*tuple(curves.handle_vertex)[:3], 1.0), (h_in, h_out)))
    for _rgba, _pts, keys, sel, _tan in items:
        for pts, colour in ((keys, theme.vertex), (sel, theme.vertex_select)):
            if pts:
                out.append(('DISCS', _px(region, pts), (*tuple(colour)[:3], 1.0), (0.0, r_out)))
    return out


def draw():
    """Driven-key curves, tangents and keys (WINDOW POST_PIXEL). Triangles and polylines, which every GPU backend
    draws at the asked size (sized points and wide plain lines are OpenGL only)."""
    context = bpy.context
    region = context.region
    space = context.space_data
    if region is None or region.type != 'WINDOW':
        return
    from . import editor_chrome
    try:
        if not editor_chrome.is_graph(space) or not editor_chrome.enabled(context):
            return
        items = draw_items(context, region, space)
    except (AttributeError, ReferenceError, TypeError):
        return
    if not items:
        return
    from .graph_keys_draw import rim_vertices, rim_indices, CORNERS
    line = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
    flat = gpu.shader.from_builtin('UNIFORM_COLOR')
    gpu.state.blend_set('ALPHA')
    for kind, pts, rgba, size in items:
        if not len(pts):
            continue
        if kind == 'DISCS':
            verts = rim_vertices(pts, size[0], size[1], width=region.width, height=region.height)
            if not len(verts):
                continue
            batch = batch_for_shader(flat, 'TRIS', {"pos": verts}, indices=rim_indices(len(verts) // CORNERS).tolist())
            flat.uniform_float("color", rgba)
            batch.draw(flat)
            continue
        batch = batch_for_shader(line, kind, {"pos": [tuple(p) for p in pts]})
        line.uniform_float("viewportSize", (region.width, region.height))
        line.uniform_float("lineWidth", size)
        line.uniform_float("color", rgba)
        batch.draw(line)
    gpu.state.blend_set('NONE')


_handle = []


def register():
    _handle.append(bpy.types.SpaceGraphEditor.draw_handler_add(draw, (), 'WINDOW', 'POST_PIXEL'))


def unregister():
    while _handle:
        bpy.types.SpaceGraphEditor.draw_handler_remove(_handle.pop(), 'WINDOW')
