# SPDX-License-Identifier: GPL-3.0-or-later
"""Maya's double-click component selection (issue #22; Maya 2026 rules, #222).

Maya 2026 polygon selection: double-click an edge = its edge loop; double-click a vertex or a face = every
vertex / face of its shell (the connected piece of the mesh). Select a component, then Shift+double-click a
second one on the same loop = the run of components between the two (both kept); for two neighbouring faces
that run is the whole face loop through both, and for two neighbouring edges on one loop the whole edge loop.
Two edges on one edge ring (side by side across a row of quads) give the run of the ring between them (#628:
pick one edge, Shift+double-click a parallel one, Collapse); two neighbouring edges on a ring give the whole ring.
After a whole edge loop was picked (double-click), Shift+double-click an edge of another loop adds that whole loop,
near or far (#687); an edge of the same loop changes nothing.
Two border edges give the border between them (round corners, the shorter way), two neighbouring ones the whole
border. A second component on no common loop, ring or border gets its whole loop (edge) or its shell (vertex /
face, e.g. Shift+double-click a separate piece) added.
Ctrl+double-click removes the edge loop / the shell under the mouse from the selection, Ctrl+Shift+double-click adds
it (#733).

Blender has the loop pick (``mesh.loop_select``: nearest edge decides the direction in every select mode) and
the linked pick (``mesh.select_linked_pick``) but no "between two picks on the loop" — ``mesh.shortest_path_select``
takes any shortest path — so the run is walked here in bmesh: an edge loop continues through a 4-valence vertex
on the edge that shares no face with the current one, an edge ring and a face loop cross a quad to its opposite
edge. On a closed loop or ring the shorter way round is taken.

Keymap: "Mesh" LEFTMOUSE DOUBLE_CLICK (Shift = between, Ctrl = deselect, Ctrl+Shift = add). A double-click is first offered to every keymap as
DOUBLE_CLICK and re-sent as PRESS only when nothing took it, so the select tool's own press items keep
working; the first click of the pair has already selected (Shift: toggled on) the component under the mouse,
which makes it the last one in the select history.
"""

import math

import bmesh
import bpy
from bpy.props import BoolProperty

from .. import undo_steps


def _continue_edge(edge, vert):
    """The edge after ``edge`` on its loop through ``vert`` (None at a pole / border)."""
    if len(vert.link_edges) != 4:
        return None
    faces = set(edge.link_faces)
    for other in vert.link_edges:
        if other is not edge and not (set(other.link_faces) & faces):
            return other
    return None


def _shortest(paths):
    paths = [p for p in paths if p]
    return min(paths, key=len) if paths else None


def edge_run(a, b):
    """Edges from ``a`` to ``b`` along their common edge loop (both included), or None."""
    if a is b:
        return [a]
    found = []
    for start in a.verts:
        path, cur, at = [a], a, start
        while True:
            nxt = _continue_edge(cur, at)
            if nxt is None or nxt is a:
                break
            path.append(nxt)
            if nxt is b:
                found.append(path)
                break
            at = nxt.other_vert(at)
            cur = nxt
    return _shortest(found)


def edge_loop(a):
    """Every edge of the edge loop through ``a`` (both ways, up to poles / borders, or round once when closed)."""
    loop = [a]
    for start in a.verts:
        cur, at = a, start
        while True:
            nxt = _continue_edge(cur, at)
            if nxt is None or nxt in loop:
                break
            loop.append(nxt)
            at = nxt.other_vert(at)
            cur = nxt
    return loop


def _opposite(face, edge):
    """The edge of the quad ``face`` across from ``edge`` (None when ``face`` is not a quad)."""
    if len(face.verts) != 4:
        return None
    ends = set(edge.verts)
    return next((e for e in face.edges if not (set(e.verts) & ends)), None)


def ring_run(a, b):
    """Edges from ``a`` to ``b`` along their common edge ring (both included), or None."""
    if a is b:
        return [a]
    found = []
    for first in a.link_faces:
        path, cur, face = [a], a, first
        while True:
            nxt = _opposite(face, cur)
            if nxt is None or nxt in path:
                break
            path.append(nxt)
            if nxt is b:
                found.append(path)
                break
            others = [f for f in nxt.link_faces if f is not face]
            if len(others) != 1:            # a border (or a non-manifold edge) ends the ring
                break
            cur, face = nxt, others[0]
    return _shortest(found)


def edge_ring(a):
    """Every edge of the edge ring through ``a`` (across quads both ways, up to borders / other faces, or round
    once when closed)."""
    ring = [a]
    for first in a.link_faces:
        cur, face = a, first
        while True:
            nxt = _opposite(face, cur)
            if nxt is None or nxt in ring:
                break
            ring.append(nxt)
            others = [f for f in nxt.link_faces if f is not face]
            if len(others) != 1:
                break
            cur, face = nxt, others[0]
    return ring


