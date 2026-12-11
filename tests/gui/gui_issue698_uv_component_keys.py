"""Issues #698 #699 #700: Maya's component keys with the mouse over the UV Editor do what the UV Editor's marking menu
items do (Vertex / Edge / Face with UV Sync Selection on, UV with it off):
- #698: from Object Mode, F9 / F10 / F11 enter the mesh's components there;
- #699: F10 after the UV component (F12) gives edges with UV Sync Selection on (a marquee then takes every edge it
  touches), never Blender's own UV edge mode;
- #700: F9 after the UV component gives vertices.
The same with the keys a user gave them in the Hotkey Editor (1 / 2 / 3, which Blender's UV Editor keymap also uses)."""

import os
import sys
from importlib import import_module

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, run, setup, step, view3d, win  # noqa: E402

C = {}


def mod(name):
    return import_module(MODULE + "." + name)


def uv_mid():
    area = C["uv_area"]
    region = next(r for r in area.regions if r.type == 'WINDOW')
    return region.x + region.width // 2, region.y + region.height // 2


def key(name, kind):
    def press():
        x, y = uv_mid()
        ev('MOUSEMOVE', 'NOTHING', x=x, y=y)
        ev(kind, 'PRESS', x=x, y=y)
        ev(kind, 'RELEASE', x=x, y=y)
    press.__name__ = f"s_{name}_press"
    step(press)


def state():
    ts = bpy.context.scene.tool_settings
    sel = tuple(ts.mesh_select_mode)
    uv_mode = mod("operators.uv_components").in_uv_mode(bpy.context.scene)
    return bpy.context.mode, sel, bool(ts.use_uv_select_sync), uv_mode


def expect(label, comp):
    want = {"VERT": (True, False, False), "EDGE": (False, True, False), "FACE": (False, False, True)}[comp]

    def look():
        mode, sel, sync, uv_mode = state()
        check(f"{label}: {comp.lower()}s of the mesh, UV Sync Selection on ({mode}, {sel}, sync {sync}, "
              f"UV mode {uv_mode})", mode == 'EDIT_MESH' and sel == want and sync and not uv_mode)
    look.__name__ = f"s_{label.replace(' ', '_')}_look"
    step(look)


def expect_uv(label):
    def look():
        mode, sel, sync, uv_mode = state()
        check(f"{label}: the UV component, UV Sync Selection off ({mode}, sync {sync}, UV mode {uv_mode})",
              mode == 'EDIT_MESH' and not sync and uv_mode)
    look.__name__ = f"s_{label.replace(' ', '_')}_look"
    step(look)


def to_object_mode(label):
    def go():
        area, region = view3d()
        with bpy.context.temp_override(window=win(), area=area, region=region):
            bpy.ops.object.mode_set(mode='OBJECT')
        check(f"{label}: back in Object Mode ({bpy.context.mode})", bpy.context.mode == 'OBJECT')
    go.__name__ = f"s_{label.replace(' ', '_')}_object"
    step(go)


@step
def s_setup():
    setup()
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        for ob in list(bpy.data.objects):
            bpy.data.objects.remove(ob)
        bpy.ops.mesh.primitive_cube_add()
        bpy.ops.object.mode_set(mode='OBJECT')
    big = max((a for a in win().screen.areas if a.type == 'PROPERTIES'), key=lambda a: a.height)
    big.type = 'IMAGE_EDITOR'
    big.ui_type = 'UV'
    C["uv_area"] = big


# --- Maya's keys -------------------------------------------------------------------------------------------------
key("f9_object", 'F9')
expect("#698 F9 from Object Mode", "VERT")
to_object_mode("F10")
key("f10_object", 'F10')
expect("#698 F10 from Object Mode", "EDGE")
to_object_mode("F11")
key("f11_object", 'F11')
expect("#698 F11 from Object Mode", "FACE")
key("f12", 'F12')
expect_uv("F12 in the UV Editor")
key("f10_uv", 'F10')
expect("#699 F10 after the UV component", "EDGE")
key("f12_again", 'F12')
expect_uv("F12 again")
key("f9_uv", 'F9')
expect("#700 F9 after the UV component", "VERT")


# --- keys given in the Hotkey Editor (1 / 2 / 3, like the report) ------------------------------------------------
@step
def s_remap():
    he = mod("ui.hotkey_editor")
    rows = {r["command"]: r for r in he.rows() if r["command"] in ("SelectVertexMask", "SelectEdgeMask",
                                                                    "SelectFacetMask")}
    ok = []
    for command, k in (("SelectVertexMask", "ONE"), ("SelectEdgeMask", "TWO"), ("SelectFacetMask", "THREE")):
        ok.append(he.assign(bpy.context, rows[command], {"type": k})[0])
    check(f"the Hotkey Editor gives the three component rows 1 / 2 / 3 ({ok})", all(ok))


to_object_mode("remapped")
key("one_object", 'ONE')
expect("#698 1 from Object Mode", "VERT")
key("f12_remapped", 'F12')
expect_uv("F12 with the remapped keys")
key("two_uv", 'TWO')
expect("#699 2 after the UV component", "EDGE")
key("f12_remapped_2", 'F12')
expect_uv("F12 again with the remapped keys")
key("one_uv", 'ONE')
expect("#700 1 after the UV component", "VERT")
key("three", 'THREE')
expect("3 in the UV Editor", "FACE")


@step
def s_restore():
    he = mod("ui.hotkey_editor")
    for r in he.rows():
        if r["command"] in ("SelectVertexMask", "SelectEdgeMask", "SelectFacetMask"):
            he.restore(bpy.context, r)


run()
