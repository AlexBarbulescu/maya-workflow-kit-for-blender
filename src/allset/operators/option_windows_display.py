# SPDX-License-Identifier: GPL-3.0-or-later
"""#101: Maya option windows of the Display menu: Display > Grid ❒ = Maya's Grid Options.

Same spec as operators/option_windows_spec.py (``F`` fields, ``Window`` = one ``allset.opt_<key>`` operator;
option_windows._extend appends ``WINDOWS``). Labels, kinds and buttons follow Maya's Grid Options;
defaults: grid size 12, spacing 5, divisions 5,
grid / axis / highlight colour = index 2 = 0.25 grey.

Maya keeps grid options per user, so the kit
keeps them where every option window keeps its values: the add-on preference ``option_settings`` (key
"grid_options"). ui/maya_grid.py draws from ``grid_settings()`` = the applied values over the defaults.
Colours: Maya picks them on its 31-entry colour index slider; Blender has a colour picker, with
index 2 grey (#404040) as the default. Grid numbers are not drawn by the kit (hidden by default).
"""

import json

import bpy
from bpy.props import FloatVectorProperty

from .option_windows import F, Window

KEY = "grid_options"
MAYA_GREY = (0.25, 0.25, 0.25)       # grey 0.25, the default of every grid colour


class FColor(F):
    """A colour (Maya: a colour index slider): display-space RGB, drawn as is like the grid lines."""

    def __init__(self, name, label, default=MAYA_GREY):
        super().__init__(name, label, "vec3color", default)

    def prop(self):
        return FloatVectorProperty(name=self.label.rstrip(":"), default=self.default, size=3, subtype='COLOR_GAMMA',
                                   min=0.0, max=1.0)


def _cm_shown():
    """Scene display units per centimetre: Grid Options keeps its lengths in cm (the grid keeps its size when a
    file or ``currentUnit`` brings another linear unit, like Maya; the Preferences window's Linear keeps the numbers
    instead, ``keep_grid_numbers``) and shows them in the scene's unit (a metre file reads 0.12 / 0.05)."""
    from . import units
    scene = bpy.context.scene
    return units.cm_unit(scene) / units.maya_unit(scene) if scene is not None else 1.0


class FCm(F):
    """A grid length kept in centimetres, shown in the scene's linear unit."""

    shown_factor = staticmethod(_cm_shown)


FIELDS = [
    # Size
    FCm("size", "Length and width:", "float", 12.0, lo=0.0001, hi=100000.0),
    FCm("spacing", "Grid lines every:", "float", 5.0, lo=0.0001, hi=100000.0),
    F("divisions", "Subdivisions:", "int", 5, lo=1, hi=20),
    # Color
    FColor("axis_color", "Axes:"),
    FColor("line_color", "Grid lines & numbers:"),
    FColor("division_color", "Subdivision lines:"),
    # Display
    F("show_axes", "Display:", "bool", True, text="Axes"),
    F("thick_axes", "", "bool", True, text="Thicker line for axes"),
    F("show_lines", "", "bool", True, text="Grid lines"),
    F("show_divisions", "", "bool", True, text="Subdivision lines"),
]


def _run_grid(context, v):
    """Apply = the grid redraws with the window's values (execute / Apply stored them first). Maya's Apply doesn't
    turn a hidden grid on (the values only change how the grid looks, Display > Grid shows / hides it)."""
    _CACHE.clear()
    from . import units
    units.sync_grid(context.scene)              # grid snapping follows the new lines (#718)
    wm = context.window_manager
    for win in wm.windows if wm else ():
        for area in win.screen.areas:
            if area.type == 'VIEW_3D':
                area.tag_redraw()
    return {'FINISHED'}


# --- Display > Toggle Show/Hide ❒ ----------------------------------------------------------------------
# Maya "Toggle Visibility Options": First Selection: Independent (default, stored 1) / Dependent (2); buttons
# Apply and Close / Apply / Close. The plain
# click and h run with the saved value (operators/visibility.toggle_dependent).
TOGGLE_KEY = "toggle_show_hide"


def _run_toggle(context, v):
    return bpy.ops.allset.visibility('EXEC_DEFAULT', action='TOGGLE',
                                     behaviour='DEPENDENT' if v["first_selection"] == "Dependent" else 'INDEPENDENT')


WINDOWS = [
    Window(TOGGLE_KEY, "Toggle Visibility Options", "Apply and Close", None, [
        F("first_selection", "First Selection:", "enum", "Independent", items=("Independent", "Dependent"))],
        _run_toggle, paths=("Display/Toggle Show/Hide",)),
    Window(KEY, "Grid Options", "Apply and Close", None, FIELDS, _run_grid, paths=("Display/Grid",),
           missing=("Perspective grid numbers: Hide / On Axes / Along Edge (default Hide)",
                    "Orthographic grid numbers: Hide / On Axes / Along Edge (default Hide)"),
           click_saved=False),
]


# --- the applied values (read by ui/maya_grid.py every draw) ----------------------------------------

def defaults():
    return {f.name: f.default for f in FIELDS}


_CACHE = {}


def grid_settings():
    """Maya grid options (lengths in centimetres): the applied ones over the defaults (cached on the stored text)."""
    from .. import preferences
    try:
        raw = preferences.get().option_settings or ""
    except (KeyError, AttributeError):
        raw = ""
    hit = _CACHE.get("raw")
    if hit is not None and hit == raw:
        return _CACHE["values"]
    values = defaults()
    try:
        saved = json.loads(raw).get(KEY) if raw else None
    except ValueError:
        saved = None
    for k, val in (saved or {}).items():
        if k in values:
            values[k] = tuple(val) if isinstance(values[k], tuple) else type(values[k])(val)
    _CACHE["raw"], _CACHE["values"] = raw, values
    return values


def keep_grid_numbers(unit_before, unit_after):
    """A new Linear working unit set in the Preferences window keeps the grid's numbers, like Maya: Length and width
    12 / Grid lines every 5 in centimetres become 12 / 5 in metres (the grid grows with the unit). A file that
    comes with another unit keeps the grid's size instead (``grid_settings`` stays in centimetres)."""
    from . import option_windows, units
    before, after = units._LENGTH_M.get(unit_before), units._LENGTH_M.get(unit_after)
    if not before or not after or before == after:
        return
    ratio = after / before
    now = grid_settings()
    option_windows.store(KEY, {**(option_windows.saved(KEY) or {}),
                               "size": now["size"] * ratio, "spacing": now["spacing"] * ratio})
    _CACHE.clear()
    units.sync_grid()                           # grid snapping follows the grown grid (#718)
