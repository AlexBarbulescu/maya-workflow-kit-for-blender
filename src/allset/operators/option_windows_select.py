# SPDX-License-Identifier: GPL-3.0-or-later
"""Maya option windows of Select > Contiguous Edges ❒ (also the Ctrl+RMB marking menu's To Contiguous Edges ❒) and
Select > Similar ❒.

Same spec as operators/option_windows_spec.py (``F`` fields, ``Window`` = one ``allset.opt_<key>`` operator;
option_windows._extend appends ``WINDOWS``). Title, labels, buttons and default values match Maya's window:
Maximum 2D angle 30 and Maximum 3D angle 90 (0 - 180), Limit number of edges selected off, Edges either side 10
(greyed while the limit is off). Select Similar Options: Similarity Tolerance 0.0010. Buttons Select / Apply / Close.
"""

import bpy

from .option_windows import F, Window


def _run_contiguous(context, v):
    return bpy.ops.allset.select_loops('EXEC_DEFAULT', ring=False, contiguous=True, max_2d=v["max_2d"],
                                       max_3d=v["max_3d"], limit=v["limit"], either_side=v["either_side"])


def _run_similar(context, v):
    if context.mode != 'EDIT_MESH':      # objects: the same type, like the menu item (the tolerance is for components)
        return bpy.ops.object.select_grouped('EXEC_DEFAULT', type='TYPE')
    return bpy.ops.allset.select_similar('EXEC_DEFAULT', tolerance=v["tolerance"])


WINDOWS = [
    Window("contiguous_edges", "Select Contiguous Edges Options", "Select",
           ("allset.select_loops", {"contiguous": True}), [
               F("max_2d", "Maximum 2D angle:", "float", 30.0, lo=0.0, hi=180.0),
               F("max_3d", "Maximum 3D angle:", "float", 90.0, lo=0.0, hi=180.0),
               F("limit", "", "bool", False, text="Limit number of edges selected"),
               F("either_side", "Edges either side:", "int", 10, lo=1, hi=50)],
           _run_contiguous, paths=("Select/Contiguous Edges",),
           enabled=lambda v, name: name != "either_side" or v["limit"]),
    Window("select_similar", "Select Similar Options", "Select", ("allset.select_similar", {}), [
               F("tolerance", "Similarity Tolerance:", "float", 0.001, lo=0.0, hi=1.0)],
           _run_similar, paths=("Select/Similar",)),
]
