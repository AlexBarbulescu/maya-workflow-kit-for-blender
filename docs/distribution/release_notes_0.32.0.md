# Release notes 0.32.0 (GitHub release)

Text for the GitHub release of v0.32.0. Full list: the 0.32.0 section of `CHANGELOG.md`.

---

**0.32.0 — UV projection nodes and manipulator, saved layouts of your own, and the reports since 0.31.0** (Blender 5.2 LTS and 5.3)

Hello everyone. This version answers the reports that came in after 0.31.0: each component mode now keeps its own
selection, Vertex mode redraws at once after a hotkey, a drag over the mesh with the Move / Rotate / Scale Tool
draws a marquee, and the Channel Box gets a scroll bar. UV > Planar, Cylindrical and Spherical now leave a
projection node with its own manipulator, you can save layouts of your own (a contribution), and the Channel Box,
Attribute Editor, Outliner and Reference Editor menus follow Maya 2026. Many selection, modeling, UV, key and skin
weight commands give Maya's results in more cases. Thank you for every report behind them.

Install it over 0.31.0 (or 0.8.0 – 0.30.0) as usual; shelves, hotkeys, scenes and the kit's settings are kept.
(Removing the kit before installing deletes them: use Export Settings first.)
Supported: Blender 5.2 LTS and 5.3. Other versions are not tested: the extension still installs on Blender 5.0 and
5.1, but they may have problems. For Blender 4.5 LTS keep using 0.6.2.

## New

- **UV projection nodes and manipulator (#748):** UV > Planar, Cylindrical and Spherical leave polyPlanarProj1 /
  polyCylProj1 / polySphProj1 in the Channel Box INPUTS with Maya's rows; a value typed there projects the same faces
  again. The projection manipulator shows right after the projection (T brings it back while the faces stay
  selected), with size handles, Planar's centre handle and turn rings; its red cross switches to move arrows and a
  view ring. The UVs follow while you drag.
- **Saved layouts of your own (#746):** Panels > Saved Layouts > Save Current Layout... keeps the panels shown under a
  name, and a right-click on a Tool Box quick layout button puts any saved layout on that button.
- **Channel Box and Attribute Editor menus follow Maya 2026:** Copy / Paste Selected Attribute Values, Edit >
  Settings and the Show rows; Pin Tab in the Attribute Editor's List menu and the Presets button naming the node type.
- **Outliner menus follow Maya 2026 (#762):** Show > Objects shows only the checked types, Display has Sort Order, and
  the right-click menu follows Maya's order.
- **Reference Editor:** right-click a row for the File / Reference / Proxy / View menus; File > Create Reference's
  option box opens the Reference Options window (Lock, Group, Load Settings, namespace).

## Fixed

- **Each component mode keeps its own selection (#750):** going back to Vertex, Edge or Face mode shows what you
  picked there, like Maya. Convert Selection still converts.
- **Vertex mode redraws at once (#749):** F9 shows the vertices right away after faces or edges were picked.
- **Marquee with the Move / Rotate / Scale Tool (#754):** a drag that starts on the mesh but off the manipulator draws
  a selection marquee instead of moving the selection.
- **Channel Box scroll bar and creation nodes (#747):** a scroll bar shows while the rows don't fit; creation nodes
  leave out the Axis rows; Disc, Gear and Super Shape get Height Baseline (#752).
- **Edge selection:** edge loops on n-gon rims and open borders (#753), Contiguous Edges with Maya's options window
  (#764), Shrink on edges (#765), Ctrl+double-click on an edge (#766), Grow / Shrink Along Loop and Select > Similar
  (with Maya's Select Similar Options window).
- **Modeling:** Smooth with Keep Border (#758), Spin Edge Forward / Backward, Collapse, Slide Edge, Target Weld,
  Extrude on vertices, and the selection after Extract and Duplicate.
- **UV:** Gather Shells (#756), Linear Align (#757), Straighten Shell and Cylindrical / Spherical at the poles.
- **Animation and rigging:** Insert Key keeps the curve's shape (#755); Smooth / Hammer Skin Weights work on every
  joint at once (#759); right-click > Paint lists Paint Select, 3D Paint and each paintable node (#761).
- **Referenced objects (#763):** Assign Material works on a referenced object and the material stays after saving;
  attributes added to referenced objects are kept.
- **Marking menus:** Maya's divider lines in the Mapping, Polygon Display and Transform Constraints submenus.

## Contributors

- @johnturello-source: saved layouts of your own and Tool Box quick layout buttons that take any saved layout
  (PR #746). Thank you for the code, the tests and the translations.

## Thank you

Thank you, truly. Every fix in this version started with someone who took the time to report a problem or ask for a
feature:

- @envwarby: the projection manipulator after a UV projection (#748), Vertex mode not redrawing after a hotkey (#749)
  and each component mode keeping its own selection (#750).
- @psokk: dragging over an edge with the Move Tool moving it instead of drawing a marquee (#754).
- @gsvetlin-beep: the polygon cylinder's Subdivisions Caps row that was out of sight in the Channel Box (#747).

Please keep telling us what breaks or feels off in real work: an issue or a Discussion post is always welcome, and
every one is read with thanks.
