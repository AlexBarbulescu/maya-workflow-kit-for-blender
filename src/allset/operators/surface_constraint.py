# SPDX-License-Identifier: GPL-3.0-or-later
"""Maya's surface transform constraint for the Move tool in mesh edit mode: the selection moves as in a plain drag,
then every selected vertex is put on the nearest point of the mesh's surface as it was when the drag began.

The surface is read before the drag changes anything, so the faces around a moving vertex keep their place under it:
a vertex dragged over its own faces moves across them (not only along the edges of the faces next to them), and
crosses onto the neighbouring faces where the drag leads it there.
"""
import bmesh
from mathutils.bvhtree import BVHTree

from .edge_constraint import _triangles


class Prepared:
    """One mesh in edit mode, read before the drag changes it: its world surface and its selected vertices."""

    def __init__(self, ob):
        self.ob = ob
        bm = bmesh.from_edit_mesh(ob.data)
        bm.verts.ensure_lookup_table()
        mw = ob.matrix_world.copy()
        self.inv = mw.inverted_safe()
        self.count = len(bm.verts)
        pos = [mw @ v.co for v in bm.verts]
        faces = [[v.index for v in f.verts] for f in bm.faces if not f.hide]
        tris = _triangles(faces, pos)
        self.bvh = BVHTree.FromPolygons(pos, tris, all_triangles=True) if tris else None
        self.sel = [v.index for v in bm.verts if v.select and not v.hide]

    def apply(self):
        """Put every selected vertex of the moved mesh on the surface as it was."""
        if self.bvh is None or not self.sel:
            return
        bm = bmesh.from_edit_mesh(self.ob.data)
        bm.verts.ensure_lookup_table()
        if len(bm.verts) != self.count:
            return
        mw = self.ob.matrix_world
        for i in self.sel:
            v = bm.verts[i]
            loc = self.bvh.find_nearest(mw @ v.co)[0]
            if loc is not None:
                v.co = self.inv @ loc
        bm.normal_update()
        bmesh.update_edit_mesh(self.ob.data, loop_triangles=True, destructive=False)


def prepare(context):
    """[Prepared] for the meshes in edit mode (call before the drag changes anything)."""
    return [Prepared(ob) for ob in context.objects_in_mode_unique_data or () if ob.type == 'MESH']


def apply(prepared):
    for p in prepared:
        p.apply()
