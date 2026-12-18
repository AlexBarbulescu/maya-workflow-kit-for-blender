# SPDX-License-Identifier: GPL-3.0-or-later
"""Maya Mesh > Smooth as real Catmull-Clark geometry on the selected faces or meshes (``smooth``, ``smooth_targets``),
or with Method Linear (poly_smooth_linear.py), kept as an editable ``polySmoothFace`` history node: ``SMOOTH`` is its
extrude_spec.Spec (made once, at import), ``allset.smooth`` records it, ``allset.smooth_edit`` changes its values
from Channel Box INPUTS. The Smooth option
window runs ``allset.smooth`` (option_windows_basic.py). Imported through poly_maya.py.
"""

import bmesh
import bpy

from .. import i18n, undo_steps


# --- Smooth ------------------------------------------------------------------------------------
# Smooth with the menu's default options (divisions 1, continuity 1, keep border / selection border,
# OpenSubdiv "sharp edges and corners"): Catmull-Clark on the chosen faces. A vertex moves
# only when all its faces are smoothed (mesh-border vertices stay with Keep Border on; off: they move along the border
# curve, and the mesh's corners stay unless only some faces are smoothed); edges between two smoothed faces get the
# Catmull-Clark edge point, other edges their midpoint. Unsmoothed neighbours keep the new
# midpoints as extra vertices (Maya's n-gons).

def _same(a, b):
    return abs(a.x - b.x) < 1e-6 and abs(a.y - b.y) < 1e-6


def _smooth_uvs(S, edges, layer, keep_map_borders, keep_border, continuity):
    """Maya's Smooth UVs on: ({(vertex, face): uv}, {(edge, face): uv}) of the UV ``layer`` for one level on the faces
    ``S``. A UV point is a vertex with one UV value (the faces around it that use that value): inside a UV shell it
    moves like the points of the mesh (Catmull-Clark in UV space), and edge points between two smoothed faces with
    the same UVs on both sides take the Catmull-Clark place; edge points on map, mesh and selection borders stay at the
    middle. Map border points stay (Keep Map Borders Internal / All) or slide along the border (None); mesh border
    corners stay with Keep Border on, the other mesh border points slide along it. A point on the border of the
    smoothed faces keeps its place in the mesh, but its UV moves (in the faces around it that aren't smoothed too).
    ``continuity`` blends each moved UV from its place on the plain split, like the points."""
    from mathutils import Vector

    def uv(f, v):
        for lp in v.link_loops:
            if lp.face is f:
                return lp[layer].uv
        return Vector((0.0, 0.0))

    def mean(vs):
        vs = list(vs)
        return sum(vs, Vector((0.0, 0.0))) / len(vs)

    fpuv = {}

    def face_uv(f):
        if f not in fpuv:
            fpuv[f] = mean(lp[layer].uv for lp in f.loops)
        return fpuv[f]

    edge_out = {}
    for e in edges:
        lf = e.link_faces
        for f in lf:
            if f not in S:
                continue
            a, b = uv(f, e.verts[0]), uv(f, e.verts[1])
            mid = (a + b) / 2.0
            out = mid
            if len(lf) == 2 and lf[0] in S and lf[1] in S:
                o = lf[1] if lf[0] is f else lf[0]
                if _same(a, uv(o, e.verts[0])) and _same(b, uv(o, e.verts[1])):
                    out = mid.lerp((a + b + face_uv(lf[0]) + face_uv(lf[1])) / 4.0, continuity)
            edge_out[(e, f)] = out

    def far(e, v, grp):
        """The UV of ``e``'s other end in the face whose winding leaves ``v`` along ``e``."""
        other = e.other_vert(v)
        cands = [f for f in e.link_faces if f in grp] or list(e.link_faces)
        for lp in e.link_loops:
            if lp.face in cands and lp.vert is v:
                return uv(lp.face, other)
        return uv(cands[0], other)

    def slide(u0, o):
        return u0 * 0.75 + (o[0] + o[1]) * 0.125

    def inner(v, lf, grp, u0):
        uedges = []
        for e in v.link_edges:
            sides = [f for f in e.link_faces if f in grp]
            if not sides:
                continue
            ouvs = [uv(f, e.other_vert(v)) for f in sides]
            uedges.append((ouvs, len(sides) == 2 and _same(ouvs[0], ouvs[1])))
        bord = [x for x in uedges if not x[1]]
        if not bord:
            n = len(uedges)
            q = mean(face_uv(f) for f in grp)
            r = mean((u0 + x[0][0]) / 2.0 for x in uedges)
            return (q + 2.0 * r + (n - 3) * u0) / n
        if any(e.is_boundary for e in v.link_edges):
            if len(lf) == 1 and keep_border:
                return u0
        elif keep_map_borders != 0:
            return u0
        o = [u for x in bord for u in x[0]]
        return slide(u0, o) if len(o) == 2 else u0

    def rim(v, lf, grp, u0):
        nb = []
        for e in v.link_edges:
            fl = list(e.link_faces)
            if not any(f in S for f in fl):
                continue
            ing = [f for f in fl if f in grp]
            if not ing:
                continue
            ous = [uv(f, e.other_vert(v)) for f in ing]
            if not (len(fl) == 2 and len(ing) == 2 and _same(ous[0], ous[1])):
                nb.extend(ous)
        if nb:
            return u0 if keep_map_borders != 0 else u0 * 0.75 + mean(nb) * 0.25
        sel = [f for f in grp if f in S]
        if not sel:
            return u0
        ns, n = len(sel), len(v.link_edges)
        qs = mean(face_uv(f) for f in sel)
        nn = mean(far(e, v, grp) for e in v.link_edges)
        return qs / ns + nn / n + u0 * (1.0 - 1.0 / ns - 1.0 / n)

    vert_out = {}
    for v in {v for f in S for v in f.verts}:
        lf = list(v.link_faces)
        done = []
        for f in lf:
            u0 = uv(f, v).copy()
            hit = next((w for k, w in done if _same(k, u0)), None)
            if hit is None:
                grp = [g for g in lf if _same(uv(g, v), u0)]
                hit = u0.lerp((inner if all(g in S for g in lf) else rim)(v, lf, grp, u0), continuity)
                done.append((u0, hit))
            vert_out[(v, f)] = hit
    return vert_out, edge_out


