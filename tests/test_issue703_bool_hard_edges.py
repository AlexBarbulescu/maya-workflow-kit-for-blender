"""#703: a baked Boolean result has hard edges where the meshes met, like Maya (the cube's flat side next to the hole
is no longer smoothed into the hole's wall); the meshes' own soft edges stay soft. Construction History off bakes it
at once, on bakes it with Delete History."""

from importlib import import_module

import bpy

import kit

mesh_maya = import_module(kit.MODULE + ".operators.mesh_maya")


def _clear():
    if bpy.context.active_object is not None and bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)


def _cube_minus_cylinder(history):
    bpy.context.window_manager.allset_construction_history = history
    _clear()
    bpy.ops.allset.create(kind='CUBE')
    cube = bpy.context.active_object
    bpy.ops.allset.create(kind='CYLINDER')
    cyl = bpy.context.active_object
    cyl.scale = (0.3, 0.3, 0.3)
    cyl.rotation_euler.x = 1.5707963
    cyl.location.y = -0.5            # a blind hole into the cube's -Y side
    for o in bpy.context.scene.objects:
        o.select_set(False)
    cube.select_set(True)
    cyl.select_set(True)
    bpy.context.view_layer.objects.active = cyl
    assert bpy.ops.allset.boolean(operation='DIFFERENCE') == {'FINISHED'}
    return cube


def _edges(me):
    sharp = me.attributes.get("sharp_edge")
    flags = [d.value for d in sharp.data] if sharp is not None else [False] * len(me.edges)
    out = []
    for e in me.edges:
        a, b = (me.vertices[i].co for i in e.vertices)
        out.append((a.copy(), b.copy(), flags[e.index]))
    return out


def _on_circle(p):
    return abs((p.x ** 2 + p.z ** 2) ** 0.5 - 0.3) < 0.02


def _check(me):
    edges = _edges(me)
    rim = [s for a, b, s in edges if abs(a.y + 0.5) < 1e-4 and abs(b.y + 0.5) < 1e-4 and _on_circle(a)
           and _on_circle(b)]
    wall = [s for a, b, s in edges if _on_circle(a) and _on_circle(b) and abs(a.x - b.x) < 1e-4
            and abs(a.z - b.z) < 1e-4 and abs(a.y - b.y) > 1e-3]
    outer = [s for a, b, s in edges if all(abs(abs(c) - 0.5) < 1e-4 for c in (*a, *b)) and (a - b).length > 0.99]
    assert len(rim) >= 16 and all(rim), (len(rim), rim)
    assert len(wall) >= 16 and not any(wall), (len(wall), wall)
    assert len(outer) == 12 and all(outer), outer
    assert me.attributes.get(mesh_maya.PART) is None


def test_history_off_bakes_hard_cut_edges():
    cube = _cube_minus_cylinder(False)
    assert not cube.modifiers
    _check(cube.data)


def test_delete_history_bakes_hard_cut_edges():
    cube = _cube_minus_cylinder(True)
    assert [m.type for m in cube.modifiers] == ['BOOLEAN']
    for o in bpy.context.scene.objects:
        o.select_set(False)
    cube.select_set(True)
    bpy.context.view_layer.objects.active = cube
    assert bpy.ops.allset.delete_history() == {'FINISHED'}
    assert not cube.modifiers
    _check(cube.data)