def _border_next(edge, vert):
    """The border edge after the border edge ``edge`` at ``vert`` (None where the border isn't a plain line)."""
    nxt = [e for e in vert.link_edges if e is not edge and e.is_boundary]
    return nxt[0] if len(nxt) == 1 else None


def border_run(a, b):
    """Border edges from ``a`` to ``b`` along their common border (both included, round corners; the shorter way
    on a closed border), or None."""
    if not (a.is_boundary and b.is_boundary):
        return None
    if a is b:
        return [a]
    found = []
    for start in a.verts:
        path, cur, at = [a], a, start
        while True:
            nxt = _border_next(cur, at)
            if nxt is None or nxt is a:
                break
            path.append(nxt)
            if nxt is b:
                found.append(path)
                break
            at, cur = nxt.other_vert(at), nxt
    return _shortest(found)


def border_loop(a):
    """Every edge of the border through the border edge ``a``."""
    loop = [a]
    for start in a.verts:
        cur, at = a, start
        while True:
            nxt = _border_next(cur, at)
            if nxt is None or nxt in loop:
                break
            loop.append(nxt)
            at, cur = nxt.other_vert(at), nxt
    return loop


def vert_run(a, b):
    """(vertices, edges) from ``a`` to ``b`` along an edge loop through both, or None."""
    if a is b:
        return [a], []
    found = []
    for first in a.link_edges:
        verts, edges, cur, at = [a], [first], first, a
        while True:
            nv = cur.other_vert(at)
            verts.append(nv)
            if nv is b:
                found.append((verts, edges))
                break
            nxt = _continue_edge(cur, nv)
            if nxt is None or nxt is first:
                break
            edges.append(nxt)
            at, cur = nv, nxt
    return min(found, key=lambda p: len(p[0])) if found else None


def face_run(a, b):
    """Faces from ``a`` to ``b`` along their common face loop (both included), or None."""
    if a is b:
        return [a]
    if len(a.verts) != 4:
        return None
    found = []
    for across in a.edges:
        path, cur = [a], a
        while True:
            others = [f for f in across.link_faces if f is not cur]
            if not others or others[0] is a:
                break
            nf = others[0]
            path.append(nf)
            if nf is b:
                found.append(path)
                break
            if len(nf.verts) != 4:
                break
            shared = set(across.verts)
            across = next((e for e in nf.edges if not (set(e.verts) & shared)), None)
            if across is None:
                break
            cur = nf
    return _shortest(found)


def face_loop(a, b):
    """The whole face loop through the neighbouring faces ``a`` and ``b`` (across their shared edge), or None."""
    shared = next((e for e in a.edges if b in e.link_faces), None)
    if shared is None:
        return None
    loop = [a]
    for start, across in ((a, shared), (b, None)):
        cur = start
        if across is None:          # walk on from b, away from a
            loop.append(b)
            if len(b.verts) != 4:
                continue
            gone = set(shared.verts)
            across = next((e for e in b.edges if not (set(e.verts) & gone)), None)
            cur = b
        else:                       # walk on from a, away from b
            if len(a.verts) != 4:
                continue
            gone = set(shared.verts)
            across = next((e for e in a.edges if not (set(e.verts) & gone)), None)
        while across is not None:
            others = [f for f in across.link_faces if f is not cur]
            if len(others) != 1 or others[0] in loop:
                break
            nf = others[0]
            loop.append(nf)
            if len(nf.verts) != 4:
                break
            gone = set(across.verts)
            across = next((e for e in nf.edges if not (set(e.verts) & gone)), None)
            cur = nf
    return loop


def select_run(bm):
    """Select the run between the last two components of the select history; count selected, or 0 when they
    are on no common loop (or the history has no such pair)."""
    hist = [h for h in bm.select_history]
    if len(hist) < 2:
        return 0
    a, b = hist[-2], hist[-1]
    if type(a) is not type(b) or not b.select:
        return 0
    if isinstance(a, bmesh.types.BMEdge):
        loop_a = edge_loop(a)
        if len(loop_a) > 1 and b not in loop_a and all(e.select for e in loop_a):
            return 0     # after a whole loop was picked, the next loop off it is added whole (like Maya)
        run = edge_run(a, b)
        if run is not None and len(run) == 2:     # neighbours on a loop: Maya takes the whole loop through both
            run = edge_loop(a)
        if not run:
            run = ring_run(a, b)                  # #628: a parallel edge on the ring = the ring between
            if run is not None and len(run) == 2:     # neighbours across one quad: the whole ring
                run = edge_ring(a)
        if not run:
            run = border_run(a, b)                # two border edges: the border between (round corners)
            if run is not None and len(run) == 2:     # neighbours on the border: the whole border
                run = border_loop(a)
        elems = run or []
    elif isinstance(a, bmesh.types.BMVert):
        run = vert_run(a, b)
        elems = (run[0] + run[1]) if run else []
    else:
        run = face_run(a, b)
        if run is not None and len(run) == 2:     # neighbours: Maya takes the whole face loop through both
            run = face_loop(a, b)
        elems = run or []
    if not run:
        return 0
    for el in elems:
        el.select_set(True)
    bm.select_history.add(b)     # the second pick stays the active component
    return len(elems)


