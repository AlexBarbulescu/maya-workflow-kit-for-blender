# Release notes 0.27.2 (GitHub release)

Text for the GitHub release of v0.27.2. Full list: the 0.27.2 section of `CHANGELOG.md`.

---

**0.27.2 — Pivots, snap keys, edge selection and the In-View Editor** (Blender 5.2 LTS and 5.3)

Hello everyone. This version is the reports that came in after 0.27.1: the custom pivot, snap keys late in a drag,
the axis line of middle drags, the component wire, the UV Editor's last face, Shift+double-click on edges, joints with
driven keys and the In-View Editor's configure menu. While fixing them we checked the same features in their other
modes and editors and fixed what we found there too. Thank you for every report behind them.

Install it over 0.27.1 (or 0.8.0 – 0.27.0) as usual; shelves, hotkeys, scenes and the kit's settings are kept.
(Removing the kit before installing deletes them: use Export Settings first.)
Supported: Blender 5.2 LTS and 5.3. Other versions are not tested: the extension still installs on Blender 5.0 and
5.1, but they may have problems. For Blender 4.5 LTS keep using 0.6.2.

## Pivot and manipulators

- **Custom pivot snaps to any mesh (#610):** while D / Insert edits the pivot, a click on a vertex, edge or face of
  any visible mesh puts the pivot there, press and drag slides it over the meshes (one undo step, Esc doesn't stop
  it), and the picked axes are Maya's. Ctrl+Z takes a pivot edit back (#648); with the Select tool D selects as usual
  (#640); undo while a hold key is down no longer leaves it on (#639).
- **D / Insert for curves, lattices and the UV Editor (#641):** the pivot of curve and surface CVs and lattice points
  is edited like mesh components, and in the UV Editor D / Insert edit the UV manipulator's pivot. UV Toolkit Pivot
  with Rotate and Scale works with Pixel Coordinates off (#649).
- **Snap keys at any moment of a drag (#622, #634, #643):** X / C / V / J pressed or let go during a Move, Scale or
  UV manipulator drag snap or stop at once, as often as you like, also with your own hotkeys.
- **No axis line across the view (#623, #632, #646):** Shift + middle drags, Rotate rings and the drags on curves,
  lattices and joints draw only the manipulator; joints get the Maya manipulator.
- **More:** Move and Scale drags keep the rotation numbers (#633); UV Editor Shift + middle drag (#642) and a Scale
  drag by the drag length (#644).

## Selection and display

- **Shift+double-click on edges (#628, #647):** a parallel edge across the quads selects the ring between them, the
  neighbouring edge the whole loop or ring, a second border edge the border between them; in the UV Editor a
  double-click on a border edge picks just that edge.
- **Thin component-mode wire (#624):** one pixel, like the object-mode wire; Shading > Smooth Wireframe works (#636).
- **UV Editor faces (#621):** every selected face has the same orange stipple, with no grey last face.
- **No band on the last edge picked (#637)** in edge mode.

## Graph Editor

- **Joints with driven keys (#630)** are listed under their own names, and driven-key curves are drawn in the graph.
- **Edit driven-key curves (#635, #645):** pick, move, scale, turn tangents, set infinity, delete, frame, copy and
  paste their keys like other keys.

## In-View Editor and modeling

- **Configure menu (#631):** the ≡ icon on every In-View Editor box: Copy / Paste Attributes, Size, Layout Reset and
  the node's attributes to show as rows; a right click on a row moves, removes or resets it. The rows and the size
  are kept per node type.
- **Maya's rows and boxes (#650, #651, #652):** each node shows Maya's rows in Maya's order; Smooth, Add Divisions,
  Bridge, Merge, Wedge, Edit Edge Flow, Circularize, Chamfer Vertices, Extract, Reduce and Remesh show a box, Edit
  Mesh > Transform and some primitives none. Bevel has Mitering and Miter Along.
- **Row drag like Maya (#653):** the rate per pixel and the value's limits.
- **Attributes that were greyed out (#655):** Extrude and Duplicate Pivot, Local Direction and Smoothing Angle; Smooth
  Keep Hard Edge and Keep Selection Border; Add Divisions U / V, Mode, Subd Method and Size; Bevel Subdivide Ngons and
  Merge Vertices; Height Baseline and Create UVs on more primitives.
- **Fixes:** Add Divisions with Divisions 2 or more (#657), Local Translate X / Y in a curved extrusion (#656), Bevel
  with Segments 2 or more (#650).

## Contributors

No pull requests were merged or ported in this version.

## Thank you

Thank you, truly. Every fix in this version started with someone who took the time to report a problem, and the kit
only gets closer to Maya because you tell us where it falls short. Thank you, every one of you:

- @GUYVERZERO: the custom pivot not working as it should (#610).
- @envwarby: the grey last face in the UV Editor (#621), snap keys pressed late in a drag (#622), the axis line in
  middle drags (#623) and the thick component-mode wire (#624).
- @Sddtx: edge double-click selection unlike Maya's (#628).
- @AlEuf01: joints with driven keys shown as the armature in the Graph Editor (#630).
- @Xanonblade: pinning more values in the Extrude and other In-View Editor boxes (#631).

There is still a lot to improve, and your reports are what move it forward. Please keep telling us what breaks or
feels off in real work: an issue or a Discussion post is always welcome, and every one is read with thanks.
