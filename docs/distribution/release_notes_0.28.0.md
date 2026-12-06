# Release notes 0.28.0 (GitHub release)

Text for the GitHub release of v0.28.0. Full list: the 0.28.0 section of `CHANGELOG.md`.

---

**0.28.0 — UV Editor, lights and references** (Blender 5.2 LTS and 5.3)

Hello everyone. This version answers the reports that came in after 0.27.2: UV Distortion and the UV grid, the UV Editor's
icons, keys and projections, more light options and light linking, Create Reference of a rig, the Move tool slide,
Alt+RMB dolly, the Snap Together Tool, the marquee and Lasso face rules, and a crash when Space went back from a
maximized pane. While fixing them we checked the same features in their other modes and editors and fixed what we
found there too. Thank you for every report behind them.

Install it over 0.27.2 (or 0.8.0 – 0.27.1) as usual; shelves, hotkeys, scenes and the kit's settings are kept.
(Removing the kit before installing deletes them: use Export Settings first.)
Supported: Blender 5.2 LTS and 5.3. Other versions are not tested: the extension still installs on Blender 5.0 and
5.1, but they may have problems. For Blender 4.5 LTS keep using 0.6.2.

## UV Editor

- **UV Distortion and the UV grid (#674):** View > UV Distortion, its icon and 7 colour each face white, red or blue
  by how much its UVs stretch it compared with the other faces of its shell, in Edit Mode and Object Mode. The grid
  runs from -10 to 10 with 0.1 lines, whole-tile lines, blue axes with red U and green V for the first half unit, and
  values along the axes that thin out with the zoom.
- **= / - size the manipulator (#675)** over the UV Editor like in the viewport; UV > UV Editor from Object Mode stays
  in Object Mode and shows the selected meshes' UVs.
- **Projections from Object Mode (#677):** Cylindrical / Spherical on an object selection project every face while
  the UV Editor is in a UV component mode. **Planar Mapping on the UV Editing shelf (#676)** projects in one click.
- **Wireframe / Shaded icons (#673)** switch the shaded UV display like the View menu items.

## Lights and rendering

- **Light Editor:** Windows > Rendering Editors > Light Editor and the Status Line button open a table of the scene's
  lights with Enable, Isolate, Color, Intensity and Exposure.
- **Light Linking Editor (#665):** Light-Centric / Object-Centric open Light Sources and Illuminated Objects side by
  side; a click links or unlinks. The links are Blender's light linking, so EEVEE and Cycles render them.
- **Light Attribute Editor (#638, #664):** a Renderer section for both engines (temperature, exposure, normalize,
  radius, ray visibility, bounces, light group), Emit Diffuse / Emit Specular, spot angles in degrees, and Light
  Radius in the Channel Box for point and spot lights.
- **Rendering menu set:** a Renderer menu, a tab row in Render Settings, the pass and channel choice in Render View,
  and Hypershade nodes of the other engine greyed with its name.

## Rigging and animation

- **Create Reference of a rig (#667):** a rig comes in once instead of 9 or 10 stacked copies, the controls drive the
  skeleton, joints keep their size, and it all stays after saving and reopening.
- **Driven keys on Vulkan (#668):** driven-key curves, their keys and tangents are drawn on every GPU backend.
- **Motion path on a scaled or turned path (#666):** square axes and the object's own scale; Follow off keeps its own
  rotation.

## Modeling, selection and navigation

- **Move tool slide (#670):** Ctrl+Shift+drag on a Move handle slides the selection along its edges the way the
  handle would move it.
- **Snap Together Tool (#659):** click the point to move, click the target, Enter snaps.
- **Select faces with Whole face / Center (#661)** for the marquee and the Lasso in the 3D View and the UV Editor;
  the Lasso takes every edge it touches.
- **Bevel World Space on mirrored objects (#663)** gets the right bevel at once.
- **Alt+RMB dolly (#672):** drag right or down zooms in, left or up zooms out.
- **Scaled and mirrored objects (#678, #679):** Extrude, Duplicate Face, Extract, Circularize, Transform Component,
  Extrude along a curve and Insert Edge Loop work in world lengths; Booleans with a mirrored object cut the right side.
- **Lasso on dense meshes (#680)** is much faster. **Primitives and Create UVs (#658):** capped ring order, round cap
  UVs, Round Cap Height Compensation and every Create UVs choice; Circularize Normal Orientation and Alignment.

## Layout

- **Space over the Time Slider (#671):** a Space tap over the Time Slider, the Shelf, the Status Line, the Tool Box or
  the right dock changes no layout (holding Space still opens the hotbox), and going back from a maximized pane no
  longer crashes Blender now and then.
- **Switch with a startup file saved in the Maya layout (#669):** the Shelf and Status Line come back every time.

## Contributors

No pull requests were merged or ported in this version.

## Thank you

Thank you, truly. Every fix in this version started with someone who took the time to report a problem, and the kit
only gets closer to Maya because you tell us where it falls short. Thank you, every one of you:

- @Fun3D2k: more options for lights (#638).
- @Sddtx: the Snap Together Tool (#659).
- @envwarby: face selection by Whole face / Center in the UV Editor and the 3D View (#661).
- @JinxSwe: Bevel in world space (#663).
- @Scorpy-laz: the point light radius in the Attribute Editor and the Channel Box (#664) and light linking (#665).
- @AreFiveDeeFour: the motion path on a scaled path (#666).
- @AlEuf01: Create Reference of a rigged file (#667) and the driven keys missing in the Graph Editor (#668).
- @Xanonblade: the Shelf disappearing after switching to the Blender side and back (#669).
- @ganesh2004jadhav-boop: slide edge on Ctrl+Shift (#670).
- @jadelion-creator: the crash with Space over the timeline (#671).
- @sheepnerfer: the viewport zoom direction (#672).
- @lucafrancescoorlandi: the UV Editor's Wireframe / Shaded icons (#673), UV Distortion and the grid (#674), = / - and
  Object Mode in the UV Editor (#675), Planar Mapping on the shelf (#676) and projections in UV component mode (#677).

There is still a lot to improve, and your reports are what move it forward. Please keep telling us what breaks or
feels off in real work: an issue or a Discussion post is always welcome, and every one is read with thanks.