def maya_loop(a):
    """Maya's edge loop of the edge ``a`` (#753): an open-border edge takes its whole border round the corners; any
    other edge goes on only through vertices with four edges (Blender's loop also runs round an n-gon's rim)."""
    return border_loop(a) if a.is_boundary else edge_loop(a)


CONTIGUOUS_MAX_2D = 30.0   # turn seen in the vertex's tangent plane, degrees (option box Maximum 2D angle)
CONTIGUOUS_MAX_3D = 90.0   # turn in space, degrees (option box Maximum 3D angle)


def _turns(edge, vert, max_3d=CONTIGUOUS_MAX_3D):
    """(turn in the tangent plane, side, edge, far vertex) for each other edge of ``vert`` that turns at most
    ``max_3d`` degrees from ``edge``, coming in along ``edge``; side > 0 = it turns left round the vertex normal."""
    din = vert.co - edge.other_vert(vert).co
    n = vert.normal
    pin = din - n * din.dot(n)
    out = []
    for f in vert.link_edges:
        if f is edge:
            continue
        w = f.other_vert(vert)
        dout = w.co - vert.co
        if din.length < 1e-12 or dout.length < 1e-12 or math.degrees(din.angle(dout)) > max_3d + 1e-3:
            continue
        pout = dout - n * dout.dot(n)
        t = 0.0 if pin.length < 1e-12 or pout.length < 1e-12 else math.degrees(pin.angle(pout))
        out.append((t, din.cross(dout).dot(n), f, w))
    return out


def contiguous_edges(edges, max_2d=CONTIGUOUS_MAX_2D, max_3d=CONTIGUOUS_MAX_3D, either_side=0):
    """Maya's Select > Contiguous Edges from ``edges``: from each end of each edge the selection goes on, one edge
    at a time, along the straightest other edge of the vertex it reaches, as long as that edge turns at most
    ``max_2d`` degrees seen in the vertex's tangent plane and at most ``max_3d`` degrees in space; it never forks
    (of two equally straight edges it takes the one turning left) and stops at an edge already selected, or after
    ``either_side`` edges when that is set. With the defaults it goes over a pole with an even number of edges and
    round a cube's bent rows, and stops at a cube corner, a mesh corner and a ring tilted toward a pole."""
    res = set(edges)
    for start in edges:
        for vert in start.verts:
            edge, count = start, 0
            while not either_side or count < either_side:
                turns = _turns(edge, vert, max_3d)
                if not turns:
                    break
                best = min(t[0] for t in turns)
                if best > max_2d + 1e-3:
                    break
                _t, _side, edge, vert = max((t for t in turns if t[0] <= best + 1e-3), key=lambda t: t[1])
                if edge in res:
                    break
                res.add(edge)
                count += 1
    return res


def edge_selection(context):
    """{object name: indices of the selected edges} of the meshes in Edit Mode."""
    return {ob.name: {e.index for e in bmesh.from_edit_mesh(ob.data).edges if e.select}
            for ob in context.objects_in_mode_unique_data if ob.type == 'MESH'}


def set_edge_selection(bm, indices):
    for f in bm.faces:
        f.select_set(False)
    for e in bm.edges:
        e.select_set(False)
    for v in bm.verts:
        v.select_set(False)
    bm.edges.ensure_lookup_table()
    for i in indices:
        bm.edges[i].select_set(True)
    bm.select_flush_mode()


def loops_like_maya(context, before, add):
    """After Blender's loop pick: the picked edge's loop (the active edge of the mesh whose selection changed) becomes
    Maya's loop, added to ``before`` when ``add``."""
    for ob in context.objects_in_mode_unique_data:
        if ob.type != 'MESH' or ob.name not in before:
            continue
        bm = bmesh.from_edit_mesh(ob.data)
        now = {e.index for e in bm.edges if e.select}
        act = bm.select_history.active
        if now == before[ob.name] or not isinstance(act, bmesh.types.BMEdge) or not act.select:
            continue
        loop = {e.index for e in maya_loop(act)}
        final = (before[ob.name] | loop) if add else loop
        if final != now:
            set_edge_selection(bm, final)
            bm.select_history.add(act)
            bmesh.update_edit_mesh(ob.data, loop_triangles=False, destructive=False)


