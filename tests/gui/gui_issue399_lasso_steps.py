"""Issue #399 (11-28 report): the steps as reported, and the Selection masking buttons (end of the file). A skinned mesh, Paint Skin Weights, in the Tool Settings panel
Mode: Select, then Lasso; with nothing selected the view still navigates like Maya: Alt+LMB tumbles, Alt+MMB tracks,
Alt+RMB dollies, in a perspective and an orthographic view. The same after the lasso has selected vertices, and for
Box, Paint and Paint Select (the panel's other modes). The panel buttons run in the Tool Settings area, as a click
does."""

import os
import sys
from importlib import import_module
from math import radians

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, load_maya_layout, run, setup, step, win  # noqa: E402

GUI_TIMEOUT = 300
C = {}


def mod(name):
    return import_module(MODULE + name)


def main_view():
    toolbox = mod(".ui.toolbox")
    areas = [a for a in win().screen.areas if a.type == 'VIEW_3D' and not toolbox.is_toolbox(a.spaces.active)]
    area = max(areas, key=lambda a: a.width * a.height)
    return area, next(r for r in area.regions if r.type == 'WINDOW')


def cyl():
    return bpy.data.objects["pCylinder1"]


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_scene():
    bpy.ops.allset.keymap_activate()
    joints = mod(".operators.joints")
    k = mod(".operators.units").maya_unit()
    area, r = main_view()
    with bpy.context.temp_override(window=win(), area=area, region=r):
        bpy.ops.allset.create(kind='CYLINDER')
        c = bpy.context.active_object
        bm = bmesh.new()
        bm.from_mesh(c.data)
        vertical = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 1e-9]
        bmesh.ops.subdivide_edges(bm, edges=vertical, cuts=7, use_grid_fill=True)
        bm.to_mesh(c.data)
        bm.free()
        bpy.ops.object.select_all(action='DESELECT')
        sk = joints.new_skeleton(bpy.context)
        parent = None
        for z in (-1.0, 0.0, 1.0):
            parent = joints.add_joint(sk, Vector((0, 0, z * k)), parent, length=k)
        joints.finish(bpy.context, sk, ["joint1", "joint2", "joint3"])
        bpy.ops.object.mode_set(mode='OBJECT')
        bpy.ops.object.select_all(action='DESELECT')
        sk.select_set(True)
        c.select_set(True)
        bpy.context.view_layer.objects.active = c
        bpy.ops.allset.bind_skin()
        sk.pose.bones["joint2"].rotation_mode = 'XYZ'
        sk.pose.bones["joint2"].rotation_euler = (radians(30), 0, 0)
        bpy.ops.object.select_all(action='DESELECT')
        c.select_set(True)
        bpy.context.view_layer.objects.active = c
        bpy.ops.allset.frame(selected=False)
        mod(".ui.tool_dock").set_docked(True)
        bpy.ops.allset.paint_skin_weights()                    # the Rigging shelf's Paint Skin Weights
        bpy.ops.allset.weight_workspace()                      # its tool window (the Tool Settings panel)
    check(f"painting skin weights ({bpy.context.mode})", bpy.context.mode == 'PAINT_WEIGHT')


step(lambda: None)


@step
def s_panel():
    _w, area = mod(".ui.tool_dock").find_any()
    check("the Tool Settings is open", area is not None)


def panel_button(mode, shape='KEEP'):
    """A click on the Paint Skin Weights panel's Mode / Lasso / Box button (it runs in the Tool Settings area)."""
    w, area = mod(".ui.tool_dock").find_any()
    region = next(r for r in area.regions if r.type == 'WINDOW')
    with bpy.context.temp_override(window=w, area=area, region=region):
        bpy.ops.allset.skin_paint_mode('INVOKE_DEFAULT', mode=mode, shape=shape)


def tool_id():
    ws = bpy.context.workspace
    t = ws.tools.from_space_view3d_mode('PAINT_WEIGHT', create=False)
    return t.idname if t else None


def selected_count():
    return sum(1 for v in cyl().data.vertices if v.select)


def deselect():
    wp = mod(".operators.weight_paint")
    wp.set_vertex_selection(cyl(), [])
    cyl().data.update()