def _smooth_once(bm, faces, continuity=1.0, keep_hard_edge=False, keep_selection_border=True, centre=None,
                 uvs=None, keep_border=True):
    """One level on ``faces``. ``continuity`` (Continuity, 0..1) blends each moved point between its place
    on the plain split (corners stay, edge points at the middle) and its Catmull-Clark place; 1 = Catmull-Clark.
    Like Maya's: ``keep_hard_edge`` keeps hard edges where they are (their points at the middle, their vertices in
    place); ``keep_selection_border`` off lets a vertex on the border of the smoothed faces slide along it (the
    border edges act as creases) instead of staying in place; ``keep_border`` (Keep Border) keeps the mesh-border
    vertices in place, off they move along the mesh border (and, with only some faces smoothed, along the border of
    the smoothed faces too, corners included). ``centre`` (face -> point) places each face's new
    middle vertex (default: the mean of its corners). ``uvs`` = (Keep Map Borders, Keep Border) smooths the UVs
    too (Maya's Smooth UVs, ``_smooth_uvs``); None splits them evenly."""
    from mathutils import Vector
    S = set(faces)
    partial = len(S) < len(bm.faces)
    fp = {f: (centre(f) if centre is not None else f.calc_center_median()) for f in S}
    edges = {e for f in S for e in f.edges}
    hard = {e for e in edges if not e.smooth} if keep_hard_edge else set()
    ep = {}
    for e in edges:
        a, b = e.verts[0].co, e.verts[1].co
        lf = e.link_faces
        if len(lf) == 2 and lf[0] in S and lf[1] in S and e not in hard:
            ep[e] = (a + b) / 2.0 * (1.0 - continuity) + (a + b + fp[lf[0]] + fp[lf[1]]) / 4.0 * continuity
        else:
            ep[e] = (a + b) / 2.0
    vp = {}
    for v in {v for f in S for v in f.verts}:
        lf = v.link_faces
        if hard and any(e in hard for e in v.link_edges):
            continue
        if not all(f in S for f in lf):
            if not keep_selection_border:
                rim = [e for e in v.link_edges if e in edges and sum(1 for f in e.link_faces if f in S) == 1]
                if len(rim) == 2 and (not keep_border or not v.is_boundary):
                    o = [e.other_vert(v).co for e in rim]
                    vp[v] = v.co.lerp(v.co * 0.75 + (o[0] + o[1]) * 0.125, continuity)
            continue
        if v.is_boundary:
            border = [e for e in v.link_edges if e.is_boundary]
            if len(border) == 2 and (len(lf) > 1 or partial) and not keep_border:
                o = [e.other_vert(v).co for e in border]
                vp[v] = v.co.lerp(v.co * 0.75 + (o[0] + o[1]) * 0.125, continuity)
            continue
        n = len(v.link_edges)
        q = sum((fp[f] for f in lf), Vector()) / len(lf)
        r = sum(((e.verts[0].co + e.verts[1].co) / 2.0 for e in v.link_edges), Vector()) / n
        vp[v] = v.co.lerp((q + 2.0 * r + (n - 3) * v.co) / n, continuity)
    uv_layers = list(bm.loops.layers.uv)
    smoothed = [_smooth_uvs(S, edges, layer, uvs[0], uvs[1], continuity) for layer in uv_layers] if uvs else None
    rim_loops = []
    if smoothed:          # the unsmoothed faces' corners at a moved UV point
        for v in {v for f in S for v in f.verts}:
            for lp in v.link_loops:
                if lp.face not in S:
                    rim_loops.append((lp, [m[0][(v, lp.face)] for m in smoothed]))
    plan = []
    for f in S:
        loops = list(f.loops)
        f_uvs = [[lp[layer].uv.copy() for layer in uv_layers] for lp in loops]
        if smoothed:
            f_uvs = [[(m[0][(lp.vert, f)], m[1][(lp.edge, f)]) for m in smoothed] for lp in loops]
        fmean = [sum((lp[layer].uv for lp in loops), loops[0][layer].uv * 0) / len(loops) for layer in uv_layers]
        plan.append((f, [lp.vert for lp in loops], [lp.edge for lp in loops], f_uvs, fmean))
    mid = {}
    for e in sorted(edges, key=lambda e: e.index):
        _ne, nv = bmesh.utils.edge_split(e, e.verts[0], 0.5)
        mid[e] = nv
    new_faces = []
    for f, corners, f_edges, f_uvs, cuv in plan:
        n = len(corners)
        c = bm.verts.new(fp[f])
        for i in range(n):
            prev = (i - 1) % n
            quad = (corners[i], mid[f_edges[i]], c, mid[f_edges[prev]])
            nf = bm.faces.new(quad, f)
            nf.select = True
            new_faces.append(nf)
            ls = list(nf.loops)
            for k, layer in enumerate(uv_layers):
                if smoothed:
                    ls[0][layer].uv = f_uvs[i][k][0]
                    ls[1][layer].uv = f_uvs[i][k][1]
                    ls[2][layer].uv = cuv[k]
                    ls[3][layer].uv = f_uvs[prev][k][1]
                    continue
                ls[0][layer].uv = f_uvs[i][k]
                ls[1][layer].uv = (f_uvs[i][k] + f_uvs[(i + 1) % n][k]) / 2.0
                ls[2][layer].uv = cuv[k]
                ls[3][layer].uv = (f_uvs[i][k] + f_uvs[prev][k]) / 2.0
    bmesh.ops.delete(bm, geom=[p[0] for p in plan], context='FACES_ONLY')
    for lp, values in rim_loops:
        for layer, value in zip(uv_layers, values):
            lp[layer].uv = value
    for v, co in vp.items():
        v.co = co
    for e, v in mid.items():
        v.co = ep[e]
    return new_faces


