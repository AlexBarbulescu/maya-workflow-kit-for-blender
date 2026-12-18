# Release notes 0.31.0 (GitHub release)

Text for the GitHub release of v0.31.0. Full list: the 0.31.0 section of `CHANGELOG.md`.

---

**0.31.0 — Game Exporter presets, add-on tabs on the shelf, Shift while tumbling, and the reports since 0.30.0** (Blender 5.2 LTS and 5.3)

Hello everyone. This version answers the reports that came in after 0.30.0: manipulator lag in heavy rigs, vertex
picking after Smooth, Transfer Attributes on mirrored copies, marking menu options, a viewport that kept splitting,
deselecting shells, UV snapping, F8 and texture borders around the UV Editor, the Game Exporter, the Outliner,
wireframe display and referenced files. It also adds the feature requests that came with them (Game Exporter
presets, add-on tabs on the shelf, Shift while tumbling, a background and backface culling for new scenes, docking
the Tool Settings) and gives Maya's results in more cases for Remesh, UV Optimize, UV > Automatic, Circularize, IK,
tangents, constraints and skinning. Thank you for every report behind them.

Install it over 0.30.0 (or 0.8.0 – 0.29.1) as usual; shelves, hotkeys, scenes and the kit's settings are kept.
(Removing the kit before installing deletes them: use Export Settings first.)
Supported: Blender 5.2 LTS and 5.3. Other versions are not tested: the extension still installs on Blender 5.0 and
5.1, but they may have problems. For Blender 4.5 LTS keep using 0.6.2.

## New

- **Game Exporter presets (#735):** each tab has a preset list like Maya's ("Model Default", "Anim Default", New,
  Rename, Delete, Save Preset, Load Preset). A preset holds every setting of its tab and is saved with the scene;
  Save Preset writes it to a file you can load in other scenes.