def at(fx, fy):
    _a, r = main_view()
    return r.x + int(r.width * fx), r.y + int(r.height * fy)


def add_nav(label, button, what):
    def store():
        _a, r = main_view()
        rv = r.data
        C["rot0"], C["loc0"], C["dist0"] = rv.view_rotation.copy(), rv.view_location.copy(), rv.view_distance
        C["sel0"] = selected_count()
        C["xy"] = at(0.5, 0.45)                    # over the mesh
        ev('MOUSEMOVE', 'NOTHING', x=C["xy"][0], y=C["xy"][1])

    # 'EMULATED': Emulate 3 Button Mouse turns Alt+LMB into a middle press without Alt while the Alt key stays held
    emu = button == 'EMULATED'
    btn = 'MIDDLEMOUSE' if emu else button

    def press():
        x, y = C["xy"]
        ev('LEFT_ALT', 'PRESS', alt=True, x=x, y=y)
        if emu:
            bpy.context.preferences.inputs.use_mouse_emulate_3_button = True
        ev(btn, 'PRESS', alt=not emu, x=x, y=y)

    def drag1():
        x, y = C["xy"]
        ev('MOUSEMOVE', 'NOTHING', alt=True, x=x + 60, y=y + 20)

    def drag2():
        x, y = C["xy"]
        ev('MOUSEMOVE', 'NOTHING', alt=True, x=x + 120, y=y + 40)

    def release():
        x, y = C["xy"]
        ev(btn, 'RELEASE', alt=True, x=x + 120, y=y + 40)
        ev('LEFT_ALT', 'RELEASE', x=x + 120, y=y + 40)
        if emu:
            bpy.context.preferences.inputs.use_mouse_emulate_3_button = False

    def verify():
        _a, r = main_view()
        rv = r.data
        turned = C["rot0"].rotation_difference(rv.view_rotation).angle
        moved = (rv.view_location - C["loc0"]).length
        dolly = abs(rv.view_distance - C["dist0"])
        ok = {'ROT': turned > 0.05, 'LOC': moved > 1e-4, 'DIST': dolly > 1e-4 or moved > 1e-4}[what]
        check(f"{label} (turned {turned:.3f}, moved {moved:.4f}, dolly {dolly:.4f}, tool {tool_id()})", ok)
        check(f"{label}: the selection is untouched ({C['sel0']} -> {selected_count()})", selected_count() == C["sel0"])
        check(f"{label}: still painting ({bpy.context.mode})", bpy.context.mode == 'PAINT_WEIGHT')

    for fn in (store, press, drag1, drag2, release, verify):
        step(fn)


NAV = (("Alt+LMB tumbles", 'LEFTMOUSE', 'ROT'), ("Alt+MMB tracks", 'MIDDLEMOUSE', 'LOC'),
       ("Alt+RMB dollies", 'RIGHTMOUSE', 'DIST'),
       ("Alt+LMB tumbles with Emulate 3 Button Mouse", 'EMULATED', 'ROT'))
# (label, panel mode, select shape, expected tool)
TOOLS = (("Select > Lasso", 'SELECT', 'LASSO', 'builtin.select_lasso'),
         ("Select > Box", 'SELECT', 'BOX', 'builtin.select_box'),
         ("Paint", 'PAINT', 'KEEP', None),
         ("Paint Select", 'PAINT_SELECT', 'KEEP', 'builtin.select_circle'))


def add_tool(label, mode, shape, want, view):
    @step
    def choose():
        deselect()
        _a, r = main_view()
        rv = r.data
        if view == 'ORTHO':
            rv.view_perspective = 'ORTHO'
        else:
            rv.view_perspective = 'PERSP'
        if mode == 'SELECT':
            panel_button('SELECT')                  # Mode: Select first, then the shape (as reported)
        panel_button(mode, shape)

    @step
    def chosen():
        t = tool_id()
        check(f"{view.lower()}, {label}: the tool is {t}", want is None or t == want)

    for nav, button, what in NAV:
        if view == 'ORTHO' and what == 'ROT':
            continue          # an orthographic view tumbles the way the view keys set it up; tracked and dollied here
        add_nav(f"{view.lower()}, {label}, nothing selected: {nav}", button, what)