def smooth(bm, faces, divisions=1, continuity=1.0, keep_hard_edge=False, keep_selection_border=True, uvs=None,
           keep_border=True):
    """Maya Smooth on ``faces`` (``divisions`` levels, Maya's Continuity, Keep Hard Edge, Keep Selection Border,
    Keep Border; ``uvs`` = (Keep Map Borders, Keep Border) with Smooth UVs on). Returns the new faces (selected)."""
    faces = list(faces)
    continuity = max(0.0, min(1.0, float(continuity)))
    for _ in range(max(0, divisions)):
        if not faces:
            break
        faces = _smooth_once(bm, faces, continuity, keep_hard_edge, keep_selection_border, uvs=uvs,
                             keep_border=keep_border)
    bm.normal_update()
    return faces


def smooth_targets(bm):
    """The faces Maya smooths for the component selection: selected faces, else the faces of the selected edges,
    else of the selected vertices, else the whole mesh."""
    faces = [f for f in bm.faces if f.select]
    if faces:
        return faces
    edges = [e for e in bm.edges if e.select]
    if edges:
        return list({f for e in edges for f in e.link_faces})
    verts = [v for v in bm.verts if v.select]
    if verts:
        return list({f for v in verts for f in v.link_faces})
    return list(bm.faces)


# polySmoothFace history node (#204): Maya's Mesh > Smooth leaves polySmoothFace1 in Channel Box INPUTS with its
# Divisions editable. Like the kit's extrude / bevel nodes it is the last kit operation on the mesh (operators/extrude_record.py
# records), editable while the mesh is still its result, in component and object mode: Method, the Exponential
# values (Continuity, Divisions) and the Linear ones (Subdivision Levels, Divisions Per Edge, Push Strength,
# Roundness); like Maya's, the In-View Editor shows Divisions after the command.

