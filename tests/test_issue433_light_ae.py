"""#433, #638: the light tabs of the Attribute Editor end with a Renderer section with the render engine's own light
settings (colour temperature, Exposure, Normalize, Radius / Soft Falloff / Spread, ray visibility, EEVEE's Influence,
Cycles' Max Bounces ... and Light Group). Every row keeps its place in both engines; a row the current engine doesn't
use is greyed with the engine's name. Emit Diffuse / Emit Specular switch the light's Diffuse / Glossy rays, which both
engines render."""

import os
import tempfile
from importlib import import_module

import bpy

import kit

ae_layout = import_module(kit.MODULE + ".ui.ae_layout")
ae_rows = import_module(kit.MODULE + ".ui.ae_rows")

COMMON = {"use_temperature", "temperature", "exposure", "normalize"}
SHAPE = {"POINT": {"shadow_soft_size", "use_soft_falloff"}, "SUN": set(),
         "SPOT": {"shadow_soft_size", "use_soft_falloff"}, "AREA": {"spread", "cycles.is_portal"}}
SUBS = {
    "Ray Visibility": {"visible_camera", "visible_transmission", "visible_volume_scatter"},
    "Influence": {"diffuse_factor", "specular_factor", "transmission_factor", "volume_factor"},
    "Light Paths": {"cycles.max_bounces", "cycles.use_multiple_importance_sampling", "cycles.is_caustics_light"},
}
EEVEE_ONLY = SUBS["Influence"]
CYCLES_ONLY = SUBS["Light Paths"] | {"spread", "cycles.is_portal"}


def _inner(row):
    return row[2] if row[0] == "engine" else row


def _paths(sec):
    return {_inner(r)[2] for r in sec.rows if _inner(r)[0] == "prop"}


def _section(kind, name):
    sections, _t = ae_layout.BY_KIND[kind]
    return next((sec for _d, sec in ae_layout.walk(sections) if sec.name == name), None)


def test_renderer_section_rows():
    for kind, shape in SHAPE.items():
        sections, _t = ae_layout.BY_KIND[kind]
        sec = _section(kind, "Renderer")
        assert sec is sections[-1] and not sec.open, kind       # last, closed until opened
        assert "Cycles" not in {s.name for _d, s in ae_layout.walk(sections)}, kind
        want = COMMON | shape
        if kind == "AREA":      # an area light's Normalize sits in its Maya section after Decay, like Maya's
            want = want - {"normalize"}
            main = _section(kind, "Area Light Attributes")
            assert main.rows[-1] == ("prop", "data", "normalize", "Normalize"), main.rows
        assert _paths(sec) == want, (kind, sorted(_paths(sec) ^ want))
        assert [s.name for s in sec.subs] == list(SUBS), kind
        for sub in sec.subs:
            assert _paths(sub) == SUBS[sub.name], (kind, sub.name)
        assert ("draw", "light_group") in sec.subs[-1].rows
        for _d, s in ae_layout.walk([sec]):
            for row in s.rows:
                attr = _inner(row)[2] if _inner(row)[0] == "prop" else None
                engines = row[1] if row[0] == "engine" else None
                if attr in EEVEE_ONLY:
                    assert engines == {'BLENDER_EEVEE'}, (kind, row)
                elif attr in CYCLES_ONLY:
                    assert engines == {'CYCLES'}, (kind, row)
                else:
                    assert engines is None, (kind, row)


def test_emit_rows_are_the_light_rays():
    for kind in SHAPE:
        main = ae_layout.BY_KIND[kind][0][0]
        assert ("prop", "ob", "visible_diffuse", "Emit Diffuse") in main.rows, kind
        assert ("prop", "ob", "visible_glossy", "Emit Specular") in main.rows, kind
        assert ("draw", "light_color") in main.rows, kind


def test_rows_reach_the_light_settings():
    for kind in SHAPE:
        light = bpy.data.lights.new(f"{kind.lower()}LightShape1", kind)
        ob = bpy.data.objects.new(f"{kind.lower()}Light1", light)
        for _d, sec in ae_layout.walk([_section(kind, "Renderer")]):
            for row in sec.rows:
                row = _inner(row)
                if row[0] != "prop":
                    continue
                owner, attr = ae_rows.resolve(ob if row[1] == "ob" else light, row[2])
                assert owner is not None and hasattr(owner, attr), (kind, row)
        owner, attr = ae_rows.resolve(light, "cycles.max_bounces")
        setattr(owner, attr, 7)
        assert light.cycles.max_bounces == 7, kind


class _Rec:
    def __init__(self, log=None):
        object.__setattr__(self, "log", [] if log is None else log)

    def __getattr__(self, name):
        def call(*args, **kw):
            self.log.append((name, args, kw))
            if name == "operator":
                return _Rec(self.log)
            return _Rec(self.log)
        return call

    def __setattr__(self, name, value):
        self.log.append(("set", name, value))


