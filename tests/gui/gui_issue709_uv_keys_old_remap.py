"""Issues #709 #710: component keys the user set in the Hotkey Editor before the UV Editor had its own items for them
(only the 3D View's items carry the key) work over the UV Editor once the Maya keys come on again (a restart): 1 gives
vertices, not Blender's UV vertex select mode (#709), and 2 from Object Mode gives edges (#710)."""

import os
import sys
from importlib import import_module

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, ev, run, setup, step, view3d, win  # noqa: E402

C = {}
ROWS = (("SelectVertexMask", "ONE"), ("SelectEdgeMask", "TWO"), ("SelectFacetMask", "THREE"))


def mod(name):
    return import_module(MODULE + "." + name)


def uv_mid():
    region = next(r for r in C["uv_area"].regions if r.type == 'WINDOW')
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
    uv_mode = mod("operators.uv_components").in_uv_mode(bpy.context.scene)
    return bpy.context.mode, tuple(ts.mesh_select_mode), bool(ts.use_uv_select_sync), uv_mode


def expect(label, comp):
    want = {"VERT": (True, False, False), "EDGE": (False, True, False), "FACE": (False, False, True)}[comp]

    def look():
        mode, sel, sync, uv_mode = state()
        check(f"{label}: {comp.lower()}s of the mesh, UV Sync Selection on ({mode}, {sel}, sync {sync}, "
              f"UV mode {uv_mode})", mode == 'EDIT_MESH' and sel == want and sync and not uv_mode)
    look.__name__ = f"s_{label.replace(' ', '_').replace('#', '')}_look"
    step(look)


def to_object_mode(label):
    def go():
        area, region = view3d()
        with bpy.context.temp_override(window=win(), area=area, region=region):
            bpy.ops.object.mode_set(mode='OBJECT')
        check(f"{label}: Object Mode ({bpy.context.mode})", bpy.context.mode == 'OBJECT')
    go.__name__ = f"s_{label.replace(' ', '_')}_object"
    step(go)


def own_items():
    """{command: (own user item, [linked user items])} of the three rows."""
    he = mod("ui.hotkey_editor")
    out = {}
    for r in he.rows():
        if r["command"] in dict(ROWS):
            pairs = he._row_pairs(bpy.context, r)
            own = [p[4] for p in pairs if p[0] == r["check"][0]]
            out[r["command"]] = (own[0] if own else None, [p[4] for p in pairs if p[0] != r["check"][0]])
    return out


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


@step
def s_old_remap():
    """What a key set in an earlier version left: only the 3D View item of each row has the new key."""
    items = own_items()
    for command, k in ROWS:
        own, linked = items[command]
        own.type = k
        check(f"{command}: linked UV Editor items still on the kit's key ({[u.type for u in linked]})",
              linked and all(u.type != k for u in linked))
    bpy.context.window_manager.keyconfigs.update()


@step
def s_restart():
    km = mod("keymap")
    km.deactivate()
    km.activate()


@step
def s_wait():
    pass


@step
def s_linked_follow():
    items = own_items()
    for command, k in ROWS:
        own, linked = items[command]
        check(f"{command}: the row keeps {k} and its UV Editor items follow ({own.type}, {[u.type for u in linked]})",
              own.type == k and linked and all(u.type == k for u in linked))


to_object_mode("#710")
key("two_object", 'TWO')
expect("#710 2 from Object Mode", "EDGE")
key("f12", 'F12')
key("one_uv", 'ONE')
expect("#709 1 after the UV component", "VERT")
key("three", 'THREE')
expect("3 in the UV Editor", "FACE")


@step
def s_restore():
    he = mod("ui.hotkey_editor")
    for r in he.rows():
        if r["command"] in dict(ROWS):
            he.restore(bpy.context, r)


run()