def _build_smooth(bm, params, unit):
    targets = smooth_targets(bm)
    for el in (*bm.verts, *bm.edges, *bm.faces):
        el.select = False
    if int(params.get("method", 0)) == LINEAR:
        from .poly_smooth_linear import smooth_linear
        faces = smooth_linear(bm, targets, int(params.get("subdivision_levels", 1)),
                              int(params.get("divisions_per_edge", 1)), float(params.get("push_strength", 0.1)),
                              float(params.get("roundness", 1.0)))
    else:
        uvs = None
        if params.get("smooth_uvs", False):
            uvs = (int(params.get("keep_map_borders", 1)), bool(params.get("keep_border", True)))
        faces = smooth(bm, targets, int(params["divisions"]), params.get("continuity", 1.0),
                       bool(params.get("keep_hard_edge", False)), bool(params.get("keep_selection_border", True)),
                       uvs, bool(params.get("keep_border", True)))
    bm.select_flush_mode()
    return list({v for f in faces if f.is_valid for v in f.verts})


# polySmoothFace values, in Maya's attribute order. Method picks the Exponential values (Continuity, Divisions, Keep
# Selection Border, Keep Hard Edge) or the Linear ones (Subdivision Levels, Divisions Per Edge, Push Strength,
# Roundness); the other method's rows show greyed out, like Maya's.
EXPONENTIAL, LINEAR = 0, 1
METHODS = (i18n.mark("Exponential"), "Linear")
FIELDS = ("method", "continuity", "divisions", "smooth_uvs", "keep_border", "keep_selection_border", "keep_hard_edge",
          "keep_map_borders", "subdivision_levels", "divisions_per_edge", "push_strength", "roundness")
MAP_BORDERS = ("None", i18n.mark("Internal"), "All")
LABELS = {"method": "Method", "continuity": "Continuity", "divisions": "Divisions",
          "smooth_uvs": i18n.mark("Smooth UVs"), "keep_border": i18n.mark("Keep Border"),
          "keep_map_borders": i18n.mark("Keep Map Borders"),
          "keep_selection_border": "Keep Selection Border", "keep_hard_edge": "Keep Hard Edge",
          "subdivision_levels": "Subdivision Levels", "divisions_per_edge": i18n.mark("Divisions Per Edge"),
          "push_strength": i18n.mark("Push Strength"), "roundness": "Roundness"}
DEFAULTS = {"method": EXPONENTIAL, "continuity": 1.0, "divisions": 1, "smooth_uvs": False, "keep_border": True,
            "keep_map_borders": 1, "keep_selection_border": True,
            "keep_hard_edge": False, "subdivision_levels": 1, "divisions_per_edge": 1, "push_strength": 0.1,
            "roundness": 1.0}
