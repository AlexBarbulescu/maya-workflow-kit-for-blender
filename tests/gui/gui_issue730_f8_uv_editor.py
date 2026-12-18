"""Issue #730: Maya's F8 (Select > Object/Component) with the mouse over the UV Editor switches Object Mode and
the mesh's components, in Edit Mode and in Object Mode, and so does a key the user gave it in the Hotkey Editor
(A, like the report). Over an Image Editor that is not the UV Editor the key goes on to the editor's own item."""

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


def expect(label, mode):
    def look():
        check(f"{label}: {mode} ({bpy.context.mode})", bpy.context.mode == mode)
    look.__name__ = f"s_{label.replace(' ', '_').replace('#', '')}_look"
    step(look)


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


key("f8_object", 'F8')
expect("#730 F8 over the UV Editor from Object Mode", 'EDIT_MESH')
key("f8_edit", 'F8')
expect("#730 F8 over the UV Editor from Edit Mode", 'OBJECT')


@step
def s_remap():
    he = mod("ui.hotkey_editor")
    row = next(r for r in he.rows() if r["command"] == "SelectToggleMode")
    ok = he.assign(bpy.context, row, {"type": "A"})[0]
    check(f"the Hotkey Editor gives Object/Component the key A ({ok})", ok)
    C["row"] = row


key("a_object", 'A')
expect("#730 A over the UV Editor from Object Mode", 'EDIT_MESH')
key("a_edit", 'A')
expect("#730 A over the UV Editor from Edit Mode", 'OBJECT')
key("f8_after_remap", 'F8')
expect("F8 no longer toggles once A has the command", 'OBJECT')


@step
def s_image_editor():
    C["uv_area"].ui_type = 'IMAGE_EDITOR'      # an Image Editor that is not the UV Editor: the key goes on


key("f8_image", 'A')
expect("A over an Image Editor leaves the mode", 'OBJECT')


@step
def s_restore():
    mod("ui.hotkey_editor").restore(bpy.context, C["row"])


run()
