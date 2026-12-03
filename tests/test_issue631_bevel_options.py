"""Bevel Options offers Mitering and Miter along like Maya (after Depth, before Chamfer; Miter along off while
Mitering is None), and Apply puts the chosen values on the polyBevel node the In-View Editor shows."""

from importlib import import_module

import bpy

import kit

ow = import_module(kit.MODULE + ".operators.option_windows")
extrude = import_module(kit.MODULE + ".operators.extrude")
miter = import_module(kit.MODULE + ".operators.bevel_miter")


def _cube_edges():
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    extrude.clear()
    bpy.ops.mesh.primitive_plane_add(size=2.0)
    ob = bpy.context.active_object
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.subdivide(number_cuts=3)
    bpy.ops.mesh.select_mode(type='EDGE')
    bpy.ops.mesh.select_all(action='DESELECT')
    bpy.ops.object.mode_set(mode='OBJECT')
    # two inner edges that turn at an inner grid vertex
    me = ob.data
    centre = min(me.vertices, key=lambda v: v.co.length).index
    picked = [e for e in me.edges if centre in e.vertices]
    picked.sort(key=lambda e: tuple(round(c, 3) for c in (me.vertices[e.vertices[0]].co + me.vertices[e.vertices[1]].co)))
    for e in picked[:1] + picked[-1:]:
        e.select = True
    bpy.ops.object.mode_set(mode='EDIT')
    return ob


def test_window_lists_mitering_and_miter_along_after_depth():
    win = ow._BY_KEY["bevel"]
    names = [f.name for f in win.fields]
    assert names.index("depth") + 1 == names.index("mitering") and names.index("mitering") + 1 == names.index(
        "miter_along") and names.index("miter_along") + 1 == names.index("chamfer"), names
    fields = {f.name: f for f in win.fields}
    assert tuple(fields["mitering"].items) == miter.MITERING and fields["mitering"].default == "Auto"
    assert tuple(fields["miter_along"].items) == miter.MITER_ALONG and fields["miter_along"].default == "Auto"
    assert not any("Miter" in m for m in win.missing), win.missing


def test_miter_along_is_off_while_mitering_is_none():
    win = ow._BY_KEY["bevel"]
    values = win.defaults()
    assert win.enabled(values, "miter_along")
    values["mitering"] = "None"
    assert not win.enabled(values, "miter_along")
    assert win.enabled(values, "mitering") and win.enabled(values, "depth")


def test_apply_puts_the_values_on_the_node():
    for label, along in (("Patch", "Edge"), ("Radial", "Auto"), ("None", "Auto"), ("Auto", "Center")):
        ob = _cube_edges()
        res = ow.run(ow._BY_KEY["bevel"], bpy.context, dict(ow._BY_KEY["bevel"].defaults(), mitering=label,
                                                             miter_along=along))
        assert not isinstance(res, str), res
        rec = extrude.current(ob)
        assert rec is not None and rec.spec.node == "polyBevel", rec
        assert rec.params["mitering"] == miter.MITERING.index(label), (label, rec.params)
        assert rec.params["miter_along"] == miter.MITER_ALONG.index(along), (along, rec.params)


def test_window_patch_gives_the_same_mesh_as_the_node_value():
    ob = _cube_edges()
    ow.run(ow._BY_KEY["bevel"], bpy.context, dict(ow._BY_KEY["bevel"].defaults(), mitering="Patch"))
    bpy.ops.object.mode_set(mode='OBJECT')
    from_window = sorted(tuple(round(c, 4) for c in v.co) for v in ob.data.vertices)
    ob = _cube_edges()
    bpy.ops.allset.bevel(mitering=miter.PATCH)
    bpy.ops.object.mode_set(mode='OBJECT')
    from_node = sorted(tuple(round(c, 4) for c in v.co) for v in ob.data.vertices)
    assert from_window == from_node and len(from_window) > 16, (len(from_window), len(from_node))