KINDS = {"method": "ENUM", "continuity": "NONE", "divisions": "INT", "smooth_uvs": "BOOL", "keep_border": "BOOL",
         "keep_map_borders": "ENUM", "keep_selection_border": "BOOL",
         "keep_hard_edge": "BOOL", "subdivision_levels": "INT", "divisions_per_edge": "INT", "push_strength": "NONE",
         "roundness": "NONE"}
EXPONENTIAL_FIELDS = ("continuity", "divisions", "smooth_uvs", "keep_border", "keep_selection_border", "keep_hard_edge",
                      "keep_map_borders")
LINEAR_FIELDS = ("subdivision_levels", "divisions_per_edge", "push_strength", "roundness")


def _other_method(params, field):
    """``field`` belongs to the method the node doesn't use (its row shows greyed out)."""
    linear = int(params.get("method", EXPONENTIAL)) == LINEAR
    return field in (EXPONENTIAL_FIELDS if linear else LINEAR_FIELDS)


def _smooth_spec():
    from . import extrude
    return extrude.add_spec(extrude.Spec(
        'SMOOTH', "polySmoothFace", FIELDS, LABELS, DEFAULTS, KINDS, None, "smooth_edit",
        _build_smooth, view_fields=("divisions",),
        choices={"method": (METHODS, (EXPONENTIAL, LINEAR)), "keep_map_borders": (MAP_BORDERS, (0, 1, 2))},
        grey=_other_method, enabled=lambda params, field: not _other_method(params, field)))


SMOOTH = _smooth_spec()


class ALLSET_OT_smooth(bpy.types.Operator):
    """Smooth the selected faces (component mode) or the selected meshes with real Catmull-Clark geometry
    (Maya Mesh > Smooth): change its Divisions in Channel Box INPUTS (polySmoothFace)"""
    bl_idname = "allset.smooth"
    bl_label = "Smooth"
    bl_options = {'REGISTER', 'UNDO'}

    divisions: bpy.props.IntProperty(name="Division levels", default=1, min=0, soft_max=4, max=6)
    method: bpy.props.IntProperty(name="Method", default=EXPONENTIAL, min=0, max=1,
                                  description="Exponential: Catmull-Clark levels (Divisions, Continuity). Linear: "
                                              "every edge split into Divisions Per Edge + 1 pieces per level")
    subdivision_levels: bpy.props.IntProperty(name="Subdivision levels", default=1, min=0, soft_max=4, max=10)
    divisions_per_edge: bpy.props.IntProperty(name="Divisions per face", default=1, min=0, soft_max=4, max=10)
    push_strength: bpy.props.FloatProperty(name="Push strength", default=0.1, min=-1.0, max=2.0, soft_min=0.0,
                                           soft_max=1.0)
    roundness: bpy.props.FloatProperty(name="Roundness", default=1.0, min=-10.0, max=10.0, soft_min=-2.0,
                                       soft_max=2.0)

    @classmethod
    def poll(cls, context):
        if context.mode == 'EDIT_MESH':
            return True
        return context.mode == 'OBJECT' and any(o.type == 'MESH' for o in context.selected_objects)

    def execute(self, context):
        from . import extrude, units
        unit = units.maya_unit(context.scene)
        params = dict(DEFAULTS, divisions=self.divisions, method=self.method,
                      subdivision_levels=self.subdivision_levels, divisions_per_edge=self.divisions_per_edge,
                      push_strength=self.push_strength, roundness=self.roundness)
        if context.mode == 'EDIT_MESH':
            for ob in context.objects_in_mode_unique_data:
                if ob.type != 'MESH':
                    continue
                bm = bmesh.from_edit_mesh(ob.data)
                if extrude.record_new(context, ob, bm, SMOOTH, params, unit) is None:
                    bmesh.update_edit_mesh(ob.data)
            return {'FINISHED'}
        done, made = set(), []
        for ob in context.selected_objects:
            if ob.type != 'MESH' or ob.data in done:
                continue
            done.add(ob.data)
            if extrude.record_object(context, ob, SMOOTH, params, unit) is not None:
                made.append(ob)
        if made:      # like Maya: the new node's In-View Editor shows at once, still in object mode
            view_layer = context.view_layer
            if view_layer.objects.active not in made:
                view_layer.objects.active = made[-1]
            extrude.SHOWN.clear()
            extrude.SHOWN["ob"] = view_layer.objects.active.name
        return {'FINISHED'}


