"""Joint display size on every path a skeleton takes (#667, also #311, #320, #328).

A joint's drawn sphere is 0.5 x Radius x Joint Size centimetres of the file the skeleton was made in: a
skeleton keeps its joints' size next to its bones whatever happens to it afterwards. Checked for a skeleton made with
the Joint Tool in each unit setup, then: the scene's units changed, referenced (and saved / opened, reloaded,
imported), appended, linked, the armature or a parent scaled, saved and opened. A rig (an IK control under a top
empty, a pole parented to a bone) referenced keeps every parent.

Each check compares joint radius / bone length (world) with the same skeleton in its own file."""

import json
import os
import subprocess
from importlib import import_module
from pathlib import Path

import bpy

import kit

TMP = Path(__file__).resolve().parents[1] / "tmp" / os.environ.get("ALLSET_SANDBOX", "test_env") / "joint_paths"

# (system, length unit, unit scale): Blender's General file, the kit's start file, Maya Units, metres at unit scale 0.01
UNITS = {
    "m": ('METRIC', 'METERS', 1.0),
    "cm": ('METRIC', 'CENTIMETERS', 1.0),
    "cm001": ('METRIC', 'CENTIMETERS', 0.01),
    "m001": ('METRIC', 'METERS', 0.01),
}
TOL = 1e-4
ROWS = []


def _mod(name):
    return import_module(kit.MODULE + "." + name)


def _set_units(scene, key):
    us = scene.unit_settings
    us.system, us.length_unit, us.scale_length = UNITS[key]


def _new(key):
    bpy.ops.wm.read_homefile(use_empty=True)
    _set_units(bpy.context.scene, key)


def _ratio(ob):
    """Drawn radius of the skeleton's first joint / its first bone's world length (both as the kit draws them)."""
    js = _mod("ui.maya_joints").skeleton(ob, bpy.context.scene)
    b = ob.data.bones[0]
    mw = ob.matrix_world
    length = (mw @ b.tail_local - mw @ b.head_local).length
    return js[b.name].radius / length


def _skeleton(key, name):
    """A 3-joint Joint Tool skeleton, joints 10 display units apart, saved to ``name``.blend; its ratio."""
    _new(key)
    k = _mod("operators.units").maya_unit()
    assert bpy.ops.allset.joint_tool(points=json.dumps([(0, 0, z * 10 * k) for z in (0, 1, 2)])) == {'FINISHED'}
    arm = bpy.context.active_object
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    arm.name = "skel"
    TMP.mkdir(parents=True, exist_ok=True)
    path = TMP / f"{name}.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(path))
    return path, _ratio(arm)


def _row(path, src, tgt, got, want, ok=None):
    ok = abs(got - want) <= TOL * max(abs(want), 1e-12) if ok is None else ok
    ROWS.append((path, src, tgt, got / want if want else float("nan"), ok))
    print(f"ROW {path:<22} {src:<6} {tgt:<6} x{got / want if want else float('nan'):.4g} {'ok' if ok else 'DIFF'}")
    return ok


def _report(name):
    bad = [r for r in ROWS if not r[4]]
    ROWS.clear()
    assert not bad, f"{name}: joint size differs from the source file on " + \
        "; ".join(f"{p} {s}->{t} x{f:.4g}" for p, s, t, f, _ok in bad)


def test_made_with_the_joint_tool_matches_maya():
    """In its own file a joint is 0.5 x Radius cm across times Joint Size (metre scenes: the preference)."""
    jd = _mod("operators.joint_display")
    units = _mod("operators.units")
    for key in UNITS:
        _path, r = _skeleton(key, f"made_{key}")
        arm = bpy.data.objects["skel"]
        b = arm.data.bones[0]
        radius = float(b.get("allset_radius", 1.0))
        length_cm = b.length / units.cm_unit()
        want = 0.5 * radius * jd.joint_size(bpy.context.scene) / length_cm
        _row("made", key, key, r, want)
    _report("Joint Tool")


def test_scene_units_changed_after():
    """Like changing Maya's linear unit: joints already made keep their size next to their bones."""
    for src in UNITS:
        for tgt in UNITS:
            if src == tgt:
                continue
            path, r0 = _skeleton(src, f"units_{src}")
            _set_units(bpy.context.scene, tgt)
            _row("units changed", src, tgt, _ratio(bpy.data.objects["skel"]), r0)
            bpy.ops.wm.save_mainfile()
            bpy.ops.wm.open_mainfile(filepath=str(path))
            _row("units changed+reopen", src, tgt, _ratio(bpy.data.objects["skel"]), r0)
    _report("units changed")


