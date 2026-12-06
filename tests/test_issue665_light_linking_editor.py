"""#665: Lighting/Shading > Light Linking Editor > Light-Centric / Object-Centric opens a Light Linking Editor: lights
and objects side by side; a click on a right-list row links it to the highlighted left rows or unlinks it. The links
are Blender's light linking, so EEVEE and Cycles render them, and undo and a saved file keep them."""

import os
import tempfile
from importlib import import_module

import bpy

import kit

lle = import_module(kit.MODULE + ".ui.light_linking_editor")
lls = import_module(kit.MODULE + ".operators.light_link_select")
menu_map = import_module(kit.MODULE + ".ui.menu_map")


def _clear():
    if bpy.context.active_object is not None and bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col)
    wm = bpy.context.window_manager
    wm.allset_lle_hl_light = wm.allset_lle_hl_object = ""


def _scene():
    _clear()
    bpy.ops.allset.create(kind='CUBE')
    bpy.ops.allset.create(kind='SPHERE')
    bpy.ops.allset.create(kind='POINT_LIGHT')
    bpy.ops.allset.create(kind='SPOT_LIGHT')
    obs = {o.name: o for o in bpy.context.scene.objects}
    cube = next(o for n, o in obs.items() if n.startswith("pCube"))
    sphere = next(o for n, o in obs.items() if n.startswith("pSphere"))
    point = next(o for o in obs.values() if o.type == 'LIGHT' and o.data.type == 'POINT')
    spot = next(o for o in obs.values() if o.type == 'LIGHT' and o.data.type == 'SPOT')
    return cube, sphere, point, spot


def _reached(light):
    return sorted(o.name for o in lle.objects(bpy.context.scene) if lls.reaches(light, o))


def test_menu_rows_open_the_editor():
    for label, mode in (("Light-Centric", 'LIGHT'), ("Object-Centric", 'OBJECT')):
        for path in (f"Lighting/Shading/Light Linking Editor/{label}",
                     f"Windows/Relationship Editors/Light Linking/{label}"):
            assert menu_map.spec(path) == ("op", "allset.light_linking_window", {"mode": mode}), path
    assert "Lighting/Shading/Light Linking Editor" not in menu_map.MAP      # Maya's submenu


def test_lists_and_modes():
    cube, sphere, point, spot = _scene()
    wm = bpy.context.window_manager
    wm.allset_lle_mode = 'LIGHT'
    assert lle.sides(wm) == ('LIGHT', 'OBJECT')
    assert [o.name for o in lle.lights(bpy.context.scene)] == [point.name, spot.name]
    assert {o.name for o in lle.objects(bpy.context.scene)} == {cube.name, sphere.name}
    wm.allset_lle_mode = 'OBJECT'
    assert lle.sides(wm) == ('OBJECT', 'LIGHT')
    items = bpy.types.WindowManager.bl_rna.properties["allset_lle_mode"].enum_items
    assert [i.name for i in items] == ["Light centric light linking", "Object centric light linking"]


def test_light_centric_click_unlinks_and_links_again():
    cube, sphere, point, spot = _scene()
    wm = bpy.context.window_manager
    wm.allset_lle_mode = 'LIGHT'
    bpy.ops.allset.lle_pick(name=spot.name)                  # highlight the spot light
    assert lle.highlighted(wm) == [spot.name]
    assert lle.right_state(bpy.context, cube) and lle.right_state(bpy.context, sphere)
    assert bpy.ops.allset.lle_toggle(name=cube.name) == {'FINISHED'}     # linked -> unlinked
    assert _reached(spot) == [sphere.name] and _reached(point) == sorted([cube.name, sphere.name])
    assert not lle.right_state(bpy.context, cube)
    bpy.ops.allset.lle_toggle(name=cube.name)                  # unlinked -> linked again
    assert _reached(spot) == sorted([cube.name, sphere.name])


def test_object_centric_click_toggles_a_light():
    cube, sphere, point, spot = _scene()
    wm = bpy.context.window_manager
    wm.allset_lle_mode = 'OBJECT'
    bpy.ops.allset.lle_pick(name=sphere.name)
    bpy.ops.allset.lle_toggle(name=point.name)
    assert _reached(point) == [cube.name] and _reached(spot) == sorted([cube.name, sphere.name])
    bpy.ops.allset.lle_toggle(name=point.name)
    assert _reached(point) == sorted([cube.name, sphere.name])