@undo_steps.no_redo_panel      # no Adjust Last Operation (Maya has none)
class ALLSET_OT_smooth_edit(bpy.types.Operator):
    """Change the last Smooth (Maya: edit the polySmoothFace node). Blender keeps no history, so only the last one
    can be changed"""
    bl_idname = "allset.smooth_edit"
    bl_label = "polySmoothFace"
    bl_options = {'REGISTER', 'UNDO'}

    method: bpy.props.IntProperty(name="Method", default=EXPONENTIAL, min=0, max=1, options={'SKIP_SAVE'},
                                  description="Exponential: Catmull-Clark levels (Divisions, Continuity). Linear: "
                                              "every edge split into Divisions Per Edge + 1 pieces per level")
    continuity: bpy.props.FloatProperty(name="Continuity", default=1.0, min=0.0, max=1.0, options={'SKIP_SAVE'},
                                        description="How smooth the result is: 0 only splits the faces, 1 smooths "
                                                    "them fully")
    divisions: bpy.props.IntProperty(name="Divisions", default=1, min=0, max=6, options={'SKIP_SAVE'})
    smooth_uvs: bpy.props.BoolProperty(
        name="Smooth UVs", default=False, options={'SKIP_SAVE'},
        description="The UVs are smoothed like the points (off: they are split evenly)")
    keep_border: bpy.props.BoolProperty(
        name="Keep Border", default=True, options={'SKIP_SAVE'},
        description="Vertices on the mesh border stay where they are (off: they slide along it); with Smooth UVs "
                    "the UV corners of the mesh border stay too")
    keep_map_borders: bpy.props.IntProperty(
        name="Keep Map Borders", default=1, min=0, max=2, options={'SKIP_SAVE'},
        description="With Smooth UVs: None lets the UV points on map borders slide along them, Internal and All "
                    "keep them where they are")
    keep_selection_border: bpy.props.BoolProperty(
        name="Keep Selection Border", default=True, options={'SKIP_SAVE'},
        description="Vertices on the border of the smoothed faces stay where they are (off: they slide along it)")
    keep_hard_edge: bpy.props.BoolProperty(
        name="Keep Hard Edge", default=False, options={'SKIP_SAVE'},
        description="Hard edges stay where they are (their vertices too)")
    subdivision_levels: bpy.props.IntProperty(
        name="Subdivision Levels", default=1, min=0, soft_max=4, max=10, options={'SKIP_SAVE'},
        description="How many times the Linear smoothing runs")
    divisions_per_edge: bpy.props.IntProperty(
        name="Divisions Per Edge", default=1, min=0, soft_max=4, max=10, options={'SKIP_SAVE'},
        description="New points on every edge per level (Linear)")
    push_strength: bpy.props.FloatProperty(
        name="Push Strength", default=0.1, min=-1.0, max=2.0, soft_min=0.0, soft_max=1.0, options={'SKIP_SAVE'},
        description="Pushes the smoothed points back out toward the original shape (Linear; negative pulls in)")
    roundness: bpy.props.FloatProperty(
        name="Roundness", default=1.0, min=-10.0, max=10.0, soft_min=-2.0, soft_max=2.0, options={'SKIP_SAVE'},
        description="How evenly the push rounds the surface (Linear)")

    @classmethod
    def poll(cls, context):
        return context.mode in {'EDIT_MESH', 'OBJECT'}

    def execute(self, context):
        from . import extrude, units
        params = {f: getattr(self, f) for f in FIELDS}
        if context.mode == 'OBJECT':
            ok = extrude.edit_from_object_mode(context, "smooth_edit", lambda _spec: params)
            return {'FINISHED'} if ok else {'CANCELLED'}
        unit = units.maya_unit(context.scene)
        done = 0
        for ob in context.objects_in_mode_unique_data:
            rec = extrude.RECORDS.get(ob.name)
            if rec is not None and rec.spec is SMOOTH and rec.pre is not None and (
                    rec.live or extrude.current(ob) is not None):
                done += bool(extrude.run(ob, rec, params, unit))
        return {'FINISHED'} if done else {'CANCELLED'}
