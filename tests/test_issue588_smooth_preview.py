"""#588: Smooth Mesh Preview points are plain Catmull-Clark steps (not pushed to the limit surface), open borders
keep their corners, and 3 draws the edit wire and components on the smooth surface (2 on the cage)."""

from importlib import import_module

import bpy

import kit

display = import_module(kit.MODULE + ".operators.display")


def _fresh(add):
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    add()
    return bpy.context.active_object


def _points(ob):
    bpy.context.view_layer.update()
    me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    return [tuple(v.co) for v in me.vertices]


def _near(points, want, eps=1e-5):
    return min(sum((a - b) ** 2 for a, b in zip(p, want)) ** 0.5 for p in points) < eps


def test_cube_corner_after_one_step():
    ob = _fresh(lambda: bpy.ops.mesh.primitive_cube_add(size=1.0))
    bpy.ops.allset.smooth_preview(level=3)
    display.preview_modifier(ob, create=False).levels = 1
    pts = _points(ob)
    # one Catmull-Clark step moves a cube corner (0.5, 0.5, 0.5) to (Q + 2R + (n - 3)P) / n with n = 3:
    # Q = mean of the face points = 1/6, R = mean of the edge midpoints = 1/3 -> 5/18 on each axis
    c = 5.0 / 18.0
    assert len(pts) == 26, len(pts)
    assert _near(pts, (c, c, c)), sorted(pts, key=lambda p: -sum(p))[:1]


def test_open_border_keeps_its_corners():
    ob = _fresh(lambda: bpy.ops.mesh.primitive_plane_add(size=2.0))
    bpy.ops.allset.smooth_preview(level=3)
    pts = _points(ob)
    for corner in ((1, 1, 0), (-1, 1, 0), (1, -1, 0), (-1, -1, 0)):
        assert _near(pts, corner), f"corner {corner} moved"


def test_three_on_the_smooth_surface_two_on_the_cage():
    ob = _fresh(lambda: bpy.ops.mesh.primitive_cube_add())
    bpy.ops.allset.smooth_preview(level=3)
    sub = display.preview_modifier(ob, create=False)
    assert sub.show_on_cage and sub.show_in_editmode
    bpy.ops.allset.smooth_preview(level=2)
    assert not sub.show_on_cage, "2 shows the cage"
    bpy.ops.allset.smooth_preview(level=3)
    assert sub.show_on_cage
    bpy.ops.allset.smooth_preview(level=1)
    assert not sub.show_viewport


def test_older_preview_is_brought_up_to_date():
    ob = _fresh(lambda: bpy.ops.mesh.primitive_cube_add())
    bpy.ops.allset.smooth_preview(level=3)
    sub = display.preview_modifier(ob, create=False)
    sub.use_limit_surface = True            # as an older version of the kit made it
    sub.boundary_smooth = 'ALL'
    bpy.ops.allset.smooth_preview(level=1)
    bpy.ops.allset.smooth_preview(level=3)
    assert not sub.use_limit_surface and sub.boundary_smooth == 'PRESERVE_CORNERS'
