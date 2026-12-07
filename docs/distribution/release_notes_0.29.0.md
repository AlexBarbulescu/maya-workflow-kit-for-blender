# Release notes 0.29.0 (GitHub release)

Text for the GitHub release of v0.29.0. Full list: the 0.29.0 section of `CHANGELOG.md`.

---

**0.29.0 — UV Editor, surfaces and crease sets** (Blender 5.2 LTS and 5.3)

Hello everyone. This version answers the reports that came in after 0.28.0: UV Editor selection, colours and marking
menus, sliding UVs, Surfaces commands that follow their curves, a Crease Set Editor, Quad Draw welding, Polygon Type,
the Group key, and a long list of viewport details. While fixing them we checked the same features in their other
modes and editors and fixed what we found there too. Thank you for every report behind them.

Install it over 0.28.0 (or 0.8.0 – 0.27.2) as usual; shelves, hotkeys, scenes and the kit's settings are kept.
(Removing the kit before installing deletes them: use Export Settings first.)
Supported: Blender 5.2 LTS and 5.3. Other versions are not tested: the extension still installs on Blender 5.0 and
5.1, but they may have problems. For Blender 4.5 LTS keep using 0.6.2.

## UV Editor

- **Slide UVs (#691):** Ctrl+Shift held at the press of a Move manipulator handle (or Ctrl+Shift + middle drag with
  the Move tool) slides the selected UVs along their UV edges; they stop at the far ends, and one undo takes it back.
- **Soft selection colours follow a B drag (#691)** on every frame instead of after the mouse is released.
- **UV and To UV Shell (#688):** UV (marking menu and F12) only switches to UV mode; To UV Shell keeps the component
  type and grows the selection to whole UV shells. The shell selection mode is UV Shell.
- **Selected component colours (#686):** with Component Colors on, selected UVs are green and selected vertices
  yellow; orange is left for edges and faces.
- **Faces after Cut (#684):** a face picked after Cut moves only its own UVs, however Face mode was set, and the UV
  shell count names its own shell.
- **Edge marquee and lasso (#683)** pick every edge they touch.
- **Unfold Method Legacy (#687)** with its options.
- **Texel Density (#693):** Get and Set count pixels per centimetre in every scene length unit, like Maya. A 2 m cube
  on a 2048 map now reads 2.56 in a metre scene too (it read 256 before). Set scales each shell about the centre of its UV
  bounding box.

## Modeling and surfaces

- **Surfaces follow their curves (#690):** Revolve, Loft, Extrude, Birail 1, Boundary / Square and Planar results
  reshape when their input curves change; CVs moved on the surface keep their offset.
- **Crease Set Editor (#689):** Windows > Modeling Editors > Crease Sets makes, edits and selects crease sets, with
  the Edit menu's bake and convert commands. The creases are Blender's own edge and vertex creases.
- **Quad Draw welding (#689):** a dragged vertex welds to any vertex in reach, inner ones too.
- **Polygon Type (#685)** starts as "3D Type", upright, readable from the front and solid; Extrude Distance is the
  whole depth.

## Selection and viewport

- **Group and parent keys (#681):** Ctrl+G, P and Shift+P work with the mouse over a view's menu bar or tool bar.
- **Hold Tab + drag (#687)** in Edit Mode selects the visible components under the stroke; Shift adds, Ctrl removes.
- **Shift+double-click (#687)** after a loop pick adds the second edge's whole loop.
- **Alt+RMB dolly speed (#687)** follows the view's width; orthographic views and cameras change their width evenly.
- **Marquee in Edit Mode (#687)** draws only the rectangle while dragging; hidden components are still picked.
- **Back faces (#687):** the Maya layout views start with Two Sided Lighting off, so back faces are marked.
- **Camera views (#687)** draw Blender's camera frame only while a gate shows.
- **Wireframe on Shaded (#689):** a selected object's wire is drawn in the selection colour only, also on slanted
  faces.

## Rigging and editors

- **Create Reference of a rig (#667):** every object keeps its parent, and joints keep their size when a rig is
  referenced, reopened, reloaded, imported, linked or appended. FBX export and import keep each joint's Radius.
- **Blender Modifiers window (#689)** opened from the Attribute Editor follows the selection.
- **Layer Editor create buttons (#682)** have their own tooltips.

## Contributors

No pull requests were merged or ported in this version.

## Thank you

Thank you, truly. Every fix in this version started with someone who took the time to report a problem, and the kit
only gets closer to Maya because you tell us where it falls short. Thank you, every one of you:

- @AlEuf01: trying Create Reference again in 0.28.0 and telling us about the parents and the joint size (#667).
- @AreFiveDeeFour: the Group key (#681), the Layer Editor tooltips (#682) and Polygon Type's depth (#685).
- @envwarby: the UV Editor's edge marquee (#683), faces moving other UVs after Cut (#684), the selected component
  colours (#686) and the UV / To UV Shell marking menu items (#688).
- @sitrarasansittu981-ux: back faces, the marquee, the dolly speed, loops, Tab drag, camera frames and Unfold (#687),
  and the Texel Density value (#693).
- @FengYeoh: crease sets, Quad Draw welding, the wireframe colour and the Modifiers window (#689).
- @jadelion-creator: Surfaces commands that follow their curves (#690).
- @suenwaichit: sliding UVs and the soft selection colours in the UV Editor (#691).

There is still a lot to improve, and your reports are what move it forward. Please keep telling us what breaks or
feels off in real work: an issue or a Discussion post is always welcome, and every one is read with thanks.
