"""#687: the Unfold UVs Options window has Method: Unfold3D / Legacy, like Maya. Legacy switches the window to its own
settings (Pin UV border, Pin UVs selected / unselected, Unfold constraint None / Vertical / Horizontal, Rescale with
Scale factor) and Unfold then unfolds conformally: every triangle keeps its 3D angles as closely as possible.

Legacy: unselected UVs stay (Pin unselected UVs, also with Pin UVs off), Pin selected UVs keeps the selected ones,
Pin UV border keeps the shell border; a shell nothing else holds keeps its first UV and the neighbour across that
UV's longest 3D edge, so it keeps its place, size and direction; Vertical moves only V, Horizontal only U (the shell
keeps its mean along that axis); Rescale sizes each shell to Scale factor x its 3D size about its bounding box
middle. Blender's UV pins don't hold UVs."""

import math
from importlib import import_module

import bmesh
import bpy

import kit

ow = import_module(kit.MODULE + ".operators.option_windows")
math_mod = import_module(kit.MODULE + ".operators.uv_optimize_math")

LEGACY = "Legacy"


def _plane(nx=4, ny=2, w=2.0, h=1.0, uvfn=None, z=None):
    """A nx x ny grid w x h in XY (lifted by ``z(x, y)``); UVs from ``uvfn(x, y)`` (default: x / w, y / h)."""
    ow.store("uv_unfold", None)
    if bpy.context.active_object is not None and bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    me = bpy.data.meshes.new("grid")
    bm = bmesh.new()
    vs = []
    for j in range(ny + 1):
        for i in range(nx + 1):
            x, y = w * i / nx, h * j / ny
            vs.append(bm.verts.new((x, y, z(x, y) if z else 0.0)))
    uv = bm.loops.layers.uv.new("UVMap")
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i
            f = bm.faces.new((vs[a], vs[a + 1], vs[a + nx + 2], vs[a + nx + 1]))
            for loop in f.loops:
                x, y = loop.vert.co.x, loop.vert.co.y
                loop[uv].uv = uvfn(x, y) if uvfn else (x / w, y / h)
    bm.to_mesh(me)
    ob = bpy.data.objects.new("grid", me)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.context.scene.tool_settings.use_uv_select_sync = True
    bpy.ops.mesh.select_mode(type='VERT')
    bpy.ops.mesh.select_all(action='SELECT')
    return ob


def _uvs(ob):
    bm = bmesh.from_edit_mesh(ob.data)
    uv = bm.loops.layers.uv.active
    return {l.vert.index: l[uv].uv.copy() for f in bm.faces for l in f.loops}


def _select_verts(ob, idx):
    bm = bmesh.from_edit_mesh(ob.data)
    for el in (*bm.verts, *bm.edges, *bm.faces):
        el.select = False
    bm.verts.ensure_lookup_table()
    for i in idx:
        bm.verts[i].select = True
    bm.select_flush_mode()
    bmesh.update_edit_mesh(ob.data)


def _run(**values):
    v = {**ow.current("uv_unfold"), "method": LEGACY, **values}
    return bpy.ops.allset.opt_uv_unfold('EXEC_DEFAULT', **v)


def _close(a, b, tol=1e-4):
    return (a - b).length <= tol


def test_window_has_method_and_legacy_settings():
    w = ow.find_path("UV Editor/Modify/Unfold")
    d = w.defaults()
    assert d["method"] == "Unfold3D", d
    f = {x.name: x for x in w.fields}
    assert f["method"].items == ("Unfold3D", "Legacy"), f["method"].items
    assert d["pin_border"] is False and d["pin_uvs"] is True and d["pin_which"] == "Pin unselected UVs", d
    assert f["constraint"].items == ("None", "Vertical", "Horizontal") and d["constraint"] == "None", d
    assert d["rescale"] is False and abs(d["scale"] - 0.02) < 1e-9, d
    assert not any("Legacy" == m.split(":")[0].strip() and "Method" in m for m in w.missing), w.missing
    assert not any("Method" in m for m in w.missing), w.missing
    # Unfold3D shows its own fields, Legacy its own; the pin choice needs Pin UVs, Scale factor needs Rescale
    assert w.enabled(d, "iterations") and not w.enabled(d, "pin_border") and not w.enabled(d, "constraint")
    leg = {**d, "method": LEGACY}
    assert not w.enabled(leg, "iterations") and not w.enabled(leg, "prevent_flips")
    assert w.enabled(leg, "pin_border") and w.enabled(leg, "pin_which") and w.enabled(leg, "constraint")
    assert not w.enabled(leg, "scale") and w.enabled({**leg, "rescale": True}, "scale")
    assert not w.enabled({**leg, "pin_uvs": False}, "pin_which")


