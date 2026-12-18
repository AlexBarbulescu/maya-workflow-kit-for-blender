"""#720: picking vertices after Mesh > Smooth on a cube with 6 divisions. The In-View Editor, the manipulator and
Channel Box INPUTS ask on every redraw whether the mesh is still the polySmoothFace result; the whole-mesh check runs
once per change of the mesh, not once per redraw, so the clicks cost about what they cost before the Smooth."""

import os
import sys
import time
from importlib import import_module

import addon_utils
import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim  # noqa: E402
from sim import MODULE, check, ev, tap, win  # noqa: E402

GUI_TIMEOUT = 240


def _view():
    tb = import_module(MODULE + ".ui.toolbox")
    return max((a for a in win().screen.areas if a.type == 'VIEW_3D' and not tb.is_toolbox(a.spaces.active)),
               key=lambda a: a.width * a.height)


def _override(**kw):
    area = _view()
    region = next(r for r in area.regions if r.type == 'WINDOW')
    return bpy.context.temp_override(window=win(), screen=win().screen, area=area, region=region, **kw)


def flow():
    tap('ESC')
    yield 1.0
    addon_utils.enable(MODULE, default_set=True)
    yield 1.0
    import_module(MODULE + ".switch").set_mode(True, layout=True)
    yield 2.5
    er = import_module(MODULE + ".operators.extrude_record")
    extrude = import_module(MODULE + ".operators.extrude")
    stats = {"checks": 0, "check_time": 0.0, "draws": 0}
    real = er._match

    def counted(*a):
        t0 = time.perf_counter()
        try:
            return real(*a)
        finally:
            stats["checks"] += 1
            stats["check_time"] += time.perf_counter() - t0

    def drawn():
        stats["draws"] += 1

    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    me = bpy.data.meshes.new("pCubeShape1")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=5, use_grid_fill=True)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("pCube1", me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    with _override(active_object=ob, object=ob):
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_mode(type='VERT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.view3d.view_selected()
        bpy.ops.allset.smooth()
        bpy.ops.mesh.select_all(action='DESELECT')
    yield 1.0
    rec = extrude.RECORDS.get(ob.name)
    check("Smooth left its polySmoothFace node", rec is not None and rec.spec.node == "polySmoothFace"
          and len(bmesh.from_edit_mesh(ob.data).verts) == 866)
    region = next(r for r in _view().regions if r.type == 'WINDOW')
    cx, cy = region.x + region.width // 2, region.y + region.height // 2
    er._match = counted
    handle = bpy.types.SpaceView3D.draw_handler_add(drawn, (), 'WINDOW', 'POST_PIXEL')
    try:
        picked = []
        for i in range(12):
            ev('MOUSEMOVE', 'NOTHING', x=cx + (i % 4) * 7 - 10, y=cy + (i // 4) * 7 - 10)
            yield 0.05
            ev('LEFTMOUSE', 'PRESS')
            ev('LEFTMOUSE', 'RELEASE')
            yield 0.1
            picked.append(ob.data.total_vert_sel)
        check(f"the clicks pick vertices ({picked})", any(picked))
        check(f"the viewport redrew while picking ({stats['draws']} redraws)", stats["draws"] >= 12)
        check(f"12 vertex picks checked the whole mesh at most twice ({stats['checks']} checks, "
              f"{stats['check_time'] * 1000:.1f} ms, {stats['draws']} redraws)", stats["checks"] <= 2)
        with _override(active_object=ob, object=ob, edit_object=ob):
            in_view_target = import_module(MODULE + ".ui.in_view_target")
            check("the node is still the mesh's last node", in_view_target.target(bpy.context)[1] is rec)
        # a moved point: the node leaves at the next redraw
        bm = bmesh.from_edit_mesh(ob.data)
        bm.verts.ensure_lookup_table()
        bm.verts[5].co.z += 0.3
        bmesh.update_edit_mesh(ob.data)
        yield 0.4
        with _override(active_object=ob, object=ob, edit_object=ob):
            check("after a point moved the mesh is no longer the Smooth result",
                  in_view_target.target(bpy.context)[1] is None)
    finally:
        er._match = real
        bpy.types.SpaceView3D.draw_handler_remove(handle, 'WINDOW')


_gen = flow()


def _tick():
    try:
        return next(_gen)
    except StopIteration:
        sim._finish()
    except Exception as e:
        import traceback
        traceback.print_exc()
        check(f"step raised {e!r}", False)
        sim._finish()
    return None


bpy.app.timers.register(_tick, first_interval=2.0, persistent=True)