def test_saved_and_opened():
    for src in UNITS:
        path, r0 = _skeleton(src, f"reopen_{src}")
        bpy.ops.wm.open_mainfile(filepath=str(path))
        _row("reopen", src, src, _ratio(bpy.data.objects["skel"]), r0)
    _report("reopen")


def test_referenced_reopened_reloaded_imported():
    """Create Reference: like Maya, the referenced joints draw as in their own file, also after saving and opening
    the scene, reloading the reference and importing its objects."""
    refs = _mod("operators.references")
    for src in UNITS:
        path, r0 = _skeleton(src, f"ref_{src}")
        for tgt in UNITS:
            _new(tgt)
            assert bpy.ops.allset.create_reference(filepath=str(path), namespace="rig") == {'FINISHED'}
            _row("reference", src, tgt, _ratio(bpy.data.objects["rig:skel"]), r0)
            out = TMP / f"uses_{src}_{tgt}.blend"
            bpy.ops.wm.save_as_mainfile(filepath=str(out))
            bpy.ops.wm.open_mainfile(filepath=str(out))
            _row("reference+reopen", src, tgt, _ratio(bpy.data.objects["rig:skel"]), r0)
            ref = refs.find(bpy.context.window_manager.allset_ref_current) or refs.find("rig")
            assert bpy.ops.allset.reference_cmd(action="RELOAD", reference=ref.name) == {'FINISHED'}
            _row("reference+reload", src, tgt, _ratio(bpy.data.objects["rig:skel"]), r0)
            assert bpy.ops.allset.reference_cmd(action="IMPORT", reference=ref.name) == {'FINISHED'}
            ob = bpy.data.objects.get("rig:skel") or bpy.data.objects.get("skel")
            _row("reference+import", src, tgt, _ratio(ob), r0)
    _report("reference")


def _load(path, link):
    with bpy.data.libraries.load(str(path), link=link) as (src, dst):
        dst.objects = ["skel"]
    ob = dst.objects[0]
    bpy.context.scene.collection.objects.link(ob)
    return ob


def test_appended_and_linked():
    """File > Append / Link of the skeleton object."""
    for src in UNITS:
        path, r0 = _skeleton(src, f"app_{src}")
        for tgt in UNITS:
            for link in (False, True):
                _new(tgt)
                ob = _load(path, link)
                name = "link" if link else "append"
                _row(name, src, tgt, _ratio(ob), r0)
                out = TMP / f"{name}_{src}_{tgt}.blend"
                bpy.ops.wm.save_as_mainfile(filepath=str(out))
                bpy.ops.wm.open_mainfile(filepath=str(out))
                _row(name + "+reopen", src, tgt, _ratio(bpy.data.objects["skel"]), r0)
    _report("append / link")


def test_scaled_armature_and_scaled_parent():
    """Maya: a joint's own scale leaves its sphere alone (the bone grows), a scaled group above scales both."""
    for src in UNITS:
        _path, r0 = _skeleton(src, f"scale_{src}")
        arm = bpy.data.objects["skel"]
        arm.scale = (3, 3, 3)
        bpy.context.view_layer.update()
        _row("armature scale 3", src, src, _ratio(arm), r0 / 3)
        arm.scale = (1, 1, 1)
        top = bpy.data.objects.new("grp", None)
        bpy.context.scene.collection.objects.link(top)
        arm.parent = top
        top.scale = (3, 3, 3)
        bpy.context.view_layer.update()
        _row("parent scale 3", src, src, _ratio(arm), r0)
    _report("scale")


def test_metre_joint_size_preference():
    """The Joint Size in Metre Scenes preference sizes the joints of skeletons made in metre scenes."""
    prefs = _mod("preferences").get(bpy.context)
    old = prefs.metre_joint_size
    try:
        for src in UNITS:
            _path, r0 = _skeleton(src, f"pref_{src}")
            prefs.metre_joint_size = old * 2
            metre = UNITS[src][1] == 'METERS'
            _row("metre pref x2", src, src, _ratio(bpy.data.objects["skel"]), r0 * (2 if metre else 1))
            prefs.metre_joint_size = old
    finally:
        prefs.metre_joint_size = old
    _report("metre preference")