def test_squashed_plane_gets_its_3d_shape_and_keeps_first_edge():
    # 2 x 1 plane whose UVs are squashed to 0.5 x 1: Legacy gives it its 3D aspect back, the first UV and its
    # neighbour along the first edge stay where they are
    ob = _plane(uvfn=lambda x, y: (0.25 + x / 4, y))
    before = _uvs(ob)
    assert _run() == {'FINISHED'}
    after = _uvs(ob)
    assert _close(after[0], before[0]) and _close(after[1], before[1]), (after[0], after[1])
    us = [p.x for p in after.values()]
    vs = [p.y for p in after.values()]
    width, height = max(us) - min(us), max(vs) - min(vs)
    assert abs(width - 0.5) < 1e-4 and abs(height - 0.25) < 1e-4, (width, height)


def test_curved_patch_keeps_angles():
    # a bent grid with planar UVs: after Legacy every quad corner is (nearly) square again, as on the surface
    ob = _plane(nx=4, ny=4, w=1.0, h=1.0, z=lambda x, y: 0.6 * x * x)
    assert _run() == {'FINISHED'}
    bm = bmesh.from_edit_mesh(ob.data)
    uv = bm.loops.layers.uv.active
    worst = 0.0
    for f in bm.faces:
        for l in f.loops:
            a = l.link_loop_next[uv].uv - l[uv].uv
            b = l.link_loop_prev[uv].uv - l[uv].uv
            worst = max(worst, abs(a.normalized().dot(b.normalized())))
    assert worst < 0.02, worst


def test_unselected_uvs_stay_selected_move():
    ob = _plane(nx=3, ny=3, w=1.0, h=1.0, uvfn=lambda x, y: (x + 0.3 * y * y, y))
    _select_verts(ob, [5, 6])
    before = _uvs(ob)
    assert _run() == {'FINISHED'}
    after = _uvs(ob)
    for i in before:
        if i not in (5, 6):
            assert _close(after[i], before[i], 1e-6), (i, before[i], after[i])
    assert not _close(after[5], before[5], 1e-3) or not _close(after[6], before[6], 1e-3)
    # Pin UVs off still holds the unselected UVs
    ob = _plane(nx=3, ny=3, w=1.0, h=1.0, uvfn=lambda x, y: (x + 0.3 * y * y, y))
    _select_verts(ob, [5, 6])
    before = _uvs(ob)
    assert _run(pin_uvs=False) == {'FINISHED'}
    after = _uvs(ob)
    assert all(_close(after[i], before[i], 1e-6) for i in before if i not in (5, 6))


def test_pin_selected_keeps_the_selection():
    ob = _plane(nx=3, ny=3, w=1.0, h=1.0, uvfn=lambda x, y: (x + 0.3 * y * y, y))
    _select_verts(ob, [5, 6])
    before = _uvs(ob)
    assert _run(pin_which="Pin selected UVs") == {'FINISHED'}
    after = _uvs(ob)
    assert _close(after[5], before[5], 1e-6) and _close(after[6], before[6], 1e-6)
    assert any(not _close(after[i], before[i], 1e-3) for i in before if i not in (5, 6))


