# SPDX-License-Identifier: GPL-3.0-or-later
"""Driven-key curves in the Graph Editor.

Maya: a channel driven by a Set Driven Key is listed under its node like a keyed one, and its driven-key curve is
drawn in the graph with the driver's value along the horizontal axis (the time axis numbers) and the driven value up.
Its keys are picked and edited like keys of a time curve.
The kit's driven key is a Blender driver whose F-curve holds those keys (``operators/driven_key.py``); Blender's
Graph Editor draws and edits drivers only in its Drivers mode, so the kit draws the listed driven-key curves itself
(WINDOW POST_VIEW, the channel's Maya colour, their keys, selected keys in the selected-key colour with their
tangents), the same way as ``graph_layers`` draws other animation layers, and edits their keys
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


def draw():
    context = bpy.context
    region = context.region
    space = context.space_data
    if region is None or region.type != 'WINDOW':
        return
    from . import editor_chrome
    try:
        if not editor_chrome.is_graph(space) or not editor_chrome.enabled(context):
            return
        items = lines(context, region, space)
    except (AttributeError, ReferenceError, TypeError):
        return
    if not items:
        return
    theme = context.preferences.themes[0].graph_editor
    key_rgba = (*tuple(theme.vertex)[:3], 1.0)
    sel_rgba = (*tuple(theme.vertex_select)[:3], 1.0)
    from .graph_handles import LINE_RGBA
    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    gpu.state.blend_set('ALPHA')
    gpu.state.line_width_set(1.5)
    for rgba, pts, _keys, _sel, _tan in items:
        batch = batch_for_shader(shader, 'LINE_STRIP', {"pos": pts})
        shader.uniform_float("color", rgba)
        batch.draw(shader)
    gpu.state.line_width_set(1.0)
    for _rgba, _pts, _keys, _sel, tan in items:
        if tan:
            batch = batch_for_shader(shader, 'LINES', {"pos": tan})
            shader.uniform_float("color", LINE_RGBA)
            batch.draw(shader)
    from .graph_keys_draw import key_size
    gpu.state.point_size_set((key_size(context) or KEY_PX) * _ui(context))
    for _rgba, _pts, keys, sel, _tan in items:
        for pts, rgba in ((keys, key_rgba), (sel, sel_rgba)):
            if pts:
                batch = batch_for_shader(shader, 'POINTS', {"pos": pts})
                shader.uniform_float("color", rgba)
                batch.draw(shader)
    gpu.state.point_size_set(1.0)
    gpu.state.blend_set('NONE')


_handle = []


def register():
    _handle.append(bpy.types.SpaceGraphEditor.draw_handler_add(draw, (), 'WINDOW', 'POST_VIEW'))


def unregister():
    while _handle:
        bpy.types.SpaceGraphEditor.draw_handler_remove(_handle.pop(), 'WINDOW')
