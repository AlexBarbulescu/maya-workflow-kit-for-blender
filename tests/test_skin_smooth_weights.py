"""Skin > Smooth Skin Weights and Hammer Skin Weights work on every joint of the skin at once: a single selected vertex
takes its edge neighbours' average, a block of selected vertices blends between the unselected vertices around it
(averaged vertex after vertex, Maximum iterations times), and the weights keep adding up to 1."""

from importlib import import_module

import bmesh
import bpy

import kit

rig = import_module(kit.MODULE + ".operators.rig_maya")
menu_map = import_module(kit.MODULE + ".ui.menu_map")

RINGS, SIDES = 7, 8


def _cylinder(weights):
    """Open tube of RINGS rings of SIDES vertices; vertex groups j0..j2 with weights(ring) per vertex."""
    if bpy.context.active_object is not None and bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    import math
    verts = [(math.cos(2 * math.pi * s / SIDES), math.sin(2 * math.pi * s / SIDES), r - 3.0)
             for r in range(RINGS) for s in range(SIDES)]
    faces = [(r * SIDES + s, r * SIDES + (s + 1) % SIDES, (r + 1) * SIDES + (s + 1) % SIDES, (r + 1) * SIDES + s)
             for r in range(RINGS - 1) for s in range(SIDES)]
    me = bpy.data.meshes.new("tube")
    me.from_pydata(verts, [], faces)
    ob = bpy.data.objects.new("tube", me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    groups = [ob.vertex_groups.new(name=f"j{i}") for i in range(3)]
    for v in me.vertices:
        for g, w in zip(groups, weights(v.index // SIDES)):
            if w:
                g.add([v.index], w, 'REPLACE')
    return ob, groups


RING_W = [(0.99, 0.01, 0.0), (0.96, 0.04, 0.0), (0.8, 0.2, 0.0), (0.5, 0.5, 0.0), (0.2, 0.8, 0.0), (0.0, 0.8, 0.2),
          (0.0, 0.5, 0.5)]


def _run(op, select, **kw):
    ob, groups = _cylinder(lambda r: RING_W[r])
    for item in (*ob.data.polygons, *ob.data.edges):
        item.select = False
    for v in ob.data.vertices:
        v.select = v.index in select
    bpy.context.tool_settings.mesh_select_mode = (True, False, False)
    bpy.ops.object.mode_set(mode='EDIT')
    assert getattr(bpy.ops.allset, op)(**kw) == {'FINISHED'}
    bpy.ops.object.mode_set(mode='OBJECT')
    out = []
    for v in ob.data.vertices:
        w = {ob.vertex_groups[g.group].name: g.weight for g in v.groups}
        out.append(tuple(w.get(f"j{i}", 0.0) for i in range(3)))
    return out


def test_menu_runs_the_kit_command():
    assert menu_map.MAP["Skin/Smooth Skin Weights"] == "allset.smooth_skin_weights"
    assert menu_map.MAP["Skin/Hammer Skin Weights"] == "allset.hammer_weights"


def test_single_vertex_takes_the_neighbour_average():
    v = 2 * SIDES + 1                                  # ring 2: neighbours on rings 1, 3 and two on its own ring
    for op in ("smooth_skin_weights", "hammer_weights"):
        got = _run(op, {v})
        want = [(RING_W[1][k] + RING_W[3][k] + 2 * RING_W[2][k]) / 4 for k in range(3)]
        assert all(abs(a - b) < 1e-5 for a, b in zip(got[v], want)), (op, got[v], want)
        changed = [i for i, w in enumerate(got) if any(abs(a - b) > 1e-6 for a, b in zip(w, RING_W[i // SIDES]))]
        assert changed == [v], changed


def test_block_blends_between_its_borders_every_joint_at_once():
    sel = set(range(2 * SIDES, 4 * SIDES))             # rings 2 and 3
    got = _run("smooth_skin_weights", sel)
    for i in sel:
        assert abs(sum(got[i]) - 1.0) < 1e-5, got[i]
    r2 = [got[i][0] for i in range(2 * SIDES, 3 * SIDES)]
    r3 = [got[i][0] for i in range(3 * SIDES, 4 * SIDES)]
    # between ring 1 (0.96) and ring 4 (0.2), evened out: ring 2 moves down, ring 3 too, both towards a straight blend
    assert all(0.66 < x < 0.75 for x in r2) and all(0.40 < x < 0.48 for x in r3), (r2, r3)
    assert max(r2) - min(r2) < 0.02 and max(r3) - min(r3) < 0.02
    unselected = [i for i in range(len(got)) if i not in sel]
    assert all(got[i] == tuple(RING_W[i // SIDES][k] for k in range(3)) or
               max(abs(a - b) for a, b in zip(got[i], RING_W[i // SIDES])) < 1e-6 for i in unselected)


def test_hammer_gives_the_same_result_as_smooth():
    sel = set(range(2 * SIDES, 2 * SIDES + 4))
    a = _run("smooth_skin_weights", sel)
    b = _run("hammer_weights", sel)
    assert max(abs(x - y) for wa, wb in zip(a, b) for x, y in zip(wa, wb)) < 1e-6


def test_more_iterations_go_further():
    sel = set(range(2 * SIDES, 4 * SIDES))
    one = _run("smooth_skin_weights", sel, iterations=1)
    five = _run("smooth_skin_weights", sel)
    i = 2 * SIDES
    assert five[i][0] < one[i][0] < RING_W[2][0], (one[i], five[i])