def _rig_source(path):
    """A rig whose controls point at each other: a top empty, an IK control under it, an IK constraint on the last
    bone aiming at it, a pole empty parented to the first bone, used as the IK pole; a locator under the control."""
    _new("cm")
    k = _mod("operators.units").maya_unit()
    assert bpy.ops.allset.joint_tool(points=json.dumps([(0, 0, z * 10 * k) for z in (2, 1, 0)])) == {'FINISHED'}
    arm = bpy.context.active_object
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    arm.name = "skel"
    coll = bpy.context.scene.collection
    top = bpy.data.objects.new("top", None)
    ctrl = bpy.data.objects.new("ctrl", None)
    pole = bpy.data.objects.new("pole", None)
    loc = bpy.data.objects.new("loc", None)
    for ob in (top, ctrl, pole, loc):
        coll.objects.link(ob)
    arm.parent = top
    ctrl.parent = top
    ctrl.location = (0, 0, 0)
    loc.parent = ctrl
    pole.parent = arm
    pole.parent_type = 'BONE'
    pole.parent_bone = arm.data.bones[0].name
    pole.location = (0, 5 * k, 0)
    last = arm.pose.bones[-1]
    ik = last.constraints.new('IK')
    ik.target, ik.pole_target, ik.chain_count = ctrl, pole, 2
    TMP.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(path))
    return {o.name: (o.parent.name if o.parent else None) for o in bpy.data.objects}


def test_referenced_rig_keeps_every_parent():
    """#667: objects of a rig that point at each other (a skeleton aiming at a control, a pole parented to a bone)
    keep their parents in the reference: every parent is the referenced copy, also after saving and opening."""
    src = TMP / "rig_loop.blend"
    parents = _rig_source(src)
    _new("cm")
    assert bpy.ops.allset.create_reference(filepath=str(src), namespace="rig") == {'FINISHED'}

    def check(when):
        for name, parent in parents.items():
            ob = bpy.data.objects[f"rig:{name}"]
            got = ob.parent
            assert (got.name if got else None) == (f"rig:{parent}" if parent else None), (when, name, got)
            assert got is None or got.library is None, (when, name, "parent is the hidden linked object")
        ik = bpy.data.objects["rig:skel"].pose.bones[-1].constraints[0]
        assert ik.target == bpy.data.objects["rig:ctrl"] and ik.pole_target == bpy.data.objects["rig:pole"], when
    check("referenced")
    out = TMP / "uses_rig_loop.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out))
    bpy.ops.wm.open_mainfile(filepath=str(out))
    check("reopened")
    refs = _mod("operators.references")
    assert bpy.ops.allset.reference_cmd(action="RELOAD", reference=refs.find("rig").name) == {'FINISHED'}
    check("reloaded")


def test_file_saved_before_this_version():
    """A skeleton file saved before skeletons kept the units they were made in: referenced into a scene with other
    units, its joints still draw as in that file (its scene comes in with the reference)."""
    jd = _mod("operators.joint_display")
    for src in UNITS:
        path, r0 = _skeleton(src, f"old_{src}")
        env = dict(os.environ, ALLSET_NO_SLOTS="1")
        subprocess.run([bpy.app.binary_path, "-b", "--factory-startup", str(path), "--python-expr",
                        "import bpy\nfor a in bpy.data.armatures:\n    a.pop(%r, None)\nbpy.ops.wm.save_mainfile()"
                        % jd.HOME],
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env,
                       check=True)
        for tgt in UNITS:
            _new(tgt)
            assert bpy.ops.allset.create_reference(filepath=str(path), namespace="rig") == {'FINISHED'}
            ob = bpy.data.objects["rig:skel"]
            assert jd.HOME not in ob.data, "the old file has none"
            _row("old file reference", src, tgt, _ratio(ob), r0)
            out = TMP / f"uses_old_{src}_{tgt}.blend"
            bpy.ops.wm.save_as_mainfile(filepath=str(out))
            bpy.ops.wm.open_mainfile(filepath=str(out))
            _row("old file reference+reopen", src, tgt, _ratio(bpy.data.objects["rig:skel"]), r0)
    _report("file saved before")
