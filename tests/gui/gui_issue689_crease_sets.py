"""#689: in a real UI: pCube1 in Edit Mode with two edges selected; Windows > Modeling Editors > Crease Sets opens the
Crease Set Editor window; New makes creaseSet1 at 2.0 with the two edges as members, and the window draws its row
(Color / Set / Crease / Members / Selected). Shot: gui_issue689_crease_sets.png."""

import os
import sys
from importlib import import_module

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, load_maya_layout, run, setup, step, win  # noqa: E402

GUI_TIMEOUT = 200
SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")
C = {"rows": []}


def mod(name):
    return import_module(MODULE + name)


def v3d():
    area = max((a for a in win().screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)
    return area, next(r for r in area.regions if r.type == 'WINDOW')


def menu(item):
    area, region = v3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        return bpy.ops.allset.menu_item(item=item)


def redraw():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            a.tag_redraw()


def _record():
    """Wrap the editor's table drawing: which set rows it draws, with their counts."""
    cs = mod(".ui.crease_sets")
    orig = cs.draw_table

    def draw_table(layout, context):
        counts = cs.stats(context.scene)
        for item in cs.sets(context.scene):
            C["rows"].append((item.name, round(item.value, 2), counts.get(item.set_id, (0, 0))))
        return orig(layout, context)

    cs.draw_table = draw_table
    C["restore"] = lambda: setattr(cs, "draw_table", orig)


@step
def s_setup():
    setup()
    load_maya_layout()


@step
def s_scene():
    area, region = v3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.allset.create(kind='CUBE')
    cube = bpy.context.active_object
    C["cube"] = cube.name
    for o in bpy.context.scene.objects:
        if o.visible_get():
            o.select_set(o == cube)
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_mode(type='EDGE')
        bpy.ops.mesh.select_all(action='DESELECT')
    bm = bmesh.from_edit_mesh(cube.data)
    bm.edges.ensure_lookup_table()
    for e in bm.edges[:2]:
        e.select_set(True)
    bmesh.update_edit_mesh(cube.data)
    _record()
    C["open"] = menu("Windows/Modeling Editors/Crease Sets")


@step
def s_new():
    mw = mod(".ui.marked_window")
    w = mw.find_window(bpy.context, "CREASE_SET_EDITOR")
    C["win"] = w
    if w is None:
        return
    area = max(w.screen.areas, key=lambda a: a.width * a.height)
    with bpy.context.temp_override(window=w, area=area):
        C["new"] = bpy.ops.allset.crease_set_new()
    redraw()


@step
def s_draw():
    redraw()


@step
def s_check():
    check(f"Crease Set Editor window opens ({C['open']})", C.get("win") is not None)
    check(f"New ({C.get('new')})", C.get("new") == {'FINISHED'})
    rows = sorted(set(C["rows"]))
    check(f"the window draws the creaseSet1 row at 2.0 with 2 members, 2 selected: {rows}",
          ("creaseSet1", 2.0, (2, 2)) in rows)
    cube = bpy.data.objects[C["cube"]]
    bm = bmesh.from_edit_mesh(cube.data)
    layer = bm.edges.layers.float.get("crease_edge")
    creased = sorted(e.index for e in bm.edges if layer and e[layer] > 0)
    check(f"the two members are creased: {creased}", creased == [0, 1])


@step
def s_shot():
    if SHOTS and C.get("win"):
        with bpy.context.temp_override(window=C["win"]):
            bpy.ops.screen.screenshot(filepath=os.path.join(SHOTS, "gui_issue689_crease_sets.png"))
    if C.get("restore"):
        C["restore"]()
    wm = bpy.context.window_manager
    for w in list(wm.windows)[1:]:
        with bpy.context.temp_override(window=w):
            bpy.ops.wm.window_close()


run()
