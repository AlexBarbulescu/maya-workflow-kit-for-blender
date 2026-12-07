"""Issue #682: the Layer Editor's two create buttons have their own tooltips, like Maya: Display tab "Create a new
layer" / "Create a new layer and assign selected objects", Anim tab "Create Empty Layer" / "Create Layer from
Selected"."""

from types import SimpleNamespace

import bpy


def _tip(cls_name, **props):
    cls = getattr(bpy.types, cls_name)
    return cls.description(bpy.context, SimpleNamespace(**props))


def test_display_tab_buttons():
    assert _tip("ALLSET_OT_layer_new", selected=False) == "Create a new layer"
    assert _tip("ALLSET_OT_layer_new", selected=True) == "Create a new layer and assign selected objects"


def test_anim_tab_buttons():
    assert _tip("ALLSET_OT_anim_layer_create", from_selected=False) == "Create Empty Layer"
    assert _tip("ALLSET_OT_anim_layer_create", from_selected=True) == "Create Layer from Selected"
