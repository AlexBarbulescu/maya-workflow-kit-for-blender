# Release notes 0.29.1 (GitHub release)

Text for the GitHub release of v0.29.1. Full list: the 0.29.1 section of `CHANGELOG.md`.

---

**0.29.1 — Pivot pick, Surface constraint, UV Editor keys and smaller fixes** (Blender 5.2 LTS and 5.3)

Hello everyone. This version fixes the reports that came in after 0.29.0: D + click for the pivot, Move with the
Surface constraint, the component keys in the UV Editor, and a set of smaller fixes from a long comparison video.
While fixing them we checked the same keys and the same
constraint in their other modes and editors. Thank you for every report behind them.

Install it over 0.29.0 (or 0.8.0 – 0.28.0) as usual; shelves, hotkeys, scenes and the kit's settings are kept.
(Removing the kit before installing deletes them: use Export Settings first.)
Supported: Blender 5.2 LTS and 5.3. Other versions are not tested: the extension still installs on Blender 5.0 and
5.1, but they may have problems. For Blender 4.5 LTS keep using 0.6.2.

## Viewport

- **D held + click picks the pivot (#695)** with a real keyboard too; it never draws an annotation in Maya mode. The
  Annotate tool keeps its own keys.
- **Ctrl+X in mesh edit mode (#703)** cuts the selected components: they are copied and deleted.
- **Transform Constraint Surface (#696):** a Move drag in mesh edit mode keeps each selected vertex on the surface as
  it was when the drag began, so it slides across its own faces instead of only along the neighbouring edges. With
  Preserve UVs on, Blender's surface snapping is used as before.
- **Boolean shading (#703):** the baked result (Construction History off, or after Edit > Delete by Type > History)
  has hard edges where the meshes met, so flat sides no longer smooth into the cut.
- **Marking menu lists (#703):** list rows are shorter, so long lists fit under the ring more often.

## UV Editor

- **Component keys from object mode (#698):** with the UV Editor under the mouse, F9 / F10 / F11 / F12 / Alt+F12
  enter Vertex / Edge / Face / UV / UV Shell, from object mode too.
- **Same as the marking menu (#699):** Edge entered by a key highlights edges, and the marquee picks every edge it
  touches.
- **Vertex from UV mode (#700):** the Vertex key leaves UV mode and enters vertex mode.
- Keys you set for these commands in the Hotkey Editor work the same way in the UV Editor.
- **To UV Shell (#702):** with UV Sync on, To UV Shell and the other selection conversions in the marking menus now
  select the same faces in the UV Editor as in the 3D View.
- **D + V pivot snap (#703):** dragging the manipulator's centre square with V held puts the pivot on the nearest UV,
  and it stays there after release.

## Windows and editors

- **Layer Editor colour box (#701):** a layer without a colour shows an empty box crossed from bottom-left to
  top-right (no longer an X that looked like a close button); a coloured layer shows a box filled with its colour.
- **Hypershade Browser (#694):** swatches and their names start at the left of the cell, so names line up down a
  column like the List view.
- **Working Units (#703):** a new Linear unit saved in Preferences keeps the grid's numbers in the new unit.

## Contributors

No pull requests were merged or ported in this version.

## Thank you

Thank you, truly. Every fix in this version started with someone who took the time to report a problem:

- @cluckn0rris-ch: D + click drawing an annotation instead of picking the pivot (Discussion #598, #695).
- @suenwaichit: Move with Transform Constraint Surface staying on the edges (#696).
- @envwarby: the UV Editor's component keys from object mode, after remapping and from UV mode (#698, #699, #700),
  and To UV Shell not showing in the UV Editor (#702).
- @krz9000: left-aligned names in the Hypershade Browser (Discussion #662, #694).
- @AreFiveDeeFour: the Layer Editor's colour box that looked like a close button (#701), and Freeze
  Transformations on a scaled locator (#697).
- @sitrarasansittu981-ux: Ctrl+X, D + V in the UV Editor, Boolean shading, Working Units and marking menu lists (#703).

Please keep telling us what breaks or feels off in real work: an issue or a Discussion post is always welcome, and
every one is read with thanks.
