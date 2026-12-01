# Release notes 0.27.0 (GitHub release)

Text for the GitHub release of v0.27.0. Full list: the 0.27.0 section of `CHANGELOG.md`.

---

**0.27.0 — Mirror with its node, Transfer Attributes options, snapping during a Move drag** (Blender 5.2 LTS and 5.3)

Hello everyone. This version is mostly your reports: Mirror now behaves like Maya's from the menu to the manipulator,
Transfer Attributes gets every option, and the Move manipulator snaps when you press V, X or J in the middle of a
drag. There are also new panel layouts, a Maya-like normals display and a long list of fixes. Thank you for every
report, video and pull request behind them.

Install it over 0.26.0 (or 0.8.0 – 0.25.0) as usual; shelves, hotkeys, scenes and the kit's settings are kept.
(Removing the kit before installing deletes them: use Export Settings first.)
Supported: Blender 5.2 LTS and 5.3. Other versions are not tested: the extension still installs on Blender 5.0 and
5.1, but they may have problems. For Blender 4.5 LTS keep using 0.6.2.

## Modeling

- **Mesh > Mirror keeps a polyMirror node (#600):** with Combine with original on, the mirror shows its In-View Editor
  and manipulator; Cut Geometry, Axis Position, Offset (also by dragging the arrow), Axis, Direction, Border, Merge
  Threshold, Smoothing Angle and Flip UVs change the result live and are in the Channel Box INPUTS. Geometry Type
  Copy / Instance / Flip work, and Axis Position Object mirrors along a rotated object's own axis.
- **Mesh > Transfer Attributes, every option (#554):** several sources, Mirroring, Flip UVs, Color borders, Sample space
  Local, Component and Topology.
- **Ctrl+middle-drag on edges or faces (#552)** pushes a shared vertex further along the normals, so the moved part
  keeps its offset.
- **Smooth Mesh Preview (#588)** has the same shape as in Maya, and 3 draws the components on the smooth surface.
- **Mesh Display normals (#592, thanks to @AlexBarbulescu):** Face / Vertex Normals draw outside Edit Mode and stay on
  each mesh (Limit to Selected works), Two Sided Lighting, Set to Face and Average across meshes.
- **Bevel corners (#213)** where three or more bevelled edges meet close with a patch of quads.
- **Extrude (face) node rows (#560)** show Translate / Rotate / Scale and the Local values in the Channel Box and the
  Attribute Editor; a second Shift+click on a picked face edge takes only the edge off (#546).

## Manipulator and navigation

- **Snap keys during a Move drag (#597):** V, X, C or J pressed after the drag started snaps from then on; V goes to
  the vertex nearest the mouse however far it is.
- **No long axis line across the view (#601)** while dragging the Move manipulator.
- **Handles over components (#591):** a plane handle over a face takes the press, and a click on a handle selects
  nothing under it. A middle press on a handle makes it the active handle (#581).
- **Alt+mouse navigation with every select tool (#399)**, also when another add-on put an Alt+mouse key in a tool's
  keymap; Paint Skin Weights' Selection masking buttons choose their tool.
- **Marking menu flicks (#585, #586, #587):** a quick flick runs exactly the item in its direction.
- **A new skeleton's origin is its root joint**, so its manipulator and pivot sit there.

## Panels, editors and scenes

- **Panels > Layouts and Saved Layouts (#596):** pane arrangements, Previous / Next Arrangement and the named layouts;
  ones with the Hypergraph, Hypershade or Render View open them beside the panes. The image plane gets image
  sequences, and an image plane with no image gets its Attribute Editor tab with a file button (#589).
- **Units (#590):** the grid, view clipping and new cameras keep their size in metre, millimetre or inch scenes, and
  Grid Options shows the scene's unit.
- **Startup cameras (#564):** undo of a Channel Box edit sets only that channel back; a view turned to top / front /
  side / persp shows that camera.
- **Graph Editor:** a click on a curve line picks the whole curve (#593); tangent handles stay when the editor is
  docked, torn off or copied (#595).
- **UV Editor:** Unfold flattens a shell in its true shape and Optimize ends in Maya's shape (#521); shell borders no
  longer flicker after undo (#584); selected UVs and the manipulator stay visible over the shell borders (#594).
- **Shelf buttons that open an editor (#599)** open it even when it is not open yet.

## Contributors

- @AlexBarbulescu — PR #592: Mesh Display normals (object-mode display, Two Sided Lighting, Set to Face, Average
  across meshes). Thank you for the work and the care in it.

## Thank you

Thank you, truly. Every fix in this version started with someone who took the time to report a problem or share an
idea, and the kit only gets closer to Maya because you tell us where it falls short. Thank you, every one of you:

- @envwarby: the middle press on a handle (#581), flickering shell borders (#584), quick marking menu flicks (#585,
  #586, #587), border lines over UVs and gizmos (#594) and the axis line during a move (#601).
- @GUYVERZERO: the Mirror options (#600).
- @DekaKirin65: vertex snapping during an axis move (#597).
- @Sddtx: Transfer Attributes options (#554).
- @ganesh2004jadhav-boop: scale from normals with Ctrl+middle-drag (#552).
- @Flam7e: the Extrude Local button (#560) and Maya-like subdivisions (#588).
- @JinxSwe: the edge toggle on picked faces (#546).
- @Nichosen: the startup cameras' attributes in the view (#564).
- @AlEuf01: navigation while painting weights (#399).
- @DAI3rd: assigning an image to an empty image plane (#589).
- @xishan2126: the grid and view clipping in other units (#590).
- @JackmanoOTP: the two-axis handles of Scale and Move (#591).
- @Scorpy-laz: adding keys on channels (#593).
- @MarvinHrn: Graph Editor handles that disappeared (#595).
- @Rickamykazy1: the image plane and the split views (#596).
- @skybluerob: the Hypershade in a custom menu bar (#599).

There is still a lot to improve, and your reports are what move it forward. Please keep telling us what breaks or
feels off in real work: an issue or a Discussion post is always welcome, and every one is read with thanks.
