"""In-View Editor configure menu (≡) in a real UI, like Maya's: a click on the ≡ icon at the title's right end opens
Copy Attributes / Paste Attributes / Layout: Size, Reset / the node's attributes; picking an unchecked attribute adds
its row at the bottom of the box; a right click on a row opens Move to Top / Move Up / Move Down / Remove Attribute /
Reset Attribute; Size Large makes the box 4x with its right edge in place; Copy on one extrusion and Paste on another
sets its values in one undo step (Ctrl+Z takes it back); Reset Attribute is one undo step too; Layout Reset gives the
default rows back; the rows are read back from the user folder (a restart) and are the same for a new node of the
type."""

import json
import os
import sys
from importlib import import_module

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, load_maya_layout, run, scale, screenshot, setup, step, tap, view3d, win  # noqa: E402

C = {}
SHOTS = os.environ.get("ALLSET_GUI_SHOTS", "")


def shot(name):
    if SHOTS:
        screenshot(os.path.join(SHOTS, name))


def mod(name):
    return import_module(MODULE + name)


def iv():
    return mod(".ui.in_view")


def pins():
    return mod(".ui.in_view_pins")


def extrude():
    return mod(".operators.extrude")


def ctx():
    area, region = view3d()
    return bpy.context.temp_override(window=win(), area=area, region=region, space_data=area.spaces.active)


def redraw():
    for a in win().screen.areas:
        a.tag_redraw()


def node():
    with ctx():
        return iv().record(bpy.context)[1]


def layout():
    with ctx():
        return iv().current_layout(bpy.context)


def shown_rows():
    _rec, lay = layout()
    return [r[0] for r in lay["rows"]] if lay is not None else None


def to_window(x, y):
    _area, region = view3d()
    return region.x + round(x), region.y + round(y)


def menu_point():
    _rec, lay = layout()
    x0, y0, x1, y1 = iv().menu_rect(lay, iv().box_scale())
    return to_window((x0 + x1) / 2, (y0 + y1) / 2)


def row_point(field):
    _rec, lay = layout()
    _f, x0, y0, x1, y1 = next(r for r in lay["rows"] if r[0] == field)
    return to_window(x0 + 8 * iv().box_scale(), (y0 + y1) / 2)


def hover_menu():
    """The pointer goes onto the ≡ icon (its gizmo lights up on this move, before the click)."""
    redraw()
    x, y = menu_point()
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)


def click_menu():
    x, y = menu_point()
    ev('LEFTMOUSE', 'PRESS', x=x, y=y)
    ev('LEFTMOUSE', 'RELEASE', x=x, y=y)


def open_row_menu(field):
    redraw()
    x, y = row_point(field)
    ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
    ev('RIGHTMOUSE', 'PRESS', x=x, y=y)
    ev('RIGHTMOUSE', 'RELEASE', x=x, y=y)


def pick(n):
    """The n-th selectable row of the open menu (labels and lines are skipped): Home, n-1 Down, Return."""
    tap('HOME')
    for _ in range(n - 1):
        tap('DOWN_ARROW')
    tap('RET')


def entry_index(field):
    """Row number of ``field`` in the configure menu: Copy, Paste, Size, Reset, then the attributes."""
    fields = [f for f, _l in pins().entries(node())]
    return 4 + fields.index(field) + 1


def fresh_cube():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    extrude().clear()
    me = bpy.data.meshes.new("pCubeShape1")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("pCube1", me)
    bpy.context.scene.collection.objects.link(ob)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    with ctx():
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_mode(type='FACE')
        bpy.ops.mesh.select_all(action='DESELECT')
    return ob


def extrude_top(ob, **kw):
    bm = bmesh.from_edit_mesh(ob.data)
    faces = sorted((f for f in bm.faces if f.normal.z > 0.9), key=lambda f: tuple(f.calc_center_median()))
    for f in bm.faces:
        f.select_set(False)
    faces[0].select_set(True)
    bm.select_flush_mode()
    bmesh.update_edit_mesh(ob.data)
    with ctx():
        bpy.ops.allset.extrude('INVOKE_DEFAULT', True, **kw)
    redraw()


@step
def s_setup():
    setup()
    load_maya_layout()
    bpy.ops.allset.keymap_activate()
    pins().forget_all()
    C["ob"] = fresh_cube()
    with ctx():
        bpy.ops.view3d.view_all()
    extrude_top(C["ob"], divisions=3, offset=0.1)


@step
def s_box():
    check(f"Extrude shows its box with Maya's rows ({shown_rows()})", shown_rows() == list(extrude().FIELDS))
    hover_menu()


@step
def s_box_click():
    click_menu()


@step
def s_pin_translate():
    shot("gui_issue631_menu.png")
    C["fields_before"] = shown_rows()
    pick(entry_index("translate_x"))


