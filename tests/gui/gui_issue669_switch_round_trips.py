"""#669: Maya -> Blender -> Maya -> Blender -> Maya with the Maya | Blender switch: starting in Blender, starting in a
new Maya scene, and with the UV Editing workspace picked in Maya mode first. Each time Maya mode shows a Maya layout with its Shelf row and Status Line strip, and Blender mode shows a Blender
workspace without kit rows."""

import os
import sys
from importlib import import_module

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import MODULE, check, load_maya_layout, run, setup, step, view3d, win  # noqa: E402

C = {}


def sw():
    return import_module(MODULE + ".switch")


def strip():
    return import_module(MODULE + ".ui.shelf_strip")


def state():
    screen = win().screen
    return {"ws": win().workspace.name,
            "maya": sw().is_maya_workspace(win().workspace),
            "shelf": strip().shelf_row_area(screen) is not None,
            "strip": strip().strip_area(screen) is not None,
            "images": sum(1 for a in screen.areas if a.type == 'IMAGE_EDITOR'),
            "masks": sorted(m.name for m in bpy.data.masks)}


def switch(mode):
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.allset.switch_mode(mode=mode)


def wait(on, name):
    def s_wait():
        import sim
        C.setdefault(name, 0)
        if (sw().is_on() != on or (on and not sw().is_maya_workspace(win().workspace))) and C[name] < 40:
            C[name] += 1
            sim._steps.insert(0, s_wait)
    s_wait.__name__ = name
    step(s_wait)


def settle(name, n=6):
    def s_settle():
        import sim
        C.setdefault(name, 0)
        if C[name] < n:
            C[name] += 1
            sim._steps.insert(0, s_settle)
    s_settle.__name__ = name
    step(s_settle)


def pick(name):
    area, region = view3d()
    with bpy.context.temp_override(window=win(), area=area, region=region):
        bpy.ops.allset.maya_workspace(name=name)


def maya_check(label):
    def s_check():
        st = state()
        print("GUI INFO", label, st, flush=True)
        check(f"{label}: Maya layout with its Shelf row and Status Line ({st})",
              st["maya"] and st["shelf"] and st["strip"])
    s_check.__name__ = "c_" + label.replace(" ", "_")
    step(s_check)


def blender_check(label):
    def s_check():
        st = state()
        print("GUI INFO", label, st, flush=True)
        check(f"{label}: a Blender workspace, no kit rows ({st})",
              not st["maya"] and not st["shelf"] and not st["strip"] and st["ws"] == "Layout")
    s_check.__name__ = "c_" + label.replace(" ", "_")
    step(s_check)


def scenario(tag, start, picked=None):
    """``start``: a function run first (leaves Maya mode on); ``picked``: a Maya workspace chosen before leaving."""
    step(start)
    wait(True, f"w0_{tag}")
    settle(f"st0_{tag}")
    maya_check(f"{tag} start")
    if picked:
        step(lambda: pick(picked))
        settle(f"stp_{tag}")
        maya_check(f"{tag} picked {picked}")
    for i in (1, 2):
        step(lambda: switch('BLENDER'))
        wait(False, f"wb{i}_{tag}")
        settle(f"stb{i}_{tag}")
        blender_check(f"{tag} blender {i}")
        step(lambda: switch('MAYA'))
        wait(True, f"wm{i}_{tag}")
        settle(f"stm{i}_{tag}")
        maya_check(f"{tag} maya {i}")


def start_blender():
    setup()
    switch('MAYA')


scenario("from_blender_uv", start_blender, "UV Editing")
scenario("new_maya", load_maya_layout)
scenario("new_maya_uv", load_maya_layout, "UV Editing")


def save_startup():
    """File > Defaults > Save Startup File while Maya mode shows UV Editing, then Blender started again with it."""
    path = os.path.join(os.environ["BLENDER_USER_CONFIG"], "startup.blend")
    tmp = os.path.normcase(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "tmp")))
    assert os.path.normcase(os.path.abspath(path)).startswith(tmp), path      # never the user's real config
    C["startup"] = path
    bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)


def restart():
    bpy.ops.wm.read_homefile()


def saved_scenario(tag, start):
    """``start`` then Maya UV Editing saved as the startup file, Blender started again with it, two round trips."""
    step(start)
    wait(True, f"w0_{tag}")
    step(lambda: pick("UV Editing"))
    settle(f"st_{tag}")
    step(save_startup)
    step(restart)
    settle(f"str_{tag}", 10)
    maya_check(f"{tag} start")
    for i in (1, 2):
        step(lambda: switch('BLENDER'))
        wait(False, f"wb{i}_{tag}")
        settle(f"stb{i}_{tag}")
        blender_check(f"{tag} blender {i}")
        step(lambda: switch('MAYA'))
        wait(True, f"wm{i}_{tag}")
        settle(f"stm{i}_{tag}")
        maya_check(f"{tag} maya {i}")
    step(lambda: os.remove(C["startup"]))


saved_scenario("saved_from_blender", lambda: None)
saved_scenario("saved_new_maya", load_maya_layout)

run()