def _draw(ob, rows):
    rec = _Rec()
    for row in rows:
        ae_rows.draw_row(rec, bpy.context, ob, ob.data, row)
    texts = [e[2].get("text") for e in rec.log if e[0] in ("prop", "prop_search")]
    greyed = any(e[0] == "set" and e[1] == "active" and e[2] is False for e in rec.log)
    return texts, greyed


def _light_ob(kind='POINT'):
    light = bpy.data.lights.new("pointLightShape1", kind)
    ob = bpy.data.objects.new("pointLight1", light)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def test_rows_grey_by_engine():
    ob = _light_ob()
    sc = bpy.context.scene
    influence = _section("POINT", "Influence").rows
    paths = _section("POINT", "Light Paths").rows
    sc.render.engine = 'BLENDER_EEVEE'
    texts, greyed = _draw(ob, influence)
    assert texts == ["Diffuse", "Glossy", "Transmission", "Volume Scatter"] and not greyed, texts
    texts, greyed = _draw(ob, paths)
    assert greyed and all(t.endswith(" (Cycles)") for t in texts), texts
    assert texts[-1] == "Light Group (Cycles)", texts
    sc.render.engine = 'CYCLES'
    texts, greyed = _draw(ob, influence)
    assert greyed and all(t.endswith(" (EEVEE)") for t in texts), texts
    texts, greyed = _draw(ob, paths)
    assert texts == ["Max Bounces", "Multiple Importance", "Shadow Caustics", "Light Group"] and not greyed, texts


def test_color_row_keeps_its_label_with_temperature():
    ob = _light_ob()
    assert _draw(ob, [("draw", "light_color")])[0] == ["Color"]
    ob.data.use_temperature = True
    assert _draw(ob, [("draw", "light_color")])[0] == ["Color"]
    assert tuple(ob.data.color) == (1.0, 1.0, 1.0), "drawing writes nothing"


def _render(engine):
    """Mean brightness of a small render of a grey plane lit by the one area light."""
    sc = bpy.context.scene
    sc.render.engine = engine
    if engine == 'CYCLES':
        sc.cycles.samples = 8
        sc.cycles.device = 'CPU'
    sc.render.resolution_x = sc.render.resolution_y = 32
    sc.render.resolution_percentage = 100
    path = os.path.join(tempfile.mkdtemp(), f"{engine}.png")
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path)
    px = img.pixels[:]
    v = sum(px[i] for i in range(0, len(px), 4)) / (len(px) / 4)
    bpy.data.images.remove(img)
    return v


def test_emit_diffuse_off_darkens_both_engines():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    sc = bpy.context.scene
    sc.world = sc.world or bpy.data.worlds.new("World")
    sc.world.color = (0, 0, 0)
    bpy.ops.mesh.primitive_plane_add(size=10)
    light = bpy.data.lights.new("areaLightShape1", 'AREA')
    light.energy = 500
    lob = bpy.data.objects.new("areaLight1", light)
    sc.collection.objects.link(lob)
    lob.location = (0, 0, 2)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    cam.location = (0, 0, 8)
    sc.camera = cam
    on = {e: _render(e) for e in ('BLENDER_EEVEE', 'CYCLES')}
    main = ae_layout.BY_KIND["AREA"][0][0]
    row = next(r for r in main.rows if r[0] == "prop" and r[3] == "Emit Diffuse")
    owner, attr = ae_rows.resolve(lob, row[2])
    setattr(owner, attr, False)                         # what the row's checkbox does
    off = {e: _render(e) for e in ('BLENDER_EEVEE', 'CYCLES')}
    for e in on:
        assert off[e] < 0.5 * on[e], (e, on[e], off[e])


def test_spot_light_radius_under_raytrace_like_point():
    """A spot light's Light Radius sits under Shadows > Raytrace Shadow Attributes, like a point light's."""
    for kind in ("POINT", "SPOT"):
        sub = _section(kind, "Raytrace Shadow Attributes")
        assert sub is not None and _paths(sub) == {"shadow_soft_size"}, kind


def test_spot_rows_in_maya_order_with_maya_angles():
    """Spot Light Attributes ends Decay Rate, Cone Angle, Penumbra Angle, Dropoff, like Maya; the angles are Maya's
    (the same values as the Channel Box's), written through to Blender's spot Size and Blend."""
    import math
    main = _section("SPOT", "Spot Light Attributes")
    tail = [r[1] if r[0] == "missing" else _inner(r)[3] for r in main.rows[-4:]]
    assert tail == ["Decay Rate", "Cone Angle", "Penumbra Angle", "Dropoff"], tail
    data = bpy.data.lights.new("spot433", 'SPOT')
    data.allset_cone_angle = 40.0
    data.allset_penumbra_angle = 5.0
    assert abs(math.degrees(data.spot_size) - 50.0) < 1e-3 and abs(data.spot_blend - 0.2) < 1e-4
    assert abs(data.allset_cone_angle - 40.0) < 1e-3 and abs(data.allset_penumbra_angle - 5.0) < 1e-3
    data.allset_penumbra_angle = -4.0
    assert abs(math.degrees(data.spot_size) - 40.0) < 1e-3 and abs(data.allset_penumbra_angle + 4.0) < 1e-3