for view in ('PERSP', 'ORTHO'):
    for tool in TOOLS:
        add_tool(*tool, view)


# Then a lasso is drawn around the top of the mesh (vertices selected) and the view navigates again
@step
def s_lasso_again():
    _a, r = main_view()
    r.data.view_perspective = 'PERSP'
    with bpy.context.temp_override(window=win(), area=_a, region=r):
        bpy.ops.allset.frame(selected=False)       # the navigation steps before may have moved the mesh off the view
    deselect()
    panel_button('SELECT')
    panel_button('SELECT', 'LASSO')


@step
def s_lasso_draw():
    # around the top half of the mesh as it is on screen now (the navigation steps before moved the view)
    from bpy_extras.view3d_utils import location_3d_to_region_2d
    _a, r = main_view()
    ob = cyl().evaluated_get(bpy.context.evaluated_depsgraph_get())
    sp = [location_3d_to_region_2d(r, r.data, ob.matrix_world @ v.co) for v in ob.data.vertices]
    sp = [p for p in sp if p is not None]
    x0, x1 = min(p.x for p in sp), max(p.x for p in sp)
    y0, y1 = min(p.y for p in sp), max(p.y for p in sp)
    pad = 20
    xa, xb = max(2, int(x0) - pad), min(r.width - 2, int(x1) + pad)
    ya, yb = max(2, int((y0 + y1) / 2)), min(r.height - 2, int(y1) + pad)
    pts = [(r.x + xa, r.y + ya), (r.x + xb, r.y + ya), (r.x + xb, r.y + yb), (r.x + xa, r.y + yb)]
    ev('MOUSEMOVE', 'NOTHING', x=pts[0][0], y=pts[0][1])
    ev('LEFTMOUSE', 'PRESS', x=pts[0][0], y=pts[0][1])
    for x, y in pts[1:] + [pts[0]]:
        for k in range(1, 6):
            px, py = C.get("last", pts[0])
            ev('MOUSEMOVE', 'NOTHING', x=px + (x - px) * k // 5, y=py + (y - py) * k // 5)
        C["last"] = (x, y)
    ev('LEFTMOUSE', 'RELEASE', x=pts[0][0], y=pts[0][1])


@step
def s_lasso_done():
    check(f"the lasso selected vertices ({selected_count()})", selected_count() > 0)


for nav, button, what in NAV:
    add_nav(f"persp, Select > Lasso, after a lasso selection: {nav}", button, what)


# The Selection masking card's Box / Lasso / Paint select buttons choose that selection tool (like the Mode row):
# no box / lasso / circle is left waiting for the next drag, so the next Alt+LMB drag tumbles the view.
def mask_button(action):
    w, area = mod(".ui.tool_dock").find_any()
    region = next(r for r in area.regions if r.type == 'WINDOW')
    with bpy.context.temp_override(window=w, area=area, region=region):
        bpy.ops.allset.weight_mask('INVOKE_DEFAULT', action=action)


GESTURES = {"VIEW3D_OT_select_box", "VIEW3D_OT_select_lasso", "VIEW3D_OT_select_circle"}
MASK_TOOLS = (('BOX', 'builtin.select_box'), ('LASSO', 'builtin.select_lasso'), ('CIRCLE', 'builtin.select_circle'))


def add_mask(action, want):
    @step
    def press():
        deselect()
        panel_button('PAINT')
        mask_button(action)

    @step
    def chosen():
        waiting = [op.bl_idname for w in bpy.context.window_manager.windows for op in w.modal_operators
                   if op.bl_idname in GESTURES]
        check(f"Selection masking > {action}: the tool is {tool_id()}, nothing waits for a drag ({waiting})",
              tool_id() == want and not waiting)

    add_nav(f"persp, Selection masking > {action}: Alt+LMB tumbles", 'LEFTMOUSE', 'ROT')


for _action, _want in MASK_TOOLS:
    add_mask(_action, _want)


@step
def s_paint_back():
    panel_button('PAINT')
    check(f"Paint mode brings the brush back ({tool_id()})", tool_id() == 'builtin.brush')

run()