def loops_off_like_maya(context, before):
    """After Blender's loop pick (added to the selection): Maya's loop of the picked edge (the active edge of the
    mesh whose selection changed) comes off ``before``."""
    for ob in context.objects_in_mode_unique_data:
        if ob.type != 'MESH' or ob.name not in before:
            continue
        bm = bmesh.from_edit_mesh(ob.data)
        now = {e.index for e in bm.edges if e.select}
        act = bm.select_history.active
        if now == before[ob.name] or not isinstance(act, bmesh.types.BMEdge):
            continue
        set_edge_selection(bm, before[ob.name] - {e.index for e in maya_loop(act)})
        bmesh.update_edit_mesh(ob.data, loop_triangles=False, destructive=False)


def shell_mode(select_mode):
    """True when a plain double-click picks the shell: vertex or face select mode without edges."""
    vert, edge, face = select_mode
    return (vert or face) and not edge


def loop_select_args(extend):
    """Keywords for ``mesh.loop_select``: only ones every supported Blender has. 5.1+ dropped ``ring`` (ring pick is
    ``mesh.edgering_select`` there; issue #84: "keyword "ring" unrecognized" on 5.2), and 4.5's default is False."""
    return {"extend": extend, "deselect": False, "toggle": False}


@undo_steps.no_redo_panel      # no Adjust Last Operation (Maya has none)
class ALLSET_OT_loop_pick(bpy.types.Operator):
    """Maya double-click: an edge selects its loop, a vertex or face its shell; Shift: the components between the
    last pick and this one along their loop; Ctrl: deselect the loop or shell; Ctrl+Shift: add it"""
    bl_idname = "allset.loop_pick"
    bl_label = "Select Loop (Maya Double-Click)"
    bl_options = {'REGISTER', 'UNDO'}

    between: BoolProperty(name="Between", options={'SKIP_SAVE'},
                          description="Select the components between the last two picks along their loop")
    deselect: BoolProperty(name="Deselect", options={'SKIP_SAVE'},
                           description="Remove the loop or shell under the mouse from the selection")
    extend: BoolProperty(name="Extend", options={'SKIP_SAVE'},
                         description="Add the loop or shell under the mouse to the selection")

    @classmethod
    def poll(cls, context):
        return context.mode == 'EDIT_MESH'

    def _between(self, context):
        n = 0
        for ob in context.objects_in_mode_unique_data:
            if ob.type != 'MESH':
                continue
            bm = bmesh.from_edit_mesh(ob.data)
            got = select_run(bm)
            if got:
                bm.select_flush_mode()
                bmesh.update_edit_mesh(ob.data, loop_triangles=False, destructive=False)
                n += got
        return n

    def execute(self, context):
        return {'FINISHED'} if self.between and self._between(context) else {'CANCELLED'}

    def invoke(self, context, event):
        from . import symmetry_select     # #445: with Symmetry on the mirrored loop / shell too
        if not symmetry_select.applies(context):
            return self._pick(context, event)
        dom = symmetry_select.domain(context.tool_settings.mesh_select_mode)
        before = symmetry_select.snapshot(context, dom)
        res = self._pick(context, event)
        if 'FINISHED' in res:
            if self.deselect:
                mode = 'SUB'
            elif self.between or self.extend or shell_mode(context.tool_settings.mesh_select_mode):
                mode = 'ADD'
            else:
                mode = 'SET'
            symmetry_select.after_pick(context, before, dom, mode)
        return res

    def _pick(self, context, event):
        if self.between and not self.deselect and self._between(context):
            return {'FINISHED'}
        # double-click on a vertex / face: its shell (Maya 2026); Shift with no common loop (e.g. another piece)
        # adds that shell. On an edge: Blender's loop pick at the mouse (Shift adds the loop to the selection).
        # Ctrl removes the shell / loop, Ctrl+Shift adds it (#733)
        try:
            if shell_mode(context.tool_settings.mesh_select_mode):
                return bpy.ops.mesh.select_linked_pick('INVOKE_DEFAULT', deselect=self.deselect, delimit=set())
            if self.deselect:
                # Blender's pick (added, so the edge under the mouse becomes the active one), then Maya's loop of
                # that edge comes off the selection there was before
                before = edge_selection(context)
                res = bpy.ops.mesh.loop_select('INVOKE_DEFAULT', **loop_select_args(True))
                if 'FINISHED' in res:
                    loops_off_like_maya(context, before)
                return res
            add = self.between or self.extend
            before = edge_selection(context)
            res = bpy.ops.mesh.loop_select('INVOKE_DEFAULT', **loop_select_args(add))
            if 'FINISHED' in res and context.tool_settings.mesh_select_mode[1]:
                loops_like_maya(context, before, add)
            return res
        except RuntimeError:
            return {'PASS_THROUGH'}


classes = (ALLSET_OT_loop_pick,)
