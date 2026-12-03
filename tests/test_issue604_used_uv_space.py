# SPDX-License-Identifier: GPL-3.0-or-later
"""#604: UV Editor View > Heads-Up Display > UV Statistics option box: the parts of the line and the percentage of
used UV space (100 x 100 points over the range, edges included, stacked faces once)."""

from importlib import import_module

import bmesh
import bpy

import kit

hud = import_module(kit.MODULE + ".ui.uv_hud")
ow = import_module(kit.MODULE + ".operators.option_windows")


def _tri(*pts):
    return [list(pts)]


def _quad(u0, v0, u1, v1):
    return [[(u0, v0), (u1, v0), (u1, v1)], [(u0, v0), (u1, v1), (u0, v1)]]


def test_coverage_counts_grid_points_edges_included():
    # points i / 100 (i = 0 .. 99): the half triangle u + v <= 1 holds 100 + 100 + 99 + ... + 2 of them
    assert round(hud.coverage(_tri((0, 0), (1, 0), (0, 1))), 4) == 0.5149
    # (0.2 .. 0.6) right triangle: rows of 41, 40, ... 1 points
    assert round(hud.coverage(_tri((0.2, 0.2), (0.6, 0.2), (0.2, 0.6))), 4) == 0.0861
    assert round(hud.coverage(_quad(0, 0, 0.505, 0.505)), 4) == 0.2601        # 51 x 51
    assert round(hud.coverage(_quad(0.003, 0.003, 0.497, 0.497)), 4) == 0.2401  # 49 x 49
    assert round(hud.coverage(_quad(0.5, 0.5, 0.5001, 0.5001)), 4) == 0.0001   # one point, on a corner
    assert hud.coverage(_quad(0, 0, 1, 1)) == 1.0
    # stacked faces count once; clockwise faces count too
    assert hud.coverage(_quad(0, 0, 0.5, 0.5) * 3) == hud.coverage(_quad(0, 0, 0.5, 0.5))
    assert hud.coverage(_tri((0, 0), (0, 1), (1, 0))) == hud.coverage(_tri((0, 0), (1, 0), (0, 1)))
    # the range: the half triangle fills 0 - 0.5; faces outside the range add nothing
    assert hud.coverage(_tri((0, 0), (1, 0), (0, 1)), (0, 0, 0.5, 0.5)) == 1.0
    assert hud.coverage(_quad(1.2, 0.0, 1.8, 1.0)) == 0.0
    assert hud.coverage(_quad(1.2, 0.0, 1.8, 1.0), (1, 0, 2, 1)) > 0.5
    assert hud.coverage([]) == 0.0 and hud.coverage(_quad(0, 0, 1, 1), (0, 0, 0, 1)) == 0.0
    # many triangles go through in chunks with the same result
    many = [t for k in range(50) for t in _quad(k / 50, 0, (k + 1) / 50, 1)]
    assert hud.coverage(many, chunk=500) == hud.coverage(many) == 1.0


def test_text():
    assert hud.used_text(0.5116, (0, 0, 1, 1)) == "51% used UV space (U  0- 1, V  0- 1)"
    assert hud.used_text(0.6899, (1, 0, 2, 1)) == "68% used UV space (U  1- 2, V  0- 1)"
    assert hud.used_text(1.0, (0, 0, 0.5, 0.25)) == "100% used UV space (U  0-0.5, V  0-0.25)"
    full = hud.statistics_text(1, 2, 3, 4, 5, 6)
    assert full == "(1/2) UV shells, (3/4) overlapping UVs, (5/6) reversed UVs"
    show = dict(hud.DEFAULT_PARTS, overlapping=False)
    assert hud.statistics_text(1, 2, 3, 4, 5, 6, show, "9% used UV space") == \
        "(1/2) UV shells, (5/6) reversed UVs, 9% used UV space"


def test_option_window_and_hud_line():
    w = ow.find_path("UV Editor/View/Heads-Up Display/UV Statistics")
    assert w is not None and w.key == hud.OPTIONS_KEY and w.title == "UV Statistics HUD Options"
    assert not w.click_saved          # a plain click still turns the display on / off
    d = w.defaults()
    assert (d["shells"], d["overlapping"], d["reversed"], d["used"]) == (True, True, True, False)
    assert (d["min_u"], d["max_u"], d["min_v"], d["max_v"]) == (0.0, 1.0, 0.0, 1.0)
    assert "UV Editor/View/Heads-Up Display/UV Statistics" in import_module(kit.MODULE + ".ui.menu_tree").OPTION_BOXES

    ctx = bpy.context
    bpy.ops.mesh.primitive_plane_add()
    ob = ctx.active_object
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        bm = bmesh.from_edit_mesh(ob.data)
        uv = bm.loops.layers.uv.active
        for f in bm.faces:
            f.select = True
            for loop, (u, v) in zip(f.loops, ((0, 0), (0.5, 0), (0.5, 0.5), (0, 0.5))):
                loop[uv].uv = (u, v)
        bmesh.update_edit_mesh(ob.data)
        ctx.scene.tool_settings.use_uv_select_sync = True
        hud._invalidate()
        stats, _pos = hud.collect(ctx)
        assert "used UV space" not in stats and stats.startswith("(")       # off by default
        assert ow.run(w, ctx, dict(d, used=True, overlapping=False)) == {'FINISHED'}
        assert ctx.window_manager.allset_uv_hud_statistics
        stats, _pos = hud.collect(ctx)
        assert stats.endswith(", 26% used UV space (U  0- 1, V  0- 1)"), stats            # 51 x 51 points
        assert "overlapping" not in stats
        ow.run(w, ctx, dict(d, used=True, max_u=0.5, max_v=0.5))
        stats, _pos = hud.collect(ctx)
        assert stats.endswith("100% used UV space (U  0-0.5, V  0-0.5)"), stats
    finally:
        ow.store(hud.OPTIONS_KEY, None)
        hud._invalidate()
        bpy.ops.object.mode_set(mode='OBJECT')