def test_pin_uv_border_keeps_the_border():
    ob = _plane(nx=4, ny=4, w=1.0, h=1.0, uvfn=lambda x, y: (x + 0.2 * math.sin(3 * y) * x * (1 - x), y))
    before = _uvs(ob)
    assert _run(pin_border=True) == {'FINISHED'}
    after = _uvs(ob)
    for i in before:
        x, y = i % 5, i // 5
        if x in (0, 4) or y in (0, 4):
            assert _close(after[i], before[i], 1e-6), i


def test_vertical_and_horizontal_constraints():
    uvfn = lambda x, y: (0.25 + x / 4, y)        # noqa: E731
    ob = _plane(uvfn=uvfn)
    before = _uvs(ob)
    assert _run(constraint="Vertical") == {'FINISHED'}
    after = _uvs(ob)
    assert all(abs(after[i].x - before[i].x) < 1e-6 for i in before)
    assert abs(sum(p.y for p in after.values()) - sum(p.y for p in before.values())) < 1e-4
    vs = [p.y for p in after.values()]
    assert abs((max(vs) - min(vs)) - 0.25) < 1e-3, max(vs) - min(vs)
    ob = _plane(uvfn=lambda x, y: (x / 2, y / 4))
    before = _uvs(ob)
    assert _run(constraint="Horizontal") == {'FINISHED'}
    after = _uvs(ob)
    assert all(abs(after[i].y - before[i].y) < 1e-6 for i in before)
    us = [p.x for p in after.values()]
    assert abs((max(us) - min(us)) - 0.5) < 1e-3, max(us) - min(us)


def test_rescale_sizes_to_scale_factor_times_3d():
    ob = _plane(uvfn=lambda x, y: (0.25 + x / 4, y))
    assert _run(rescale=True, scale=0.5) == {'FINISHED'}
    after = _uvs(ob)
    us = [p.x for p in after.values()]
    vs = [p.y for p in after.values()]
    # 3D 2 x 1 (Maya units) x 0.5, about the middle of the unfolded shell (0.25..0.75 x 0..0.25)
    assert abs((max(us) - min(us)) - 1.0) < 1e-4 and abs((max(vs) - min(vs)) - 0.5) < 1e-4, (us, vs)
    assert abs((max(us) + min(us)) / 2 - 0.5) < 1e-4 and abs((max(vs) + min(vs)) / 2 - 0.125) < 1e-4


def test_blender_uv_pins_do_not_hold():
    ob = _plane(uvfn=lambda x, y: (0.25 + x / 4, y))
    bm = bmesh.from_edit_mesh(ob.data)
    uv = bm.loops.layers.uv.active
    for f in bm.faces:
        for l in f.loops:
            if l.vert.index == 14:
                l[uv].pin_uv = True
    bmesh.update_edit_mesh(ob.data)
    assert _run() == {'FINISHED'}
    vs = [p.y for p in _uvs(ob).values()]
    assert abs((max(vs) - min(vs)) - 0.25) < 1e-4


def test_menu_click_uses_saved_method():
    ob = _plane(uvfn=lambda x, y: (0.25 + x / 4, y))
    ow.store("uv_unfold", {**ow.current("uv_unfold"), "method": LEGACY})
    try:
        assert bpy.ops.allset.uv_unfold() == {'FINISHED'}
    finally:
        ow.store("uv_unfold", None)
    vs = [p.y for p in _uvs(ob).values()]
    assert abs((max(vs) - min(vs)) - 0.25) < 1e-4, max(vs) - min(vs)


def test_anchor_pins_longest_edge():
    import numpy as np
    P = np.array([(0, 0, 0), (1, 0, 0), (0, 2, 0), (1, 2, 0)], float)
    U = np.array([(0, 0), (0.5, 0), (0, 0.5), (0.5, 0.5)], float)
    assert math_mod.legacy_anchor_pins(P, U, [[0, 1, 3, 2]]) == [0, 2]
    U2 = U.copy()
    U2[2] = U2[0]          # a UV on top of the first one is passed over
    assert math_mod.legacy_anchor_pins(P, U2, [[0, 1, 3, 2]]) == [0, 1]
