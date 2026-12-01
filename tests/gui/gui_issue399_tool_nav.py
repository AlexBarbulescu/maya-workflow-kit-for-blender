"""Issue #399: with Paint Skin Weights in Select mode, Alt+LMB tumbles, Alt+MMB tracks and Alt+RMB dollies with the
Lasso as with the Box, also when the Lasso tool's keymap has an Alt+mouse press item of its own (another add-on's, or
one added in Preferences > Keymap) that would take the press. When the user switches off the kit's own Alt+LMB tumble,
that item runs instead."""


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




ADDED = []


def put(kcname, button):
    """An Alt+mouse press item in the Lasso tool keymap that takes the press (it never hands it on)."""
    kc = getattr(bpy.context.window_manager.keyconfigs, kcname)
    km = kc.keymaps.new("3D View Tool: Select Lasso", space_type='VIEW_3D', region_type='WINDOW') \
        if kcname == "addon" else kc.keymaps["3D View Tool: Select Lasso"]
    kmi = km.keymap_items.new("wm.context_toggle", button, 'PRESS', alt=True)
    kmi.properties.data_path = "space_data.show_region_toolbar"
    ADDED.append((kcname, km.name, kmi.as_pointer()))
    bpy.context.window_manager.keyconfigs.update()


def take():
    for kcname, name, ptr in ADDED:
        km = getattr(bpy.context.window_manager.keyconfigs, kcname).keymaps[name]
        for kmi in [k for k in km.keymap_items if k.as_pointer() == ptr or (k.idname == "wm.context_toggle"
                                                                           and k.alt == 1)]:
            km.keymap_items.remove(kmi)
    ADDED.clear()
    bpy.context.window_manager.keyconfigs.update()


def choose(shape):
    deselect()
    panel_button('SELECT')
    panel_button('SELECT', shape)


NAVS = (("Alt+LMB tumbles", 'LEFTMOUSE', 'ROT'), ("Alt+MMB tracks", 'MIDDLEMOUSE', 'LOC'),
        ("Alt+RMB dollies", 'RIGHTMOUSE', 'DIST'))

for _kc in ("addon", "user"):
    for _label, _button, _what in NAVS:
        step(lambda k=_kc, b=_button: put(k, b))
        step(lambda: None)
        for _shape in ('LASSO', 'BOX'):
            step(lambda sh=_shape: choose(sh))
            step(lambda: None)
            add_nav(f"{_kc} item in the Lasso keymap, Select > {_shape}: {_label}", _button, _what)
        step(take)
        step(lambda: None)


# the user switched the kit's Alt+LMB tumble off: the Lasso keymap's own Alt+LMB item runs
@step
def s_user_off():
    put("addon", 'LEFTMOUSE')
    km = bpy.context.window_manager.keyconfigs.user.keymaps["3D View"]
    for k in km.keymap_items:
        if k.idname == "allset.tumble" and k.type == 'LEFTMOUSE' and k.alt == 1:
            k.active = False
    bpy.context.window_manager.keyconfigs.update()
    choose('LASSO')


step(lambda: None)


@step
def s_user_off_press():
    _a, r = main_view()
    space = main_view()[0].spaces.active
    C["toolbar"] = space.show_region_toolbar
    C["rot0"] = r.data.view_rotation.copy()
    x, y = at(0.5, 0.45)
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
    ev('LEFT_ALT', 'PRESS', alt=True, x=x, y=y)
    ev('LEFTMOUSE', 'PRESS', alt=True, x=x, y=y)


step(lambda: (ev('LEFTMOUSE', 'RELEASE', alt=True, x=at(0.5, 0.45)[0], y=at(0.5, 0.45)[1]),
              ev('LEFT_ALT', 'RELEASE', x=at(0.5, 0.45)[0], y=at(0.5, 0.45)[1])))


@step
def s_user_off_check():
    space = main_view()[0].spaces.active
    check(f"kit tumble switched off: the Lasso keymap's own Alt+LMB item ran (toolbar {C['toolbar']} -> "
          f"{space.show_region_toolbar})", space.show_region_toolbar != C["toolbar"])


run()
