# Release notes 0.30.0 (GitHub release)

Text for the GitHub release of v0.30.0. Full list: the 0.30.0 section of `CHANGELOG.md`.

---

**0.30.0 — Smooth Linear, Target Weld, hotbox zone menus and snapping on the extrude manipulator** (Blender 5.2 LTS and 5.3)

Hello everyone. This version answers the reports that came in after 0.29.1: Target Weld, the Maya | Blender switch,
marking menus in the hotbox, IK on a straight chain, the UV Editor's component keys, snapping on the extrude
manipulator, a Mirror error and constraints in referenced rigs. It also makes more greyed-out rows of the modeling
nodes work: Smooth's Linear method and Smooth UVs, Bevel's Force Parallel and Mirror Plane Center. While fixing them
we checked the same features in their other modes and handles and fixed what we found there too. Thank you for every
report behind them.

Install it over 0.29.1 (or 0.8.0 – 0.29.0) as usual; shelves, hotkeys, scenes and the kit's settings are kept.
(Removing the kit before installing deletes them: use Export Settings first.)
Supported: Blender 5.2 LTS and 5.3. Other versions are not tested: the extension still installs on Blender 5.0 and
5.1, but they may have problems. For Blender 4.5 LTS keep using 0.6.2.

## Modeling

- **Smooth: Method Linear (#658):** the Smooth option window has Add divisions Exponentially / Linearly; Subdivision
  Levels, Divisions Per Edge, Push Strength and Roundness change the result from the In-View Editor, Channel Box and
  Attribute Editor.
- **Smooth UVs, Keep Map Borders and Keep Border (#658):** Smooth UVs (off at first) smooths the UVs like the points,
  keeping or sliding map borders as set.
- **Bevel: Force Parallel (#658):** the band sides run parallel to the bevelled edges; with Chamfer off, round
  corners are matched point by point.
- **Mirror Plane Center (#658):** its value on the mirror axis moves the mirror plane like Offset.
- **Mirror no longer fails (#712):** with Cut Geometry on, a Direction, Axis or plane position that cuts the whole
  mesh away (or puts the plane on a face) is a valid result instead of a Python error; turning the value back
  mirrors it again.
- **No more red insides or white materials in the Maya layout (#714, #716, #717):** the views start with Two Sided
  Lighting on again, as in 0.28, so the inside of an open mesh and textured objects show their own shading and
  colours instead of the Face Orientation colour, under every theme. Lighting > Two Sided Lighting off still marks the
  faces that point away from the camera.
- **Duplicating a group keeps its children in place (#715):** Duplicate, Duplicate Special and Duplicate with
  Transform on a group or locator away from the origin, turned or scaled no longer scatter the copies of its children.
- **Extruding again after a distance-0 extrusion (#713):** every selected face moves together, also when some of
  their points sit at the same place as others; before, only some moved and left stretched faces and loose edges.
  The same holds for Extrude along a curve and for `cmds.polyExtrudeFacet`.
- **Target Weld (#704):** a middle-button drag merges the two components half-way between them. Preserve UVs is off by
  default; off, the UVs stay where they are and merged vertices that share a UV shell take the average of their UVs.

## Snapping

- **Extrude manipulator (#711):** its translate arrows and plane handles (also for edge extrusions, Duplicate Face,
  Extract and Transform Component) snap like the Move manipulator: grid (X), curve (C), point (V) and step (J), from
  the Status Line or keys held before or pressed during the drag.
- **Around it (#711):** the Mirror manipulator's arrow and the Smart Extrude move arrow snap the same way. Step
  snapping on these handles follows J only. The Universal Manipulator's centre arrows snap to points and curves, not
  to the grid.
- **Grid snapping follows the Maya grid (#718):** Snap to grids and X land on the grid's finest lines (Grid lines
  every / Subdivisions), also after Grid Options, the Preferences' Linear unit or the scene units changed them.

## Marking menus and hotbox

- **Zone menus per mouse button (#706):** in the Marking Menu Editor, a marking menu of your own can be used in a
  hotbox zone (North, South, East, West or Center) with the mouse buttons you pick.
- **The hotbox stays up (#707):** with Space still held, the hotbox stays under a menu opened from it and is still
  there when that menu closes, so the next menu opens without pressing Space again.

## Rigging and animation

- **IK on a straight chain (#708):** making an IK handle on a perfectly straight chain of 3 or more bones no longer
  rolls the start joint a quarter turn (which twisted the bound skin); the chain only turns toward the handle when it
  moves.
- **Referenced rigs keep their constraints (#667):** joints with orient, point, parent or scale constraints follow the
  referenced targets, and IK handles follow their Pole Vector targets, right after Create Reference, after saving and
  opening the scene again, and after Reload. A reference made with an earlier version picks this up when it is
  created again (Replace Reference or a new Create Reference).

## UV Editor

- **Component keys you set before updating (#709, #710):** keys given to the vertex, edge, face and UV component
  commands in the Hotkey Editor before the UV Editor had its own items now work there too, from Object Mode as well.
- **Sharp grid lines at 100 % display scaling:** the 1 px grid lines are drawn on whole pixels instead of half-dark
  over two pixel rows, and far from 0-1 when zoomed out they stay on their UV values.

## Windows and layout

- **Maya | Blender switch (#705):** switching back to Maya shows the Maya workspace you left (UV Editing, Animation,
  ...), and the Status Line and Shelf rows stay after the switch instead of turning into empty Image Editors.
- **Time Slider bookmarks at 100 % display scaling:** with bookmarks the ruler starts under the border with the area
  above, so a click, Ctrl + double-click or Ctrl + drag works anywhere on a bookmark's coloured bar (before, only its
  lowest row took one at UI scale 1.0).
- **Ctrl+X tooltip (#703):** the Japanese and Chinese tooltip shows its mesh edit mode line as in English.
- **Hypershade Select Objects with Material (#719):** a mesh that uses the material on only some faces gets those
  faces selected, ready for Isolate Select; objects that use it everywhere are selected as objects.

## Contributors

No pull requests were merged or ported in this version.

## Thank you

Thank you, truly. Every fix in this version started with someone who took the time to report a problem:

- @sitrarasansittu981-ux: Ctrl+X in mesh edit mode, whose Japanese and Chinese tooltip now says so too (#703).
- @skilarmbabcock: Target Weld's missing middle-button merge to the center and its UVs (#704).
- @spoialastefandaniel-blip: the Maya workspace that wasn't remembered and the extra editors above the viewport after
  a Maya | Blender switch (#705).
- @Nichosen: marking menus per mouse button in the hotbox and the hotbox going away after its menus (#706, #707).
- @zzador: the IK chain that twisted as soon as its handle was made (#708).
- @envwarby: the UV Editor's component keys after remapping and from Object Mode (#709, #710), and the extrude
  manipulator ignoring snapping (#711).
- @Scorpy-laz: the Python error from Mirror (#712) and the materials that all turned white in the Maya layout (#714).
- @psokk: grid snapping that did not land on the drawn grid (#718) and Select Objects with Material that selected only
  the object, not the faces using the material (#719).
- @thegamingcro: the copies of a group's children landing in the wrong place (#715).
- @dylanpearson004-coder: the faces left behind when extruding selected faces again (#713), and the red inside of an
  open mesh and the red on textured objects (#716, #717).
- @AlEuf01: constraints and Pole Vectors that stopped following in a referenced rig (#667).

Please keep telling us what breaks or feels off in real work: an issue or a Discussion post is always welcome, and
every one is read with thanks.
