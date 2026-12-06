"""#663: Bevel with World Space on an object whose scale differs per axis and mirrors it (one or more negative
axes): the first bevel gives the same world result as on the same mesh with its transform applied, and so does a
later change of Fraction. Edges are picked by their world midpoints, so both copies bevel the same edges."""

import random
from importlib import import_module

import bmesh
import bpy
from mathutils import Vector

import kit

extrude = import_module(kit.MODULE + ".operators.extrude")


def _cube(scale, rot, apply):
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.mesh.primitive_cube_add()
    ob = bpy.context.active_object
    ob.scale = scale
    ob.rotation_euler = rot
    if apply:
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    return ob


def _world(ob):
    mw = ob.matrix_world
    return sorted(tuple(round(c, 4) for c in (mw @ v.co)) for v in bmesh.from_edit_mesh(ob.data).verts)


def _pick(ob, seed):
    bm = bmesh.from_edit_mesh(ob.data)
    for el in (*bm.verts, *bm.edges, *bm.faces):
        el.select = False
    mw = ob.matrix_world
    edges = sorted(bm.edges, key=lambda e: tuple(round(c, 3) for c in mw @ ((e.verts[0].co + e.verts[1].co) / 2)))
    rnd = random.Random(seed)
    for e in rnd.sample(edges, rnd.choice((1, 2, 3))):
        e.select_set(True)
    bmesh.update_edit_mesh(ob.data)


def _bevel(scale, rot, apply, seed):
    ob = _cube(scale, rot, apply)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.context.tool_settings.mesh_select_mode = (False, True, False)
    _pick(ob, seed)
    assert bpy.ops.allset.bevel('EXEC_DEFAULT') == {'FINISHED'}
    first = _world(ob)
    assert extrude.set_params(bpy.context, fraction=0.3) == {'FINISHED'}
    edited = _world(ob)
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.data.objects.remove(ob)
    return first, edited


def _gap(a, b):
    if len(a) != len(b):
        return float("inf")
    return max((Vector(p) - Vector(q)).length for p, q in zip(a, b))


def test_mirrored_scaled_objects():
    rnd = random.Random(7)
    for n in range(16):
        scale = tuple(rnd.choice((-1, 1)) * rnd.uniform(0.2, 4) for _ in range(3))
        if all(s > 0 for s in scale):
            scale = (-scale[0], scale[1], scale[2])
        rot = tuple(rnd.uniform(-1, 1) for _ in range(3))
        a, a2 = _bevel(scale, rot, False, n)
        b, b2 = _bevel(scale, rot, True, n)
        assert _gap(a, b) < 1e-3, ("first bevel", scale, len(a), len(b), _gap(a, b))
        assert _gap(a2, b2) < 1e-3, ("after a change", scale, _gap(a2, b2))


def test_two_negative_axes_bevel_at_once():
    """The case that made nothing at first: scale (3, -0.3, -1)."""
    a, _a2 = _bevel((3, -0.3, -1), (0, 0, 0), False, 0)
    b, _b2 = _bevel((3, -0.3, -1), (0, 0, 0), True, 0)
    assert len(a) > 8 and _gap(a, b) < 1e-3, (len(a), _gap(a, b))
