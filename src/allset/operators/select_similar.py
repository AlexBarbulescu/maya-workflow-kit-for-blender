# SPDX-License-Identifier: GPL-3.0-or-later
"""Maya Select > Select Similar on components (vertices, edges, faces), like Maya.

A component is similar to a selected one of the same type when its shape matches within the Similarity Tolerance
(default 0.001, Select Similar Options):

- faces: the same area and the same perimeter (rotation, position and facing do not matter);
- vertices: the same lengths of the edges at the vertex and the same angles between them, seen along the vertex
  normal;
- edges: the same length, and ends that are similar vertices.

Each type allows its own share of the tolerance (SHARE), in scene units: large components need a closer match
than small ones, like Maya.

Every mesh in component mode is searched; the selection grows to every match and keeps the component type.
"""

import math

import bmesh
import bpy
from bpy.props import FloatProperty

DEFAULT_TOLERANCE = 0.001
# Share of the Similarity Tolerance each component type allows: at 0.001 a face with sides 0.00005 longer, a vertex
# with edges 0.0001 longer and an edge 0.0005 longer still match.
SHARE = {'FACE': 0.25, 'VERT': 0.15, 'EDGE': 0.6}


def _edge_gaps(v):
    """Angles between neighbouring edges around the vertex, seen along its normal (sorted)."""
    n = v.normal
    dirs = []
    for e in v.link_edges:
        d = e.other_vert(v).co - v.co
        d = d - n * d.dot(n)
        if d.length_squared > 1e-18:
            dirs.append(d)
    if len(dirs) < 2:
        return ()
    x = dirs[0].normalized()
    y = n.cross(x)
    th = sorted(math.atan2(d.dot(y), d.dot(x)) for d in dirs)
    return tuple(sorted((th[(i + 1) % len(th)] - th[i]) % math.tau or math.tau for i in range(len(th))))


def vert_key(v):
    return (tuple(sorted(e.calc_length() for e in v.link_edges)), _edge_gaps(v))


def edge_key(e, vkeys):
    ends = sorted((vkeys[e.verts[0]], vkeys[e.verts[1]]))
    return (e.calc_length(), tuple(ends))


def face_key(f):
    return (f.calc_area(), f.calc_perimeter())


def close(a, b, tol):
    """Nested tuples of numbers: same shape, every number within ``tol``."""
    if isinstance(a, tuple):
        return isinstance(b, tuple) and len(a) == len(b) and all(close(x, y, tol) for x, y in zip(a, b))
    return abs(a - b) <= tol


def similar(bm, kind, tolerance, wanted=None):
    """(elements of ``kind`` ('VERT' / 'EDGE' / 'FACE') similar to the selected ones, their keys)."""
    tol = tolerance * SHARE[kind]
    if kind == 'FACE':
        elems = [f for f in bm.faces if not f.hide]
        keys = {f: face_key(f) for f in elems}
    else:
        vkeys = {v: vert_key(v) for v in bm.verts if not v.hide}
        if kind == 'VERT':
            elems = list(vkeys)
            keys = vkeys
        else:
            elems = [e for e in bm.edges if not e.hide]
            keys = {e: edge_key(e, vkeys) for e in elems}
    sel = [keys[x] for x in elems if x.select]
    if wanted is None:
        wanted = sel
    out = set()
    for x in elems:
        k = keys[x]
        if x.select or any(close(k, w, tol) for w in wanted):
            out.add(x)
    return out, sel


class ALLSET_OT_select_similar(bpy.types.Operator):
    """Select the components shaped like the selected ones (Maya Select Similar)"""
    bl_idname = "allset.select_similar"
    bl_label = "Select Similar"
    bl_options = {'REGISTER', 'UNDO'}

    tolerance: FloatProperty(name="Similarity Tolerance", default=DEFAULT_TOLERANCE, min=0.0, soft_max=1.0,
                             precision=4, step=0.01)

    @classmethod
    def poll(cls, context):
        return context.mode == 'EDIT_MESH'

    def execute(self, context):
        mode = tuple(context.scene.tool_settings.mesh_select_mode)
        kind = 'VERT' if mode[0] else 'EDGE' if mode[1] else 'FACE'
        obs = [ob for ob in context.objects_in_mode_unique_data if ob.type == 'MESH']
        bms = [(ob, bmesh.from_edit_mesh(ob.data)) for ob in obs]
        wanted = []
        for _ob, bm in bms:       # the selection of every mesh in component mode is matched in every mesh
            wanted += similar(bm, kind, self.tolerance, wanted=[])[1]
        if not wanted:
            return {'CANCELLED'}
        for ob, bm in bms:
            found, _sel = similar(bm, kind, self.tolerance, wanted)
            for x in found:
                x.select_set(True)
            bm.select_flush_mode()
            bmesh.update_edit_mesh(ob.data)
        return {'FINISHED'}


classes = (ALLSET_OT_select_similar,)