- **Other add-ons on the shelf (#727):** Shelf menu > Add-on Tabs adds a shelf button that opens another add-on's
  3D View sidebar tab, the way a Maya plug-in's tools start from a shelf. The preference "Add-on Tabs on the Custom
  Shelf" adds one for every add-on tab.
- **Shift while tumbling or tracking (#737):** Shift held during an Alt+LMB tumble or Alt+MMB track keeps the rest of
  the drag on one axis, like Maya; letting go tumbles freely again. With the new preference "Snap Tumble to Axis
  Views" on, Shift snaps the tumble to the nearest axis view instead. Shift no longer ends a drag of Blender's
  navigation gizmo.
- **Background for new scenes (#738):** the background you cycle to with Alt+B stays for the next scenes, like Maya;
  Preferences > Display > View > Background sets it directly.
- **Backface culling (#731):** Display > Polygons > Backface Culling and Reset Display now set every 3D View, and
  Preferences > Display > Polygons > Backface culling starts new Maya scenes with it on.
- **Dock the Tool Settings (#739):** a floating Tool Settings has Dock Left and Dock Right on its ::::: handle menu;
  Dock Right puts it in a tab of the right dock.
- **Texture border edges in the 3D View (#729):** UV shell borders are drawn white and thick in edit mode, from the
  UVs, while the UV Editor's Texture Borders is on, with Display > Polygons > Texture Border Edges or with the Cut and
  Sew UV Tool.
- **Finer In-View Editor drags (#721):** Ctrl, Ctrl+Shift and Shift with a middle drag anywhere in the view change the
  selected row slower or faster, like Maya's slider keys.
- **Search by Hotkey (#734):** typing modifiers alone lists every hotkey that uses them, and a typed key also finds it
  with more modifiers ("R" lists Ctrl+R and Shift+R), like Maya's Hotkey Editor.

## Fixed

- **Manipulator drags in heavy rigs (#741):** Move, Rotate, Scale and the Universal Manipulator preview only the newest
  mouse position, so a short drag on a rig with hundreds of bones no longer freezes for seconds.
- **Vertex picking after Smooth (#720):** redraws no longer check the whole smoothed mesh each time.
- **Transfer Attributes on mirrored copies (#728):** the Component sample space pairs face corners by face and vertex,
  like Maya, so a mirrored copy takes the right UVs and they stay live. The old matching through UVs is the UV sample
  space now, without an error.
- **Marking menu options with Shift / Ctrl (#742):** letting go on an item of a Shift+RMB or Ctrl+RMB marking menu
  runs it with its saved options; only the option box opens the options window.
- **Four View pressed twice (#732):** pressing a layout again while it is being made changes nothing, and Single
  Perspective View joins a viewport split by an earlier version back into one.
- **Ctrl+double-click (#733):** removes the face or vertex shell under the mouse from the selection (an edge loop on
  an edge); Ctrl+Shift+double-click adds it.
- **UV snapping with X (#740):** the UV pivot edit and moving UVs with the manipulator or a middle drag snap to the UV
  grid every 0.05 at any zoom, like Maya; a middle drag during the pivot edit moves the pivot.
- **F8 over the UV Editor (#730):** Object / Component works with the mouse over the UV Editor too.
- **Game Exporter (#723):** the Model tab leaves the startup cameras out, and Multiple Files writes no empty files.
- **Outliner (#724):** hidden objects are middle-dragged and parented like visible ones.
- **Wireframe display (#721):** no orange pixels beside the selection wire in Wireframe on Shaded, a faster
  wireframe view in big scenes, and the Shaded display (5) shows a kit material's metal and roughness.
- **Referenced files (#744, #745):** opening the scene and Reload Reference bring in the nodes the referenced file
  added since and drop the ones it deleted, keeping your edits; joints animated in the referenced file can be keyed
  (the first key gives them their own copy of the file's animation).

## Maya's results in more cases

- **Mesh > Remesh (#658):** builds real triangles and keeps an editable polyRemesh node (Max Edge Length, Collapse
  Threshold, Smooth Strength in Channel Box INPUTS and the In-View Editor) instead of Blender's voxel Remesh modifier.
  Scenes saved with an earlier version keep their Remesh modifier.
- **UV Optimize (#521):** a whole shell keeps its area and is fitted back onto its old UVs as one piece.
- **UV > Automatic (#488, #150):** each face takes the plane closest to its normal and the shells pack in rows.
- **Circularize (#465):** Edge Loop takes the best-fit plane; inner points of a block of faces relax evenly, so a
  symmetric block stays symmetric.
- **Bevel Force Parallel (#658):** each band side takes the larger of its two end distances.
- **IK (#181, #162):** chains of three or more bones are solved by Blender's IK constraint; the default pole vector is
  worked out with the start joint at its preferred angle; a 2-bone elbow stays on the pole vector side.
- **Tangents (#210):** Clamped on rotation curves holds keys flat within 0.05 radians, like Maya.
- **Constraints (#168):** Average and No Flip Interp Types blend the same way round as Maya with turned target parents
  and other rotate orders.
- **Orient Joint (#161):** an end joint keeps its frame unless auto orient sets the secondary axis.
- **Skinning (#164):** Maintain max influences, Mirror Skin Weights and Closest in hierarchy give Maya's weights in
  the cases of equal weights, locked influences and equal distances.
- **Tension deformer:** meshes with quads and n-gons bend and stretch like in Maya.

## Contributors

No pull requests were merged or ported in this version.

## Thank you

Thank you, truly. Every fix in this version started with someone who took the time to report a problem or ask for a
feature:

- @Scorpy-laz: manipulator drags that froze in a heavy character rig, with a patch that pointed at the cause (#741).
- @lucafrancescoorlandi: Transfer Attributes scrambling the UVs of mirrored copies, with a clear comparison to Maya
  (#728).
- @jadelion-creator: the slowdown after Smooth (#720).
- @Sddtx: marking menu items opening their options window with Shift / Ctrl held (#742).
- @skilarmbabcock: the viewport that kept splitting into more panels (#732) and a classic viewport background option
  (#738).
- @psokk: deselecting shells with Ctrl+double-click (#733), UV snapping (#740), the Game Exporter's startup cameras
  (#723) and presets (#735), dragging hidden objects in the Outliner (#724), docking the Tool Settings (#739) and
  Search by Hotkey (#734).
- @envwarby: F8 over the UV Editor (#730), texture border edges in the 3D View (#729) and backface culling for new
  scenes (#731).
- @FengYeoh: the wireframe display, Shaded display and In-View Editor drags in the detailed list (#721).
- @JackmanoOTP: snapping to orthographic views while tumbling (#737).
- @dfdsfg43s: other add-ons' tools next to the kit's shelf (#727).
- @AlEuf01: referenced files whose new nodes didn't show up and referenced joints that couldn't be keyed (#744, #745).

Please keep telling us what breaks or feels off in real work: an issue or a Discussion post is always welcome, and
every one is read with thanks.