@step
def s_pinned():
    rows = shown_rows()
    check(f"picking Translate X in the ≡ menu adds its row at the bottom ({rows})",
          rows == list(extrude().FIELDS) + ["translate_x"])
    saved = json.load(open(pins().path(), encoding="utf-8"))
    check(f"the rows are saved for polyExtrudeFace ({saved})",
          saved["rows"].get("polyExtrudeFace", [])[-1:] == ["translate_x"])
    open_row_menu("translate_x")


@step
def s_move_top():
    pick(1)            # Move to Top


@step
def s_moved():
    rows = shown_rows()
    check(f"Move to Top puts the row first ({rows})", rows[:1] == ["translate_x"])
    open_row_menu("translate_x")


@step
def s_move_down():
    pick(3)            # Move Down


@step
def s_moved_down():
    rows = shown_rows()
    check(f"Move Down puts it second ({rows})", rows[:2] == ["thickness", "translate_x"])
    open_row_menu("translate_x")


@step
def s_remove():
    pick(4)            # Remove Attribute


@step
def s_removed():
    rows = shown_rows()
    check(f"Remove Attribute takes the row out ({rows})", rows == list(extrude().FIELDS))
    C["div"] = node().params["divisions"]
    open_row_menu("divisions")


@step
def s_reset_attr():
    pick(5)            # Reset Attribute


@step
def s_reset_done():
    d = node().params["divisions"]
    check(f"Reset Attribute sets Divisions back to its start value ({C['div']} -> {d})", C["div"] == 3 and d == 1)
    redraw()
    x, y = menu_point()
    ev('MOUSEMOVE', 'NOTHING', x=x - 300, y=y - 300)
    ev('Z', 'PRESS', ctrl=True)
    ev('Z', 'RELEASE', ctrl=True)


@step
def s_reset_undone():
    d = node() and node().params["divisions"]
    check(f"Ctrl+Z takes Reset Attribute back in one step ({d})", d == 3)
    C["right"] = layout()[1]["box"][2]
    C["width"] = layout()[1]["box"][2] - layout()[1]["box"][0]
    hover_menu()


@step
def s_reset_undone_click():
    click_menu()


@step
def s_size():
    pick(3)            # Size >
    tap('RIGHT_ARROW')


@step
def s_size_large():
    tap('HOME')
    tap('DOWN_ARROW')
    tap('DOWN_ARROW')
    tap('RET')         # Large


@step
def s_large():
    box = layout()[1]["box"]
    w = box[2] - box[0]
    # it grows to the left from its right edge, kept inside the view (here it reaches the view's left side)
    in_place = abs(box[2] - C["right"]) < 2 or abs(box[0] - 4 * scale()) < 2
    check(f"Size Large makes the box 4x wide, growing to the left ({C['width']:.0f} -> {w:.0f}, "
          f"{C['right']:.0f} -> {box[2]:.0f}, left {box[0]:.0f}, size {pins().size()})",
          pins().size() == 2 and abs(w - 4 * C["width"]) < 2 and in_place)
    shot("gui_issue631_large.png")
    hover_menu()


@step
def s_large_click():
    click_menu()


@step
def s_copy():
    pick(1)            # Copy Attributes


@step
def s_second_node():
    C["ob2"] = fresh_cube()
    extrude_top(C["ob2"])


@step
def s_second_rows():
    r = node()
    check(f"a new polyExtrudeFace node shows the same rows ({shown_rows()}, divisions {r.params['divisions']})",
          shown_rows() == list(extrude().FIELDS) and r.params["divisions"] == 1)
    hover_menu()


@step
def s_second_rows_click():
    click_menu()


@step
def s_paste():
    pick(2)            # Paste Attributes


@step
def s_pasted():
    r = node()
    check(f"Paste Attributes sets the copied values ({r.params['divisions']}, {r.params['offset']:.3f})",
          r.params["divisions"] == 3 and abs(r.params["offset"] - 0.1) < 1e-4)
    redraw()
    x, y = menu_point()
    ev('MOUSEMOVE', 'NOTHING', x=x - 300, y=y - 300)
    ev('Z', 'PRESS', ctrl=True)
    ev('Z', 'RELEASE', ctrl=True)


@step
def s_paste_undone():
    r = node()
    check(f"Ctrl+Z takes the paste back in one step ({r and r.params['divisions']})",
          r is not None and r.params["divisions"] == 1)
    hover_menu()


@step
def s_paste_undone_click():
    click_menu()


@step
def s_pin_scale():
    pick(entry_index("local_scale_x"))


@step
def s_restart():
    before = shown_rows()
    pins().reload()         # what the kit reads at its next start: the saved file
    redraw()
    after = shown_rows()
    check(f"the rows and the size come back from the saved file ({before} / {after}, size {pins().size()})",
          after == before and after[-1] == "local_scale_x" and pins().size() == 2)
    hover_menu()


@step
def s_restart_click():
    click_menu()


@step
def s_layout_reset():
    pick(4)            # Reset


@step
def s_reset_rows():
    rows = shown_rows()
    check(f"Layout > Reset gives the default rows back and keeps the size ({rows}, size {pins().size()})",
          rows == list(extrude().FIELDS) and pins().size() == 2)
    pins().forget_all()


run()