def test_only_included_light_keeps_its_other_links():
    """A light set to reach only its Include entries (Blender's own Make Light Links): unlinking its last one
    leaves it reaching nothing, linking another adds an Include entry."""
    cube, sphere, point, spot = _scene()
    lls.set_link(point, cube, True)               # already reached: nothing to do
    assert point.light_linking.receiver_collection is None
    col = bpy.data.collections.new("only cube")
    col.objects.link(cube)
    col.collection_objects[0].light_linking.link_state = 'INCLUDE'
    point.light_linking.receiver_collection = col
    assert _reached(point) == [cube.name]
    candidates = lle.objects(bpy.context.scene)
    lls.set_link(point, sphere, True, candidates=candidates)
    assert _reached(point) == sorted([cube.name, sphere.name])
    lls.set_link(point, sphere, False, candidates=candidates)
    lls.set_link(point, cube, False, candidates=candidates)         # the last Include entry
    assert _reached(point) == [], _reached(point)


def test_unlink_from_two_highlighted_lights():
    cube, sphere, point, spot = _scene()
    wm = bpy.context.window_manager
    wm.allset_lle_mode = 'LIGHT'
    lle.set_highlighted(wm, [point.name, spot.name])
    bpy.ops.allset.lle_toggle(name=sphere.name)
    assert _reached(point) == [cube.name] and _reached(spot) == [cube.name]


def test_no_highlight_does_nothing():
    cube, *_ = _scene()
    bpy.context.window_manager.allset_lle_mode = 'LIGHT'
    assert bpy.ops.allset.lle_toggle(name=cube.name) == {'CANCELLED'}


def test_one_undo_takes_a_click_back():
    cube, sphere, point, spot = _scene()
    wm = bpy.context.window_manager
    wm.allset_lle_mode = 'LIGHT'
    lle.set_highlighted(wm, [spot.name])
    names = spot.name, cube.name
    bpy.ops.ed.undo_push(message="before")
    bpy.ops.allset.lle_toggle('EXEC_DEFAULT', True, name=cube.name)     # True: an undo step like a click
    assert not lls.reaches(bpy.data.objects[names[0]], bpy.data.objects[names[1]])
    bpy.ops.ed.undo()
    assert lls.reaches(bpy.data.objects[names[0]], bpy.data.objects[names[1]])


def test_select_highlighted():
    cube, sphere, point, spot = _scene()
    wm = bpy.context.window_manager
    wm.allset_lle_mode = 'LIGHT'
    lle.set_highlighted(wm, [spot.name])
    bpy.ops.allset.lle_toggle(name=cube.name)
    bpy.ops.allset.lle_select_highlighted(side='LEFT')
    assert [o.name for o in bpy.context.selected_objects] == [spot.name]
    bpy.ops.allset.lle_select_highlighted(side='RIGHT')
    assert [o.name for o in bpy.context.selected_objects] == [sphere.name]


def _render(engine):
    """Brightness of the cube's top face and of the ground, seen from above, lit by the spot light only."""
    sc = bpy.context.scene
    sc.render.engine = engine
    if engine == 'CYCLES':
        sc.cycles.samples = 8
        sc.cycles.device = 'CPU'
    sc.render.resolution_x = sc.render.resolution_y = 48
    sc.render.resolution_percentage = 100
    path = os.path.join(tempfile.mkdtemp(), f"{engine}.png")
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path)
    px = img.pixels[:]
    w = img.size[0]
    v = sum(px[(24 * w + 24) * 4:(24 * w + 24) * 4 + 3]) / 3
    bpy.data.images.remove(img)
    return v


def test_links_render_in_eevee_and_cycles_and_are_saved():
    cube, sphere, point, spot = _scene()
    bpy.data.objects.remove(sphere)
    bpy.data.objects.remove(point)
    sc = bpy.context.scene
    sc.world = sc.world or bpy.data.worlds.new("World")
    sc.world.color = (0, 0, 0)
    spot.location = (0, 0, 10 * cube.dimensions.z)
    spot.rotation_euler = (0, 0, 0)
    spot.data.energy = 5000 * max(1.0, cube.dimensions.z) ** 2
    spot.data.spot_size = 1.2
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    cam.location = (0, 0, 5 * cube.dimensions.z)
    sc.camera = cam
    lit = {e: _render(e) for e in ('BLENDER_EEVEE', 'CYCLES')}
    wm = bpy.context.window_manager
    wm.allset_lle_mode = 'LIGHT'
    lle.set_highlighted(wm, [spot.name])
    bpy.ops.allset.lle_toggle(name=cube.name)
    dark = {e: _render(e) for e in ('BLENDER_EEVEE', 'CYCLES')}
    for e in lit:
        assert dark[e] < 0.5 * lit[e], (e, lit[e], dark[e])
    path = os.path.join(tempfile.mkdtemp(), "links.blend")
    names = spot.name, cube.name
    bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
    bpy.ops.wm.open_mainfile(filepath=path)
    sc = bpy.context.scene
    assert not lls.reaches(sc.objects[names[0]], sc.objects[names[1]]), "the saved file keeps the unlink"
