# SPDX-License-Identifier: GPL-3.0-or-later
"""The selection wire over Blender's own wire (#689).

With Wireframe on Shaded (``overlay.show_wireframes``) or an object's ``show_wire`` Blender draws its own wire on the
object too, in the theme's selected-object orange. Blender keeps that wire on its surface per pixel: a wire fragment
up to one pixel's depth change of the surface behind the surface still shows. The kit's wire uses one small depth
offset per object, so on slanted faces Blender's orange won some pixels (dashed green / orange edges, whole bevel
edges orange).

This pass draws the selected wire of such objects with the same per-pixel rule: it reads the view's depth once a
redraw and keeps a fragment when it is no further than the surface plus the depth change to the neighbouring pixels
(``selection_wire_gpu.DEPTH_OVER``; the instanced wire of many objects has the same test). Where Blender's wire shows,
the kit's lead green / white is drawn over it.

#721: Blender draws that wire antialiased (Preferences > Viewport > Smooth Wires: Overlay, on by default), about two
pixels wide where it is strongest (silhouettes), so beside the kit's one-pixel line its orange edge pixels still
showed (dashed orange along outlines). While Blender smooths its wire on shaded objects, this pass draws the selected wire antialiased
too (as the Smooth Wireframe option does), which covers Blender's. Related: ``selection_wire`` (calls it), ``selection_wire_gpu`` (the
position code, the edge strips).
"""

_shaders = {}


def blender_smooth(context):
    """Blender draws its overlay wire on shaded objects antialiased (a preference the kit only reads). Wireframe shading
    keeps the plain line: there the Maya way is X-ray (no Blender wire under the kit's), and without X-ray the plain
    line stays the same picture drawn one by one or instanced."""
    space = getattr(context, "space_data", None)
    if space is None or space.shading.type == 'WIREFRAME':
        return False
    try:
        return bool(context.preferences.system.use_overlay_smooth_wire)
    except AttributeError:
        return False


def view_wire(space):
    """Blender draws its own wire on every object of this view: Wireframe on Shaded, or wireframe shading without
    X-ray (with X-ray nothing hides the wire, the plain wire covers Blender's)."""
    shading = space.shading
    if shading.type == 'WIREFRAME':
        return not shading.show_xray_wireframe
    return space.overlay.show_wireframes


def _shader(smooth):
    sh = _shaders.get(smooth)
    if sh is None:
        import gpu
        from .selection_wire_gpu import _SMOOTH_VERTEX, DEPTH_OVER, _POSITION, _sh, over_inputs
        _sh()                  # settles ``_POSITION``
        info = gpu.types.GPUShaderCreateInfo()
        info.push_constant('MAT4', 'mvp')
        info.push_constant('VEC4', 'color')
        info.push_constant('FLOAT', 'bias')
        over_inputs(info)
        info.vertex_in(0, 'VEC3', 'pos')
        info.fragment_out(0, 'VEC4', 'fragColor')
        if smooth:
            info.push_constant('VEC2', 'viewportSize')
            info.vertex_in(1, 'VEC3', 'end_pos')
            interface = gpu.types.GPUStageInterfaceInfo('selection_wire_over_edge')
            interface.no_perspective('FLOAT', 'edge_distance')
            info.vertex_out(interface)
            info.vertex_source("void main() {" + _SMOOTH_VERTEX + "}")
            info.fragment_source("void main() {" + DEPTH_OVER
                                 + "fragColor = vec4(color.rgb, color.a * clamp(1.0 - abs(edge_distance), 0.0, 1.0));}")
        else:
            info.vertex_source("void main() { " + _POSITION[0] + " }")
            info.fragment_source("void main() {" + DEPTH_OVER + "fragColor = color; }")
        sh = _shaders[smooth] = gpu.shader.create_from_info(info)
    return sh


def depth_texture():
    """(the view's depth as a texture, its origin in the framebuffer) or (None, None)."""
    import gpu
    x, y, w, h = gpu.state.viewport_get()
    if w <= 0 or h <= 0:
        return None, None
    flat = gpu.types.Buffer('FLOAT', w * h)
    gpu.state.active_framebuffer_get().read_depth(x, y, w, h, data=flat)
    return gpu.types.GPUTexture((w, h), format='R32F', data=flat), (x, y)


_strips = {}       # id(batch) -> (batch, strip batch)


def _strip(entry):
    batch = entry[0]
    got = _strips.get(id(batch))
    if got is not None and got[0] is batch:
        return got[1]
    from .selection_wire_gpu import _strip_batch
    strip = _strip_batch(_shader(True), *entry[3])
    _strips[id(batch)] = (batch, strip)
    return strip


def bind_depth(shader, depth):
    """Give ``shader`` (bound) the view's depth (``depth_texture``) for ``DEPTH_OVER``."""
    shader.uniform_sampler("depth_tx", depth[0])
    shader.uniform_int("origin", depth[1])


def draw(projection, objects, leads, entries, biases, colors, smooth, depth=None):
    """Draw the wires of ``objects`` (Blender's own wire shows on them) over Blender's wire, one by one. ``depth``: the
    view's ``depth_texture`` when read already."""
    import gpu
    depth = depth or depth_texture()
    if depth[0] is None:
        return
    size = gpu.state.viewport_get()[2:]
    test = gpu.state.depth_test_get()
    blend = gpu.state.blend_get()
    try:
        gpu.state.depth_test_set('NONE')
        if smooth:
            gpu.state.blend_set('ALPHA')
        for ob, is_lead, entry, bias in zip(objects, leads, entries, biases):
            batch = entry[0]
            if batch is None:
                continue
            strip = smooth and len(entry) > 3 and entry[3] is not None
            sh = _shader(bool(strip))
            sh.bind()
            bind_depth(sh, depth)
            mvp = projection @ ob.matrix_world
            if strip:          # as the instanced strips: the offset in the matrix
                mvp[2] -= float(bias) * mvp[3]
            else:
                sh.uniform_float("bias", float(bias))
            sh.uniform_float("mvp", mvp)
            sh.uniform_float("color", colors[0 if is_lead else 1])
            if strip:
                sh.uniform_float("viewportSize", size)
                _strip(entry).draw(sh)
            else:
                batch.draw(sh)
    finally:
        gpu.state.blend_set(blend)
        gpu.state.depth_test_set(test)
    if len(_strips) > 256:
        _strips.clear()


def clear():
    _strips.clear()
    _shaders.clear()
