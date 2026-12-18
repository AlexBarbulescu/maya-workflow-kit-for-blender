# Changelog

All notable changes to Maya Workflow Kit (earlier versions were called Allset for Maya Users and, before that, Maya Kit). Format: [Keep a Changelog](https://keepachangelog.com/), versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.32.0] — 2026-12-17

**UV projection nodes and manipulator, saved layouts of your own, Maya's menus in the Channel Box, Attribute Editor,
Outliner and Reference Editor, and the reports since 0.31.0:** each component mode keeps its own selection, Vertex
mode redraws at once, a drag over the mesh with the Move / Rotate / Scale Tool draws a marquee, the Channel Box gets a
scroll bar, and edge loops, Contiguous Edges, Grow / Shrink, Select Similar, Smooth, Collapse, Spin Edge, Slide Edge,
Target Weld, Extrude, Extract, Duplicate, the UV tools, Insert Key and skin weight smoothing give Maya's results in
more cases.

### Added
- **Your own saved layouts** (pull request #746 by @johnturello-source): Panels > Saved Layouts > Save Current Layout... keeps the panels shown (their
  arrangement, the editor in each pane and the pane sizes) under a name. Your layouts are listed under Panels > Saved
  Layouts after Maya's, in every scene, with Delete Saved Layout to remove one; they are kept in the extension's user
  folder (`saved_layouts.json`).
- **Tool Box quick layout buttons take any saved layout** (#746): right-click one of the three quick layout buttons for
  Maya's saved layouts and yours, like Maya's Tool Box: the one you pick goes on that button and is shown, and the
  button keeps it. Save Current Layout... in that menu saves the layout shown and puts it on the button.
- **Channel Box menus follow Maya 2026**: Channels has Copy / Paste Selected Attribute Values (paste puts the copied
  values on every selected object that has those attributes, whatever channels are selected); Show All moves to
  Show > Show All. Edit > Settings lists the slider speeds, Hyperbolic, the manipulator choices and Reset to Default
  in Maya's order, Edit > Channel Names is a submenu, and the Edit and Show menus list Maya's other rows (greyed out
  where the kit has no matching command).
- **Attribute Editor menus follow Maya 2026**: List starts with Pin Tab (on, the Attribute Editor keeps its node and
  tab; off, it follows the selection), and Load Selected Attributes and the Dynamics / Kinematics / Deformers / Lights /
  Shading submenus are greyed until the tab is pinned, like Maya. The Show menu lists Maya's rows in Maya's order, and
  the Presets button names the node type of the tab shown (Save mesh Preset...).
- **Outliner menus follow Maya 2026** (#762): the Show menu has Maya's Objects submenu, where a checked type is shown alone
  (check several to show all of them; Clear Below or Show > Show All shows every type again), and Show Selected
  Type(s) shows only the types of the selected objects; while a type is picked the set rows leave too. Display lists
  Maya's rows in Maya's order with Sort Order (Scene Hierarchy / Alphabetical Within Type), and the right-click menu
  follows Maya's order (Sets has Create Partition; Add / Remove Selection to Set are always there). The kit's own
  Display items (Blender's columns, Blender Collections) come last.
- **Right-click a row in the Reference Editor** for Maya's File / Reference / Proxy / View menus; the row you
  right-click becomes the selected reference, so Reload, Unload, Replace and the other commands act on it.
- **Create Reference options like Maya's**: the File > Create Reference option box opens the Reference Options
  window: Lock (the new reference comes in locked), Group (its top objects go under a new group, named
  `<reference node>group` or the Group Name you type), Load Settings (Load no references brings it in unloaded) and
  the namespace (the file name or a string). Create Reference and Ctrl+R use the saved values; the Maya options
  Blender has no counterpart for are listed greyed out.
- **Edits on referenced objects are kept like Maya's reference edits** (#763): List Reference Edits also lists a new
  parent, the keys and an assigned material. Assign New / Existing Material works on a referenced object (it used
  to stop with an error) and the material stays after saving and reloading the reference; a referenced mesh
  whose source has no material slot gets a warning instead. An attribute added to a referenced object or joint
  (Add Attribute) keeps its value, limits and keys after saving, opening and reloading (it used to be lost).
- **UV > Planar, Cylindrical and Spherical keep their projection node** (#748): the Channel Box INPUTS shows
  polyPlanarProj1 / polyCylProj1 / polySphProj1 with Maya's rows in Maya's order (Projection Center, Image Center,
  Rotate, Projection Width and Height or the sweeps, Image Scale, Rotation Angle), filled in from the selection; a
  value typed there projects the same faces again. Like the kit's other modeling nodes, only the last one can be
  changed. The projection manipulator shows right after the projection (and on T while the projected faces stay
  selected): the projection's outline with handles for its size (corners scale both values together), Planar's centre
  handle and the Cylindrical / Spherical turn rings; a click on its red cross switches to move arrows, plane handles
  and a ring that turns the projection about the view axis, like Maya. Dragging a handle updates the UVs as you drag.

### Fixed
- **Component mode keys redraw the view at once** (#749): F9 (and any key you give Vertex mode) shows the vertices
  right away after faces or edges were picked; the view used to keep drawing the old mode until the camera moved or
  something was selected.
- **Each component mode keeps its own selection** (#750): Vertex, Edge and Face mode (F9 / F10 / F11, the marking
  menu) each remember what was picked in them, like Maya: going back to a mode shows its picks again instead of the
  other mode's picks turned into vertices, edges or faces, and a mode used for the first time starts with nothing
  picked. Convert Selection (Ctrl+F9 / F10 / F11 and the Ctrl+right-click menu) still converts. Multi-Component mode
  (F7) converts as before.
- **Dragging over a mesh with the Move, Rotate or Scale Tool draws a marquee** (#754): with an edge selected, a drag
  that started on the mesh but off the manipulator moved the edge; it now draws a selection marquee, like Maya. The
  manipulator handles move, rotate and scale as before.
- **UV > Cylindrical / Spherical at the poles** (#748): a point on the projection axis (the top and bottom of a
  sphere) gets the middle U column, like Maya; it used to take the angle of each face around it.
- **Smooth Skin Weights and Hammer Skin Weights** (#759): Smooth Skin Weights works on every joint of the skin at once, like
  Maya (it used to smooth only the active vertex group, so the weights often didn't change or no longer added up to
  1). Both commands now give the same result, like Maya's: each selected vertex takes its neighbours' average, vertex
  after vertex and Maximum iterations times over (5; in Smooth Skin Weights' option box), so a block of selected
  vertices blends between the vertices around it.
- **Channel Box scroll bar** (#747): while the Channel Box's rows don't all fit above the Layer Editor, a scroll bar
  shows on their right like Maya's: drag it, or click above or below it to move one page (the wheel still scrolls).
  It replaces the small arrows on the name line.
- **Primitive nodes in the Channel Box** (#747): like Maya, the INPUTS rows of polyCylinder1 and the other creation
  nodes leave out Axis X / Y / Z (and a NURBS surface's Pivot); NURBS Circle lists Normal and Center first. The
  Attribute Editor still has them all.
- **Height Baseline on Disc, Gear and Super Shape** (#752): their input nodes have Height Baseline like Maya's (-1 puts the
  bottom of the shape on the origin, 1 the top; the Disc moves along its Z side). The Channel Box leaves out Helix
  Direction and Super Shape Shape, which Maya keeps in the Attribute Editor.
- **Edge loops on n-gon rims and open borders** (#753): double-clicking an edge, and Select > Convert Selection >
  To Edge Loop, go on only through vertices with four edges like Maya, so on the rim of an n-gon cap (a Cylinder or
  Cone with Subdivisions Caps 0) they keep just that edge instead of running round the cap. Double-clicking an edge
  on an open border now selects the whole border, round the corners, like To Edge Loop.
- **Insert Key keeps the curve's shape** (#755): like Maya, the inserted key and the keys on either side get Fixed tangents,
  so moving other keys afterwards no longer reshapes the span around the new key (Insert Key and the Graph Editor's
  Insert Keys Tool).
- **UV Gather Shells** (#756): Modify > Gather Shells and the UV Toolkit button move each selected shell (every shell
  when none is selected) by whole tiles into the 0-1 tile, keeping its size, rotation and place inside the tile, like
  Maya, instead of packing and scaling the shells.
- **UV Linear Align** (#757): Modify > Linear Align and the UV Toolkit button put the selected UVs on one straight
  line through the middle of them like Maya (the direction of the two UVs farthest apart, turned toward U to whole
  degrees, half-way between the UVs farthest out on either side), instead of Blender's Straighten between the end UVs.
- **Smooth Keep Border** (#758): Mesh > Smooth now keeps the vertices of an open mesh border where they are while
  Keep Border is on (the default), like Maya; before, they always slid along the border, which pulled in the rims of
  an open cylinder. Off, they slide along the border; with only some faces smoothed, the border of those faces counts
  as border too (mesh corners included).
- **Right-click Paint submenu** (#761): the Paint submenu in a mesh's right-click list now follows Maya: Paint Select and
  3D Paint, then one submenu per paintable node sorted by type (`mesh` vertex colours, `skinCluster` paintWeights,
  `blendShape` paintTargetWeights / weights, and the weights of each deformer such as `cluster` or `deltaMush`).
  A row starts painting that attribute on the object; a deformer without weights yet starts at weight 1. Before, it
  only had Paint Skin Weights, also on meshes without a skin.
- **Marking menu dividers**: the Mapping, Polygon Display, Polygon Display All and Transform Constraints submenus of
  the Shift+right-click and Ctrl+Shift+right-click menus have Maya's divider lines between their groups of rows.
- **Select > Contiguous Edges like Maya** (#764): through each vertex the selection goes on along the straightest other
  edge while it bends little, seen along the surface and in space. It goes over a sphere's poles and a cap's centre
  to the opposite edge and round a cube's bent sides, and stops at a cube's corners, a mesh corner and a ring
  tilted toward a pole. Before, it took Blender's edge loop.
  Its option box opens Maya's Select Contiguous Edges Options window: Maximum 2D angle (30) and Maximum 3D angle
  (90) set how much the next edge may bend, and Limit number of edges selected with Edges either side (10) stops the
  selection that many edges past each selected edge. The selection never forks: where two edges are equally
  straight it takes one, and it stops at an edge already selected. The menu item and the Ctrl+right-click marking
  menu's To Contiguous Edges use the saved values.
- **Shrink on edges** (#765): Select > Shrink (`<`) with edges selected lets go of each edge that has a vertex
  with an unselected edge, and of the edges on an open border of the mesh, like Maya. With a whole plane selected
  the inner edges stay; before, border edges could stay.
- **Ctrl+double-click on an edge** (#766) removes the same edge loop a double-click selects: on an n-gon cap's
  rim only the clicked edge comes off, not the whole rim.
- **Grow / Shrink Along Loop like Maya**: Grow Along Loop on edges takes one step of Contiguous Edges from each end,
  so an edge ending at a pole goes on to the edge straight across it. Shrink Along Loop on faces lets go of a face
  with fewer than two selected neighbours (the tip of a strip) and of a face whose one side is selected and the
  opposite side is not; an open border of the mesh never makes an end, and the triangles round a pole stay while
  two of their neighbours are selected. Shrink after Grow Along Loop from one face gives back that face.
- **Select > Similar on components like Maya**: faces with the same area and perimeter are selected (a plane's
  quads all match, a stretched row does not), vertices with the same edge lengths and angles around them (a plane's
  inner vertices, corners or border vertices), and edges of the same length whose ends are alike. Before, vertices
  were matched by their normal only, so every vertex of a flat plane was selected. Its option box opens Maya's
  Select Similar Options window with Similarity Tolerance (0.0010); the menu item uses the saved value.
- **Edit Mesh > Spin Edge Forward / Backward turn the right way**: Forward turns the edge counter-clockwise seen from
  the faces' normal side and Backward clockwise, like Maya (they were the other way round between quads). The same for
  Ctrl+Alt+Right / Left and Spin Forward / Backward in the Shift+right-click edge marking menu.
- **Edit Mesh > Collapse puts the vertex where Maya does**: a face collapses edge by edge along its vertex order (on
  a quad the point lands nearer its last corners, not in the middle), several faces one after another in face order,
  and a chain of edges one edge after the other. Before, every group went to its centre.
- **UV Straighten Shell keeps a bent loop's straight length**: the straightened line is as long as its two end UVs
  were apart, like Maya, so a loop that curved in UV space comes out shorter than it ran (before, it kept its curved
  length and the strip came out longer).
- **Extrude on vertices selects the whole new cone**: after Edit Mesh > Extrude with vertices selected, the tips and
  every new vertex (the base ring and the Divisions rings) are selected, like Maya, so moving the selection moves the
  cone. Before, only the tips were selected.
- **Slide Edge follows Maya beside caps, on borders, at corners and on separate paths**: a loop on the rim of an
  n-gon cap no longer turns around the rim when slid towards the cap (it stays; only the ends of a partial rim path
  slide along the rim), a border path also slides outward, the outside corner of a bent path moves between both of
  its side edges, the two sides of a bent path no longer swap at the corner, and Absolute takes one distance for each
  connected path instead of one for the whole selection.
- **Target Weld with selected vertices follows Maya**: dragging a vertex onto the target also merges every selected
  vertex into it, whether the dragged vertex is selected or not; a middle-button drag puts them all half-way between
  the dragged vertex and the target (before, at the average of all of them); and nothing is selected afterwards.
- **Extract and Duplicate select like Maya**: after Edit Mesh > Extract or Duplicate (Separate on) the rest of the
  mesh is selected together with the new pieces, and the last piece is the active one (Maya's lead). When Extract
  leaves the mesh in one piece (every face picked), nothing is separated: the faces stay selected in face mode with
  the Extract node, and a warning says so.

## [0.31.0] — 2026-12-15

**Game Exporter presets, add-on tabs on the shelf, Shift while tumbling and the reports since 0.30.0:** Mesh > Remesh
builds real triangles, UV Optimize, UV > Automatic, Circularize, IK, tangents, constraints and skinning give Maya's
results in more cases, and the reports that came in after 0.30.0 are fixed (manipulator lag in heavy rigs, Smooth,
Transfer Attributes, marking menu options, Four View, deselecting shells, UV snapping, F8 and texture borders in the
UV Editor, the Game Exporter, the Outliner, wireframe display, referenced files and more).

### Added
- **Game Exporter presets** (#735): each tab of the Game Exporter has a preset list like Maya's. "Model Default" and
  "Anim Default" are made when the window opens, and a preset holds every setting of its tab (clips, Path and File
  Name too). New Preset starts from a template (the two defaults or a saved preset file), Rename keeps names unique on
  the tab, Delete asks first, Save Preset writes the preset to a file in the kit's own user folder and Load Preset adds
  a file as a new preset on its own tab. A scene that already has Game Exporter settings keeps them in its first
  presets.
- **Other add-ons' sidebar tabs on the shelf** (#727): Shelf menu > Add-on Tabs lists the 3D View sidebar tabs of
  other add-ons and adds a button for one to the shown shelf, the way a Maya plug-in's tools start from a shelf. The
  button shows that tab in the sidebar; pressed again on the shown tab it hides the sidebar. The preference "Add-on
  Tabs on the Custom Shelf" (off unless turned on) adds a button to the Custom shelf for every add-on tab, also for
  add-ons installed later; a button deleted from the shelf is not added again.
- **Shift during a tumble or track** (#737): like Maya, Shift held at any time during an Alt+LMB tumble or Alt+MMB
  track keeps the rest of the drag on one axis (the direction the mouse moves after Shift went down); letting go of
  Shift tumbles or tracks freely again. The new preference "Snap Tumble to Axis Views" (off unless turned on, under
  Display > View) makes Shift during a tumble snap the view to the nearest axis view instead.
- **Viewport background stays for new scenes** (#738): like Maya, the background cycled to with Alt+B (grey, light
  grey, the blue-to-black gradient, black) is kept for the next scenes started in the Maya layout, File > New Scene and
  Ctrl+N. Preferences > Display > View > Background sets it directly; it starts at Grey. Blender's own File > New and
  opened files keep their own background.
- **Backface culling for new scenes** (#731): Preferences > Display > Polygons > Backface culling (off unless turned
  on) starts new Maya scenes with Backface Culling on in every 3D View.
- **Dock a floating Tool Settings** (#739): the ::::: handle menu of a floating Tool Settings (its own window, or the
  tab torn off the right dock) offers Dock Left (a column left of the viewport) and Dock Right (a tab of the right
  dock, raised), like Maya's Tool Settings. The side is kept in the Tool Settings Tab preference, so a Tool Box
  double-click opens it there again.
- **Texture border edges in the 3D View** (#729): in edit mode the UV shell borders of a mesh are drawn white and
  thick over the component wire (a selected border edge in the selected-edge colour), from the UVs, also on a new
  cube. They show while a UV Editor is open with View > Texture Borders (9) on, with Display > Polygons > Texture
  Border Edges on (off at first; Reset Display turns it off) or with the 3D Cut and Sew UV Tool active. Before, the
  3D View showed Blender's red seam overlay instead.
- **In-View Editor: Ctrl / Shift middle drag anywhere in the view** (#721): like Maya's slider keys, a middle drag in
  an empty part of the view with Ctrl held changes the In-View Editor's selected row at a tenth of the plain rate,
  Ctrl+Shift at a hundredth and Shift ten times faster. The Move / Rotate / Scale tools keep their own Ctrl / Shift
  middle drags.
- **Hotkey Editor: Search by Hotkey with modifiers** (#734): typing modifiers alone ("Shift", "Ctrl+Shift") lists
  every hotkey that uses them, and a typed key finds that key with at least the typed modifiers, like Maya's Hotkey
  Editor: "R" lists Ctrl+R and Shift+R, "Shift+R" lists Ctrl+Shift+R too.

### Changed
- **Mesh > Remesh** (#658): builds real triangles and keeps an editable polyRemesh node (Max Edge Length, Collapse
  Threshold, Smooth Strength in Channel Box INPUTS and the In-View Editor) instead of adding Blender's voxel Remesh
  modifier. Faces become triangles like Mesh > Triangulate, edges longer than Max Edge Length are split at their
  middle (the longest first), edges shorter than Collapse Threshold % of it are collapsed to their middle, and Smooth
  Strength moves the points off the mesh border a little toward their neighbours. UVs and materials follow the new
  triangles. Near open borders and on curved surfaces Maya can split a little less. Scenes saved with an earlier
  version keep their Remesh modifier.
- **UV Optimize on a whole shell** (#521): a shell with nothing held keeps its UV area and is turned and moved as one
  piece to lie as close to its old UVs as it can, instead of keeping one of its UVs exactly in place. Quads still
  split along their shorter 3D diagonal.
- **UV > Automatic** (#488, #150): each face takes the plane closest to its own normal (on a tie, the plane along
  X), faces on one plane that share an edge form a shell, and the shells are packed in rows into 0-1 at one scale.
  The planes are the same as before for every Planes choice. Fewer pieces now gives the same shells as Less
  distortion.
- **Circularize** (#465, #658): Normal Orientation Edge Loop takes the plane that fits the edge loop best. On a
  block of faces the inner points are relaxed twice toward their neighbours, all at once, so a symmetric block
  stays symmetric and the same input always gives the same result.
- **IK handles on chains of three or more bones** (#181): Blender's IK constraint now solves the whole chain. The end
  joint still goes to the handle, the Pole Vector and Twist still set the bend plane, and a straight chain still
  stays straight without rolling; the joints in between can bend differently than before. A scene saved with an
  earlier version drops the kit's old helper pieces (a hidden empty and a Copy Rotation per bone) the first time
  its handle updates.
- **Clamped tangents on rotation curves** (#210): a key is held flat when a neighbouring key is within 0.05 radians
  of it, as on Maya rotation curves, so keys a few degrees apart keep it flat; before, the kit used 0.05 degrees.
- **Orient and parent constraint Interp Type** (#168): with Average, a target whose parent is turned is read the way
  Maya reads it, so the blend between targets goes the same way round as in Maya. No Flip on an owner whose rotate
  order is not xyz picks the same side as Maya.
- **Orient Joint** (#161): an end joint keeps its frame unless the secondary axis is set with auto orient, like Maya
  (joints made with the Joint Tool still end lined up with the world). A joint that sits on the line to its parent
  takes its second axis from its own frame instead of its parent's.
- **Default pole vector of an RP IK handle** (#162): it is worked out with the start joint at its preferred angle
  too, so a start joint turned by hand no longer changes it, and in the start joint's parent space, so an unevenly
  scaled skeleton gets the same pole vector as in Maya. A straight 2-bone chain gets the preferred angle 90° about
  its middle joint's own Y axis, and only when that joint has no joint orient, rotation or preferred angle, like
  Maya.
- **UV Optimize on quads with diagonals of the same length** (#521): such a quad is split along its corners 1 - 3,
  like Maya.
- **Default pole vector of a straight RP chain**: when two axes are equally good, the last one is taken, like Maya.
- **Parent constraint offset**: the offset rotation of a target is read as a plain Euler rotation.
- **RP handle on a 2-bone chain** (#162): the elbow keeps bending toward the pole vector when the upper bone turns
  far away from the line from the start joint to the handle; before, it could flip to the other side.
- **Skinning** (#164): Maintain max influences drops the earlier of two equal weights and gives the weight to the first
  influence when only locked influences stay; Mirror Skin Weights keeps every influence it copies; Closest in
  hierarchy starts at the joint closest to the point and takes joints along the hierarchy until it has Max
  influences, every end joint included; at equal distances (a left / right pair) the earlier joint is kept.
- **Tension deformer**: meshes with quads and faces of five or more corners bend and stretch like in Maya.
- **Bevel Force Parallel** (#658): each side of a bevel band takes the larger of the distances at its two ends, and a
  point on two band sides goes where the two sides meet.
- **Marking menu items with Shift / Ctrl held** (#742): letting go on an item of a Shift+RMB or Ctrl+RMB marking menu
  runs the command with its saved options, like Maya; only the option box (□) opens the options window. Before, the
  held key was read as a Shift / Ctrl+click on the item, which opened the options window of Layout UV, Unfold,
  Optimize, Extrude, Bevel and the like.
- **Backface culling from Display > Polygons** (#731): the check items, Reset Display and the marking menu's
  "Backface Culling on / off for All Polys" set every 3D View and the Four View panels kept for later, like Maya's
  polygon display; before, only the largest view changed.
- **Shaded display (5) shows metal and roughness** (#721): kit materials keep their viewport display Metallic /
  Roughness equal to the material's own values, so the kit's 5 shows a metal material's shine without switching to 7.
  A value fed by a texture keeps the display value; materials made in Blender keep Blender's own display values.

### Fixed
- **Manipulator drags in heavy scenes** (#741): the Move, Rotate and Scale manipulators, the Universal Manipulator and
  the edge-constrained Rotate drag no longer work through every queued mouse move: in a rig with hundreds of bones and
  drivers a short drag froze for seconds. Only the newest mouse position is previewed; the result and the single undo
  step are the same.
- **Picking vertices after Smooth** (#720): every viewport redraw checked the whole smoothed mesh to find whether it
  was still the result of its Smooth node, so vertex picking lagged after Mesh > Smooth. The answer is now kept until
  the mesh changes, is undone or redone.
- **Transfer Attributes, Component sample space** (#728): every face corner takes the source corner at the same vertex
  of the face with the same vertices, like Maya, so a mirrored copy (faces running the other way round, same point
  numbers) takes the right UVs, and the UVs stay live. Points, normals and point colors go by point number. The
  matching through UVs that Component did before is now the UV sample space, which no longer reports an error.
- **Four View pressed twice** (#732): pressing a layout again (or tapping Space again) while it was still being made
  split a panel again, and after that every press added three panels. A press while a layout is still being made now
  changes nothing, Single Pane joins every 3D View panel beside the kept one back into one, and Four View, Space or a
  panel arrangement on a viewport of stray panels first joins them into one.
- **Ctrl+double-click deselects a shell** (#733): on a face or vertex it removes the shell under the mouse from the
  selection (on an edge its edge loop, with Symmetry the mirrored side too), and Ctrl+Shift+double-click adds it, like
  Maya. Before, it ran Blender's loop deselect, which removed nothing or a face loop.
- **UV snapping with X** (#740): while D / Insert edit the UV Editor's pivot, and while moving UVs with the Move
  manipulator or the middle drag, X puts the pivot or manipulator on the UV grid every 0.05 (the 0.1 grid lines and the
  halves between them) at any zoom and with every Snap Base, like Maya; an arrow snaps only its own axis. Before, the
  snapping used Blender's zoom-dependent UV grid steps, which did not line up with the drawn grid. A middle drag during
  the pivot edit moves the pivot instead of the UVs.
- **F8 over the UV Editor** (#730): F8 (Object / Component) and a key given to it in the Hotkey Editor now work with
  the mouse over the UV Editor too.
- **Game Exporter Model tab** (#723): Export All left the startup cameras (persp, top, front, side) in, so Multiple
  Files wrote a file for each. The Model tab now leaves the startup cameras and control shapes out, as the Animation
  Clips tab did, and Multiple Files writes no file for a top object with nothing the Cameras / Lights boxes let through.
- **Middle-dragging hidden objects in the Outliner** (#724): a hidden object picked in the Outliner (or hidden with H
  while selected) is dragged with the others and parented or reordered like a visible one; it stays hidden.
- **Wireframe display** (#721): Wireframe on Shaded no longer shows orange pixels beside the green selection wire
  along outlines, and in wireframe shading the wire of many unselected objects is drawn in one pass, so orbiting and
  dollying a big scene is about as fast as with Maya mode off.
- **Shift during a navigation gizmo drag** (#737): Shift no longer ends a drag of Blender's navigation gizmo.
- **Referenced files that changed** (#744): objects and collections the referenced file added after it was referenced
  come in when the scene is opened and on Reload Reference (at the top of the file's scene and as new members of its
  collections, named ns:name), and nodes the file deleted go. The reference's existing nodes keep their edits, and a
  file referenced twice gives each reference its own copies.
- **Keying referenced joints animated in their file** (#745): S and Key Selected set nothing on the joints of an
  animated referenced skeleton. The first key now gives the node its own copy of the file's animation, the file's keys
  kept: S, Shift+W / E / R, Channel Box Key Selected (only the chosen channels), Auto Key, character sets and
  setKeyframe.

## [0.30.0] — 2026-12-10

**Smooth Linear, Target Weld, hotbox zone menus and snapping on the extrude manipulator:** more greyed-out rows of the
modeling nodes work, and the reports that came in after 0.29.1 are fixed (Target Weld, the Maya | Blender
switch, marking menus in the hotbox, IK on a straight chain, UV Editor keys, extrude snapping, Mirror, constraints in
referenced rigs and more).

### Added
- **Bevel: Force Parallel** (#658): the polyBevel node's Force Parallel row is no longer greyed out. On, the two new
  points at each end of a bevelled edge on the same side sit at the same distance from the edge, so the band sides
  run parallel to the bevelled edges, like Maya. With Chamfer off, round corners are matched point by point across
  the joint's edges. Off keeps the bevel as before.
- **Smooth: Method Linear** (#658): Mesh > Smooth's option window has Add divisions Exponentially / Linearly, and the
  polySmoothFace node's Method, Subdivision Levels, Divisions Per Edge, Push Strength and Roundness rows are no longer
  greyed out. Linear splits every edge into Divisions Per Edge + 1 pieces, smooths the split mesh, pushes the points
  back out by Push Strength and evens that push with Roundness, like Maya; Subdivision Levels repeats it. The rows of
  the method the node doesn't use are greyed out. Exponential results are unchanged.
- **Smooth: Smooth UVs, Keep Map Borders and Keep Border** (#658): these polySmoothFace rows are no longer greyed out.
  Smooth UVs (off at first, like Maya) smooths the UVs like the points: inside a UV shell they move the same way,
  map borders stay (Keep Map Borders Internal or All) or slide along the border (None), and with Keep Border off the
  UV corners of the mesh border slide too. Off, the UVs are split evenly as before.
- **Mirror: Mirror Plane Center** (#658): the polyMirror node's Mirror Plane Center rows are no longer greyed out.
  The value on the mirror axis moves the mirror plane the same way Offset does; the other two don't move it, like
  Maya.
- **Target Weld: middle-button drag merges to the center** (#704): with the Target Weld Tool, dragging a vertex or
  edge onto another with the middle mouse button merges them half-way between the two, whatever Merge To is set to,
  like Maya. A left-button drag still follows Merge To.
- **Hotbox zone menus per mouse button** (#706): in the Marking Menu Editor, a marking menu of your own can be
  used in a hotbox zone (North, South, East, West or Center) with the left, middle and right mouse buttons you pick,
  like Maya's Use marking menu in: Hotbox. A click with that button in that zone opens it; a zone button without a
  menu of its own opens the zone's menu as before.
- **Hotbox stays up after its menus** (#707): with Space still held, the hotbox stays drawn under a menu opened
  from it (a menu name's dropdown or a zone's marking menu) and is still there when that menu closes, like Maya:
  open the next menu without pressing Space again.
- **Maya | Blender switch remembers the Maya workspace** (#705): switching back to Maya shows the Maya workspace
  that was shown when you switched to Blender (UV Editing, Animation, ...), like Maya opening its last workspace.
  The first switch shows Maya Classic.

### Changed
- **Target Weld: UVs like Maya** (#704): Preserve UVs is off by default, like Maya.
  - **Off:** the UVs stay where they are. Where the merged vertices share a UV shell, they take the average of their
    UVs.
  - **On:** the UVs of each moving vertex move with it in every UV shell it is in, then the same averaging applies.
    With Merge To Target the merged vertex keeps the target's UV; Merge To Center gives the UV half-way between them.
  - Across a UV seam, the moving vertex keeps its own UV in the shell the target isn't in. Before, the merged vertex
    took the target's UV in every shell.

### Fixed
- **Time Slider bookmarks at 100 % display scaling**: in the Maya layout at UI scale 1.0 only the lowest row of a
  bookmark's coloured bar took a click; the rows above it belong to the border with the area above. With bookmarks
  the Time Slider ruler now starts under that border, so a click, Ctrl + double-click or Ctrl + drag works anywhere
  on the bar.
- **UV Editor grid lines are sharp at 100 % display scaling**: the 1 px grid lines are drawn on whole pixels instead
  of half-dark over two pixel rows, and far from 0-1 when zoomed out they stay on their UV values (they had drifted by
  up to a few pixels).
- **Extruding faces again after an extrusion of distance 0** (#713): with Keep Faces Together on, every selected face
  now moves, also when some of their points sit at the same place as others (an earlier extrusion that was not
  dragged, or faces extruded apart). Before, only some faces moved and the rest stayed behind, joined by stretched
  faces and loose edges. The same holds for Extrude along a curve and for `cmds.polyExtrudeFacet`.
- **Extrude manipulator snaps** (#711): dragging a translate arrow or plane handle of the extrude manipulator (also
  of edge extrusions, Duplicate Face, Extract and Transform Component) now snaps like the Move manipulator:
  grid (X), curve (C), point (V) and step (J) snapping, from the Status Line snap buttons or the keys held before or
  pressed during the drag. With grid snapping the face lands on a grid line along the arrow; with point snapping it
  goes level with the vertex nearest the mouse. The Mirror manipulator's arrow (Mirror Plane Center) snaps the same
  way, and the Smart Extrude move arrow now snaps to the grid, curves and points too (X / C / V held or pressed during
  the drag). Step snapping on these handles follows J only, not the Move Tool's own Step Snap setting. The Universal
  Manipulator's centre arrows keep snapping to points and curves but no longer to the grid, like Maya.
- **Mirror no longer fails with a Python error** (#712): with Cut Geometry on, turning Direction or Axis (or moving
  the mirror plane) so that the whole mesh lies on the side the cut takes away, or so that the plane lies on one of
  its faces, raised "The attributes do not produce a valid polyMirror" and refused the change, also when going back
  to Object Mode. Like Maya, these are valid results now: the mesh is cut away (or only that face is left) and turning
  the value back mirrors it again. A manipulator drag to values a node can't build keeps the last result instead of
  stopping with an error.
- **No red insides or white materials in the Maya layout** (#714, #716, #717): the Maya layout's views started with
  Two Sided Lighting off, shown with Blender's Face Orientation overlay, which paints faces in the theme's Face
  Orientation colours: the inside of an open mesh and parts of textured objects turned red, and under a theme that
  colours front faces every material turned that colour. Lighting stays Blender's, which lights both sides of a face,
  so the views start with Two Sided Lighting on again, as in 0.28. Lighting > Two Sided Lighting off still marks the
  faces that point away from the camera.
- **Duplicating a group keeps its children in place** (#715): Duplicate, Duplicate Special and Duplicate with
  Transform on a group (or locator) that is away from the origin, turned or scaled put the copies of its children
  somewhere else, as if the group's move were applied twice. The children's copies now sit exactly on the originals,
  like Maya.
- **IK handle on a straight chain no longer twists it** (#708): on a chain of 3 or more bones drawn perfectly
  straight, the start joint rolled a quarter turn about the chain as soon as the IK handle was made, twisting the
  skin bound to it. The chain now stays as it was and, like Maya, only turns toward the handle when it moves.
- **UV Editor component keys you set before updating** (#709, #710): a key given to SelectVertexMask, SelectEdgeMask,
  SelectFacetMask or SelectUVMask in the Hotkey Editor before the UV Editor had its own items for them now works there
  too, from Object Mode as well: 1 (your key for vertices) no longer gives the UV component, and 2 no longer does
  nothing in Object Mode. The UV Editor's items take the row's key when the Maya keys come on.
- **Ctrl+X tooltip in Japanese and Chinese** (#703): the tooltip shows its mesh edit mode line as in English.
- **Status Line and Shelf rows after a Maya | Blender switch** (#705): cleaning up after a switch to Blender no
  longer removes what marks the Status Line and Shelf rows while a Maya workspace still uses them. Those rows could
  turn into empty Image Editors after switching back to Maya.
- **Constraints of a referenced rig** (#667): a referenced rig follows its own controls. Joints with an orient,
  point, parent or scale constraint follow the referenced targets, and IK handles follow their Pole Vector targets,
  right after Create Reference, after the scene is saved and opened again, and after Reload. The rig's hidden
  constraint helpers come in with the reference, and Remove Reference takes them away again. A reference made with
  an earlier version picks this up when it is created again (Replace Reference or a new Create Reference).
- **Grid snapping follows the Maya grid** (#718): Snap to grids (and holding X) lands on the grid's finest lines,
  Grid lines every / Subdivisions, like Maya, also after Display > Grid ❒ changed them, after a new Linear unit in
  the Preferences window grew the grid, and after the scene's unit system changed. Before, the snapping step stayed
  at one centimetre, so in those cases the objects did not land on the drawn grid.
- **Hypershade Select Objects with Material** (#719): when a mesh uses the material on only some of its faces, those
  faces are selected (Edit Mode, face selection), so Isolate Select shows just them; objects that use it on every
  face are selected as objects. The same in the Edit menu, the node's marking menu and the swatch menu.

## [0.29.1] — 2026-12-08

**Pivot pick, Surface constraint, UV Editor keys and smaller fixes, from your reports:** D + click picks the pivot
with a real keyboard, Move with Transform Constraint Surface slides points across their own faces, the UV Editor's
component keys work from object mode and after remapping, and Ctrl+X, Boolean shading, Working Units, the Layer
Editor's colour boxes and the Hypershade Browser's names behave as expected.

### Fixed
- **D held + click picks the pivot** (#695): with a real keyboard, Blender's annotation keys (D + click / drag,
  D + right-click) took the click before the pivot pick. Maya mode leaves those keys out; the Annotate tool keeps its
  own keys, Ctrl + drag with its Pencil still erases.
- **Transform Constraint Surface** (#696): a Move drag in mesh edit mode keeps each selected vertex on the nearest
  point of the surface as it was when the drag began, so a vertex slides across its own faces instead of only along
  the neighbouring edges. With Preserve UVs on, Blender's surface snapping is used as before.
- **UV Editor component keys** (#698, #699, #700): with the mouse over the UV Editor, F9 / F10 / F11 / F12 / Alt+F12
  enter Vertex / Edge / Face / UV / UV Shell the same way as the UV Editor's marking menu, from object mode too, so
  Edge entered by a key highlights edges and the marquee picks every edge it touches, and the Vertex key leaves UV
  mode. Keys set for these commands in the Hotkey Editor move the UV Editor items with them. Over other Image Editors
  the keys pass through.
- **To UV Shell and the other selection conversions show in the UV Editor** (#702): with UV Sync on, converting the
  selection from a marking menu selected the faces in the 3D View but left the UV Editor's selection as it was.
- **Ctrl+X in mesh edit mode** (#703) cuts the selected components: they are copied and deleted.
- **D + V in the UV Editor** (#703): dragging the manipulator's centre square with V held puts the pivot on the UV
  nearest the mouse, and the pivot stays there after release. An axis arrow with V held still moves the pivot along
  that axis only.
- **Boolean shading** (#703): the baked result (Construction History off, or after Delete by Type > History) has
  hard edges where the meshes met, so flat sides no longer smooth into the cut.
- **Working Units and the grid** (#703): a new Linear unit saved in Preferences keeps the grid's numbers in the new
  unit.
- **Marking menu lists** (#703): list rows are shorter, so long lists fit under the ring more often.

### Changed
- **Layer Editor colour box** (#701): a display layer without a colour shows an empty box crossed from bottom-left to
  top-right instead of an X that looked like a close button; a layer with a colour shows a box filled with it.
- **Hypershade Browser** (#694): swatches and the names under them start at the left of their cell, in every swatch
  size and tab, so names line up down a column like the List view.

## [0.29.0] — 2026-12-07

**UV Editor, surfaces and crease sets, from your reports:** slide UVs along their edges, UV Editor selection and
colours, UV / To UV Shell, Surfaces commands that follow their curves, a Crease Set Editor, Quad Draw welding to any
vertex, Polygon Type that starts solid, Create Reference that keeps every parent and joint size, and a set of
viewport fixes.

### Added
- **Slide UVs** (#691): in the UV Editor, Ctrl+Shift held at the press of a Move manipulator handle drag (or
  Ctrl+Shift + middle drag with the Move tool) slides every selected UV along the UV edge that goes most along the
  drag, like Maya. The UVs share one fraction of their edges and stop at the far ends; a drag away from every edge
  leaves a UV in place. The drag stays a slide until it ends; release makes one Move undo step, Esc puts it back.
- **Crease Set Editor** (#689): Windows > Modeling Editors > Crease Sets opens a table of crease sets (Color, Set,
  Crease, Members, Selected) with New, Add, Remove, Select and Delete. A component belongs to one set at a time;
  changing a set's Crease creases all its members; removing a member or deleting a set clears its crease. The Edit
  menu has Select Crease Sets From Selection, Bake Crease Values to Mesh, Create Crease Sets from Mesh and Set Edge
  Hardness from Crease Values. The creases are Blender's own edge and vertex creases; one undo restores a set and
  its creases together.
- **Surfaces follow their curves** (#690): Revolve, Loft, Extrude, Birail 1, Boundary / Square and Planar results
  are rebuilt when an input curve's CVs move (also in Edit Mode) or the curve object moves. CVs moved on a NURBS
  result keep their offset, a result moved away stays where it was put, a renamed curve keeps its link, deleting an
  input curve leaves the surface as it is, and copies of a result carry no history.
- **Hold Tab + drag** (#687): in Edit Mode, holding Tab and dragging with the left mouse button picks the visible
  vertices, edges or faces the cursor passes over; Shift adds, Ctrl removes, one undo takes the drag back. A Tab tap
  keeps its own action.
- **Shift+double-click after a loop pick** (#687) adds the second edge's whole loop.
- **Unfold Method Legacy** (#687): UV Editor > Unfold options have Method Unfold3D / Legacy with the Legacy options.
- **FBX joint Radius:** exporting a rig writes each joint's Radius as its skeleton size and importing reads it back,
  so joint size survives an FBX round trip.

### Fixed
- **Texel Density** (#693): UV Toolkit / UV Editor Get and Set count pixels per centimetre whatever the scene's length
  unit, like Maya. A 2 m cube on a 2048 map now reads 2.56 in a metre scene as well (it read 256, pixels per metre).
  Set scales each shell about the centre of its UV bounding box.
- **Soft selection colours during a B drag** (#691): in the UV Editor the colours follow the falloff radius on every
  frame of the drag instead of after the release.
- **UV and To UV Shell** (#688): UV (marking menu, F12) only switches the component type to UV, picking and
  converting nothing; To UV Shell keeps the component type and grows the selection to every UV shell it touches.
- **UV Editor component colours** (#686): with Component Colors on, selected UVs are green and selected vertices
  yellow, like Maya; edges between them keep the wire colour.
- **Faces after Cut** (#684): Face mode set with Blender's select mode buttons or keys now picks only the face's own
  UVs, so neighbouring faces' UVs no longer move with it; the UV shell count names the picked UVs' shells only.
  Turning UV Sync Selection off from the header picks one UV again.
- **UV edge marquee and lasso** (#683) pick every edge they touch, like Maya.
- **Polygon Type** (#685): starts as "3D Type", upright, readable from the front view and 2.5 units deep; the
  Attribute Editor's Extrude Distance is the whole depth.
- **Ctrl+G, P and Shift+P** (#681) work with the mouse over a view's menu bar or tool bar.
- **Layer Editor create buttons** (#682) have their own tooltips; the Anim tab's two create buttons too.
- **Quad Draw Auto Weld** (#689): a dragged vertex welds to any vertex within the weld radius, inner vertices too;
  welding two corners of one face removes that face.
- **Wireframe on Shaded** (#689): a selected object's wire is drawn in the selection colour only; Blender's own wire
  no longer shows through on slanted faces.
- **Blender Modifiers window** (#689) opened from the Attribute Editor follows the selection; Copy Tab still stays
  on its object.
- **Create Reference of a rig** (#667): every object keeps its parent in a rig whose skeleton and controls use each
  other, and joints keep their size when a rig is referenced, reopened, reloaded, imported, linked or appended into a
  scene with other units.
- **Alt+RMB dolly speed** (#687) follows the view's width; orthographic views and cameras change their width evenly.
- **Marquee in Edit Mode** (#687) draws no hidden wires while dragging; hidden components are still picked.
- **Back faces** (#687): the Maya layout views start with Two Sided Lighting off, so back faces are marked.
- **Camera views** (#687) draw Blender's camera frame only while a gate shows.

## [0.28.0] — 2026-12-05

**UV Editor, lights and references, from your reports:** UV Distortion and a UV grid with axes and values, = / - for
the UV manipulator, one-click Planar Mapping and projections from Object Mode; a Light Editor, a Light Linking
Editor and light Attribute Editor tabs laid out like Maya's; Create Reference brings a rig in once and keeps it
working; the Move tool slide, Alt+RMB dolly, the Snap Together Tool, the marquee and Lasso face rules, and a crash
when Space went back from a maximized pane.

### Fixed
- **Space over the Time Slider; crash going back from a maximized pane** (#671): a Space tap over the Time Slider,
  the Shelf, the Status Line, the Tool Box or the right dock changes no layout, like Maya, where they are not panels;
  holding Space there still opens the hotbox. A Space tap that brought a maximized pane back switched the layout
  while Blender was still handing the same event to the layout it had just freed, so Blender crashed now and then;
  the tap now switches the layout right after that event.
- **Alt+RMB dolly direction** (#672): a drag right or down zooms in, left or up zooms out, like Maya; before, a
  vertical drag zoomed the other way, so a down-right diagonal cancelled itself out. The same holds for the
  Alt+LMB+MMB chord, the Dolly tool, camera and orthographic views and the UV / Image Editor; Invert Zoom Direction
  (Mouse) still reverses both.
- **Move tool slide** (#670): Ctrl+Shift+drag on a Move handle, Ctrl+Shift+middle-drag and the Edge transform
  constraint move the selection the way the handle would (its axis, its plane, the free move for the centre) and put
  every vertex on one of its own edges by the same fraction. A loop dragged across its edges stays put; a drag along
  an edge slides only its leading end. Esc puts it back, one undo step takes it back. The Keyboard = Blender
  preference says that these Maya manipulator keys are off there.
- **Switch with a startup file saved in the Maya layout** (#669): the Blender side shows Blender's workspaces and
  Maya mode comes back with its Shelf and Status Line every time; before, the Shelf and Status Line rows became
  empty Image Editors.
- **Create Reference of a rig** (#667): a rig comes in once (before, 9 or 10 stacked copies), each collection and
  object is overridden on its own so skins, parents, constraints and drivers point at the referenced copies, the
  controls (IK handles, pole targets, locators) stay in the reference's group and drive the skeleton, joints keep
  their size next to meshes from a file with other units, and it all stays after saving and reopening. A second
  reference of the same file gets its own overrides.
- **Graph Editor driven keys on Vulkan** (#668): driven-key curves, their keys and the selected keys' tangents are
  drawn on every GPU backend, with handle points at the tangents' ends; before, the keys were missing on Vulkan.
- **Motion path on a scaled or turned path** (#666): an object on a path scaled differently per axis keeps square
  axes and its own scale; with Follow off it keeps its own rotation and only its position follows the path.
- **Bevel World Space on mirrored objects** (#663): a mesh mirrored by negative scale and scaled per axis gets the
  right bevel at once (before, the first bevel came out wrong or made nothing).
- **UV projections from Object Mode** (#677): Cylindrical / Spherical run on an object selection project every face
  of the selected meshes while the UV Editor is in a UV component mode; before, they projected nothing.
- **UV Editing shelf Planar Mapping** (#676) runs UV > Planar, so one click projects.
- **UV Editor Wireframe / Shaded icons** (#673) switch the shaded UV display like View > Wireframe / Shaded.
- **UV Editor = / -** (#675): = / Shift+= / - over the UV Editor size the manipulator like in the viewport (the
  numpad keys still zoom). UV > UV Editor from Object Mode stays in Object Mode and shows the selected meshes' UVs;
  its RMB menu picks the component, like Maya.
- **Light Radius in the Channel Box** (#664): point and spot lights show Light Radius after Shad Color, and Radius in
  the Attribute Editor's renderer section; both are the light's Radius.
- **Lengths on scaled objects:** Extrude, Duplicate Face, Extract, Circularize, Transform Component, Extrude along a
  curve and Insert Edge Loop's Equal distance work in world lengths on an object scaled per axis, so the result is
  the same as on the object with its scale applied (#678).
- **Booleans with a mirrored object** (#679): Slice, Hole Punch and Cut Out with a negative-scale object cut the
  right side.
- **Lasso on dense meshes** (#680): a Whole face lasso over 90,000 faces takes about 0.16 s instead of 4.8 s.
- **Primitives and Create UVs** (#658): capped Cone / Pyramid / Prism number their rings like the Cylinder, from the
  bottom cap's innermost ring outwards; round cap rings are evenly spaced in UV; Round Cap Height Compensation keeps
  the caps inside a low cylinder or pipe; every Create UVs choice of Cylinder, Prism, Helix, Pyramid, Cube, Cone,
  Sphere and Plane gives its own layout.

### Added
- **UV Distortion and the UV grid** (#674): View > UV Distortion, its icon and 7 colour each face white, red or blue
  by how much its UVs stretch it compared with the other faces of its shell, in Edit Mode and Object Mode. The UV
  Editor grid runs from -10 to 10 with 0.1 lines, whole-tile lines, blue axes with red U and green V for the first
  half unit, and values along the axes that thin out with the zoom.
- **Light Editor:** Windows > Rendering Editors > Light Editor and the Status Line button open a table of the
  scene's lights with Enable, Isolate, Color, Intensity and Exposure; Isolate turns the other lights off, every click
  is one undo step.
- **Light Linking Editor window** (#665): Light-Centric / Object-Centric open two lists side by side, Light Sources
  and Illuminated Objects, each with an Edit menu and a search field; a click on a right row links or unlinks it.
  The links are Blender's light linking, so EEVEE and Cycles render them. Select Lights Illuminating / Shadowing
  Object select the lights whose linking reaches the selection.
- **Light Attribute Editor** (#638): a Renderer section for both engines (temperature, exposure, normalize, radius,
  ray visibility, EEVEE influence, Cycles bounces, light group), rows the current engine doesn't use greyed with its
  name; Emit Diffuse / Emit Specular switch the light's diffuse / glossy rays; area Normalize after Decay; spot
  Decay Rate, Cone Angle, Penumbra Angle and Dropoff in degrees like the Channel Box, spot Light Radius under
  Raytrace Shadow Attributes.
- **Rendering:** a Renderer menu in the Rendering menu set (Render View, Area Light, Skydome Light, Physical Sky,
  Light Portal); a Common / renderer / AOVs tab row in Render Settings; Render View with the pass and channel choice
  in its header and Remove All; Attribute Editor render rows that follow the render engine; Hypershade's Blender
  nodes of one engine greyed with its name in the other.
- **Snap Together Tool** (#659): the first click marks the point on the object to move, the second the target point
  with a dashed guide; Enter snaps (one undo step). The option box holds Move and rotate / Move only and Snap to
  polygon face.
- **Select faces with Whole face / Center** (#661): a preference for the marquee and the Lasso in the 3D View and
  the UV Editor; Center shows the face centres as dots. The Lasso takes every edge it touches, like the marquee.
- **Circularize: Normal Orientation and Alignment** (#658).

## [0.27.2] — 2026-12-03

**Pivots, snap keys, edge selection and the In-View Editor, from your reports:** D / Insert pivot editing snaps to
any mesh and works for curves, lattices and in the UV Editor; snap keys work at any moment of a drag, with no axis line
across the view; Shift+double-click on edge rings and borders; a thinner component wire and no grey last face in the
UV Editor; joints with driven keys and editable driven-key curves in the Graph Editor; and In-View Editor boxes with
Maya's rows, row drag and configure menu.

### Fixed
- **Add Divisions with Divisions 2 or more** (#657): Divisions is the number of levels, like Maya's: each level cuts
  every face into quads at its edges' middles and its middle (the centre of its outline), so Divisions 2 makes a quad
  a 4 x 4 grid, and a triangle or a five-sided face becomes quads too; before, Divisions 2 made a 3 x 3 grid, a
  triangle four triangles and a five-sided face kept its shape.
- **Local Translate X / Y inside a curved extrusion** (#656): on a curved region of faces (a band round a sphere, a
  cylinder's side) the vertices inside the extruded region move along their own surface, like Maya's; before, they
  took the mean of their faces' directions and the region tore (some vertices hardly moved).
- **D / Insert pivot editing for curves, lattices and in the UV Editor** (#641): with the Move, Rotate or Scale tool, D
  (held, or a short tap to toggle) and Insert edit the pivot of curve CVs, surface CVs and lattice points like mesh
  components: the handles move and turn only the pivot and the points stay; the placed pivot then stays for Rotate
  and Scale, goes along with a Move drag and is dropped by a new selection. A click on a mesh places it; a click on
  the CVs or on empty space changes nothing, like Maya. In the UV Editor D / Insert edit the UV manipulator's pivot
  the same way: the U and V arrows drag it along U or V, the centre freely, the UVs stay; Rotate and Scale then turn
  and scale about it, a Move drag takes it along, a new UV selection drops it, and a click away from the manipulator
  ends the edit; X held or pressed during a pivot drag puts the pivot on the UV grid point nearest the mouse. Before,
  D and Insert did nothing there.
- **Undo of a component pivot edit** (#648): in component mode (and in the UV Editor) each pivot edit is one undo step, like
  Maya's: Ctrl+Z puts a dragged, turned, picked or reset pivot back and Shift+Z brings it forward again, and Ctrl+Z
  after a Move drag that took a UV pivot along takes both back. A pivot drag with X / C / V snapping is one step too
  (before, it also left an empty step). Before, Ctrl+Z left the pivot where it was.
- **UV Toolkit Pivot with Rotate and Scale** (#649): after the UV Toolkit's Pivot buttons, the UV Editor's Rotate and Scale
  turn and scale the UVs about the picked point, with Pixel Coordinates on or off. Before, with Pixel Coordinates off
  (the default) they turned them about a point far outside the UV range.
- **Curves, lattices and joints: only the manipulator during a drag** (#646): Move, Rotate and Scale manipulator drags on
  curve and surface CVs, lattice points and joints (joint Edit Mode and Pose Mode) draw only the manipulator, like on
  objects and mesh components, and X / C / V / J pressed or let go during the drag snap at once. Joints now get the
  Maya manipulator too, at the joint's pivot with its axes; a click on it still picks the joint under it. Before, a
  long line ran across the view along the axis and the snap keys did nothing during the drag.
- **Shift+double-click on edge rings and borders** (#628): pick an edge, then Shift+double-click the parallel edge right
  next to it across one quad = the whole edge ring; Shift+double-click a second border edge = the border edges between
  the two (round corners, the shorter way), a neighbouring one = the whole border, like Maya. Before, the neighbours
  gave only the two edges and two border edges the whole border. In the UV Editor a double-click on a UV border edge
  selects just that edge (Shift adds it), like Maya; before, it took the whole side.
- **Custom pivot slide and its axes** (#610): Esc during a D + drag slide no longer stops it; the pivot slides on until
  the button is let go, like Maya. In component mode a picked component's axes always make the Move and Rotate axis
  orientation Custom, also when they are the World axes; before, the orientation stayed as it was then (World, or the
  object's axes with Object).
- **No band on the last edge picked** (#637): in edge mode, edges picked around a face (or every edge selected and one
  clicked) all look the same, like Maya; before, the last one had a thick white band. The Wedge hinge mark now shows
  only for an edge picked on a face that was picked as a face (face mode, then edge mode and the edge, or the face and
  the edge in Multi-Component mode).
- **Custom pivot (D / Insert) snaps to any mesh** (#610): while the pivot is edited, a click on a vertex, edge or
  face of any visible mesh, not only the selected ones, puts the pivot there (Shift: position only, Ctrl:
  orientation only), in object and component mode; the pre-selection highlight shows that component, and the
  selection stays. Press and drag slides the pivot over the meshes under the mouse, one undo step for the whole
  slide. The picked axes are Maya's: X along the surface normal, Y along an edge. The pivot orientation rings show
  only their front halves and the arrows, plane handles and centre win where they cross, so grabbing the pivot no
  longer turns it by accident.
- **Hold keys end after an undo** (#639): pressing Ctrl+Z while holding D (pivot edit) or X / C / V / J (snapping) and then
  letting the key go ends the hold as usual; before, Affect Only Origins or snapping stayed on.
- **Object mode D / Insert only with Move, Rotate and Scale** (#640): with the Select tool, D and Insert no longer turn
  pivot editing on, so D + click selects as usual, like Maya and like component mode.
- **Thin component-mode wire** (#624): the blue wire of a mesh in component mode and its orange selected edges are
  one pixel wide, like the green object-mode wire (two pixels at UI scale 2, the width of Blender's own edit edges).
  Before, they were drawn about twice as thick. In UV mode (F12) the wire stays two pixels, so no orange line of the
  selected mesh edges shows beside it. **Shading > Smooth Wireframe** in the view's menu bar now works (#636): it
  antialiases the Maya selection and component wires of that view, like the panel toolbar's anti-aliasing button.
- **Snap keys at any moment of a Move drag** (#622): X / C / V / J held before the drag and let go during it stop
  snapping at once, and can be pressed and let go again as often as you like, like the keys pressed during the drag.
  The middle drag with no active handle and Shift + middle drag snap with keys pressed during them too, and a key
  given to these snaps in the Hotkey Editor works during the drag the same way. Before, a key let go during the drag
  kept snapping until the drag ended, and those middle drags ignored the keys.
- **UV Editor: snap keys at any moment of a manipulator drag** (#634): X (grid), V (UV points) and J (step) pressed
  during a drag of the UV Move, Rotate or Scale manipulator, or during the middle drag of these tools, snap at once,
  and let go stop snapping at once, as often as you like; a key held before the drag works as before, and a key given
  to these snaps in the Hotkey Editor works the same way. The snapped results are those of Blender's UV snapping.
  Only the manipulator is drawn, and the drag is one undo step. Before, the keys pressed during the drag did nothing
  (X drew an axis line), and a key let go during it kept snapping until the drag ended.
- **UV Editor: Shift + middle drag** (#642): with the UV Move or Scale tool, Shift + middle drag moves or scales the
  selected UVs along U or V, whichever the drag goes along first, like Maya and like the 3D View; before, it did
  nothing.
- **UV Editor: Scale drag by the drag length** (#644): the UV Scale manipulator's factor is 1 plus the horizontal drag
  (the vertical drag for the V box) over a fixed screen length, wherever the handle was grabbed, like Maya and the
  3D View's Scale drag; a middle drag up or down changes nothing and to the left shrinks. Before, the factor was the
  mouse's distance from the pivot over the press point's, so a press near the pivot scaled far too fast and moving
  up or down changed it.
- **Scale manipulator: J at any moment of the drag** (#643): J pressed during an object Scale drag (handle or middle
  drag) steps the scale in tenths at once, and let go stops at once, as often as you like, like the Move and Rotate
  drags; before, J pressed during the drag did nothing and a J held before the drag kept stepping until it ended.
- **No axis line in Shift + middle drags** (#623): Shift + middle drag with the Move and Scale tools draws only the
  manipulator, like the other Move and Scale drags; before, a long line ran across the view along the axis.
- **Rotate manipulator: no axis line across the view** (#632): dragging a Rotate ring, or middle-dragging with an active
  ring, draws only the manipulator, like Maya, and J pressed or let go during the drag steps the angle on / off.
  Before, a long line along the rotation axis and a dashed line to the cursor were drawn and keys during the drag did
  nothing.
- **Move and Scale drags keep the rotation numbers** (#633): an object at Rotate Z 200 (or X 370) keeps those values after a
  Move or Scale manipulator drag; before, they turned into the same rotation written another way (-160, 10).
- **Graph Editor: joints with driven keys** (#630): a joint whose channel has a Set Driven Key is listed under its
  own name with the driven channel, like a keyed joint; a selected joint without keys is listed as its own node too.
  Driven-key curves of joints and objects are now drawn in the graph (the driver's value across, the driven value
  up, in the channel's colour, with their keys). Before, the list showed only the skeleton's node and the graph
  stayed empty.
- **Shift + double-click on an edge ring** (#628): pick an edge, then Shift + double-click a parallel edge across the
  same row of quads to select the edges of the ring between them (the shorter way round a closed ring), ready for
  Edit Mesh > Collapse. Before, the clicked edge's whole loop was added instead.
- **UV Editor: every selected face looks selected** (#621): in face mode the selected faces are drawn with the same
  orange stipple as in the 3D View, all of them alike, and the other faces are not filled, like Maya. Before, the
  last face picked was drawn grey like an unselected face lying over another shell, and in UV and vertex mode faces
  whose corners were all selected were filled too. The stipple follows the faces during a drag. It belongs to
  **Component Colors** in the kit preferences: with it off, or after switching to Blender, the UV Editor fills its
  faces itself again.
- **Shift + double-click on the neighbouring edge selects the whole loop** (#647): pick an edge, then Shift + double-click
  the edge right next to it along its loop, and the whole edge loop through both is selected, like neighbouring
  faces; before, only the two edges stayed selected.
- **Graph Editor: edit driven-key curves** (#635): the keys of a driven-key curve are picked and edited like other
  keys: click (Shift toggles, Ctrl+Shift adds), marquee, left drag on a key or middle drag with the key tools (move,
  turn tangents, scale), Shift drags along one axis, a left drag from a selected key's tangent end turns it, Tangents
  and Curves > Pre / Post Infinity menus, Delete, and F / A frame the curve. Selected driven keys and time keys move
  together, auto tangents stay automatic, the driven channel follows at once, and every edit is one undo step.
  Deleting a curve's last key leaves the channel no longer driven at its current value, like Maya. New driven keys
  are no longer selected when they're made.
- **Graph Editor: copy and paste driven keys** (#645): Ctrl+C / Ctrl+V and Edit > Copy / Paste take the keys of
  driven-key curves, like Maya: the first pasted key lands at the current time number on the driver axis (with the
  paste options' Time Range Clipboard, where it was copied), Merge replaces only keys at the same place, values are
  the ones shown (degrees for rotations), and the pasted keys are selected. They go onto the driven-key curves with
  selected keys, else back onto the curves they came from. Before, nothing was copied.
- **Bevel with Segments 2 or more** (#650): at the end of a bevelled chain on a flat surface the profile runs straight
  across through the old end vertex, and a box corner where two bevelled edges meet keeps the same two corner points
  as with Segments 1, like Maya. Before, the chain end lost a vertex and bent, and the corner points moved.
- **In-View Editor rows** (#650): each node shows Maya's rows in Maya's order. Bevel: Fraction, Segments, Depth and
  Chamfer (Offset stays in Channel Box INPUTS); Add Divisions: Divisions only; Duplicate: Offset, Local Translate Z and
  Keep Faces Together, now a working switch (off: every copied face is a piece of its own); extrude along a curve: the
  plain extrusion's five rows (Twist and Taper stay in Channel Box INPUTS); Bridge: Divisions, Taper, Twist, Direction
  (Source), Direction (Target), Bridge Offset and Curve Type; Cylinder, Cone, Torus, Pipe and Helix lose the extra rows
  and Pyramid gets Number Of Sides. Before, these boxes showed other rows. The Soccer Ball's Radius and Side Length
  change together, like Maya.
- **In-View Editor boxes** (#651, #652): Smooth, Add Divisions (polySubdFace on faces, polySubdEdge on edges, Divisions
  down to 0) and Bridge show their box after the command (Smooth in object mode too), like Maya; Edit Mesh > Transform,
  Disc, Platonic Solids, Gear, Super Shape and the NURBS primitives show none (Transform keeps its manipulator).
- **Reduce and Remesh start values** (#651): Mesh > Reduce starts at Percentage 50, and switching Reduction Method to
  Vertex Count or Triangle Count starts that count at the current result's, so the shape stays; Mesh > Remesh starts
  with Max Edge Length = the mesh's average edge length, like Maya. Before, Reduce started at 0 % and Remesh at
  Blender's voxel size.
- **Primitive rows stop at the slider end** (#653): a row drag on a primitive's In-View Editor stops where Maya's does:
  sizes at 0.01 and 100, subdivisions at their minimum and 50 (Helix, Prism Number Of Sides and Torus Twist at their
  own ends); a typed value can still go past. Before, a drag went on past them.
- **In-View Editor row drag** (#653): a row drag changes a value: a number 0.1 per pixel (Ctrl finer, Shift
  coarser, both together finest), a whole number one per 10 pixels, an angle (Bridge Twist, Wedge Angle) about one
  degree per pixel, and it stops at the value's limits (Fraction 0 to 1, Segments 1 to 12, extrude Divisions 1 to 25,
  Bridge and Add Divisions down to 0, Merge Threshold 0 to 1, a value outside the range comes back into it ...). An On /
  Off row doesn't drag: a click on its value toggles it, a click on its name only selects the row (the same for the
  other rows: a click on the value types it). Rows that don't apply are grey and take no edit, locked values have a
  blue-grey field, and the box widens to fit its names and values.

### Added
- **Pyramid, Prism, Pipe, Helix and Soccer Ball: Height Baseline and Create UVs** (#655): their creation nodes have
  Height Baseline (-1 puts the bottom on the origin, 1 the top; the helix moves by half its Height) and Create UVs
  (None: no UVs; the Soccer Ball keeps its UVs whatever the value), in Channel Box INPUTS and as In-View rows; the
  Pipe has Round Cap Height Compensation (the round caps stay inside the Height).
- **Bevel: Subdivide Ngons and Merge Vertices** (#655): Subdivide Ngons off leaves each corner where three or more
  bevelled edges meet one polygon; Merge Vertices off keeps the vertices the bevel makes on top of each other apart
  (Fraction 1), on merges them within Merge Vertex Tolerance, like Maya's. Force Parallel shows greyed out.
- **Add Divisions: Divisions U / V, Mode, Subd Method; Size on edges** (#655): polySubdFace keeps Mode (Quads or
  Triangles: a fan from each face's middle) and Subd Method (Linear: a quad cut into Divisions U x Divisions V, a
  triangle's edges into Divisions V pieces), polySubdEdge keeps Size (each edge cut into whole pieces at least that
  long), in Channel Box INPUTS and as In-View rows.
- **Smooth: Keep Hard Edge and Keep Selection Border; Circularize: Smoothing Angle** (#655): Keep Hard Edge keeps hard
  edges where they are (their middles and the vertices on them); Keep Selection Border off lets the vertices on the
  border of the smoothed faces slide along it, like Maya's (Method Linear and its rows show greyed out). Circularize
  sets the edges at the vertices it moves hard where their faces meet at Smoothing Angle or more, soft otherwise.
- **Extrude and Duplicate: Pivot, Local Direction, Smoothing Angle, the edge extrusion's handles** (#655): the
  polyExtrudeFace, polyExtrudeEdge and polyChipOff (Duplicate, Extract) nodes keep Pivot (what Rotate and Scale turn
  and scale about; it starts at the centre of the picked components) and Local Direction (what the local X axis
  follows; along a face's normal it takes world Z, then world Y, like Maya's), in Channel Box INPUTS and as editable
  In-View Editor rows. Extrusions keep Smoothing Angle: the edges they make are hard where their faces meet at that
  angle or more (30 at the start), soft otherwise, like Maya's; before, every side edge was hard. The edge extrusion
  now has Translate, Rotate, Scale, Local Translate X / Y, Local Rotate and Local Scale too (each edge turns and
  scales about its middle), and polyChipOff's Duplicate switches between keeping the faces the copies come from and
  taking them out (Extract).
- **Merge, Wedge, Edit Edge Flow, Circularize, Chamfer Vertices and Extract keep their values editable** (#651): each
  leaves its Maya node (polyMergeVert, polyWedgeFace, polyEditEdgeFlow, polyCircularize, polyChamfer, polyChipOff) with
  Maya's In-View Editor rows and Channel Box INPUTS: Merge's Distance Threshold, Wedge Angle and Divisions, Edge Flow
  and Adjust Edge Flow, Circularize's Normal Offset, Radial Offset, Twist, Relax Interior, Evenly Distribute and Add
  Divisions (Normal Orientation, Alignment and Supporting Edges show greyed out), the chamfer's Width (Length and
  Divisions locked), and Extract's Offset, Local Translate Z and Keep Faces Together with its manipulator. Merge to
  Center and Chamfer Vertices show their box after T (Show Manipulator Tool), like Maya. Extract with Separate extracted
  faces on makes the faces an object of their own and shows the node there, still in object mode; so does Duplicate with
  Separate duplicated faces on (before, it ended with the Move Tool and no box).
- **Bevel Mitering and Miter Along** (#650): the polyBevel node has Mitering and Miter Along, in Channel Box INPUTS and in
  the In-View Editor, whose rows are now Fraction, Segments, Depth, Mitering, Miter Along and Chamfer, like Maya's.
  Mitering shapes the corner where two bevelled edges turn in a flat surface: Auto and Uniform keep a sharp outer
  corner, Patch makes the corner a square of quads, Radial rounds its outside with an arc about the inner corner, None
  leaves out the outer corner (each edge stops on the next edge, an arc between them). Miter Along shows Auto greyed
  out (its other choices keep that shape). The Bevel Options window offers Mitering and Miter along too, after Depth,
  and puts them on the node; Miter along is off while Mitering is None, like Maya's.
- **Reduce and Remesh In-View Editors** (#651): Mesh > Reduce and Mesh > Remesh show Maya's rows (Reduction Method,
  Percentage, Vertex Count, Triangle Count; Max Edge Length, with Collapse Threshold and Smooth Strength greyed out) and
  set the Decimate / Remesh modifier from them.
- **In-View Editor configure menu** (#631): every In-View Editor box has Maya's ≡ icon at the right end of its title.
  It opens Copy Attributes / Paste Attributes (the values of one node onto another node of the same type, one undo
  step; another node type keeps its values), Layout: Size (Small, Medium, Large: the box at 1x, 1.5x or 4x, growing to
  the left) and Reset (the node type's default rows), and the node's attributes in Maya's order: a checked one is a
  row of the box, a newly checked one is added at the bottom. A right click on a row opens Move to Top, Move Up, Move
  Down, Remove Attribute and Reset Attribute (the value back to the node's start value, one undo step). The rows and
  the size are kept per node type, for every node of that type, in a new scene and after a restart. Attributes the
  kit doesn't compute yet are listed too and show the node's start value greyed out. Smooth's Continuity now works
  (from a plain split at 0 to the full smoothing at 1), in Channel Box INPUTS and as a row.

## [0.27.1] — 2026-12-01

**UV Editor, Hypergraph and hidden skeletons, from your reports:** UV Editor drag selection, snap keys and framing,
UVs shown in object mode, the Shift+RMB edge / vertex menus and used UV space; the Hypergraph's zoom, keys and hidden
nodes; skeletons hidden with Ctrl+H stay pickable; Show > Lights keeps the lighting; Ctrl / Shift+click on menu items
and Alt+LMB with Emulate 3 Button Mouse on macOS and Linux.

### Added
- **Mirror Plane Rotate on the polyMirror node** (#600): Channel Box INPUTS shows Mirror Plane Rotate X / Y / Z and the
  Mirror manipulator has X / Y / Z rotate rings on the plane's own turned axes (a drag turns the plane about that
  ring's axis); the cut, the copy and the merged seam follow the turned plane like Maya. The manipulator sits at the
  mirror plane centre, its arrow in the mirror axis's colour and turned with the plane, and its yellow centre square
  drags Offset like the arrow.
- **UV Editor Shift+RMB edge and vertex marking menus** (#604): with edges selected Shift+RMB opens the edge menu
  (Move and Sew Edges, Straighten Shell, Optimize, Sew, Stitch Together, Cut, Unfold, Orient Shell to Edges), with
  vertices selected the vertex menu (Optimize, Create UV Shell, Layout, Unfold, Normalize), each with the UV Editor
  tool list below, like Maya. Before, both opened the UV menu.
- **UV Statistics option box** (#604): View > Heads-Up Display > UV Statistics □ turns the shell, overlapping and
  reversed counts off one by one and adds the percentage of used UV space (off at first) for a U / V range (0 - 1 at
  first), counted on a 100 x 100 grid of points.
- **UV Editor in object mode** (#603): the selected meshes' UVs are drawn at full strength (with the Shaded colours
  when Shaded is on), and RMB opens the Face / Edge / UV / Vertex / UV Shell marking menu, which enters that
  component mode, like Maya.

### Changed
- **In-View Editor choice rows like Maya** (#600): a click shows a plain list of the choices with a radio mark on the
  current one (no title); a sideways drag moves one entry per 100 px.
- **Mirror's Automatic merge threshold** (#600) is worked out once when the node is made and then shown and kept as
  its Merge Threshold value, like Maya.

### Fixed
- **UV Editor drag selection after C or D** (#602): C and D over the UV Editor no longer switch Blender's tool to
  Cursor or Annotate (with the toolbar hidden), after which a drag moved the 2D cursor or drew instead of drawing a
  marquee. Q / W / E / R still pick the select / move / rotate / scale tools.
- **UV Editor X / V / J snap the UVs while held** (#611): snap to the grid, to UV points or in steps during a drag,
  and back to the earlier setting on release, like Maya. Before, X turned the 3D View's snapping on and left it on,
  and V / J did nothing there. A new key given to these snaps in the Hotkey Editor works in the UV Editor too.
- **C and D switch no tool in other modes either** (#612): in curve edit, Weight / Vertex / Texture Paint, Metaball
  and the hair-curve modes D no longer picks Annotate, and in Weight Paint C no longer picks Cursor.
- **UV Editor A / F frame the UVs on screen** (#613), also in object mode (the selected meshes' UVs), like Maya;
  View > Frame All / Frame Selection do the same. Before, A framed the 0 - 1 area and F did nothing in object mode.
- **Show > Lights off keeps the lighting** (#605) in views lit by the scene lights (Material Preview / Rendered with
  Scene Lights): only the light shapes are hidden, like Maya. Turning Cameras or Locators on there brings the light
  shapes back with them; Solid / Wireframe views hide the lights as before.
- **Hypergraph** (#606, #607, #608): Alt+LMB+MMB zooms whichever button goes down first (Alt+MMB alone tracks); keys
  over the graph run the 3D View's object keys (for example Ctrl+H, P / Shift+P, F8 / F9, your own edits included);
  a hidden object picked in the graph counts as selected, so show / hide keys and Delete act on it and its node is
  drawn selected.
- **More keys over the Hypergraph, like Maya** (#615, #617): Q / W / E / R, Ctrl+T, the Space hold and Ctrl+C work
  with the pointer over the graph, and [ / ] (Alt+Z / Alt+Y) step back and forward through the graph's own zooms and
  frames.
- **Hypergraph Alt+RMB and Alt+LMB+MMB zoom** (#619) follows only left / right movement and at a gentler speed, zooms
  out a little faster than in, like Maya, and follows Blender's Invert Zoom setting.
- **Hidden skeletons can be picked again** (#616): in Object Mode, Ctrl+H (h, Hide Unselected, Hide All) on a
  skeleton hides its root joint instead of the object, like Maya, so its joints can still be picked in the Hypergraph
  and Outliner. Show Last Hidden, Show All, Shift+H, the Outliner eye and the Channel Box Visibility bring them back.
  Delete over the Hypergraph deletes picked joints with the joints below them. Select All, Invert Selection and a
  marquee or lasso leave the hidden skeleton out, like Maya; Select All by Type > Joints and Select > Hierarchy still
  pick it.
- **Hypergraph middle-mouse drag left hidden nodes behind** (#620): dragging a selected node parents the whole
  selection, hidden nodes included; an unselected node goes alone and becomes the selection.
- **Showing a hidden joint left the joints below it hidden** (#625): a joint hidden with Ctrl+H and shown again with
  its Outliner eye or Channel Box Visibility now brings the joints below it back too, like Maya (a joint below that
  was hidden on its own stays hidden).
- **Delete did nothing on joints picked in the viewport** (#626): Delete / Backspace in Pose Mode and skeleton Edit
  Mode delete the picked joints with the joints below them, like Maya.
- **Ctrl+Shift+click to add a menu item to the shelf, and Shift / Ctrl+click for the option box, on macOS and Linux**
  (#609): the menu item reads the modifiers from the click itself where the system key state can't be read.
  The hotbox's Maya menus do the same (#627).
- **Alt+LMB tumble with Emulate 3 Button Mouse on macOS and Linux** (#629): with Blender's middle-mouse emulation on,
  Alt+LMB drag now tumbles there too, as on Windows.
- **Channel Box INPUTS value fields** of polyMirror, polySmartBevel, polyBridgeEdge, polySubdFace and
  polyAverageVertex were missing.
- **No axis line in the other Move manipulator drags either** (#601): C pressed during the drag, a Status Line snap
  button turned on, Ctrl held at the press or pressed during the drag, Shift during the drag, the middle drag along
  the active handle, and X / J in a front / side / top view or on a rotated handle now show only the manipulator,
  like Maya. C puts the pivot onto the edge or curve drawn near the mouse, X onto the grid point nearest the mouse
  and J moves in whole steps along the handle, as Blender's snapping does; in an orthographic view the grid step
  follows the zoom as before. Blender-only snapping (faces, edge midpoints, aligned rotation) still uses Blender's
  move.

## [0.27.0] — 2026-11-30

**Mirror, Transfer Attributes and the Move manipulator work the Maya way:** Mirror keeps a polyMirror node with its
In-View Editor and manipulator, Transfer Attributes gets every option, snap keys pressed during a Move drag snap,
Panels > Layouts and Saved Layouts, normals display kept on each mesh, and many fixes from your reports.

### Added
- **Mesh > Transfer Attributes, every option like Maya** (#554): more than one source (each target point takes the
  closest of them); Mirroring X / Y / Z across the target's own plane; Flip UVs U / V; Color borders Ignore (one
  color per point) and Preserve (color borders stay where the source has them); Sample space Local for positions;
  Component reads positions, normals and colors through the UVs and Topology by point number (positions only when
  the point counts match). Points read off a bent quad follow its shorter diagonal. The options window shows Sample
  space in two rows, and Flip UVs / Color borders are greyed only while UV Sets / Color Sets are Off.
- **Mesh Display normals** (thanks to @AlexBarbulescu, #592): Face / Vertex Normals also draw on meshes outside Edit
  Mode; Lighting > Two Sided Lighting (off marks the faces turned away from the camera); Set to Face works on vertex
  and face selections; Average works across every selected mesh with the distance in world space and Replace Zero
  Normals By; Set Vertex Normal, Lock and Unlock act on the selected faces' corners in face selection.
- **Display > Polygons > Face / Vertex Normals are kept on each mesh, like Maya:** the display stays on after the
  mesh is deselected, shows in Object and Edit Mode in every view, is saved with the scene and follows undo. The
  toggles act on every mesh; **Limit to Selected** (now a working check item, kept between sessions) limits them to
  the selected meshes. Reset Display turns the normals off too, and the Attribute Editor's Display Normals rows are
  the mesh's own switches.
- **Mesh > Mirror keeps a polyMirror node you can change right away** (#600): with Combine with original on, the
  mirror is a history node shown with its In-View Editor and manipulator, like Maya: Cut Geometry, Axis Position,
  Offset (also by dragging the manipulator arrow), Axis, Direction, Border, Merge Threshold, Smoothing Angle and
  Flip UVs change the result live and are also in the Channel Box INPUTS. The options window adds Border (Merge
  border vertices / Bridge border edges / Do not merge borders), Smoothing Angle and Flip UVs with its direction.
  Choice rows of the In-View Editor show the value name: drag sideways to step through the values, click for the list.
  Geometry Type (with Cut Geometry off) adds Instance, an instance of each object scaled -1 along the axis, and
  Flip, the object itself turned the same way (Flip UVs flips its UVs too); Axis Position Object mirrors across the
  object's own axis plane, so a rotated object mirrors along its own axis like Maya.
- **Panels > Layouts and Saved Layouts** (#596): Layouts lists Single Pane, Two Panes Side by Side / Stacked, Three
  Panes Split Top / Left / Bottom / Right, Four Panes and Previous / Next Arrangement; the panes keep their order and
  each panel its camera and settings. Saved Layouts lists the named layouts (Four View, Front/Persp, Persp/Graph,
  Persp/UV Editor, Script Editor/Persp and the others) with their panel sizes, and the Tool Box Front/Persp button
  works. The image plane's Attribute Editor gets Use Image Sequence, Image Number and Frame Offset.
- **Panels > Saved Layouts with the Hypergraph, the Hypershade or the Render View** (#596): these editors are
  windows in the kit, so the layout sets its other panes and opens them beside it; Persp/Relationship Editor shows an
  Outliner under the persp view (Blender keeps sets and layers as collections there).
- **Image plane with no image** (#589): Create > Free Image Plane's Attribute Editor has the imagePlane tab with
  Display Mode, Image Name and Alpha Gain; Image Name's folder button picks the plane's image.
- **Graph Editor: a click on a curve line picks the whole curve** (#593), like Maya: Shift toggles it, Ctrl+Shift adds
  it, and the Add Key tool's middle click then keys that curve.
- **Bevel corners:** with Chamfer on and Segments above 1, a corner where three or more bevelled edges meet closes
  with a patch of quads, like Maya, instead of one large polygon (#213). Smart Bevel keeps its corner polygon.

### Changed
- **UV Editor > Modify > Unfold flattens a shell in its true shape** (#521): a flat or developable part (a strip bent
  in its own plane, an open tube) comes out exactly as it lies in 3D, and curved shells (domes, cups, cut spheres)
  stretch less; each Iteration relaxes the stretch once more. Prevent self border intersections now acts: a shell
  whose border would cross itself, or that would keep a flipped triangle, unfolds the earlier way instead.
- **Extrude (face) in the Channel Box and the Attribute Editor:** the node shows Translate, Rotate, Scale, Local
  Translate, Local Rotate and Local Scale with the other values, in Maya's order, so the values the manipulator set can
  be read and typed in; the In-View Editor keeps its five rows (#560).
- **Edge mode: a second Shift+click on the edge picked on selected faces takes only the edge off**, the faces stay
  selected, like Maya's toggle (#546).
- **persp / top / front / side cameras and undo:** undoing (redoing) a Channel Box or Attribute Editor edit of the
  camera's translate, rotate or Orthographic Width sets only that channel back (again); the place the views moved the
  camera to stays, like Maya. A view turned to top, front, side or persp shows that camera's place and width (#564).
- **A new skeleton's origin is its root joint:** the Joint Tool (and `cmds.joint`) puts the skeleton's origin on the
  first joint, so the Move / Rotate / Scale manipulator of the selected skeleton sits on the root joint and the
  skeleton turns and scales about it, like Maya; the root joint's Translate in the Channel Box is its place. Skeletons
  in existing files keep their origin.
- **Smooth Mesh Preview has the same shape as in Maya** (#588): each level is one plain Catmull-Clark step and open
  borders keep their corners; in component mode 3 draws the wire and components on the smooth surface, 2 on the
  cage. A preview made by an older version is updated the next time 2 or 3 is pressed.
- **UV Optimize on a free shell** (#521): a fully selected shell splits its quads along the shorter 3D diagonal and
  keeps its place, so one iteration on a squashed, bent shell ends in Maya's shape.
- **Grid, view clipping and new cameras in metre, millimetre or inch scenes** (#590): the Maya grid and the startup
  cameras' clipping keep their size when the linear unit changes, Grid Options shows its lengths in the scene's unit,
  and a new camera's icon and Camera, Aim and Up's up node keep their size, like Maya.
- **Middle press on a manipulator handle makes it the active handle** (#581) and the middle drag moves along it, like
  Maya; a middle drag away from the manipulator still uses the last active handle.

### Fixed
- **Snap keys pressed during a Move manipulator drag** (#597): holding V (or X, C, J) after the drag of an arrow,
  plane handle or the centre has started snaps from then on, like Maya; before, only a key held before the press
  snapped. With V the moved pivot goes onto the vertex drawn nearest the mouse however far it is, like Maya (before,
  the mouse had to be right over the vertex). A plain drag moves exactly as before, and one undo takes the whole drag
  back.
- **No long axis line across the view while dragging the Move manipulator** (#601): an arrow, plane handle or centre
  drag shows only the manipulator with its yellow active handle, like Maya, also with V, X or J held (X and J land
  on whole grid steps as before). In a front / side / top view or on a rotated handle X and J still use Blender's
  move, which shows its line.
- **Ctrl+middle-drag with the Move tool on edges or faces** (#552): edges or faces that meet at an angle push the
  vertex they share further along their normals, like Maya, so the moved part keeps its offset (two faces at a right
  angle move their shared corner the full distance along both normals). Vertices still move each along its own
  normal by the same distance, so a selection of vertices grows like a scale.
- **Shelf buttons that open an editor** (#599): a shelf button made with Ctrl+Shift+click from Windows > Hypershade,
  Graph Editor, UV Editor, Dope Sheet or Node Editor (or UV > UV Editor) opens that editor, also when it is not open
  yet; items of an editor's own menu bar still run in that editor.
- **Marking menu flicks** (#585, #586, #587): a quick flick released before the menu is drawn always runs the one
  radial item in its direction: very quick flicks no longer run nothing, a flick down no longer runs a row of the list
  under the ring, and a small hook at the end of a flick no longer reaches a submenu item.
- **Manipulator handles over components** (#591): a press on a Move / Scale plane handle over a face drags the handle,
  and a click without a drag on any handle selects nothing under it, like Maya.
- **Alt+mouse navigation with every select tool** (#399): an Alt+mouse key that another add-on or the keymap put in
  a select tool's keymap no longer stops Alt+LMB tumble, Alt+MMB track or Alt+RMB dolly under that tool. Paint Skin
  Weights' Selection masking Box / Lasso / Paint select buttons choose that tool instead of starting a shape at once.
- **UV Editor:** shell borders no longer flicker off on every other redraw after an undo (#584); selected UVs and the
  manipulator stay visible over the thick shell border lines (#594).
- **Graph Editor keeps its tangent handles** when docked, torn off or copied (#595).
- **Assign Existing Bake Set** accepts every bake set in its list again (#575).

## [0.26.0] — 2026-11-28

**The Hypershade works with a Maya user's hands:** right-click node menus, Tab to create a node, middle-mouse drag to
connect, a swatch menu in the Browser and a Property Editor that follows the picked node. UV soft select colours, the
joint marking menu and fixes from your reports.

### Added
- **Hypershade graph: right-click node menus**: in a material's Shader Editor, a right-click opens the graph
  marking menu for what is under the mouse (the empty graph, a material, a texture, a utility node or the Material
  Output). It names the node, lists the nodes feeding it and fed by it in Inputs / Outputs, and its commands act on
  that node (select its stream, mute or unmute the inputs, select the objects using the material, swatch size, help).
  Entries Blender has no counterpart for are greyed with a short note on what to use instead.
- **Hypershade graph: Tab, 1 - 4 and stream keys**: Tab opens a field to type a node name (Blender shader nodes by
  their Blender names, the kit's texture and utility nodes by Maya names) and makes the node where the mouse was.
  1 / 2 / 3 / 4 collapse the selected nodes, show only connected sockets or show every socket; , . / select up, down
  or both ways along the stream (with Shift they also frame it); = and - zoom. Geometry Nodes keep Blender's keys.
- **Hypershade graph: middle-mouse drag to connect**: a node dragged with the middle mouse button onto another node
  opens a list of that node's inputs, and the chosen one gets the dragged node's first output; Ctrl+middle-mouse makes
  the default connection without the list. Off a node, Alt+middle-mouse still pans.
- **Hypershade Browser: swatch menu**: a right-click on a material swatch lists Assign Material To Viewport
  Selection, Paint Assign Shader (greyed), Select Objects with Material, Refresh Swatch, Graph Network, Frame Objects
  with Material, Select Input Nodes, Rename and Help, in that order.
- **Hypershade Property Editor follows the Graph**: a texture or utility node picked in the Graph shows its type,
  name, settings and unconnected inputs, with the material's tab beside it; a swatch click goes back to the
  material. The map button's File and Checker come with a place2dTexture in front (Scale repeats the texture like
  Repeat UV, Location moves it like Offset), and the Property Editor then shows the new texture node. The map button
  of a connected attribute starts its list with the connected node, which picks it.
- **Hypershade Create: Blender section** (#577): the Create tree has Favorites, Maya and Blender. The Blender section
  lists every Blender shader node by Blender's names under Blender's Add menu categories; a shader click makes a new
  material with that shader, any other node goes into the current material. Search lists both.
- **UV Editor: soft select colours** (#579): with soft select on, the UV Editor colours the UVs a UV Move / Rotate /
  Scale will move, yellow at full weight through red to black at the falloff radius, on the UV edges and, in UV
  vertex mode, on the points, following the scene's falloff curve, radius and Connected setting; during a drag they
  follow it.
- **Joint marking menu** (#578): a right-click on a joint (Pose mode, or object mode on a skeleton) opens the joint
  marking menu: Set Preferred Angle, Assume Preferred Angle, Edit Joints with Add / Insert / Remove, and the joint's
  name with Select and Select Hierarchy.

### Fixed
- **UV Editor manipulator follows a pick at once** (#579, #582): with UV Sync Selection off, picking UVs, edges or
  faces with a single click (plain, Shift, Ctrl+Shift or Ctrl) moves the Move / Rotate / Scale manipulator to the
  picked components right away, not only after a marquee selection or the next edit.
- **Create in component mode** (#583): a Shelf Editor button made from a Create menu item (primitives, lights,
  cameras, ...) leaves component mode and makes the object, like the menu item.
- **Delete History during Interactive Creation** (#577): Delete History while a primitive waits for its height keeps
  the shape, so the height drag still works instead of the shape collapsing to 0. Picking another tool while a later
  step waits finishes the primitive with the remaining steps' defaults.
- **Option boxes in object mode** (#580): the option box of Reverse Surfaces, Add Divisions, Average Vertices, Poke,
  Edit Edge Flow and Quadrangulate on a mesh picked in object mode runs the command on the whole mesh like a plain
  click, and Adjust Last Operation shows its settings.

## [0.25.0] — 2026-11-27

**UV Unfold, Delete and Duplicate Face work the way Maya does; joints can be hidden, shown and picked in the
Hypergraph.** UV Editor fixes and a Symmetrize brush, startup cameras that follow their views, and many fixes from
your reports.

### Added
- **UV Editor: Symmetrize brush tool** (Tools > Symmetrize, Modify > Symmetrize, the UV Toolkit and the Shift+right-click
  marking menu): the first click picks an edge on the mesh's symmetry line; then each click or drag gives the UVs under
  the brush, on its side of the Mirror Axis Position line, their counterpart's UV mirrored across that line. Settings:
  Brush size, Mirror Axis U / V, Mirror Axis Position, Flood Shells.
- **Extrude manipulator world / local switch and rotate ring** (#560): the face extrusion manipulator has the
  light-blue ring and the world / local switch, like Maya's. The ring turns the extruded faces (Local Rotate; a press
  shows the three rotate rings); on world axes the handles move, turn and scale them along the world axes
  (Translate / Rotate / Scale about the centre of the extruded faces). Local and world values add up the way Maya's
  polyExtrudeFace does, and each level of a divided extrusion takes its share.
- **Hypergraph: Hierarchy shows joints** (#566): every joint is a node under its parent joint (joint1 > joint2 >
  joint3), an object parented to a joint stands under that joint, and a skeleton's root joints stand in for it, like
  the Outliner. Clicking or boxing joint nodes picks those joints; a middle-mouse drag onto a joint parents there.
- **UV Editor: B for soft select** (#571): tap B to turn soft select on or off, hold B and drag with the left or
  middle mouse button to set the falloff radius, as in the 3D View.
- **Multi-Cut: Shift keeps the slice angle in 10 degree steps** (#574): while Shift is held during a slice drag, the
  line's angle on screen goes to the nearest 10 degrees, keeping its length. The tool shows the knife pointer.
- **Hotkey Editor: Save** (#559): Blender's Save Preferences button at the bottom of the Hotkey Editor saves the
  hotkeys at once (the kit itself never saves the preferences); Close stays.

### Fixed
- **UV Toolkit Unfold Along U / V** (#557): one click unfolds all the way along the axis (a second click changes
  nothing); the length along U (V) follows the scale V (U) already has, so a squashed strip gets its full width at
  once. A bent quad unfolds as the two triangles on its shorter diagonal, so curved shells get the same width as in
  Maya. With part of a shell selected, only the selected UVs move and the rest of the shell holds them.
- **UV Editor > Modify > Unfold on part of a shell** (#558): only the selected UVs move (selected faces: their
  corner UVs; an edge: the UVs at its ends; a vertex: its UV); the rest of the shell stays where it is, like Maya.
  Pins set before are kept.
- **Edit Mesh > Duplicate** (#562): the option box opens the Duplicate Face Options window from every menu (the main
  menu bar too), and a plain click of the menu item uses its values, so with Separate duplicated faces off the copies
  stay in the mesh. Copied faces that share a vertex stay joined (Keep Faces Together); Offset insets only the outer
  border of side-by-side faces, and Local Scale applies before Offset.
- **UV Editor vertex and edge picks on shell borders** (#556): with the Vertex and Edge components (UV Sync
  Selection on) a picked vertex or edge is drawn as selected on every UV shell that has it, so what the UV Editor
  shows as selected is what UV commands (Align, Unfold, ...) move, like Maya. A picked face still shows only its
  own UVs.
- **UV Editor borders during a drag** (#571): shell and texture borders stay drawn while UVs are dragged and follow
  them, instead of flickering.
- **Ctrl+right-click quick flicks** (#561): a quick flick converts the selection however short it is: left = To
  Vertices, up = To Edges, right = To UVs, down = To Faces. Any quick mark that ends on a radial submenu item runs
  that submenu's item in the same direction.
- **Delete key on edges and vertices** (#565): Delete / Backspace removes the selected edges and keeps their
  vertices (the faces on both sides merge), and removes only the selected vertices that have two edges (others stay),
  like Maya. The selection is cleared even when nothing could go.
- **Edit Mesh > Delete Edge/Vertex** (#569): on edges it cleans up only the end vertices left with two edges, one
  edge at a time, so two parallel edges of one face keep both side faces; Ctrl+Delete / Ctrl+Backspace do the same.
- **Hide / Show on joints** (#568): in Pose mode and skeleton Edit mode, H, Ctrl+H, Alt+H, Shift+H, Ctrl+Shift+H and
  Display > Hide / Show act on the selected joints; a hidden joint hides the joints below it, and Show All, Show Last
  Hidden and Show > Joints bring hidden joints back.
- **Startup cameras and their views** (#564): the Near / Far Clip Plane of persp, top, front and side and persp's
  Focal Length show in their views; editing persp's translate or rotate moves the perspective view, top / front /
  side's Orthographic Width and translate zoom and pan theirs, and moving a view moves its camera. Like Maya, camera
  moves from the view are not undoable while attribute edits are.
- **Smart Duplicate** (#570): a copy whose drag is cancelled with right-click is always taken back.
- **Multi-Component mode** (#572): the pre-selection highlight shows the vertex, edge or face under the mouse (it
  showed vertices only).
- **Wedge in Multi-Component mode** (#546): the picked edge is the hinge in either pick order, and Shift+click on an
  edge of a selected face picks that edge instead of dropping the face.
- **Time Slider: Delete / Backspace** (#573): over the Time Slider they delete the selection, as in the viewport,
  instead of every key of the selected object.
- **Opening a file starts on the Select tool** (#576): File > Open puts the 3D View on the Select tool, like Maya,
  instead of the tool the file was saved with.
- **Script joints:** `cmds.joint(p=...)` keeps the parent joint's axes (the world's for a root joint), so its rings and
  local axes draw like Maya's.

## [0.24.0] — 2026-11-25

**UV Editor commands work on the selection the way Maya does, and Transfer Attributes transfers normals.** UV shell
commands, projections and the UV Toolkit follow the picked shells; soft select, Multi-Cut and Wedge fixes from your
reports.

### Added
- **UV Editor > Image > Measure Pixel Distance**: opens a Pixel Distance window with the width (U Distance), height
  (V Distance) and diagonal (Distance) of the selected UVs' bounding box in pixels for map sizes 4096 down to 128,
  like Maya; also from the Shift+right-click UV marking menu. Measure Again re-reads the selection.
- **UV Editor > Image > Dim**: draws the image darker under the UVs (off by default, like Maya); the UVs keep their
  colours. Its option box (Image Dim Options) sets Dimming (default 0.5) and changes the image while the slider is
  dragged; the toolbar's Dim button toggles it too. Image > Unfiltered stays greyed: Blender always draws the image
  unfiltered.
- **3D Cut and Sew UV Tool: double-click** (#555): double-clicking an edge cuts the UVs along its whole edge loop,
  Ctrl+double-click sews the loop, like Maya.
- **Select > Convert Selection > To Contained Edges / To Contained Faces**: select only what the selection fully
  holds, like Maya. Edges from faces are the edges inside the face selection (not its outline); from vertices both
  ends must be selected. Faces need every vertex (from edges: every edge) selected. When nothing is contained the
  selection stays as it was.
- **Channel Box SHAPES rows of cameras, lights and locators** (#481): cameras show Lens Squeeze Ratio, Shutter Angle
  and Center Of Interest in Maya's order; point, directional, spot and area lights show Shad Color, Use Depth Map
  Shadows and Dmap Bias (spot lights also Dropoff), kept as values without changing Blender's shadows (Dmap Bias also
  takes a negative value; Lens Squeeze Ratio and Center Of Interest stay above 0); a locator shows its
  shape with Local Position (moves the locator's drawing) and Local Scale.
- **Hotkey Editor: more UV commands** (#551): the UV Toolkit's Pivot, Edit Pivot, Reset, Snap and Measure buttons,
  Unfold (Option) and Layout (Option), and Select Overlapping / Non-Overlapping / Back-Facing / Front-Facing UVs.

### Fixed
- **Mesh > Transfer Attributes** (#554): select the source mesh, then the target: the target takes the source's
  vertex normals, vertex positions, UV sets and color sets, live, like Maya (it used to add an empty Data Transfer
  modifier that transferred nothing). With Vertex normal On a hard-edged low-poly mesh takes the smooth normals of the
  mesh around it, one normal per vertex. The option box opens Transfer Attributes Options (Vertex position, Vertex
  normal, UV Sets, Color Sets, Sample space, Search method); Mirroring, Flip UVs and Color borders stay greyed, and
  only one source is used when several are selected.
- **Soft Select with the Scale Tool** (#548): dragging a Scale handle in component mode moves the points around the
  selection by the soft-select falloff, like Move and Rotate.
- **New objects moved together with others** (#547): with soft select on, moving an object in object mode no longer
  drags the objects next to it; soft select acts on components, like Maya's Volume and Surface falloff.
- **Multi-Cut across faces** (#545): a point on an edge that shares no face with the last point cuts straight across
  the faces in between, like Maya, instead of being refused; the preview line follows the cut.
- **UV commands with UV Sync Selection** (#549): Flip, Normalize, Snap and Stack, Optimize and Orient Shells to Edges
  change only the selection's shells; shells that only share a vertex with the selection stay where they are.
  With an edge or vertex selected, Unfold, Layout, Layout Along, Unfold Along U/V, Orient Shells, Stack Shells, Stack
  Similar Shells, Snap, Randomize, Unitize and Texel Density Set work on the shells beside it (they used to take every
  shell, or did nothing), like Maya; Map Border still needs faces.
- **UV projections in UV component mode** (#553): with UV Sync Selection off, Planar, Cylindrical, Spherical,
  Automatic, Contour Stretch, Normal-Based and Best Plane project only the picked UV faces; with only UVs or UV edges
  picked nothing is projected and a warning asks for faces (they used to re-project every face of every mesh), like
  Maya.
- **Unfold keeps a shell's direction** (#521): a shell whose UVs were laid out facing the right way keeps its
  direction after Unfold, like Maya; it used to take whatever direction the unwrap gave it. A mirrored or collapsed
  layout still takes the unfold's direction.
- **Optimize with one pinned UV** (#521): a fully selected shell with a single pinned UV relaxes as a free shell and
  keeps the mean of its UVs in place (the pin moves with it), like Maya; two or more pinned UVs still stay.
- **Wedge hinge edge** (#546): an edge picked in edge mode and then the faces added in face mode (F11, the marking
  menu or the header's mode buttons, then Shift+click) now gives Wedge its hinge, like Maya, which keeps the edge picked across the switch; Wedge used to turn about the
  same edge of the face every time. The hinge edge (the edge picked on the selected faces, either order) is drawn
  as a thick line, since a selected face's edges all look selected in edge mode.
- **Cut UV Edges and Create UV Shell** (#550): shells that are already separate are left where they are.
- **Bevel with an absolute Offset next to a twisted face** (#213, part): the new edge across each end comes out like
  Maya's.

## [0.23.0] — 2026-11-25

**The Hotkey Editor lists Maya's commands, not only the ones with a key.** Menu items, editor commands and UV Toolkit
buttons can each take a key of your own.

### Added
- **Hotkey Editor: menu item commands** (#530): like Maya's Hotkey Editor, the list has every main-menu item's command
  (Merge, Merge (Option), Merge to Center, Combine, Target Weld ...) with Maya's names and categories, found by command
  or menu label. A key given to one of them runs that menu item, or its option box for an "(Option)" command.
- **Hotkey Editor: editor commands** (#537, #538, #539): the UV Editor commands (Unfold U / V, Align, the Cut/Sew and
  Modify commands ...), the UV Toolkit buttons (Custom Scripts > UV Toolkit), X-Ray (Toggle) and X-Ray Joints
  (Toggle), and the Graph Editor (tangents, infinity, key tools, views, buffer curves), Hypershade (delete by type,
  browser views and sorting, graph connections, windows), Dope Sheet (inbetweens, channels, frame views) and Trax
  Editor (Create Clip) commands, each running the kit's menu item that does the same.
- **Hotkey Editor: Custom Scripts > Windows** (#541): UV Editor, Outliner, Hypershade, Graph Editor, Dope Sheet, Trax
  Editor, Node Editor and Attribute Spread Sheet toggles open the editor's window, or close it when it is open.
- **Edit Mesh > Duplicate** copies faces like Maya's Duplicate Face (#542): each selected face is copied in place as a
  piece of its own. Separate duplicated faces (on) makes every piece an object and selects the copies with the Move
  Tool; off, the copies stay in the mesh with the node's manipulator, In-View Editor and Channel Box inputs. Offset
  moves each copy's edges inward. The Shift face marking menu's Duplicate Face runs it.
- **Viewport toolbar Multisample Anti-aliasing** (PR #536): the toolbar button (off) smooths the selection wires,
  the Edit Mode component wires and the manipulator handles in that viewport only; Blender's preferences are not
  touched. Thanks to cnzim for this contribution.
- **UV Toolkit buttons where Maya has them** (#535): raised buttons two to a row in Maya's pairs and names, area
  titles at the left, one button with U / V choices beside it for Unfold Along, Layout Along, Flip and the like.
- Unfold UVs Options: Prevent self border intersections, Map size and Room space can be set (#504).

### Changed
- UV Toolkit: the arrow buttons of Pivot, Move, Snap and Distribute are all one size, with pictures.
- UV Toolkit Measure shows its pixel text in the Command Line result field instead of a report banner.

### Fixed
- Marking menus: a quick flick past a radial submenu item runs that submenu's item in the same direction, like
  Maya's compound marks; Ctrl+right-click flicked left, up, right or down converts the selection to vertices, edges,
  UVs or faces (#543).
- Maya mode keys stay clear of keymap edits made in Blender mode: a Blender key switched off or changed in Blender
  mode (the mouse wheel zoom, for one) no longer switches off the same Maya key; those edits come back when Blender
  mode returns (#544).
- UV Toolkit Move / Rotate / Scale with UV Sync Selection move only the selected faces' UVs; shells of unselected
  faces sharing those vertices no longer turn along (#540).
- Mesh Display > Apply Color and Prelight show the colours at once in the Solid 3D Views (#531).
- Edit Mesh > Wedge turns the selected faces up around the picked edge, like Maya (before, they turned into the mesh),
  and in edge mode Shift+click on an edge of the selected faces picks it while the faces stay selected (#546).
- Bevel on an object selection bevels every edge of the selected meshes and stays in object mode, and World Space
  bevels non-uniformly scaled meshes evenly, like Maya (#532).
- Edit Mesh > Circularize on an edge loop puts the circle in the same plane as Maya, and on a block of faces the
  inner vertices spread out like Maya's (#465).
- UV > Automatic with 8 and 12 planes puts every face on the same plane as Maya and makes the same shells, also with
  Layout on (#488).

## [0.22.0] — 2026-11-23

**Materials, lights and render start values are Blender's own.** The kit keeps Maya's menus, hotkeys and Attribute
Editor layout for shading and lighting, while shaders, light power and falloff, their values and the render start
values are Blender's. Scenes saved with an
earlier version open unchanged: nothing in them is converted.

### Added
- Key > Pose Breakdowner, Relax Pose to Breakdown and Push Pose from Breakdown, right below Set Breakdown Key (#496):
  Blender's pose in-between tools in Pose Mode, whose Blender keys (Shift+E, F3 search) are Maya keys in the kit.
- **UV Editor option windows** (#497, #502): Modify > Unfold and Layout, Cut/Sew > Auto Seams, Move and Sew, Merge
  and Stitch Together, and the other Modify commands open their option windows (option box or Shift+click), with
  Apply, Apply and Close and Reset like the other kit option windows.
- **UV Editor marking menus** (#499, #501): Ctrl+right-click opens the selection conversion menu (to UVs, vertices,
  edges, faces, shells, shell borders ...), Ctrl+Shift+right-click the active tool's options menu (Move, Rotate,
  Scale, Select and the UV brush tools).
- **UV Toolkit Transform** (#494, #509): Pivot (selection / UV area, Edit Pivot, Reset), Move by a step in eight
  directions and typed U / V positions, Rotate by an angle, Scale by a factor in U and V, U or V, Snap of the
  selected shells onto a corner, edge middle or the centre of a range, presets for the step, angle and factor, a
  Step Snap row per area, Retain Component Spacing, Distribute U / V, a right-click menu on the Rotate buttons that
  turns by 45 or 15 degrees, and Rotate in the image's pixels so shapes keep their look on a non-square image.
- **UV Toolkit look** (#494): command buttons show a kit-drawn picture and their text from the left edge, flat until
  the pointer is over them, in even columns; Align is a row of six pictures.
- **UV Editor > Modify > Optimize** (#498, #510, #511): evens out UV distortion of the selected shells (Iterations,
  Surfangle, Power, Prevent triangle flips, Pin UV border, Pin UVs, Edge weights), keeps one UV of a free shell in place, and has the Legacy (relax) method in
  its option window. The UV brush Optimize uses it too.
- **UV Editor brush tools** (#500, #512 – #519): Tools > Unfold, Optimize, Cut, Sew, Pin, Smear, Smudge, Lattice, Grab
  and Pinch are UV Editor tools that work on the UVs under the brush (the selected UVs when there is a selection),
  with a brush marking menu (the brush tools, Last Tool naming the tool it goes back to, Falloff Type, Invert Pin),
  middle-mouse drag for size and strength, Smudge's Middle mouse initiates, Cut / Sew Steady Stroke, Cut Open Ratio
  and Display All Shell Borders, Lattice Falloff, Use bounding rectangle, Show move manipulator and line drags, Grab
  Direction and Twist, Pinch, and Pin's Paint / Smooth methods (Shift+drag smooths the pins).
- **Stitch Together** (#503): stitches every selected border edge at once, the smaller shell moving onto the larger
  one (Order in its option window).
- **Flip** (#506): Modify > Flip uses its Coordinate (Pivot, Selection Center, Global) and Cut UV Perimeter options.
- **Layout over UDIM tiles** (#505): Layout's Shell Distribution with Tiles U / V spreads the shells over tiles.
- **Marking menu pictures** (#525): marking menu items (the radial items and the list) show their command's picture
  left of the label, the kit's own drawings; a disabled item's picture is grey. The Mesh menu's Booleans and
  Unsmooth items and the UV Toolkit's Pin, Unpin and Invert buttons have pictures too.

### Changed
- One New Material: Lighting/Shading > Assign New Material (and Shift+T), Assign Favorite Material, the marking menu's
  Assign Favorite Material, Hypershade Create > Materials, the Hypershade Favorites list and the shelf's Standard
  Surface Material button all make the same new material: Blender's Principled BSDF with Blender's values, named by
  Blender (Material, Material.001 ...). The Maya surface shader kinds (Lambert, Blinn, Phong, Phong E, Anisotropic,
  Standard Surface, OpenPBR Surface) are no longer listed; their shelf buttons stay in place, greyed, and point to
  the Standard Surface Material button. The command line's `shadingNode lambert -asShader` (and the other surface
  shader types) makes the same material and returns its name.
- No lambert1: new objects have no material (Blender's grey), however they are made. Assigning a material to some
  faces leaves the other faces without a material. Use Assign New Material to give an object a material.
- Attribute Editor: a material tab shows the Principled BSDF inputs by Blender's names, in the order of Blender's
  material panel (Base, Diffuse, Subsurface, Specular, Transmission, Coat, Sheen, Emission, Thin Film). The Blinn
  Eccentricity and Phong Cosine Power rows are gone; Roughness is shown instead. `setAttr .eccentricity` /
  `.cosinePower` on the command line now report that the attribute does not exist; Standard Surface attribute names
  (`setAttr Material.baseColor`, `specularRoughness` ...) reach the matching Principled input.
- Ramp Shader, Layered Shader, Surface Shader and Use Background are greyed in Hypershade Create and on the shelf; the
  tooltip and the Help Line say how to build them in the Shader Editor (Layer Weight + Color Ramp, Mix Shader,
  Emission, Holdout), and the command line's `shadingNode` gives the same sentence.
- Hypershade Delete, Delete Unused Nodes and Delete All Materials treat every material the same (no material is
  kept back). The command line's `initialShadingGroup` stands for the shapes without a material: `sets -q` lists
  them and `sets -e -forceElement initialShadingGroup` takes the material off a shape.
- **Lights: Blender's power.** New lights have Blender's own values (power, falloff, spot cone and penumbra, area
  size, directional Angle). The Channel Box and Attribute Editor row in Maya's Intensity place shows Blender's Power
  (a directional light: Strength) itself, so its number looks different from before (for example thousands instead
  of 1); keys and driven keys on it were power keys already and work as before. On the command line `setAttr
  pointLight1.intensity 100` now sets the power to 100 as it is, and `decayRate` is no attribute: Blender lights fall
  off with distance squared (in Cycles a Light Falloff node in the light's node tree changes it). The Decay Rate row
  is greyed with that note.
- New cameras keep Blender's depth of field values (F Stop, Focus Distance). Orthographic Width, the gate mask
  opacity and a new camera that is not renderable stay as before.
- The Maya layout file's Render Settings image size is Blender's (1920 x 1080).
- Imported materials keep Blender's names (Material.001).

### Fixed
- UV Editor: Shift+marquee toggles the faces, edges, vertices or UVs it catches, like Shift+click (#524). With UV Sync
  Selection on in face mode it cleared the selection, and with it off a UV shared by several faces stayed picked.
- UV Editor: Select > Convert Selection > To Vertices / Edges / Faces / UVs convert the selection instead of only
  switching the select mode (#507).
- Translations: the toolkits' "Drag" selection style has its own Japanese text, apart from the Fields "Drag" (#508).
- UV Toolkit Flip U / Flip V and the UV marking menu's Flip Along U / V use the Flip options (Coordinate, Cut UV
  Perimeter) like Modify > Flip, instead of mirroring around Blender's transform pivot (#520).
- UV Editor: Stitch Together and Move and Sew with a mirrored shell fold it onto the other shell like Maya (#523).
- UV Editor: Layout's Distribute over several tiles shares the shells out by count, tile after tile, like Maya (#522).
- UV Editor: Modify > Unitize makes every face its own UV shell on the 0-1 square, like Maya; UVs of neighbouring
  faces no longer stay joined and move along (#526).
- UV Editor: faces picked in the 3D View show only their own UV edges in the selection colour; the edges of other
  shells on the same mesh edges no longer look selected (#527).
- Marking menus: a list that would leave the window beside the ring moves closer to the ring instead of over it.
- Blender 5.3: closed outlines draw every side (#528): marking menu option boxes, the marquee and lattice frames, the
  Graph Editor scale box, the Outliner drop frame and the UV brush circle missed their last side.
- Viewport: with the gradient background (Alt+B), image planes stay drawn in wireframe display and wherever no mesh
  is in front of them; the gradient covered them before (#529).
- Rigging: picking another tool (Q / W / E / R, the toolbar, the Tool Box or a menu entry) ends Skin > Move Skinned
  Joints like Maya, also W while the Move tool is active; the joints go back to Pose with that tool (#415).
- Turning the UV Manipulator preference on or off in Blender mode no longer gives Blender's UV Move / Rotate / Scale
  tools the kit's handles; the kit's UV tools leave cleanly when Maya mode is turned off.
- Animation: a Graph Editor or Dope Sheet open during playback no longer slows Maya mode down as the scene gets
  more animated: its Stats fields (the selected keys' time and value) are read once per playback instead of on every
  frame (#344).

### Older scenes
- Nothing is converted when a scene is opened: lambert1, materials made by earlier versions (with their Maya Diffuse
  node) and Ramp / Layered / Use Background node set-ups keep rendering as they were saved, and so do cameras and
  lights: a light keeps its saved power, and a "Maya Decay Rate" Light Falloff node an earlier version put on it
  keeps rendering in Cycles (edit it in the Shader Editor; the kit no longer changes it). Their materials show the same Principled BSDF tab. An old lambert1 keeps its objects but is no longer given
  to new objects. Lighting/Shading > Convert Old Kit Materials still turns the older materials into plain Principled
  BSDF materials.

## [0.21.0] — 2026-11-23

Thank you for the reports since 0.20.1. **Materials change in this version:** new materials are now plain Blender
Principled BSDF materials, so they render and export like any Blender material (see Changed). This update also
makes Twist, Squash, Flare, Sine and Wave deform like Maya on meshes, curves, lattices and surfaces, reworks many UV
tools (Sew, Move and Sew, Unfold, Layout, Planar, Cylindrical, Spherical, Automatic), adds Selection Constraint:
Angle, edge-sliding Rotate / Scale and image plane attributes, and fixes the Channel Box, keys and tangents, Grow /
Shrink, Symmetry selection, Ungroup, Fill Hole, skinning and playback. Thanks to @pixelkeyblade18, @suenwaichit,
@Kill-butterfly, @invader-zimm, @envwarby, @magmastk and @JinxSwe for reports that showed what to fix.

### Added
- Image planes: the Attribute Editor tab of an image plane (imagePlane) has Image Plane Attributes with Display Mode,
  Image Name and Alpha Gain. Lower Alpha Gain to see through a reference image and trace over it (#436).
- Selection Constraint: Angle, like Maya. Set it in the Modeling Toolkit (Selection Constraint: Angle and the angle
  next to it) or in the Move / Rotate / Scale / Select tool option menus (Selection Constraints > Angle). A click or
  marquee on faces, edges or vertices then also selects the connected ones whose normal is within that angle of the
  picked one, so one click picks a flat or gently curved patch; Shift and Ctrl add and remove whole patches (#435).
- Rotate and Scale tools in mesh edit mode: Ctrl+Shift+drag on a manipulator ring or handle, or Ctrl+Shift+middle-drag
  anywhere, rotates or scales the selection with every vertex sliding along whichever of its own edges best follows
  the drag, like Maya: a move that points off the surface is put back on it first, a vertex stops at the far end of
  its edge, and with vertices or edges selected the edges between selected vertices are left out, so an edge loop
  slides across its neighbours instead of along itself (#429).

### Fixed
- Switching to Blender and back to Maya, or saving the file and opening it again, keeps the Maya layout's panels
  like a Maya scene keeps them: the viewport split into several panels (a perspective and a side view, the Four
  View), each panel's background, grid and other display settings, and its view. They came back as one perspective
  panel with the starting background and the grid on (#458).
- Marking Menu Editor: a Shelf Button item made from one of several buttons with the same label runs that button;
  the list tells such buttons apart (#446).
- Kit editor windows asked for again come to the front, like Maya: Shelf Editor, Hotkey Editor, Marking Menu Editor,
  Hypergraph and the other kit editor windows (#450).
- Windows > UI Elements > Status Line closes the Maya layout's Status Line row and the shelf stays; turning it on
  brings the row back (#447).
- Help Line and Command Line both off hide the bottom row instead of leaving Blender's status bar there (#448).
- Show > Joints off in a panel keeps rig controls drawn as curve shapes; they follow Show > NURBS Curves (#451).
- Channel Box INPUTS and the Attribute Editor show a creation node's Axis / Pivot / Normal / Center on the scene's
  axes, like the Create option windows (#454).
- Constrain > Aim / Normal / Tangent (Aim vector, Up vector) and Attach to Motion Path (Front axis, Up axis) name the
  object's own axes as the Channel Box shows them; the defaults keep an aimed object upright and saved option values
  keep what they did (#453).
- Copy Skin Weights with Influence Association Closest bone pairs bones, not joints, like Maya (#462).
- Frame Selected on several objects apart comes as close as the objects' own boxes allow, like Maya, instead of
  framing the box around all of them from farther away (#473).
- Graph Editor: a Linear tangent points the key's in and out tangents at the neighbouring keys; a segment is straight
  only between two linear keys, like Maya (#471).
- Graph Editor: Linear Pre / Post Infinity follows the end key's tangent (flat after an Auto or Linear end key), and
  each side keeps its own infinity type, like Maya (#472).
- Switching to Blender keeps another add-on's wrapper of the timeline header or the toolbar; Maya mode takes back only
  its own change (#449).
- UV > Cylindrical / Spherical sit on the selection's centre around the scene's up axis, like Maya: the view angle no
  longer changes the result, and Cylindrical spans the tile's height over the selection's height (#442).
- Edit Edge Flow on a loop that runs from border to border keeps the whole loop on the surface: the border vertices
  follow the curve along the border and the inner ones no longer settle below it, like Maya (#466).
- Edit Mesh > Extrude with edges and a curve selected extrudes the edges along the curve in Divisions steps with Taper
  and Twist, like faces; along a curve every step turns on from the previous one, so faces and edges follow a curve
  that bends in more than one plane, like Maya (#444, #490).
- Edit Mesh > Circularize on a block of faces puts the circle around the mean of all the selected faces' vertices and
  moves the vertices inside the block onto the circle's plane, like Maya (#465).
- Deform > Nonlinear > Twist, Squash, Flare, Sine and Wave deform meshes and curves like Maya, in the handle's space:
  Twist turns and Flare scales from the Low bound to the High bound, bounds set further out spread the effect, Squash
  stretches and bulges between the bounds, Sine waves the object sideways along the handle and Wave makes rings
  around it; the Channel Box and the Attribute Editor show the deformers' own attributes (#457, #461).
- Deform > Nonlinear > Squash has Start Smoothness and End Smoothness: they round the bulge off towards the Low and
  High bound, and at their highest ease it smoothly into the bound, like Maya (#492).
- Insert Edge Loop and Offset Edge Loop with "Insert with edge flow" put the new loop on the same curve as Edit Edge
  Flow, like Maya: halfway along the ring it sits where Edit Edge Flow puts it, nearer an edge it eases towards the
  straight cut, and several loops at once are cut straight. Edit Edge Flow on a loop next to a border row no longer
  pushes that loop too far out (#491).
- Deform > Nonlinear > Twist, Squash, Flare, Sine and Wave on a lattice or a NURBS surface deform it like on a mesh,
  like Maya: the same shapes in the handle's space, following the handle, the node's attributes in the Channel Box
  (keyable), Envelope and the node's weights. The shape is a shape key of the node's name, removed with the node
  (#493).
- Locked channels are no longer keyed by Key Selected, Key All Keyable, Breakdown and Set Key, like Maya (#476).
- Renaming in the Channel Box, Status Line or Outliner cleans up the typed name like Maya (leading digits dropped,
  other characters turned into _, a trailing # numbered) instead of refusing it; a name like Cube_01 names its shape
  Cube_Shape1 (#477).
- Ungroup lists the freed children last among their new siblings in the Outliner, like Maya (#478).
- New cameras start not renderable with the same gate mask opacity as Maya, and new directional lights start with no
  light angle, like new Maya ones (#479).
- Attribute Editor: Horizontal / Vertical Film Aperture are shown and typed in inches, like Maya (#482).
- Channel Box: a camera's SHAPES shows Film Aperture (inches), Focal Length, F Stop, Focus Distance and Locator Scale
  instead of the clip planes, and lights show Use Ray Trace Shadows, like Maya (#481).
- Polygon Cube, Sphere, Cone, Plane and Torus have Height Baseline and Create UVs in the Channel Box like the
  Cylinder, with the same choices and starting values as Maya; Height Baseline stays within Maya's range (#480).
- Sew UV Edges keeps the shells where they are and joins the UVs on each edge half-way, like Maya (#483).
- Move and Sew sews an open border inside one UV shell like Sew UV Edges (#484).
- Unfold keeps every UV cut, also a cut inside one shell, so a cylinder side unfolds flat like Maya (#485).
- UV > Planar projects along the scene's axes and fits the selection's box in the scene, also on moved, turned or
  scaled objects; clicking the menu item gives the option window's result (#487).
- UV Layout keeps every shell's orientation and first scales the shells to one texel density, like Maya (#486).
- UV > Automatic with 3, 4, 5, 8 or 12 planes groups the faces into shells like Maya, as 6 planes already did: the
  same planes, the same Fewer pieces angle and shells that stop where they would overlap; with 8 planes a face
  exactly between two planes, such as a cube side, can still go to another shell (#488).
- Mesh edit mode, edge selection: a marquee picks every edge it touches, like Maya, also the edges that cross its
  border, so a box along a row of faces picks the edges along the row without the ones across it having to be
  wholly inside too. Shift toggles, Ctrl removes, Ctrl+Shift adds; with "Marquee Selects Hidden Components" off and
  X-ray off, only edges seen in front count (#438).
- Shelf Editor: switching a button's Command Type to Python fills the Python field with that button's own command
  (a menu item's operator, an operator with its properties, a tool or a menu) instead of the default Add Cube code,
  so it can be edited from there, for example to add settings to the call (#441).
- UV > Planar (and Planar Map X / Y / Z in the Shift+right-click Mapping menu): the X, Y and Z axis choices project
  along the scene's X, Y and Z axes, the axes the Channel Box and the manipulator show; Y and Z were swapped (#439).
- UV > Planar fits the projection like Maya: the longer side spans 0-1 and the shorter side is centred in the UV
  tile instead of sitting at its bottom or left edge (#440).
- UV > 3D Grab UV Tool picked over the 3D View no longer raises a Python error: it sets the Grab tool in the UV
  Editor, which opens first when none is open (#434).
- macOS: the kit's own Ctrl keys (such as Ctrl+1 Isolate Select) and the Ctrl clicks inside its tools (Multi-Cut,
  Connect, 3D Cut and Sew, Distance Tool, Interactive Creation, the 2D Pan/Zoom Tool) also answer Cmd, like Blender's,
  and a Ctrl key the kit removed or replaced no longer leaves its Cmd copy behind (#432).
- Hiding the Tool Box (Preferences > UI Elements, Windows > UI Elements > Tool Box, the hotbox) closes the Tool Box
  column of the Maya layout instead of leaving Blender's toolbar in it; showing it again puts the column back left of
  the Outliner. In Blender's own layouts it shows or hides the viewport's toolbar (#437).
- Symmetry: with Symmetry on, clicking, Shift / Ctrl / Ctrl+Shift clicking, a marquee, a lasso and a double-clicked
  edge loop also pick the mirror partners, like Maya: Shift toggles both, Ctrl removes both, Ctrl+Shift adds both
  (Object, World and Topology symmetry). Grow / Shrink and UV picks don't mirror (#445).
- Mesh edit mode: Ctrl+Shift+click adds the clicked component instead of selecting the shortest path from the active
  one (#445).
- Mesh edit mode in Maya mode: the first hover after a move, a click or another edit no longer stalls on a dense mesh
  while the pre-selection highlight reads the mesh again (#452).
- Option windows read X / Y / Z as the scene axes the Channel Box and the manipulator show, like Maya, instead of
  taking Y as the up axis: Edit > Duplicate Special, the Constraint axes and the Scale Constraint Offset, Mesh >
  Mirror, Skeleton > Mirror Joints, Skin > Mirror Skin Weights, the Multi-Cut slice planes and Extract offset,
  ShrinkWrap Along X / Y / Z, the Create windows' Axis, Axis definition, Pivot and Center, Surfaces > Revolve /
  Extrude, Orient Joint and the Joint Tool's world orientation, and the World up vector. The defaults keep their
  result (Axis Z: a primitive stands upright; World up vector 0 0 1; Mirror Joints across XZ; Revolve about Z), and
  option values saved by an older version keep doing what they did (#443).
- Select > Grow (>) on edges adds only the edges that share a vertex with the selection, and Shrink (<) also lets go
  of the vertices and faces on the open border of a mesh, like Maya (#455).
- Select > Convert Selection > To Edge Loop on a border edge selects the whole border, round its corners, like Maya
  (#456).
- Skin > Bind Skin to Selected joints: a joint that isn't bound adds no reach to its parent, so the vertices next to an
  unselected branch go to the nearest bound joints, like Maya (#459).
- Skin > Copy Skin Weights onto a mesh skinned to a skeleton with other joint names replaces the destination's
  weights instead of adding to them (#460).
- Mesh > Fill Hole with one border edge of a hole selected (or a few) closes that whole hole, like Maya (#463).
- Edit > Ungroup with Preserve position off keeps the children's local values, so they move by the group's transform,
  like Maya (#464).
- Key > Paste Keys with Paste method Insert and Copies above 1 keeps the earlier copy's key where two copies
  meet, like Maya; Merge still keeps the later one (#467).
- Create > Cameras > Camera gives the new camera Maya's F Stop, Focus Distance and Orthographic Width,
  so the Attribute Editor shows Maya's values and a switch to orthographic frames the same width (#468).
- Key > Bake Simulation gives the baked keys the default (Auto) tangents, like any new key in Maya, so with
  Sample by above 1 the values between the baked keys follow a smooth curve instead of straight lines (#469).

### Changed
- **Materials are plain Blender materials now.** New materials (shelf buttons, Assign New Material, Assign Favorite
  Material, the Hypershade, and the lambert1 every new object gets) are plain Principled BSDF materials with Blender's
  own values, so they look the same in Eevee and Cycles as any Blender material and export to FBX, glTF and USD with
  their colour and textures. Lambert, Blinn, Phong, Standard Surface and the other kinds give the material its Maya
  name, labels and Attribute Editor layout; a texture connected to Color goes straight to Base Color. **Scenes saved
  with earlier versions render as before.** To turn their kit materials into plain Principled materials, use
  Lighting/Shading > Convert Old Kit Materials once (a texture on Color then shows a little brighter, as Blender's
  Base Color has no extra diffuse factor). Ramp Shader, Layered Shader and Use Background keep their extra nodes,
  and Surface Shader its glow, for now. A new Standard Surface no longer changes Roughness and Coat Roughness (#470).
- Playback in Maya mode does a little less on every frame: the viewport drawings and frame updates that have nothing
  to show (camera aim lines, bend handles, distance dimensions, a polygon being placed, IK / FK chains, Simple Deform
  bends, ghosts, vertex keys, the blue pencil) stop after their cheapest check, and the Range Slider row, the Range
  Slider bar's colours and a Graph Editor toolbar's row are worked out again only when what they depend on changed
  (#344).

## [0.20.1] — 2026-11-21

Thank you for the quick reports after 0.20.0. This update fixes FBX rigs, floating panels and working next to other
workflow add-ons, makes Multi-Cut follow Symmetry, adds the Connect Tool's Segments and Maya's Curve options for
Extrude, and lets Isolate Select show only the faces you picked. The Rotate and Scale tools turn or scale each
component group about its own normal with Ctrl+middle-drag, Keep Blender Keys brings back Tab and Alt+E next to the
Maya keys, and more Maya menu items run. Thanks to @cnzim for the Move Skinned Joints fix, and to @Darkkanji,
@lucafrancescoorlandi, @invaderzod, @suenwaichit, @cookies908, @NevilArt, @ganesh2004jadhav-boop and @Scorpy-laz for reports that
showed what to fix, and to @scoegrams for the Keep Blender Keys idea.

### Added
- Edit Mesh > Extrude option box: Maya's Curve rows (Curve: None / Selected / Generated, Taper, Twist; Taper and
  Twist greyed with Curve: None). Curve: Generated makes a straight path curve along the faces' normal and extrudes
  along it, so a straight extrusion can taper and twist; the window's Taper, Twist, Thickness and Divisions now reach
  an extrusion along a selected curve too (#418).
- Connect Tool: a Segments, Slide or Pinch value typed into the tool's options re-does the connection the tool just
  made, like Maya. The Modeling Toolkit's Connect button enters the Connect Tool and shows its Connect Options
  (Slide / Segments / Pinch, Reset Settings, Keyboard/Mouse Shortcuts), and the Tools button of the active tool shows
  pressed. Reset Tool in the Tool Settings resets the Connect Tool's options too. (#421)
- Isolate Select with components: Ctrl+1 (or Show > Isolate Select > View Selected) with faces selected shows only
  those faces, with vertices or edges selected the faces around them, like Maya; an edited mesh with nothing selected
  leaves the view. Show > Isolate Select gets Add Selected Objects / Remove Selected Objects, which add or take out
  objects, or faces with components selected. Leaving Isolate Select shows the faces again and keeps the faces you
  hid yourself hidden; undo keeps the isolation as it is. Blender hides faces per mesh, so the other 3D Views hide
  them too while one view isolates them, and Object Mode shows the whole mesh. (#427)
- Add-on preferences: Keep Blender Keys (off by default) keeps two Blender keys next to the Maya keys in the 3D View:
  Tab switches between Object Mode and Edit Mode (the operator search stays on Ctrl+F) and Alt+E toggles Local View
  (instead of Alt+E Clear Rotation). Each can be turned off on its own. Keys Maya mode already uses (Ctrl+Tab, Q, W,
  E, R, the period key, F, Space) stay Maya keys, the Quad Draw tool keeps its Tab, and the other editors keep their
  Tab. Thanks to @scoegrams for the idea and the key list. (#226)
- More Maya menu items run (#108): Visualize > Create Turntable (a copy of the view's camera turns once around the
  selection on a group pivoted at its centre, and the view looks through it; the option box sets the frames and the
  direction), Select > Components > Control Vertex for curves and surfaces, Select > Surface Border and CV Selection
  Boundary, the Shape Editor's Shapes > Rebuild Target, Edit > Delete All by Type > Sounds, and Windows > Home
  (Blender's start screen).
- Rotate and Scale tools, mesh components: Ctrl+middle-drag turns each group of connected selected components about
  its own normal, or scales it across its normal (the face stays in its plane), around the group's centre, like Maya.
  The drag to the right turns clockwise / grows, to the left the other way; in Object Mode Ctrl+middle-drag is the
  plain middle drag (#430).
- Attribute Editor, lights: a Cycles section (closed at first) with the light settings that have no Maya attribute
  row: Exposure, Normalize, Spread (area lights), Soft Falloff (point and spot lights), Portal (area lights), Max
  Bounces, Multiple Importance and Shadow Caustics, like the render engine's section of a light in Maya. Thanks to
  @Scorpy-laz. (#433)

### Changed
- Extrude along a curve: with two curves selected the first picked one is the path, like Maya; with Keep Faces
  Together off the faces taper and twist about the centre of all of them, like Maya; its Channel Box rows follow
  Maya's attribute order (#418).

### Fixed
- Extrude along a curve (a selected curve or Curve: Generated) uses Offset, like Maya: each step's border edges
  move in by its share of Offset after the taper; the option box's Offset reaches it and the node has an Offset
  row in the Channel Box and the In-View Editor (#424).
- File > Import with Maya Units and Axes keeps the rest skeleton of a rig whose bones Blender connects (for example an
  auto-rigged character's spine, arms and legs): those joints no longer land turned 90 degrees with a broken pose, and joints with a
  slight joint orient keep their exact offset, so the pose channels are 0 at the bind pose. (#416)
- A floating Tool Settings, Channel Box / Layer Editor, Attribute Editor or Modeling Toolkit that went behind the main
  window comes back to the front when it is asked for again (Windows > General Editors, Ctrl+A, a tool's option box,
  a Tool Box double-click), at the same place and size, like Maya. Windows > General Editors > Tool Settings now only
  shows the Tool Settings, like Maya's item; the Status Line button still shows or hides it. (#417)
- Skin > Move Skinned Joints: a click on empty space leaves Edit Mode also in a split 3D View, with Blender keys and with
  the Tool Box hidden; a click on a joint's wire (also at a large Joint Size), inside a wide B-Bone or on the Move handle
  keeps editing the joints, and one Undo / Redo steps the joint selection back and forth. Move Skinned Joints stays on after
  a click elsewhere, like Maya's tool: the next joint pick edits joints again, and choosing it again goes back to editing.
  Thanks to @cnzim. (#415)
- With another workflow add-on that clears the 3D View sidebar's Tool tab while its layout is on (Blenda 4D), Maya mode
  starts again: the kit's tool settings stay on Blender's Active Tool panel while that add-on has it out, and a failed
  start no longer leaves the Maya top bar over the other add-on's (and Blender's) menu bar. Switching Maya mode off
  leaves alone a layout that another add-on made from the Maya layout (only the kit's own Maya layout goes), no longer
  puts back sidebar panels their add-on took out, and copes when the kit's own panels were taken out and put back.
  (#423)
- Multi-Cut works with Symmetry like Maya: with Object, World or Topology symmetry on, a cut, a Ctrl+click edge loop
  and a slice are made on both sides of the mesh, and the preview shows the mirrored side too. A cut that is its own
  mirror (across the middle) is made once. (#420)
- Isolate Select stays with its panel when the layout changes, like Maya: a Space tap from the single perspective view to
  the four view and back used to move the isolation to the side panel and then drop it, so the perspective view showed
  and marquee-selected the hidden objects again. Each panel of the four view keeps its own Isolate Select. (#422)
- macOS: Cmd+1 is Isolate Select too, like Maya on macOS (3D View and UV Editor). It used to switch Edit Mode to
  vertex selection, so a face click after it picked vertices instead of the face. (#422)
- Isolate Select: a marquee or lasso without Shift / Ctrl in Object Mode replaces the whole selection, like Maya. An
  object the view hides (picked in the Outliner, or selected before Ctrl+1) used to stay selected and came back
  selected when Isolate Select ended. (#422)
- Maya mode only takes the place of Blender's own draw in the headers it draws (top bar, status bar, 3D View, Outliner,
  UV, Node, Graph Editor, Dope Sheet, Script Editor, Trax Editor). A function another add-on put in front of a header,
  or in the place of Blender's draw, keeps drawing while Maya mode is on, and switching Maya mode off gives each
  header's draw list back as it was. (#425)
- A kit header draw that another add-on puts back into a header after Maya mode is off (it took the kit's draw for
  Blender's while Maya mode was on) now draws Blender's own header: no more error from the editor icon row when
  Maya mode is switched next to another workflow add-on (Blenda 4D). (#426)
- A panel's Show > None, then Show > Polygons, hides the light shapes in that view and the lights still light it,
  like Maya. Blender hid the lights' light with their shapes. Blender draws light, camera and locator shapes
  together, so while cameras or locators are shown in the view, Show > Lights off still hides the lights by type
  and they stop lighting it. (#433)
- Blender 5.0: the Maya layout no longer prints a BufferError on every redraw of the time range bar and the Channel
  Box / Layer Editor dock. (#431)

## [0.20.0] — 2026-11-20

Thank you for the reports. This release makes marking menus and the Move tool feel more like Maya, fixes UV Unfold,
Layout, Straighten Shell and Camera-based mapping, makes Paint Skin Weights easier, and adds Maya's Image Plane menus.
Thanks to @AlEuf01, @envwarby, @GUYVERZERO, @JinxSwe, @leo2ard, @magmastk, @PucaJam and @suenwaichit for reports that
showed what to fix.

### Fixed
- Edit Mesh > Average Vertices and the vertex marking menu's Average Vertices round the selected vertices at once,
  like Maya: Blender's Smooth Vertices drag with no amount used to move nothing and wait for the mouse, which felt frozen on a
  heavy mesh. The polyAverageVertex node keeps its Iterations (10) editable in the In-View Editor and Channel Box INPUTS, and
  the option box shows Iterations. (#396)
- Quad Draw: a Shift+drag relax on a live surface (also with Soft Selection) no longer pulls the mesh's far side through to the
  front, and relaxed vertices stay where they were on the surface instead of sliding toward the camera near the outline. (#389)
- In Isolate Select, RMB on an object seen through a hole in another opens the marking menu for the object you see, not for one
  Isolate Select hides, so Vertex / Edge / Face work from any angle. (#395)
- An object-mode click no longer stops on "'NoneType' object has no attribute 'vertices'" when the scene has a curve with no
  splines or one whose Geometry Nodes output is only instances, and selecting such a curve no longer stops the selected-object
  wire from drawing. (#390)
- Hotkey Editor: every keyboard key Blender has can be assigned, including the "<" key of German and other European
  keyboards, "+", the Menu key and the media keys; the list shows "<" and "+" for them. (#386)
- Marking menus: like Maya, a radial submenu opens when the pointer rests on it for a moment; a stroke that keeps
  moving goes over it, so list rows beyond it can be reached (Ctrl+RMB: To Shell under To Faces). (#387)
- Marking menus: like Maya, a stroke that lets go on a radial submenu item before its submenu opens runs nothing and
  closes the menu, instead of leaving the menu open; a quick click still keeps the menu up (#387).
- UV > Camera-based (and UV Editor > Create > Camera-based) with an object selected in object mode maps the whole
  object from the 3D View, like Maya; it only showed a warning. Camera-based also works from a separate UV Editor
  window, in object and component mode. (#392)
- Straighten Shell (UV Toolkit, UV Editor > Modify, the UV marking menu) straightens the selected UV edge loop along
  U or V and unfolds the rest of its shell around it, so a ribbon shell becomes a straight strip, like Maya. It asked
  for an active face before. (#393)
- Unfold, Layout and Straighten Shell keep the mesh and UV selection, with UV Sync Selection on or off and with
  several meshes in edit mode, like Maya; the selection was lost or the whole mesh ended up selected.
- Move tool: Ctrl+drag on an axis arrow moves freely in the plane of the other two axes and makes that plane the
  active handle, like Maya; a Ctrl+click only makes it the active handle (#383). Ctrl+drag along the axis with grid
  snapping is now the preference "Ctrl+Drag on a Move Axis Snaps", off by default: in the Move Tool Settings, in
  Windows > Settings/Preferences > Preferences > Manipulators and in the add-on preferences.
- Extrude manipulator: Ctrl+drag on a scale cube scales the other two axes together, Ctrl+drag on an arrow moves in
  the other two axes, like Maya (#383).
- Move tool in component mode: Ctrl+Shift+drag on a manipulator handle slides the selected components along their
  edges, like Maya (#391).
- Move tool in component mode: Ctrl+middle-drag moves the selected components along their normals, like Maya: a
  vertex along its own normal, an edge along the edge's normal keeping its length, a face along the face's normal
  (#394). The Transform Constraint "Along Normals" moves edges the same way.
- The viewport panel toolbar's Image Plane button picks an image file like Maya: the image becomes an image plane
  facing that view (top / front / side at the origin; every click there adds another image), attached in front of
  the camera a camera view looks through; when that camera already has one, the button shows or hides it. It made
  an empty plane facing front before. (#398)
- Paint Skin Weights: F frames the selected vertices where the posed mesh shows them (or the painted mesh when none
  is selected), instead of the selected joints (#399).
- Paint Skin Weights: Select mode selects vertices with a box or a lasso (Tool Settings > Brush > Select: Box /
  Lasso); Box stays the first choice (#401).
- Skin > Mirror Skin Weights: the option box opens Mirror Skin Weights Options (Mirror across, Direction: Positive
  to negative, Influence Association, Normalize) instead of mirroring +X onto -X at once, so -X onto +X works too
  (#402).
- Skin: a skinned mesh keeps its pose in component mode, with its components, colours and preselection on the posed
  mesh like Maya, also for skins bound before or by Blender's own tools; Paint Skin Weights shows its wireframe the
  first time on a mesh, and opening it again after Select mode stays in the tool (#397).
- Option boxes: a command whose settings are its own (Edit Mesh > Add Divisions, Skin > Smooth Skin Weights and
  others) shows them on a click of its option box, like Maya.
- Marking menus: off the item boxes, the highlighted item is the one whose box lies nearest the pointer's direction,
  like Maya: the sectors follow the box sizes and a menu with few items has one in every direction. Below the top of
  the list under the ring only its rows are picked, and a radial item already highlighted stays so there.
- Marking menus: a stroke released soon after the press is a mark, like Maya: it runs the item of its
  direction, never the list row it ends on (a release right after the press runs nothing, see below).
- Move tool in component mode: while Ctrl+Shift is held over a manipulator handle, a "slide" label shows under the
  mouse, like Maya's slide cursor; a drag then slides the selected components along their edges (#391).
- Straighten Shell: when the straightened line crosses a ribbon shell of two or more faces, the shell's width moves
  only part of the way from its old layout toward its 3D proportions, like Maya; a line along the ribbon, or across
  a one-face ribbon, still gives the shell its 3D proportions (#413).
- Move tool in component mode: the "slide" label stays under the mouse for the whole Ctrl+Shift slide drag, like
  Maya's slide cursor, and goes away when the drag ends or is cancelled and the keys are let go (#410).
- Marking menus: right around the centre nothing is highlighted or picked, like Maya (#411).
- Marking menus: a rest opens the highlighted radial submenu when its box lies on the way from the centre to the
  pointer, like Maya: beyond a wide box also at a shallow angle, not past the box's far corner; moving on
  starts the rest again (#412).
- Marking menus: a release right after the press runs nothing, like Maya, also on a radial item, counted from
  when the press came even when Blender handles it a frame late; a quick click in the centre still keeps the menu
  up (#414).
- Skin: with Normalize Weights set to Disable or Enable (Skin > Normalize Weights), a posed skin's components, their
  colours and preselection stay on the posed mesh in component mode, like Maya (#407).
- Translations: every option window (Copy / Mirror Skin Weights Options and the others) shows its title, buttons,
  field names, choices and Not in Blender lines in Japanese and Chinese (Simplified / Traditional), and each
  "X Options" title uses the menu item's translation; the translation template lists them too (#408).
- Viewport panels: View > Image Plane (Import Image..., Import Movie..., Image Plane Attributes) and a right-click
  menu on the panel toolbar's Image Plane button (Import Image..., Display Mode None / RGBA, Delete), like Maya. A
  plane with Display Mode None is not drawn but stays selectable, so Image Plane Attributes selects it, and no
  plane is drawn while Show > Image Planes is off (#409).

## [0.19.0] — 2026-11-18

Thank you for the reports and the help. This release brings Maya's IK/FK switching, the rest of the Time Slider
Bookmarks, new Graph Editor and Dope Sheet tools, smoother window drags and lighter joint drawing in Maya mode, and
fixes for #320 and #334. Thanks to @AlexBarbulescu for the Shelf Editor drag in #382, and to @AlEuf01,
@GIBBETGAMES and @pixelkeyblade18 for reports that showed what to fix.

### Added
- **IK/FK switching**: Skeleton > Enable IK/FK Control and Enable IK Handle Snap work like Maya. With Snap on, turning
  a joint of an IK chain takes the IK handle along to the end joint (and keeps it there at Ik Blend 0); with IK/FK
  control off, a keyed handle keeps its joints from turning; Snap is greyed out while IK/FK control is on.
- IK chain joints hold the IK solution in their rotate channels like Maya: the Channel Box shows the solved rotation,
  and Ik Blend 1 → 0 keeps the IK pose instead of jumping back to old FK values.
- Key > IK/FK Keys > **Connect to IK/FK**: the selected objects get an Ik Blend that follows the IK handle; selecting
  such an object works for Set IK/FK Key (its translate is keyed too), Enable IK Solver and Move IK to FK.
- A turned joint of an IK chain stays turned like Maya (Enable IK/FK Control on, or Enable IK Handle Snap off, and
  with snap too) until the chain is solved again: the handle moves or turns, its Ik Blend, Pole Vector, Twist or
  Solver Enable changes, the time changes while the handle has keys, or the scene is opened again. Selecting, moving
  the skeleton or turning other joints keeps the turned pose.
- With Enable IK Handle Snap at Ik Blend 1, turning a joint of an RP chain turns the handle's Pole Vector with the
  start joint like Maya, so moving the handle afterwards keeps the arm in the plane it was turned into.
- **Time Slider Bookmarks**: Visualize > Time Slider Bookmarks > Edit, Show Bookmarks and Bookmark Manager work like
  Maya. Edit changes the name, colour, start and end of the bookmark at the current time; Show Bookmarks hides them
  on the Time Slider; the Bookmark Manager window lists every bookmark to rename, recolour, retime, update from the
  selected range, frame or delete, frames all of them and adds new ones.
- Each Time Slider bookmark has its own colour on the Time Slider (a random one of Maya's colours, or the one picked
  in the Create dialog) and keeps its range and colour when renamed.
- On the Time Slider, like Maya: the mouse over a bookmark shows its name and range; a right-click on the bookmark
  strip opens the bookmark menu, whose actions work on the bookmark under the mouse; a click on a bookmark leaves the
  time where it is; Ctrl + double-click highlights the bookmark's range.
- Time Slider bookmarks: Ctrl + drag a bookmark to move it, or near its start or end to move that end; the time goes
  to the frame under the mouse, like Maya.
- Time Slider bookmarks: the mouse over a bookmark draws its two end lines down through the Time Slider in its colour,
  and each bookmark shows a line at both ends, like Maya.
- Graph Editor: Edit > Transformation Tools > **Region Keys Tool** (and its toolbar button): a marquee leaves its
  region as a box; drag a side or corner to scale the keys inside, drag inside it to move them, like Maya.
- Graph Editor: Select > **Pre-Select Highlight** draws the curve under the mouse brighter before you click it (off
  by default, like Maya).
- Graph Editor: Select > **Prefer Selected Curves**: while some curves have selected keys or tangents, clicks and
  marquees pick the keys of those curves first (off by default, like Maya).
- Dope Sheet: Channels > **Offset Keys** moves the selected keys by a number of frames (option box: offset to a
  frame, time range), like Maya.
- Shelf Editor: with the new preference Shelf Editor Drag (off by default), each Shelf Contents row has a grip:
  click it, move the mouse up or down and click again to put the button there (Esc puts it back). Thanks to Alex
  Barbulescu (#382).

### Changed
- A bookmark made without a selected range covers the current frame only, the time moves to its end, and Frame
  Next / Frame Previous Bookmark wrap round, like Maya.
- Next Bookmark / Previous Bookmark wrap round like Maya: after the last bookmark Next goes back to the first one.
- Graph Editor Pre-Select Highlight, like Maya: the highlight stays when the mouse leaves the curve view and goes as
  soon as a drag starts there (moving keys, a marquee, panning); the mouse must be on the curve line, not just near it.
- Dragging or resizing a window in Maya mode is smoother (#334): the Channel Box dock and the Time Slider's Range
  Slider no longer read back the screen at every step, and the shelf, the Outliner, the dock's tabs, the Time Slider
  and the Graph Editor draw what they drew before instead of working it out again.
- Joints with controls draw faster while playing: controls are placed in runs and their custom shape values are
  worked out once (#344).

### Fixed
- Joints keep their Radius size when the armature object is scaled (#320).
- RP handles with Twist and IK chains of three or more bones write the solved rotation into the joints right after
  the handle moves.
- Layout fit: with windows on displays of different scaling, each window is fitted at its own scaling (#334).
- Moving UVs in the UV Editor while the 3D View shows the UV selection (the UV component) can no longer crash
  Blender; playback with a selection no longer rebuilds the wires of objects that don't move.

## [0.18.0] — 2026-11-17

Fixes and Maya behaviours for the issues reported since 0.17.0 (#344, #363, #367, #369, #370, #371, #373, #374,
#375, #377, #378, #379, #380, #381) and for two older ones checked again (#292, #334), Maya's Distance Tool, sets
that hold components, and a long list of Maya menu items that now work. Thanks to @AlexBarbulescu for #376: the
Channel Box multi-value typing (#375), Ctrl+D in the Outliner, the Hide / Show submenus, Time Slider Bookmarks, the
new Booleans, the heads-up display lines, All Components, Clipboard Actions, Transfer Attribute Values, LOD,
Displacement to Polygons, the Interactive Grooming brushes, hidden groups in Duplicate / Freeze / Delete History and
the instance marks, with their translations; and for his comment on #374 that led to the camera view F fix.

### Added
- **Distance Tool** (#370): Create > Measure Tools > Distance Tool works like Maya's. Click two points in a view to
  get locator1, locator2 and distanceDimension1, all in the Outliner (the dimension with its own ruler icon). The
  views draw the dimension line with arrowheads, dotted lines and the distance in the scene's Maya units, and the
  number follows when either locator moves. Hold X, C or V while clicking to snap to the grid, a curve or edge, or a
  point; a click on an existing locator measures from it, and the tool stays on for the next measurement. One
  measurement is one undo step, deleting a locator (any way) deletes its dimension, and the measurements are saved
  with the file. Before, the item opened Blender's ruler, whose measurements didn't show in the Outliner.
- **Sets with components** (#373): Create > Sets > Set and Quick Select Set keep a vertex, edge or face selection
  (on one or more meshes, whole objects can be mixed in), like Maya. Selecting the set (Edit > Quick Select Sets,
  its Outliner row, Select Set Members) picks the components again in the matching component mode; the Outliner
  lists the members by their Maya names (`pCube1.vtx[0:3]`); Add / Remove, Remove From Current Set, Delete Set and
  the command line's sets work with them, and they are saved with the scene. Sets of whole objects work as before.
- **Channel Box multi-value typing** (#375): drag down over the values, type a number and press Enter, and it goes
  into every selected channel of every selected object, like Maya, without clicking a field again.
- Maya menu items that now work (#376): Display > Hide and Show open their submenus again with the by-type items;
  Visualize > Time Slider Bookmarks (Create, Next / Previous, Frame, Unframe, Delete, Delete All); Mesh > Booleans
  Slice, Hole Punch, Cut Out and Split Edges (also in the Shift+RMB marking menu); Set Range to > Sound Length;
  Display > Heads Up Display > Current Frame, Focal Length and Scene Timecode, and In-view Messages; Display >
  Animation with Joint Labels; Display > Show > All Components (every mesh, also from Object Mode, like Maya);
  Mesh > Clipboard Actions; Edit > Transfer Attribute Values; Edit > LOD (Create LOD Group, Generate LOD Meshes,
  Ungroup LOD Group); Modify > Convert > Displacement to Polygons; the Generate > Interactive Grooming Tools
  brushes (on Blender's hair sculpt brushes).
- Outliner: Ctrl+D runs Edit > Duplicate (groups with their children), like Maya (#376).
- Preferences, off by default (Maya has neither): Mark Instances in the Outliner (purple rows, a chain-link badge
  and an "Instance of" tip) and Freeze / Delete History Unshare Instances (#376).
- Windows > Settings/Preferences > Preferences > Time Slider > Playback > Update View (Active / All) for playback
  in the four view (#344).

### Changed
- **Nonlinear Bend works like Maya's** (#379): Curvature is in degrees (with the bounds at -1 / 1, 180 rolls a plane
  into a full cylinder and 90 into a half one), Low Bound and High Bound can reach past the object, and the bend
  works along the handle's length, so a flat object bends instead of spinning in its own plane. In the Maya layout
  views the handle draws Maya's lines: the straight line between the bounds, the same line bent, and a short line
  towards the side it bends to. The Channel Box and the Attribute Editor show Envelope, Curvature, Low Bound and
  High Bound. Like Maya, every nonlinear deformer's handle takes its size from the object's longest side, so on a
  flat plane the bend handle stands upright and bends nothing until it is turned to lie along the plane. A bend on a
  lattice, curve or surface follows its handle too. Bends made with earlier versions keep their values.
- **Hotkey Editor** (#381): like Maya, giving a command a key that other kit commands already use takes the key from
  them, so the new key works in the viewport right away. The editor warns first (Return assigns, Esc cancels), and
  the details show "Also used by" with a Remove From Others button. A command with two Maya hotkeys shows two rows,
  "Undo" and "Undo (2nd hotkey)", and each row changes only its own key. A hotkey the kit binds in several modes
  (NonSacredTool, the last tool, in Object Mode and in mesh Edit Mode) is one row, and searching "last tool" finds
  it. Restore and Restore All Maya Hotkeys give taken keys back.
- **Extrude Local Translate Z**: like Maya, a vertex inside the extruded faces moves along its own normal, so the
  corner of a cube with all three faces extruded moves straight out along the corner by the full distance.
- **Tool Settings opens in its own window** (#367): double-clicking a tool (also Windows > General Editors > Tool
  Settings, the Status Line button, a tool's option box, Paint Skin Weights) opens the Tool Settings as a floating
  window at the top left of the viewport, like Maya, in the four view and in a single view, and again where it was
  put last. The window's handle > Dock puts it left of the viewport (in the four view left of all four panels) until
  it is torn off again; tearing it off or closing it gives the width back to the viewport.
- **Four view playback** (#344): like Maya's Playback > Update View: Active, only the panel the mouse was last in
  is redrawn while playing, and every panel when playback stops; set Update View to All for all four. Changing the
  frame without playing still redraws every panel.
- **Playback redraws less** (#344): while playing, only the viewports and the Time Slider are redrawn, no longer
  the Tool Box column and the shelf; Alt+V, the Time Slider's play buttons and Playback > Play start playback from
  the viewport. The ViewCube's buttons, the Range Slider and the background colour check also do less on each
  frame. What you see doesn't change.
- **Delete History on a deformed mesh** (#369): like Maya, the deformer goes together with its handle or lattice
  (nonlinears, cluster, softMod, ffd), its weights and the animation curves that drove it, so no keys are left for
  a deformer that is gone. The mesh keeps the shape of the current frame and its own keys; a handle another mesh
  still uses stays. With only the handle selected, Delete History changes nothing, like Maya.
- **Time Slider keys** (#369): like Maya, the Time Slider shows, steps through (. and ,) and edits the keys of the
  selected nodes only: a deformer's keys and a blendShape's weight keys belong to that node, so selecting the mesh
  or the handle doesn't show them (they stay in the Graph Editor and the Dope Sheet). . and , go round from the last
  key to the first.
- **Channel Box selection** (#375): like Maya, the value cells of selected channels are blue, in the column the
  selection was made in (a drag over the values marks the values, a pick on the names marks the names), also on
  creation history rows. The value editor shows the cell's value, selected so typing replaces it: Enter writes it
  into every selected channel, also when unchanged, on Windows, macOS and Linux alike; a click away writes only a
  changed value; Esc writes nothing.
- **Freeze Transformations on a group**: the group, and groups and locators inside it, read 0 / 0 / 1 like Maya;
  each child's pivot is its place in the group's frame, so the Attribute Editor and Unparent show Maya's values.
  Cameras, lights, armatures, light probes and speakers are not frozen and take the group's change into their
  channels. Reset Transformations also puts the pivot back at the frame origin. Center Pivot, Reset / Match Pivot,
  a pivot moved with D and Bake Pivot on a parent keep the children's values (like Maya, where a pivot edit changes
  no child's channels). Nothing moves in the view.
- **Instances, Freeze / Delete History**: like Maya, Freeze leaves an instance as it is, with a warning, and Delete
  History on an instance bakes the shared mesh once for every object that shares it. Before, both gave the instance
  a mesh of its own (now the Unshare preference).
- HUD Focal Length shows the view's lens on 36 mm film like Maya's cameras, written without trailing zeros; looking
  through a camera it shows that camera's focal length.
- Duplicate, Duplicate with Transform, Duplicate Special, Freeze Transformations and Delete History include a
  selected group that Show > Locators hides, like Maya (#376).
- Blender 5.3: Weight Paint in Maya mode opens without 5.3's brush shelf under the views, like Maya's Paint Skin
  Weights (the shelf can still be opened, and the kit's brush picker shows it as a popup).

### Fixed
- **Extruding a whole mesh** (#377, #378): when every face of a mesh is extruded (a plane with divisions, or Edit
  Mesh > Extrude on the object), the old faces stay as the bottom, turned the other way, like Maya: a plane becomes a
  closed slab, and Thickness on an open shell (a tube, a box without a lid) gives a wall with both sides and rim
  faces. Before, the old faces were deleted and their edges and vertices were left behind without faces, so they
  couldn't be dissolved, and Thickness lost the original side.
- **A click after an extrusion** (#380): on Blender 5.3, once an extrusion was changed (its manipulator, the In-View
  Editor or the Channel Box INPUTS), a click on a face, edge or vertex selected nothing until the component mode
  changed; only a marquee worked. The same could happen after Smart Extrude, Connect Tool, Insert / Offset Edge Loop
  drags, Quad Draw and primitive values in component mode.
- **Time Slider numbers** (#292): the mouse wheel (also with Ctrl or Shift), trackpad zoom and scroll, numpad + / -
  and Ctrl / Shift + middle drag no longer zoom or scroll the Time Slider for a moment, like Maya (a plain middle
  drag still moves the time). The frame numbers fit a short Time Slider instead of being cut off at the top.
- **Time Slider height** on Blender 5.x: with a UI scale above 1.0 the Time Slider keeps a ruler tall enough for its
  numbers; before, it got thinner as the scale grew and almost vanished at 2.0.
- **Narrow windows**: the Range Slider row keeps every Time Slider button in view in narrow windows and at large
  UI scales, four-digit frames included (on Blender 5.x the play buttons could be pushed out of sight).
- **Dragging a window to another monitor** (#334): the kit no longer moves the mouse pointer while a window is
  dragged or resized, which could make the dragged window jump on Windows; the Maya layout is fitted once the windows
  stand still.
- Four view with Tool Settings (#367): the Tool Settings no longer goes into one of the four panels, so Space over
  a panel keeps it alone and brings the four view back again, also with the window open or torn off; switching to
  Blender closes the floating Tool Settings window.
- Kit windows and docks never split a panel of the four view (#367): a window that fits in a panel is cut out of
  that panel alone for one redraw, docked editors (Channel Box, Outliner, editors docked from their window, the
  shelf) go beside the whole four view, and the four view keeps its panel sizes, to the pixel, after a window, a
  dock or any number of Space taps. Opening a kit window over a viewport can no longer crash Blender while a
  manipulator tooltip is waiting.
- Your own changes to the kit's keys stay after switching Maya → Blender → Maya and after restarting Blender in
  Blender mode, and a Blender key changed in Blender mode stays changed after using Maya mode (#363).
- Alt+RMB in a view that looks through a camera, or through a light with Look Through Selected, dollies with a
  left / right drag too, like in the perspective view (#371): the camera moves along its view direction (an
  orthographic camera changes its width), Esc puts it back and Ctrl+Z undoes it.
- F in a view that looks through a camera fills the whole view like Maya, with or without a gate shown, instead of
  fitting the selection to the camera's frame (#374).
- Graph Editor and Dope Sheet windows opened small start at frame 1 instead of showing frame 0 at the left.
- Channel Box: with several objects selected, a click on a value and then a click away no longer writes the first
  object's value into the others.
- A tab stack the kit makes opens at the width its tab needs, like Maya: Windows > UI Elements > Attribute Editor
  on Blender's own screen no longer opens a narrow column with its menu bar in three rows, and Ctrl+A resizes it.
- Japanese and Chinese: every string of the kit has a translation (the Channel Box value tooltip and the Distance
  Tool's points had none, and Japanese missed the Shelf Editor, Range Slider and Playblast file strings).

### Known differences
- Sets hold mesh vertices, edges and faces; curve CVs and lattice points can't be put in a set yet.
- A bend on a lattice or a surface has no Envelope yet.
- Extrude Thickness where faces of very different sizes meet at a vertex can come out slightly different from Maya.
- Update View: Active applies while playing; scrubbing the Time Slider still redraws every panel of the four view.
- A kit window bigger than a panel of the four view folds the view for two redraws while its place is cut out.

## [0.17.0] — 2026-11-16

Blender 5.3 support and a batch of fixes and Maya behaviours from a contributor. Thanks to @AlexBarbulescu for
#366 and #372: the Blender 5.3 changes (keymap data, Outliner sorting, the Properties tab flags, the text size
argument, the new 5.3 keys), the Outliner pan (#365) and search row, Chamfer off keeping the shape (#368), Center
Pivot with the children, the camera gates, Field Chart and Safe Action / Title, repeating modal tools with G, the group
manipulators, the shelf right-click menu, the window rejoin, the dolly fix, and the optional Blender controls below,
with their translations.

### Added
- **Blender 5.3 support**: Blender 5.3 is supported alongside 5.2 LTS, and every test and release check runs on
  both (Industry Compatible keymap data of 5.3, its Outliner sorting, its new Properties tab, the renamed text size;
  Maya keys keep winning over 5.3's new Weight / Vertex Paint Alt+A pie and Grease Pencil Draw Ctrl+M / G). Blender
  versions after 5.3 are not offered the extension until they are tested. Help links (Help menus, marking menus, the
  shelf, the Layer Editor, Outliner and Preferences help) open the manual, API and release notes of the running
  Blender: 5.3's pages on Blender 5.3.
- Maya Outliner: Alt+middle-drag pans the rows both ways, so a deep joint chain can be seen (#365); the search field
  is a row under the menu bar, like Maya; right-click > Set Active Camera on a camera row.
- Panel toolbar: Resolution Gate and Film Gate, one at a time like Maya (on sets the camera's Overscan to 1.3, off to
  1.0; the render size is written above the resolution gate), Field Chart, and Safe Action / Safe Title as separate
  toggles; a gate button in Blender's own view looks through the panel's startup camera.
- Shelf: right-click a button for Open / Edit / Delete; a user button can be framed while a kit preference is on
  (its "checked" field names the preference).
- G repeats a modal command started from a shelf, menu or marking menu (Knife: a fresh cut each time).
- Shift+double-click a vertex or face on another piece adds that piece's shell.
- File dialog: a folder pasted into the file name field opens that folder.
- With Show > Locators off, a selected group still shows its Move / Rotate / Scale manipulators and its contents'
  selection wire.
- Preferences, all off by default (Maya has none of these): Blender's shading controls in the panel toolbar, camera /
  projection buttons under the ViewCube, Material Preview HDRI and look-dev spheres, Blender's selectable / eye /
  render columns in the Maya Outliner, Tool Settings as a tab of the right dock, panel display settings kept across
  sessions, and Eevee / Cycles items in the panel Renderer menu that set the scene engine (Maya's Renderer menu only
  changes the panel).

### Changed
- Center Pivot centres on the object's own geometry and all its children, like Maya, the box built level by level in
  each parent's space.
- Chamfer off keeps the original surface: the support edges stay on the original faces, the corners stay and the
  volume is unchanged (#368); like Maya the step count is even (2 segments give the 1-segment shape, 4 the 3-segment
  one).
- Faster scene updates: the kit's update handlers share one pass over each update instead of each walking it again.

### Fixed
- The Maya grid stays behind meshes in Material Preview and EEVEE Rendered, like Maya, instead of showing through
  their seams: a depth pass draws the visible opaque meshes first, keeping each mesh's batch until that mesh changes
  (Preferences > Grid Behind Surfaces, on by default).
- Alt+RMB dolly no longer jumps the wrong way when the cursor wraps at the edge of the view or a pen tablet jumps.
- A window reopened at its remembered place no longer resizes the Outliner or the dock when the carved pieces are put
  back.
- The ViewCube's face names lie on their faces.
- In the right dock's tab stack a section header no longer takes the click meant for the tab beside it.
- Auto-Save Preferences keeps the option window values you saved.
- Blender 5.3: Paint Skin Weights draws its brush panels (5.3's Shape panel), starts with a brush that sets the
  value, and its Value / Opacity follow the brush's shared settings; shelf tab text uses a readable colour on light
  themes; the Range Slider's Keying item opens the whole Keyframing popover.
- Blender 5.3: the Graph Editor shows Translate and other length curves in the scene's unit (centimetres in a Maya
  scene); the kit's keys, tangents and other layers' curves are drawn on those curves again, and its key clicks and
  drags, the Scale Keys box, the Sculpting Tools, framing, value lines and Add Key follow that axis. The kit's own cm
  labels are left out on 5.3, where Blender's numbers already read cm.
- The Channel Box keeps updating its values after File > Open and File > New, and the pivot, joint, curve sync,
  constraint group and Component Editor watchers start again after a file is opened.
- The Tension and Solidify rest-position handler keeps running after a file is opened.
- Finished modal tools are no longer counted as running wherever the kit checks a window's modal tools.
- Switching to Maya mode shows the Maya layout ready before its first frame (sizes, Outliner, icons, Time
  Slider), instead of settling over the first second; the Range Slider starts at its settled width.

## [0.16.0] — 2026-11-14

A speed release: Maya mode is much lighter in big and rigged scenes (clicks, box selection, playback, scrubbing,
posing, the Outliner and the Graph Editor). Thanks to everyone who reported, asked and tested in Issues and
Discussions.

### Changed
- **Maya mode is much faster in big and rigged scenes** (#344). With rigged characters or thousands of objects, Maya
  mode used to redo a lot of work on every click, drag and frame. That work is now done once and kept, or skipped
  when nothing changed; what you see and what gets picked stay the same.
- **Playback and scrubbing with rigs**: rig controls (bones with a custom shape), B-Bone and Envelope joints are drawn
  all at once instead of being built again shape by shape on every frame, each sphere, pyramid and control shape point
  is drawn once, only the rigs whose pose changed are drawn again, and the four-view layout shares one build of the
  joints between its views. The ViewCube and the axis triad keep their drawing while the view stays, a frame change
  drops only the selection wires whose shape changed, and dragging the time to the left of frame 0 no longer updates
  the whole scene on every mouse move. Playback with the armatures shown is much closer to Blender mode, and scrubbing
  keeps up better (#344).
- **Clicking joints**: a click on a joint goes into Pose Mode in one step, updates the scene fewer times and checks
  only what a click can change (the parent rule, the pick priority, and the curve, key and history checks are skipped
  when a click can't affect them), so picking joints and controls in big rigs, also rigs with many curve controls,
  answers much faster (#344).
- **Box selection over joints**: the first frame after letting go shows the final selection (before, Blender's own
  box result, with the meshes picked and the joints dropped, could show for a frame or two); a box over several
  skeletons switches modes once; a box over thousands of objects puts the selection back in one pass; and the Time
  Slider shows the keys of a new joint selection sooner.
- **Posing and moving rigs**: while a rig control or many joints are dragged, the Channel Box, the Status Line, the
  Time Slider and the skeletons keep what doesn't change on each mouse step, only the moved part of the rig (a hand, a
  foot, a finger) is drawn again, and other characters keep their joint lines. The Channel Box still shows the live
  values while you drag. Moves and joint picks in big scenes no longer read every object (#344).
- **Many selected objects**: the selection wire stays light with thousands of objects selected (before, with nearly
  every object of a big scene selected a single redraw could take seconds), orbiting and playback with hundreds of
  objects selected no longer slow down, and Delete, Export Selection and Isolate on many picked objects are quicker.
- **The Maya Outliner in big scenes**: it rebuilds faster after a load, an undo or a rename, its rows find their
  objects without walking the whole file, scrolling and hovering the rows no longer rebuild Blender's hidden tree, the
  steps of a move no longer reread the whole update, and edits no longer leave old rows behind during a long session.
- **Graph Editor and Channel Box**: with a keyed rig selected the Graph Editor's Maya list and Stats fields redraw
  quickly, keys and tangents of many curves are read once per redraw, and a pan moves the drawing instead of building
  it again. The Channel Box redraws quickly with many picked joints, with controls that have many custom attributes,
  with a deformer handle's inputs and with long animation curves.
- **Edit Mode on big meshes**: clicks and box selections stay quick with Maya's component colours; only the selection
  is read again, not the whole mesh.
- **Everyday UI**: the shelf row is laid out once per redraw and reuses its shapes; the Time Slider (it skips selected
  objects that have no animation), the Range Slider, the top bar, the Status Line and the dock ask less on every
  redraw; a marking menu redraws only the editors it covers.
- A new group (Ctrl+G) goes into the collection its members share (or the active collection when they share none);
  before, it went into the first selected object's first collection, which could be a set or a display layer (#359).
- A display layer's Template and Reference reach every object below a member, as its visibility already did: the
  children of a member object, the objects under a member joint and the joints of a skeleton below a member (drawn
  grey or black, not picked). The layer nearest the root wins over a child's own layer. Select Objects picks every
  member, Template, Reference and hidden ones included, and the Hypergraph colours a kit skeleton's node with its root
  joint's layer.

### Added
- Display layers hold joints, like Maya: Create Layer from Selected and Add / Remove Selected Objects take a joint
  picked in a view (Pose Mode, or Edit Mode with the Move tool) as the member itself instead of the whole skeleton; a
  kit skeleton picked as a whole stands for its root joints, and other rigs stay object members. Hiding the layer
  hides that joint, the joints below it and the objects parented under them; Template draws them grey and Reference
  black, and clicks, marquees and lassos skip them. The joints above the member, the skeleton object and each joint's
  own Visibility are left alone, and skinned surfaces keep deforming. Add moves a joint between layers, Remove, Empty
  and Delete give it back, and membership follows renames, save and reload, duplicates and undo. Layers saved with
  earlier versions keep working (#355).
- A joint's Visibility off (Channel Box, the Outliner eye or Blender's hide) hides the joints and objects below it,
  like Maya, without changing their own Visibility; the Outliner eye sets the clicked joint only (#355).
- Duplicate on joints, like Maya: Ctrl+D (Edit > Duplicate) copies each picked joint with the joints below it, in
  place under the same parent (a root's copy is a new root), in Pose Mode and in joint Edit Mode; the copies take the
  next joint numbers, keep their joint attributes and display layers but no animation, and are picked afterwards. A
  joint duplicated while posed keeps its pose. Shift+D (Duplicate with Transform), Duplicate Special (copies moved,
  turned and scaled one step more each) and Shift+drag on the manipulator copy picked joints too, and Duplicate
  Special's note about joint copies shows in the Command Line.
- Dragging the ViewCube tumbles the view the same way round as Alt+LMB, and when you look through a camera it turns
  the camera; a click without a drag still looks along that face, and Esc or a right-click during the drag puts the
  view back (#357).
- Blue Pencil (Visualize > Blue Pencil): drawn frames show as light blue marks on the Time Slider, Alt+< / Alt+> jump
  to the previous / next drawn frame (wrapping around at the ends), Ghost Previous / Ghost Next show the drawings of
  the nearest drawn frames, fading with distance and hidden during playback, and Tool Settings has Pencil, Line and
  Eraser (#357).
- Modify > Center Pivot works in component mode, like Maya: each edited object's pivot goes to the centre of its
  selected components (the whole object when nothing is selected), the geometry and translate channels stay where
  they are, and you are back in object mode with those objects selected; one undo brings back component mode, the
  mesh and the pivot (#356).
- Attribute Editor: Blender Modifiers... (under Select / Load Attributes / Copy Tab) opens the object's whole Blender
  modifier stack in a floating window, Add Modifier included. The README FAQ explains how modifiers map to the Maya
  interface (#358).
- Maya Outliner: Display > Blender Collections shows the scene's collections with Blender's own rows, and Maya
  Outliner in that header goes back. The README FAQ explains groups and collections (#358, #359).

### Fixed
- Four view: a panel that looks through a camera keeps that camera, with its zoom and offset, when Space switches
  between the four views and one view, and a panel split off a camera view no longer takes over that view's camera
  (#362).
- UV Editor: selected edges on a shell border show in the selection colour on top of the Texture Borders line
  (#361).
- A quick marquee over joints or rig controls picks the same joints as a slow one; before, a drag that started right
  after another one could end with only the objects or part of the controls selected.

### Known differences
- Panels > Layouts > Single Perspective View keeps the camera the perspective panel looks through; Maya goes back to
  the persp camera.
- Blue Pencil frames can't be moved on the Time Slider yet (Shift+drag in Maya).
- In very big rigged scenes Maya mode still does more work than Blender mode: scrubbing, box selection over joints
  and moving or posing a rig stay heavier there.
- Scrubbing a very big scene is slower while a second Blender window (such as a floating editor) is open; close it
  when scrubbing feels heavy.

## [0.15.0] — 2026-11-12

### Added
- Traditional Chinese translation: the kit's menus, marking menus, shelves and tooltips follow Blender's Traditional
  Chinese (繁體中文) interface language (from @yoyomaimai, #341 — thank you!).
- Render > Render Sequence opens its option window again. All Render-Enabled Cameras renders the frame range once per
  camera whose Renderable check is on, one after another, and with more than one camera each camera's frames go into a
  folder named after the camera; Esc stops the camera that is rendering and the ones still waiting, and the render
  camera and output path come back afterwards. Current Camera and Alternate Output File Location work too. Renderable
  is set per camera in the Attribute Editor (camera tab > Output Settings), in the window's camera list or in Render
  Settings > Common > Renderable Cameras; persp is on and top / front / side are off, like Maya, cameras you create are
  on (Panels > Orthographic > New cameras off), and choices saved with 0.8.0 come back. In Maya mode Render Settings
  has a Common panel right under Render Engine, like Maya's, with Frame Range > Skip existing frames (Blender's
  Overwrite off + Placeholders on) and Renderable Cameras (#252).
- Modify > Match Transformations: all five items open option windows, like Maya. Match All Transforms has Translate /
  Rotate / Scale and Match bounding box size, Match Translation / Rotation / Scaling have All or X / Y / Z (Scaling
  also Match bounding box size), and Match Pivots has Rotate / Scale and Orientation. A checked channel takes the
  value a full match gives it and the others stay, and a plain menu click runs with the saved options (#350).
- Texture file browsers start in the project's sourceimages folder in Maya mode, like Maya: the Image Texture node's
  Open button (Hypershade, Shader Editor), the Attribute Editor File row, the Image Editor's Open, Dome Light and any
  other Open button that loads an image into an empty slot. Blender's own start folder stays when the project has no
  sourceimages folder (none is made), when Preferences > File Paths > Textures was changed, or when the slot already
  has an image (#349).
- Alt+LMB+MMB zooms the Graph Editor, Dope Sheet, Node Editor, NLA and UV Editor the way their Alt+RMB does, like
  Maya: hold Alt and press the left and the middle button together, either one first. In the Graph Editor, Dope Sheet
  and NLA, letting go of the left button carries on panning with the middle one; in all of them, pressing a let-go
  button again zooms again. Alt+LMB and Alt+MMB alone still pan (#325).
- Viewport panel toolbar: a click on Bookmarks bookmarks the view's camera (cameraView1, cameraView2 ...); its
  right-click menu and the new View > Bookmarks list them (picking one puts the view back), Create 2D Bookmark keeps
  the 2D pan / zoom, and Edit Bookmarks... opens a Bookmark Editor (name, description, apply, delete, new). The 2D
  Pan/Zoom button works in every view: off shows the view without its 2D pan / zoom (a camera's whole frame), on
  brings it back, and its right-click menu lists the 2D bookmarks (#346).
- View > Camera Tools > 2D Pan/Zoom Tool is a tool, like Maya: a left or middle drag pans the picture (Mode 2D Zoom in
  Tool Settings zooms instead, Zoom scale sets the rate) and Ctrl+drag zooms into a box; picking the tool doesn't
  turn 2D Pan/Zoom on by itself (#346).

### Changed
- The `\` key (2D Pan/Zoom) works like Maya in every view, not only in views that look through a camera: a tap turns
  the view's 2D Pan/Zoom on or off; with `\` held a middle drag pans the picture with the mouse and a right drag zooms
  it (right / down in, left / up out), and a left drag does nothing. Before, `\` + left drag panned and `\` + middle
  drag zoomed. Blender's persp, top, front and side views are moved by the kit and come back exactly when 2D Pan/Zoom
  is turned off; the camera itself never moves, and a camera view's vertical 2D pan now follows the mouse one to one
  (#346).
- Edit > Duplicate (Ctrl+D), Shift+D, Smart Duplicate and `cmds.duplicate` make a plain copy, like Maya: the geometry
  as it shows at the current frame (shape-key mix, skin pose and deformers baked in), without history, deformers,
  shape keys, keys, drivers or constraints, so animating the original no longer moves the copy. Keyed channels keep
  their current values; materials, the smooth mesh preview and children stay, and a child hidden with Hide is copied
  the same way and stays hidden. Particle systems (hair) and Collision are not copied, and Cloth is baked at the
  current frame. A few Blender modifiers stay on the copy: one switched off in the viewport stays as it is (one that
  reads another object, such as an Armature or a Hook, is left out), Multires keeps its levels and sculpt detail (a
  posed sculpt keeps its pose), and a Geometry Nodes modifier you set up stays live with its inputs and the modifiers
  after it. A Subdiv Proxy copy is the cage only, like copying a Maya proxy cage, and Mesh > Smooth Proxy > Subdiv
  Proxy (also in the Shift+RMB menu) makes the same proxy as Ctrl+Shift+~, on every selected mesh, turning a
  Subdivision modifier already there into the proxy. Duplicate Special's option box adds Duplicate input graph (each
  copy gets its own copies of the inputs and of the animation) and Duplicate input connections (each copy shares the
  original's inputs, as Ctrl+D did before); both keep every modifier, hair included. `cmds.duplicate` takes
  upstreamNodes / inputConnections (#347).
- The last picked object leads, like Maya, also when a box, lasso, Outliner range, Select All or a Select menu item
  adds objects without making them active: Modify > Match Transformations and Match Pivots take it as the source, and
  in Maya mode (Object mode) it becomes the active object, so the Channel Box, the Attribute Editor and the green
  selection wire show it; one Undo takes back the selection with its lead (#338).
- New cameras start with the fit Maya gives them: cameras made with Create > Cameras start with Fit Resolution Gate
  Fill on their 36 x 24 mm film back; the persp / top / front / side cameras of a new scene, the persp camera used to
  render a scene without a camera, `cmds.camera` and Panels > New cameras start with Horizontal, so their render is as
  wide as the film back whatever the render shape. Cameras made before keep Blender's Auto fit, so their render
  doesn't change; pick their Fit Resolution Gate in the Attribute Editor to change it (#345).
- Create Camera From View (Ctrl+Shift+C, and a new row in the panel's View menu) copies the camera the view looks
  through instead of making a new camera1, like Maya: fit, film back, focal length or orthographic width, Overscan,
  clip planes, film offset and Renderable, at the same place; the persp / top / front / side views copy their own
  camera with what the view shows. The copy is named after that camera (persp1, top1 ...), the view looks through it,
  the selection stays, and one Ctrl+Z takes it back (the view then shows what it showed before). Panels > Orthographic
  has New > Front / Back / Right / Left / Top / Bottom (front1 ..., 30 units wide), and the view's label names the
  camera it looks through.
- Component mode D / Insert (pivot editing) keeps the Move, Rotate or Scale tool and its manipulator, which shows the
  pivot handles at the pivot, like Maya: the arrows, planes and centre move the pivot, the small rings turn its axes,
  a click on empty space puts it back on the selection with world axes, and middle drags move it too. With any other
  tool (the Select tool and the Universal Manipulator included) D and Insert do nothing, like Maya, and Shift+drag on
  a handle no longer extrudes while the pivot is edited. A placed component pivot moves with the components: a Move
  drag (soft selection included) takes it along, Rotate and Scale work about it and leave it in place, Undo / Redo
  take it back and forward with the move, and Pin Component Pivot keeps it where it is. A pivot edit left on ends
  when another file is opened (File > Open / New / Revert), so the next file keeps its own pivot point and selection
  modes (#351).
- The Maya Outliner (the kit's Outliner in the Maya layout, Windows > Outliner or docked) is drawn by the kit as a
  Maya tree: the startup cameras first, then the objects in creation order, each joint as a row under its parent joint
  (no skeleton or Pose rows in between), an object parented to a joint under that joint, and the sets after the last
  row. A click picks a row (Ctrl adds or removes, Shift picks a range) and a left drag picks the rows it passes (it no
  longer parents: the middle drag does, like Maya); a middle drag parents a row onto another (onto a joint: under that
  joint, kept in place; a joint moves only within its skeleton and a root joint moves the whole skeleton; between two
  rows: placed there; onto a set: adds to it; onto empty space: to the world); double-click or Enter renames; the
  arrow keys pick-walk; F (Reveal Selected) opens the rows down to the selection; Delete or Backspace deletes the
  picked rows with everything below them; the right-click menu has Shapes, Reveal Selected, Hide In Outliner, Sets,
  Display and Show (on a set row: the set's menu). Display > Visibility Column adds an eye column, and the rows above
  the selection get a light highlight, so a closed row shows that it holds the selection: like Maya, picking in the
  viewport doesn't open the tree. Display > Shapes adds the shape rows (pCube1 > pCubeShape1), and the search field
  keeps the matching rows and the rows above them. Blender's own Outliner rows come back when Maya mode is switched
  off and when the kit is disabled, and a saved file opens in plain Blender as usual (#348).
- Alt+RMB in the Node Editor zooms with a left / right drag only, and in the UV Editor it zooms in with a drag right
  or down and out with a drag left or up, like Maya (#325).
- Render > Render Sequence (the menu item and the Rendering shelf button) runs with the options saved in its option
  window, like Maya. Options saved there with 0.8.0 (the camera, All Render-Enabled Cameras, Alternate Output File
  Location) are used again, so open its option box once to check them (#252).

### Fixed
- Alt+LMB+MMB dolly in the viewport: letting go of one button carries on with the one still held, like Maya: the
  middle button goes back to the track, the left one to the tumble, as often as the other button is pressed again,
  also when looking through a camera (#343).
- Playback in Maya mode is faster: the Maya-style joints are built in arrays each frame and what a pose doesn't change
  is read once per playback, the Range Slider no longer reads the screen on every frame, and a selected skinned
  character's selection wire reads only its moving points (#344).
- Camera gates match the render frame, like Maya: the Film Gate is the camera's film back (Horizontal x Vertical Film
  Aperture) and sits on the Resolution Gate (the render frame) the way Maya places it. Attribute Editor > Film Back >
  Fit Resolution Gate has Fill, Horizontal, Vertical and Overscan, and the kit sets Blender's Sensor Fit from it again
  when the render size, pixel aspect or film back changes (#345).
- Mesh Display > Soften Edge, Harden Edge and Soften/Harden Edges show their result on meshes with history: they take
  the place of a Smooth by Angle modifier that would turn the result back (on an object it is removed, like Blender's
  Shade Smooth; on selected edges its look is kept on the other edges), and the Shift+RMB Soften/Harden Edges items on
  objects and edges run the same commands. In component mode one Ctrl+Z brings back the edges and the modifier (its
  settings and place in the stack) with the selection, Shift+Z brings the result back, and Edit > Undo History lists
  the steps as Object Mode, Edit Mode, Soften Edge. They no longer open Adjust Last Operation; the angle is in
  Soften/Harden Edges' option box (#342).
- Edge slides with the Move tool's Transform Constraint keep the UV layout in place (the slid UVs no longer jump to
  the corner of the UV space), and the UVs follow an edge slide only with Preserve UVs on. With Preserve UVs on, Scale
  tool and Universal Manipulator drags, the Input Line and the Component Editor give the right UVs, also after a
  cancelled drag (#340).
- Auto Key keys a changed constraint target weight that already has keys, like Maya: typed or dragged in the Channel
  Box (a one-target weight typed there is keyed right away, in the same undo step) or changed in the Attribute Editor,
  also when it goes back to a value it had on another frame (1 -> 0 -> 1) (#329).
- Outliner: joints show as rows of the Maya Outliner, and Display > Shapes no longer turns it into Blender's
  Outliner (#348).
- Panels > Tear Off / Tear Off Copy: the torn-off view shows the panel menu bar and the panel toolbar like the docked
  panel, without a second Status Line row (#346).
- A click on the option box of a Maya menu item opened from the Space hotbox opens its options instead of running the
  command, in submenus too (#350).
- The UV Editor button on the UV Editing shelf opens the UV Editor window, like Windows > Modeling Editors > UV
  Editor, instead of turning the shelf into a UV Editor; a shelf left showing the UV Editor is a shelf again when the
  file opens (#352).
- UV Unfold no longer freezes Blender on dense meshes: a 15 000-face shell took over a minute and a 65 000-face one
  more than 15 minutes, now a few seconds. Unfold, Layout and Unstack with several meshes in Edit Mode no longer tear
  a face picked in another mesh off its shell. With UV Sync Selection off, UV > Sew UV Edges, Merge UVs, Cut UV Edges,
  Delete UVs, Split UVs and Auto Seams, run from outside the UV Editor with no UV picked, use the 3D View selection,
  like Maya; before, they did nothing, and Auto Seams cut every shell of the mesh (#354).

## [0.14.0] — 2026-11-08

### Added
- Edit Mesh > Transform (Transform Component) on faces or edges: the manipulator has the light-blue rotate ring and
  the world / local switch, like Maya. Dragging the ring turns the components about the view axis by the angle the
  mouse sweeps round the centre (Local Rotate, one undo step); a press on it also shows three rotate rings, a click
  hides them again. The globe button at the upper right puts the manipulator on world axes, where the arrows, scale
  cubes, centre square and rings drive Translate, Scale and Rotate instead of the local values; a new Transform
  Component starts on local axes. Vertices keep the move and scale handles without a ring, like Maya (#321).

- Windows > Settings/Preferences > Shelf Editor: a floating editor for the shelves. Add, rename, duplicate, reorder
  and delete shelves and buttons, and edit a button's label, icon, tooltip and command (a Blender operator, a Maya menu
  item, a menu or pie menu, a tool, a Python command, or a separator). Changes stay a draft until Save, which keeps
  shelf changes made meanwhile; Discard drops them. Icons come from Blender's icons, the kit's icons or PNG files
  (from @LoongVeeng, #310 — thank you!).
- In-View Editor: a plain middle drag anywhere in the view changes the yellow row, and a middle click picks a row
  without changing it. Two In-View Editor options in Preferences > Maya Workflow Kit, both off: In-View Editor Speed
  Pie (a drag-speed pie at the title's right end) and Move In-View Editor by Title (dragging the title moves the
  editor, which then keeps that offset beside its object). Two marking menu options there, both off: Quick Gestures
  (menus stay hidden while the pointer keeps moving and a mark picks radial items by its direction) and Submenu Return
  Ring (rest on the ring at the parent menu's centre to go back to it) (from @LoongVeeng, #301 — thank you!).

- Ctrl + left / middle / right drag on a number field of the Attribute Editor, the Channel Box, option windows and
  the 3D View sidebar changes it in fine / normal / coarse steps, like Maya; Esc restores the value and a drag is
  one undo step.
- Channel Box INPUTS: the attributes of a modeling node (Extrude, Bevel, Bridge, Add Divisions) are channels. Click
  a name to select it and middle-drag in the view to change it (also in component mode), type one value into every
  selected channel and object, and lock them. The Channel Box settings menu has Standard / Invisible / No
  Manipulators, and Display > Heads Up Display > In-View Editors shows or hides the In-View Editor.
- Edit Mesh > Bridge makes an editable polyBridgeEdge node: Bridge Type (Linear path, Smooth path, Smooth path +
  curve), Divisions, Twist, Taper, Bridge Offset, Direction, Smoothing Angle and a Taper Curve graph, also in Bridge
  Options. Edit Mesh > Add Divisions makes an editable polySubdFace node.
- Two Preferences options, both off by default: Persistent Modeling History (every modeling node of a mesh stays
  editable, also after reopening the file; changing an earlier node replays the later ones, and Rebind Selection
  picks new components when one is gone) and Option Boxes in Floating Windows (option boxes open in windows that
  stay open, several at a time) (from @youngmin2k, #326 — thank you!).

### Changed
- Simplified Chinese translation: about 300 labels and tooltips corrected, with consistent terms, clearer wording and
  Chinese punctuation (from @RIPTIDE-z, #260 — thank you!).

### Fixed
- Nonlinear deformers (Bend, Twist, Squash, Flare, Sine, Wave) can be keyed and animated: S keys the attributes of
  a deformer node expanded in the Channel Box INPUTS, from the deformed object or its handle, Channels > Key Selected
  keys a picked deformer attribute, keyed attributes show their keyed colour, and Auto Key keys a keyed deformer
  attribute when it changes (#339).
- Graph Editor: a dragged tangent handle end stays under the mouse; before, it fell behind by up to a few pixels
  depending on the view's zoom, and weighted handles on curves with large values could move far off.
- Graph Editor > List > Bookmarks items show their tooltips again.
- A keyed constraint target weight now drives the constraint while you scrub, on objects and joints. S keys the
  weights shown under a constraint node opened in Channel Box INPUTS (pCube1W0 ...) along with the node's channels,
  on every selected node with that constraint; before, S keyed only Translate / Rotate / Scale / Visibility, so a
  typed weight stayed at its last value on every frame. With one target the weight works like Maya's: any weight
  above 0 (0.5, 1, 2 ...) keeps the object or joint fully on its target and 0 leaves it on its own channels, so a
  weight keyed from 0 to 1 jumps onto the target on the frame after the 0 key instead of blending; the Channel Box
  and the Attribute Editor still show the typed or keyed weight. The weight of a joint following one object or
  locator had no effect before, keyed or not; scenes saved with such a joint get the new rule when they open. A
  one-target weight keyed by an earlier version moves its keys to the new weight the next time you type or key it in
  the Channel Box (#329).
- Constraints with two or more targets: setting every weight to 0 puts the object or joint back at its rest
  position, like Maya (its own place, or where the constraint put it when it was made without Maintain Offset), also
  while scrubbing keyed weights; partly zero weights blend the others as before. A node constrained without Maintain
  Offset keeps that pose in its own channels (keyed or driven channels keep their curves), so turning the constraint
  off or deleting it leaves the node there (#329).
- Time Slider: it shows exactly the playback range, and the wheel and Ctrl+middle zoom no longer change it (the Range
  Slider sets what it shows). The Range Slider row fits the header, so no scrollbar appears between the Time Slider
  and the Range Slider; the playback fields always show the range that plays (typing another number turns the
  preview range on), and a one-frame range still draws two handles. A right-click on a display layer row itself opens
  the layer menu. Playblast closes its render window and brings the player to the front, and Save to File with a
  movie name names the movie in the result line (#319).
- S works with the mouse over the Channel Box too (right after typing a weight, say), and over the Attribute Editor,
  the Outliner and other panels, like Maya: it keys what S over the viewport keys, the selected channels
  and the open constraint weights included. Editors with an S of their own (Graph Editor, Dope Sheet, Node and UV
  editors) and typing in a field keep it (#329).
- Modify > Match Transformations with rig controls: the last picked node is the source and every node picked before
  it receives its transform, whether it is an object or a bone. A control (an IK hand, say) picked first and a
  locator picked last now puts the control on the locator; before, the whole rig object moved. Match Pivots takes
  a control picked last as its target point (#338).
- Mesh > Fill Hole closes every hole whose border edges are selected, whatever the number of edges around it (a
  cylinder rim too); with nothing selected it closes every hole of the mesh. Edit Mesh > Bridge with one closed loop
  of border edges selected fills it with a single face, like Maya; two loops bridge as before. The Shift+RMB menus,
  the shelf button and the Modeling Toolkit run the same commands (#337).
- Show Manipulator Tool (T) in object mode stays in object mode, like Maya: it shows the manipulator and In-View
  Editor of the selected object's newest input node (the last extrusion, bevel or Transform Component), or only the
  In-View Editor for a primitive's creation node (polyCube1: Width, Height, Depth, Subdivisions Width / Height /
  Depth), right of the object. An input node clicked open in Channel Box INPUTS is the one T shows. Dragging an
  In-View row or a manipulator handle there rebuilds the node in one undo step; Q / W / E / R hide it again (#327).

## [0.13.0] — 2026-11-07

### Added
- **Edit Mesh > Smart Bevel** (#303), Maya 2027's bevel, below Bevel in the Edit Mesh menu, in the Modeling Toolkit's
  Components and in the Shift+RMB edge / face menus, with an option window. Width is a length in scene units, not a
  fraction of the edges, and Limit Width keeps it below what the edges around the bevel allow, so a wide value on
  dense geometry does not collapse edges. Filter picks the selected edges (default), every hard edge of the mesh or
  every edge whose faces meet at the Filter Angle or more. Output: Set Border Edges to Hard, Smoothing Angle, Weld
  Opposing / All Arcs (merge the bevel's vertices within a tolerance). It is a polySmartBevel history node: Channel
  Box INPUTS rows (Width, Segments, Depth, Limit Width, Set Border Edges To Hard, Smoothing Angle), the In-View
  Editor and a manipulator arrow that drags the Width; T brings the manipulator back. Depth works like Bevel's
  (1 round, 0 flat, -1 concave). Cutback Relaxation and Remove Isolated Arcs are listed as not available.
- **Universal Manipulator on components** (#318): Ctrl+T in a mesh component mode (and Modify > Transformation
  Tools > Universal Manipulator) now opens the kit's box tool around the selected vertices, edges or faces instead
  of Blender's Transform tool. The corner boxes scale the selected components along one box axis with the
  opposite face staying (Ctrl: about the centre, Shift: evenly), the edge arrows rotate them (Rotate around
  Pivot = the selection's centre point, Center = the box centre), the centre handles move them, and a typed
  length scales them to that size. Local space uses the edited object's axes. Unselected vertices and the
  object itself stay as they are; one Ctrl+Z takes a drag back.
- **Modular editor windows** (#319): a Graph Editor, Dope Sheet or UV Editor pane has a Panels menu like the
  viewport's: Panel swaps the editor, Tear Off opens the editor as its own window and leaves a 3D View in the pane,
  Tear Off Copy opens a copy and keeps the pane. A floating editor window's handle docks it at the bottom, left,
  right or top of the main viewport with its settings; a window moved to another monitor keeps its place there.
- **Skeleton > HumanIK leads to Rigify** (#319): one submenu with Enable Rigify Add-on, Add Meta-Rig, Generate Rig,
  Rig Settings, Bone Rig Type and Rig Controls.
- **Connect Tool** (#322): Mesh Tools > Connect is an interactive tool like Maya's, with Slide / Segments / Pinch in
  the Tool Settings, a middle-mouse drag that re-does the last connection, a HUD line, and Maya's rules for a
  selection made before the tool (one edge connects its ring).
- **Edit Mesh > Transform** leaves an editable Transform Component node (#321). **Edit Mesh > Extrude** with faces
  and a curve selected extrudes along the curve and keeps the bottom of a lone face; on edges it keeps connected
  edges together and offsets border edges out of the face (#321).
- **Curves > Insert Knot** works on one selected curve point, keeps the curve's shape, warns without a point and
  leaves the curve as it is when a curve end is selected (#321).
- **UV Editor View > Grid** option box sets the UDIM tile grid; the **Light Linking** editors open on the light's
  Light and Shadow Linking panels (#321).
- **Mesh > Booleans keep construction history** like Maya, and Delete takes a Boolean result's hidden inputs with it,
  in the viewport and the Outliner (#324).
- **Panel toolbar camera list** (#325): the camera icon's right-click menu lists every camera in name order, then New
  Perspective, New Orthographic (Front / Side / Top) and Stereo Cameras. **Alt+LMB+MMB dollies** the view like Maya,
  in either button order (#325).
- **Constraint weights in the Channel Box** (#329): a constraint's target weight (pCube1W0) is a channel like Maya's:
  select it, Key Selected, Breakdown, Delete Selected and the keyed state, on objects and joints.
- **Joint Size in Metre Scenes** preference (default 10), so metre scenes don't draw thread-thin joints (#328).
- **Channel Box > Settings > Radius to Hierarchy** sends a typed Radius down the joint chain; B-Bone and Envelope
  display draw wire versions of Blender's bone shapes (#320).
- **Search and Replace Names**: Search For takes $ for a suffix and ^ for a prefix like Maya (#322). **Grow / Shrink
  Selection** on the < > key of non-US keyboards and in the UV Editor (#322).
- **Selection highlight in Rendered shading** (#330): the lead's green and the other selected objects' white wire draw
  in a lit view (EEVEE, Cycles) like Maya; the IPR picture stays clean.
- **T** shows the last extrude / bevel manipulator and In-View Editor, with no error in edit mode (#327).

### Fixed
- Channel Box: picking channels redraws only the editors that show them, so a click responds at once (#316).
- Outliner: h hides the picked rows and never shows objects hidden before (#322).
- Pose Mode: a box over rig controls picks every control in it, custom shapes included (#323).
- Edge bevels keep their new edges in centimetre scenes (#321).
- Bevel: strip edges whose faces meet at exactly the Smoothing angle are all soft, so a 3-segment bevel no longer
  shades one strip faceted next to a smooth one (#331).
- Marking menus: a radial submenu gives the menu it opened from back: drag back inside the ring through an empty
  sector of the submenu, or press Esc, and the parent menu is there again, in press and click mode (#332).
- Repeat Last: G after Ctrl+G groups again, like Maya; the README key table lists G / Shift+G (#333).
- Kit windows: the place file is written once a window stands still, never while it is dragged (#334).
- A joint Radius confirmed with Enter in the Channel Box redraws the joint at once (#320).
- Time Slider: a double-click highlights the whole visible range like Maya instead of running Blender's channel
  editability toggle, and the "Toggle Channel Editability" panel that toggle left over the Time Slider is closed
  (#335).
- h (Toggle Visibility) in a scene saved by an earlier version: an object hidden with h back then no longer comes
  back when h hides another object (#336).

### Changed
- Translation template: the new strings (Smart Bevel, Radius to Hierarchy, Connect Tool) are in the template and in
  the Japanese and Simplified Chinese tables.

### Known differences
- Smart Bevel is this kit's bevel geometry with Maya 2027's options: Cutback Relaxation and Remove Isolated Arcs are
  not available, and Depth follows Bevel's Depth (1 round, 0 flat, -1 concave).
- The Universal Manipulator on components goes beyond Maya, which shows no manipulator for a component selection.

## [0.12.0] — 2026-11-05

### Added
- **Camera Overscan** (#313): a camera's Attribute Editor > Display Options has Overscan, like Maya. A view that
  looks through the camera (Panels > Look Through Selected or the Panels camera list) fits the camera's frame to
  the view at Overscan 1 (a new camera's value), and 1.3 / 2 leave that much room around it. Changing the value
  updates the views that look through that camera; zooming such a view afterwards still works.
- **Graph Editor List > Bookmarks** works like Maya's (it was greyed). Bookmark Current Objects makes a bookmark set
  (Bookmark, Bookmark1, ...) of the objects the Graph Editor lists; Bookmark Selected Curves makes one that remembers
  the selected curves. Bookmark sets show in the Outliner like other sets: selecting one selects its objects, so the
  Graph Editor shows them. The List > Bookmarks menu also lists them: choosing one loads it into that Graph Editor
  (Auto Load turns off) with the bookmark's set row above its objects, a curve bookmark shows only its curves.
  Remove All Bookmarks deletes them.
- **Graph Editor Sculpting Tools** (Edit > Transformation Tools > Sculpting Tools): Grab, Smooth, Smear and Key
  Reducer brushes work like Maya's (they showed a notice). Drag over the curves: Grab moves the keys under the brush
  up or down with the drag, Smear drags keys along the stroke's path, Smooth pulls keys toward their neighbours, and
  Key Reducer deletes keys that lie on the line between their neighbours (a curve's first and last keys stay). The
  brush's pull fades out toward its edge; like Maya it spans the same frames across at any zoom (about 3 frames
  each side) and a set height on screen; B + drag sideways changes its size. Brushes change key
  values, not times; with keys selected only those change. Each stroke is one undo step; Esc or Q / W / E / R / T
  ends the tool.
- **Graph Editor Curves > Clamp Curves and Offset Curves** work like Maya's (they showed a notice). Clamp Curves sets
  the selected keys' values above a limit (default 0) to the limit, or with the option those below it; Offset
  Curves moves the selected keys one frame later by default, or by any number of frames, or so the first one lands
  on a given frame. With no key selected they act on every key of the shown curves. Like Maya's Time Range option
  (All / Playback / Custom) they can keep only those keys inside the Time Slider's playback range or between a Start
  and End time. Tangents keep their shape; the settings are in the option box (Adjust Last Operation).
- **Playback Looping Once and Oscillate** (Playback > Playback Looping, the Time Slider's right-click menu and the
  loop button at the right end of the Range Slider, which steps Continuous → Once → Oscillate): Once stops on the
  last frame of the playback range (the first frame when playing backward), and play pressed there starts again from
  the other end; Oscillate plays forward and backward between the ends. Continuous loops as before. The setting is
  saved with the scene.
- **Enable Stepped Preview** (Playback menu): every animation curve plays and scrubs as if its keys were stepped,
  like Maya: each channel shows the value of the key before the current frame. Only what you see changes: the keys,
  their interpolation and the Graph Editor curves stay as they are, and Auto Key doesn't key the stepped values.
  Animation layers and Trax clips step each layer's and clip's curves (and keyed layer weights) before blending
  them. Driver curves and NLA strips the kit did not make stay as they are; final renders (F12) show the curves'
  own values.
- **Move keys on a motion trail** (Visualize > Motion Trail Editor): in the Maya layout's views, left-drag a key
  marker of a motion trail to move that key, like Maya's editable trail. A click picks the key (and, like Maya,
  replaces the object selection); Shift toggles a key in the picked set, Ctrl removes it, Ctrl+Shift adds it, and
  all picked keys move together. With the Move tool, picked keys get a move manipulator with world X / Y / Z arrows,
  plane squares and a centre square: an arrow moves along that axis only, a square in that plane, the centre in the
  view plane, and a middle drag anywhere uses the last handle you dragged (drawn yellow). The object's location
  keys at that frame change so it passes through the new point (a parent's space is taken into account; a channel
  with a curve but no key at that frame gets one; a channel without an animation curve and a locked channel stay);
  the trail follows while you drag. Picked keys are drawn in the trail's Selected Key Color. Esc or right click puts
  a move back, one undo takes it back, and a click off the trail selects as before. An object's own gizmo, or a
  mesh's own surface in front of its key, wins over the key marker, like Maya. Works for object trails in Object
  Mode and bone trails (heads) in Pose Mode; objects moved by a constraint or driver and connected or constrained
  bones can't be moved this way.
- **Keys > Remove Key in the Graph Editor and Dope Sheet**: Unsnapped, Before Current Frame, After Current Frame,
  Outside Selected Range and Ripple Delete now work like Maya's (they were greyed). They act on the curves of the
  selected keys; the range is the selected keys' first to last time. Outside Selected Range adds a key at each end
  of the range where a curve has none, so the curve keeps its shape there; Ripple Delete removes the keys inside the
  range and moves the later keys back to close the gap. Unsnapped and Before / After Current Frame use the shown
  curves when no key is selected.
- **Graph Editor tangent handles like Maya** (#296): in Maya mode the Graph Editor draws a non-weighted tangent at
  a fixed length on screen along its direction, however steep it is and whatever the zoom, and a weighted tangent
  at its real end. Unselected tangents are grey, selected ones white. Click a handle end to select it (Shift
  toggles, Ctrl+Shift adds); drag it to turn a non-weighted tangent (its length in time stays a third of the way to
  the next key, so only the angle changes) or to move a weighted one (Lock Tangent Length keeps its length). A
  unified tangent turns both sides; an automatic one becomes unified. Middle-drag with the Move Keys tool moves the
  selected handles, a marquee picks handle ends, Esc or right click puts a drag back, and one undo takes it back.
  View > Tangents (Always / Never / On Active Keys) works as before. The add-on preference Fixed-length
  Tangents (also in Windows > Settings/Preferences > Preferences > Animation, on by default) turns it off; Maya mode
  off gives the Graph Editor its own handles back.
- **Universal Manipulator** (#318): Ctrl+T in Object Mode, or Modify > Transformation Tools > Universal
  Manipulator, puts a box around the selection, like Maya. Drag a corner box to scale along the box axis closest to
  the drag with the opposite face fixed (Ctrl: about the box centre; Shift: all axes, the opposite corner fixed),
  drag an arrow pair on an edge to rotate about that edge's direction, a centre arrow to move along that axis and
  the centre circle to move in the view plane. The box lengths are written beside three edges: click one, type a
  length and press Enter to scale that axis to exactly that size. Tool Settings has Transform space (World /
  Local), Rotate around (Pivot / Center) and Reset Tool. Each drag is one undo step. In component modes Ctrl+T
  stays Blender's Transform tool.
- **Tooltips follow the interface language** (#317): tooltips the kit builds when you hover a button (the panel
  toolbar, the Graph Editor icon row, the shelf, greyed menu items, editor notices) are translated, and they are in
  the translation template, so your own translation file can change them. A Maya submenu's tooltip is its name.
- **Range Slider fills the timeline header** (#319): the bar grows into the free room after the playback end fields,
  like Maya, and gives it back when the header gets narrower.

### Fixed
- **Kit-drawn panels ignored the Blender theme** (#312): the Graph Editor / Dope Sheet list, the Time Slider ruler
  and the Range Slider kept Maya's dark greys with a light theme. They now move with the theme's editor background
  and text colours; with Blender's default theme they look as before. Selection blue and axis colours stay.
- **Delete Keys / Cut Keys windows from the Graph Editor and Dope Sheet**: with several keys selected on one curve
  they could delete other keys than the selected ones. They now delete exactly the selected keys.
- **Camera and Aim shows its aim line in the Maya layout** (#299): the Maya layout's views draw a thin dark blue line
  from a Camera and Aim rig's camera to its aim node (and, for Camera, Aim and Up, to its up node), like Maya. It
  follows either end as it moves and turns green while the rig's group is selected. Turn it off per rig with the
  group's *Display Connector* in the Attribute Editor's Extra Attributes. Blender's relationship lines stay off in
  these views (Maya draws no line from a child to its parent); turning them on in a view shows Blender's lines
  there instead.
- **Joints drawn far too large in a scene shown in metres** (#311): a joint's Radius (and Display > Animation >
  Joint Size) is a plain number in centimetres, like Maya, so a Radius 1 joint is 1 cm across whatever the scene's
  length unit. In a metre scene the kit drew it 1 m across, so the joints of a human-sized skeleton (for example one
  imported from FBX) covered the whole character. Scenes shown in centimetres (the kit's default) are unchanged.
  Change the size with *Display > Animation > Joint Size* or a joint's *Radius* in the Channel Box.
- **Channel Box highlight** (#316): a clicked channel showed its highlight only after the mouse left the row. It
  now shows at once, with the mouse still on it.
- **Channel Box right-click menu** (#315): the Channels menu (and the Ctrl+right-click Edit menu) opens to the left
  of the Channel Box when there is room, so it no longer covers the channel names and values.
- **Your own translation file and text Blender translates itself** (#317): an entry such as Center Pivot in your
  file now shows in the kit's menus, marking menus, shelf and Channel Box even where Blender has its own
  translation (your file first, then the kit's table, then Blender's). The Channel Box's Translate / Rotate / Scale
  X Y Z names are translatable and have Japanese and Chinese text.
- **Graph Editor tangent buttons without the Maya icon row** (#319): the header buttons shown when Maya editor menus
  are off use the kit's tangent curve pictures instead of Blender icons that didn't match their names.
- **Joint Radius** (#320): a Radius typed in the Channel Box goes to every selected joint, like Maya, and the joints
  redraw at once (Display > Animation > Joint Size too). A skeleton set to Blender's Stick or Wire display draws one
  line per bone and no spheres.
- **Bevel (Fraction) at an acute or right corner of two bevelled edges**: the new corner no longer slides past the
  far end of either edge, so Fraction 1 there brings it to the edge's end.

### Changed
- **Bevel at a tip where two bevelled edges leave two or more other edges between them** (#213): for example two
  neighbouring edges at the tip of a pyramid. The faces on the far side now meet at one new vertex on the bisector
  of those faces laid flat around the tip, at the bevel width from both bevelled edges, on the surface like Maya (it
  used to sit inside the mesh, closer to the tip). Still different from Maya: Maya widens such a tip by an amount
  that changes with the order of the mesh's edges (a mirrored mesh can give a different width), so the kit keeps
  the plain bevel width there.
- **Bevel (Fraction) at a corner of three bevelled edges whose angles differ a lot** (#213): for example a box
  corner where one face is skewed. Each face's new corner and the bevel width now follow an approximation of Maya's
  corner, so the corner is closer to Maya's shape than before. This is an approximation and still differs from
  Maya. Corners whose angles are close (such as a plain box corner) are unchanged.

## [0.11.0] — 2026-11-04

### Added
- **RMB marking menu in Sculpt Mode** (#294): RMB over the mesh while sculpting opens the same marking menu as in
  Object Mode, like Maya. Object Mode, Vertex, Edge, Face, Multi and Select leave Sculpt Mode for that mode. A
  brush that maps its texture as a stencil keeps RMB for moving the stencil.
- **Drag a camera from the Outliner into a view** (#294): middle-drag a camera from the Outliner and drop it on
  a viewport; that viewport looks through the camera as its own camera, like a Maya panel. Other objects dropped
  on a viewport change nothing, and middle-drags inside the Outliner still parent.
- **Your own translations** (#293): *Preferences > Add-ons > Maya Workflow Kit > Translations* writes an English
  template of every kit text, grouped by menu, editor, marking menu, shelf and window. Copy it to
  `<language code>.json` (for example `de_DE.json`) in the translations folder and fill in what you like: empty
  values stay English, and a file for Japanese or Chinese corrects the built-in translation. Reload Translations
  reads the files again; the kit follows Blender's interface language.
- **Create > Cameras > Camera and Aim / Camera, Aim and Up** (#299): Create > Cameras opens its submenu. Camera and
  Aim puts `camera1` and `camera1_aim` in `camera1_group`, with the camera always looking at the aim; Camera, Aim and
  Up adds `camera1_up`, which rolls the camera. Each node moves and keys on its own, and moving the group moves the
  whole rig, like Maya.
- **UV Editor Shift+RMB marking menus like Maya's** (#298): Shift+RMB in the UV Editor opens the UV editing menu
  for the component: UVs / edges / vertices (Snap, Straighten, Optimize, Align, Rotate, Layout, Unfold, Normalize),
  UV shells or faces, with Cut / Sew / Merge, the shell arranging commands, Tools and Pinning in the list below.
- **Time for new scenes** (#308): File > New Scene, Ctrl+N and the Status Line's new button give the new scene the
  New Scene Time (default 24 fps), like Maya's New Scene Options. Set it in the New Scene option box, the kit's
  Preferences window (Settings > Working Units) or the add-on preferences; Blender's own File > New and startup
  file are not changed. "Do not reset working units" now keeps the open scene's units and frame rate.
- **Keyboard: Maya / Blender** (#309): a Keyboard choice in the add-on preferences and the Hotkey Editor. Blender
  uses your active Blender keymap alone while the Maya layout, menus and tools stay; Maya puts the kit's Maya keys
  back. Ctrl+Alt+Shift+M switches Maya mode with either choice.
- **Click a manipulator handle to make it the active handle** (#304): like Maya, a click on a Move or Scale handle
  or a Rotate ring makes it the active handle without moving anything, drawn yellow; a middle-mouse drag anywhere
  in the view then moves, rotates or scales along it. A click on the Move / Scale centre frees it, and a click on
  the Rotate view ring makes the view axis the active handle.
- **Trax Editor and animation clips** (#287): Windows > Animation Editors > Trax Editor opens Blender's NLA Editor
  with Maya's Trax menu bar. Create > Animation Clip (with its option window: name, leave keys in timeline, time
  range, include hierarchy / subcharacters) turns the keys of the current character set, or of the selected
  objects and the objects below them, into a clip: a source clip (`clip1Source`) and an instance (`clip1`) on
  its own track, with a character set for the clip's channels (`pCube1Ch`, `multiCh`). Several objects share one
  clip. Library > Insert Clip and the sidebar's Clip Library (rename, insert at the current time, delete) reuse a
  source clip as often as needed; Edit > Duplicate, Split, Trim Before / After, Modify > Enable/Disable,
  Activate/Deactivate Keys, Remove Empty Tracks and Create > Blend (over the part where two clips overlap) work on
  the selected clips; scale and cycle are the strip's own Scale and Repeat. Animation layers stay on top of the
  clips. Playback > Set Range to > Enabled Clips and Edit > Delete All by Type > Clips work too. A clip keeps its
  absolute values (Maya's Relative offset is not there), and two clips blend only where they overlap.

### Fixed
- **Faster local Bevel on large meshes**: a Bevel on a few edges of a big mesh no longer rebuilds the hard / soft
  edge state of the whole mesh; untouched edges keep their own hardness.
- **Alt+RMB dolly ignored Invert Zoom Direction** (#295): the kit's Alt+RMB drag zoom in the viewport and the UV /
  Image Editor now follows Blender's *Preferences > Input > Invert Zoom Direction*, like Blender's own drag zoom.
  The mouse wheel is Blender's zoom and keeps its own Invert Wheel Zoom Direction setting.
- **= / - didn't resize the Rotate manipulator** (#283): the keys (and numpad + / -) changed only the Move and
  Scale manipulators. The Rotate tool now has the kit's own manipulator too: X / Y / Z rings drawn and grabbed on
  their front half, a larger view ring and a grey trackball outline (drag inside it to rotate freely), in the
  same axis colours as Move / Scale, and it follows = / - like them. With Gimbal axes the rings follow the
  rotation channels.
- **Joints hidden again after switching workspaces** (#289): each workspace had its own viewport, so wireframe
  set in General was gone in Rigging and the mesh hid the joints inside it. Switching workspaces now keeps the
  main view's display mode (wireframe / shaded, X-Ray, X-Ray Joints, Wireframe on Shaded), like Maya's persp
  panel.
- **Outliner button opened a new window** (#290): in a layout without the Tool Box column (Blender's own
  layouts, Modeling - Expert) the Tool Box Outliner button hid the Outliner and the next click opened it in a new
  window. It now docks the Outliner back on the left of the main viewport.
- **Alt+LMB stopped tumbling after a ViewCube click** (#288): a ViewCube face turned the persp view into an
  orthographic side view, where the kit locks tumbling like Maya's top / front / side views, so the view stayed stuck.
  A perspective view now stays perspective, like Maya's persp camera.
- **Alt+LMB stopped tumbling after Alt was pressed again during a tumble** (#288): Blender's rotate snapped the view
  to the nearest side view when Alt was pressed mid-drag and turned the persp view orthographic, so it locked like
  a top / front / side view. Tumbling no longer snaps, like Maya.
- **Cut edges show as borders right away** (#298): after Cut UVs the cut edge is drawn as a thick texture border at
  once, also a single edge cut inside a UV shell that stays in one piece (UV Editor and the 3D Cut and Sew tool).
- **Blender's tabs come back cleanly after a new scene made in Maya mode** (#307): switching to Blender after
  File > New Scene in Maya mode no longer mixes Maya and Blender workspace tabs. A new scene that was never saved
  drops its Maya workspaces on the switch and gets your startup workspaces (else Blender's own), showing the
  workspace you had before Maya mode. A saved file keeps its Maya workspaces.
- **View > Select Camera works in scenes made in Blender mode** (#297): the first Select Camera in a perspective or
  top / front / side view gives the scene the persp / top / front / side cameras every Maya scene has (one undo
  step) and selects the view's camera; the panel toolbar's Select Camera button is no longer greyed there.
- **No empty strip between the Status Line and the Shelf** (#305): when the Blender window gets bigger than the
  Maya layout (for example when it is maximized), the Status Line row stays one row high and the Shelf keeps its
  height; the extra room goes to the viewport.
- **Space tap kept splitting the view on high-DPI screens** (#302): at a large UI scale the kit didn't find its own
  four view, so every Space tap split the panel under the mouse into four more. A Space tap now switches between one
  panel and the four view at any UI scale.
- **Hair hidden under a hidden parent** (#291): a parent hidden with Blender's own eye / H no longer hides its
  children in Maya mode, so hair curves parented to a hidden surface mesh or rig show up as they do in Blender.
  Maya's Hide (Visibility) and display layers still hide the whole hierarchy.
- **Tiny vertices on Vulkan and Metal**: edit-mode vertices, the hovered-vertex highlight, the mesh tools' hovered
  vertex and the UV shell preview's points were single pixels with the Vulkan / Metal backends and ignored the theme
  Vertex Size. They now keep their size on every backend.
- **Japanese Maya terms** (#286): 16 Japanese menu labels (Set Key, Render Sequence, Quad Draw, Target Weld, Center
  Pivot, Reverse Normals, Match Translation / Rotation / Scaling, Conform, Reduce, Retopologize, Triangulate,
  Quadrangulate and their tools) and the labels and tooltips that use them now read as in Japanese Maya.
- G keeps the last modeling command after display, selection and component-menu changes, and reaches Repeat
  ahead of other add-ons' viewport G menus. Recent Commands uses the same filter; cancelled menu commands stay cancelled.
- **Look Through keeps the scene camera** (#294): Panels > Look Through Selected and the Panels camera lists no
  longer make the camera the scene's render camera when the view had none of its own.

## [0.10.0] — 2026-11-02

### Added
- **Rename from the Channel Box** (#283): click the object's name at the top of the Channel Box, type a new
  name and press Enter, like Maya's name field. Spaces become "_", a name already in use gets the next free
  number, and the shape is renamed with it (box -> boxShape). In component mode the name is the shape's.
- **Numpad digits work like the top row** (#283): as on a Maya keyboard, numpad 1 / 2 / 3 set the smooth
  preview, numpad 4 / 5 / 6 / 7 the display mode and numpad 0 the rough display; in the UV Editor and Graph
  Editor the numpad digits do what the top-row digits do there.
- **Numpad + / - size the manipulator** (#283): in the 3D View the numpad + and - keys make the Move / Scale
  manipulator bigger and smaller like = and -, as on a Maya keyboard (Blender's numpad zoom is replaced;
  Shift+numpad + / - still dolly).
- **Auto Key on points** (#272): with Auto Key on, moving points in component mode keys the points that
  already have keys, on the axes that changed, like Maya. Points without keys stay unkeyed. The Channel Box CVs
  table shows keyed point values in the key colour, with the keyed / animated mark at the end of the row.
  Shift+W / E / R set no key on points (they have no Translate / Rotate / Scale), like Maya.
- **Time Slider ticks for keyed components** (#272): in component mode (mesh, curve, surface or lattice edit mode)
  the Time Slider shows the keys of the selected vertices, CVs or lattice points, so keys set with S on them are
  visible there.
- **blendShape weights in animation layers, character sets and Set Driven Key** (#271): weight channels picked
  in the Channel Box (INPUTS > blendShape) can go into the selected animation layers (Channels > Add to Selected
  Layers; keys on the weight then go onto the layer, the layer weight scales it and the Channel Box marks the weight
  as a layer member; Remove From Selected Layers and Delete Layer take it out again), into a character set (Create
  Character Set From Channel Box, Add to / Remove from Character Set; S on the current character keys them), and
  into Set Driven Key (Load Driver / Load Driven load the blendShape node with that weight).
- **Save your own workspaces** (#277): Windows > Workspaces > Save Current Workspace As... saves the current
  layout (areas, editors and their sizes) under a name. Your saved workspaces are listed after Maya's in
  Windows > Workspaces and the Status Line workspace menu, in every scene; choosing one brings that layout into
  the open scene without changing its contents. Reset Current Workspace returns it to its saved state and
  Delete Current Workspace removes it. Only the layout is saved, in the extension's user folder; new scenes
  still start in Maya Classic.
- **UV-only edge and face selection, double-click loops** (#264): the UV Toolkit has UV Edge and UV Face
  buttons next to UV and UV Shell: they pick UV edges / UV faces apart from the mesh (UV Sync Selection off), so a
  shell border picks one side only. In the UV Editor a double-click on a UV edge selects its UV edge loop,
  Ctrl+double-click its edge ring, and a double-click on a UV or a UV face its whole UV shell; Shift adds to the
  selection. Loops stop at UV seams. The Vertex / Edge / Face buttons still pick mesh components.
- **Maya-style UV manipulator** (#264): in the UV Editor the Move, Rotate and Scale tools (W / E / R) show
  Maya-style handles at the centre of the selected UVs' box: U and V arrows and a centre square for free moves, one
  ring that turns the UVs about that centre, U and V scale boxes and a centre box for uniform scaling. Dragging a
  handle acts along it; a drag off the handles still draws a marquee. Preferences > Maya Workflow Kit > UV
  Manipulator turns them off and gives back Blender's UV gizmos.
- **Checker density** (#264): in the UV Editor Ctrl+Up / Ctrl+Down make the checker map finer or coarser, one
  step at a time (never below 1); the density stays with the checker when you turn it off and on.
- **Fuller UV Toolkit** (#264): every UV Toolkit button now works. Select By Type has Back-Facing, Front-Facing,
  Overlapping, Non-Overlapping, Texture Borders and Unmapped; Create, Cut and Sew and Arrange and Layout list all
  of their UV Editor menu commands (Auto Seams, Split, Stitch Together, Merge, Gather Shells, Layout Along,
  Randomize, Stack Similar, Unitize ...), with the same option boxes as the menus. New: Align Min / Avg / Max U and
  V (with the UV Shell mask whole shells move), Unfold Along U / Unfold Along V (the other coordinate stays),
  and Straighten UVs with U / V buttons and an angle tolerance (30 degrees). Stack Similar lays shells of the same
  shape onto each other.
- **Lattice points in the Channel Box** (#274): with lattice points selected in lattice edit mode, the Channel Box
  shows the CVs line like for mesh vertices; click it for a table of the selected points (number, X, Y, Z in the
  lattice's own space) where you can type new values (`+=0.1` works).
- **Maya manipulator for curve and surface CVs** (#274): in curve and NURBS surface edit mode the Move and Scale
  tools show the same Maya-style manipulator as objects, mesh components and lattice points, placed at the
  selected CVs (Bezier points and handles count by their own selection), instead of Blender's transform gizmo.
- **Transform Constraint: Along Normals** (#262): the Move tool's Transform Constraint (Tool Settings and the
  tool option marking menus' Transform Constraints) has Along Normals: in mesh edit mode a manipulator or
  middle-mouse drag moves each selected component along its own normal.
- **Type Manipulator** (#258): Modify > Transformation Tools > Type Manipulator, or the Type Manipulator button in
  the type's Attribute Editor tab (Text section), lets you move, rotate and scale single characters of a type, like
  Maya. Click a character to pick it, then use the Move / Rotate / Scale tools or the Channel Box; each character
  turns and scales about its own middle. Editing the text, font, spacing, extrude or bevel afterwards keeps the
  character transforms. Reset Character / Reset All put characters back; clicking another object turns the
  manipulator off.

### Changed
- **IPR opens its own render window** (#277): Render > IPR Render Current Frame, Redo Previous IPR Render and the
  Status Line IPR button now open a separate window with a 3D View in Rendered shading, like Maya's IPR render
  window, instead of switching your viewport to Rendered. The window shows only the picture (no overlays or
  toolbars), looks where the main view looks and follows it while you tumble, and the IPR button looks pressed
  while it is open. IPR again, or closing the window, stops it; your viewport keeps its own shading throughout.
- **Shift+drag names what it does** (#277): while you Shift+drag the Move / Rotate / Scale manipulator, an in-view
  message says "Shift Duplicate" (objects are copied) or "Shift Extrude" (components are extruded). A Shift+click
  shows nothing; the add-on preference In-View Messages turns it off.
- **Other add-ons stay in reach in Maya mode** (#221): menus other add-ons add to Blender's top bar now follow
  the Maya menus in the menu bar (or sit at the end of the » menu when the bar is full), and tools other add-ons
  add to the 3D View toolbar stay there after the Maya tools.
- **Bigger keys in the Graph Editor** (#277): keys are drawn as 11 px dots (Blender's theme draws 6 px) in their
  own colour, so they are easier to see and to grab; a selected key keeps Blender's active-key dot in the middle.
  The add-on preference Key Size (also in Windows > Settings/Preferences > Preferences > Animation) sets the size;
  0 shows Blender's own keys. Toolbar buttons that do different things no longer share an icon (Center current
  time, Auto load, Unconstrained drag, Re-normalize curves).
- **Bigger tangent handles in the Graph Editor** (#277): tangent handle points are drawn as bold rings that
  grow with the Key Size preference, black when unselected and in the selected colour when selected, so
  they are easier to see and to grab and never look like keys. Key Size 0 shows Blender's own handles.
- **Graph Editor / Dope Sheet toolbar fits narrow editors** (#277): when the editor is too narrow for every
  toolbar button, the button groups that fit stay in Maya's order and the rest move into a » menu at the
  right end of the row (with their Maya names), instead of being cut off.
- **Graph Editor / Dope Sheet toolbar pictures** (#277): every toolbar button now has its own picture that
  shows what it does: tangent buttons draw the curve shape they give around a key (Auto, Spline, Clamped,
  Linear, Flat, Stepped, Plateau ...), key tools draw keys with the tool's motion, the view buttons show how
  curves are laid out and the infinity buttons show the repeated curve. Hover a button for its Maya name.
- **Scale Keys box: Shift and moving keys** (#270): in the Graph Editor with the Scale Keys tool (r), Shift+drag on
  a corner of the box scales the keys in time or in value only, whichever way the drag starts; a drag inside the
  box moves the selected keys. A click inside the box without dragging, a press on a key that isn't selected and
  Shift+click still select keys as before.
- **Channel Box middle-drag follows the axis** (#273): with Translate X / Y / Z selected in the Channel Box, a
  middle-mouse drag in the viewport moves the object (or joint) along that axis as it is drawn on screen, like
  dragging that arrow of the Move manipulator, so up / down drags count too. Selected Rotate channels turn
  0.36 degrees per pixel (right or down turns up). Other channels stay a sideways slider.
- **Custom attributes drag faster in the Channel Box**: a middle-mouse drag on a selected custom attribute (an
  attribute added with Add Attribute) changes it by 0.1 per pixel at Medium speed, like Maya (it was 0.01). Ctrl /
  Shift and the Slow / Fast speeds scale it as before.
- **Transform Constraint from the Move handles** (#280): with Surface set, dragging an arrow or plane handle of
  the Move manipulator keeps the move to that axis or plane while each point stays on the mesh surface (before,
  any handle moved freely). The setting in the Move Tool Settings can be picked in Object Mode too (it was greyed
  there and looked unavailable); it acts on components in mesh edit mode. Edge slides along edges from any handle
  or a middle-mouse drag, like before.
- **The 3D View shows the UV selection in UV mode** (#264): after F12 (UV), the vertices of the UVs you pick in
  the UV Editor are drawn as selected in the 3D View and every other vertex as unselected, like Maya, instead of
  the whole mesh looking selected. Mesh component colours now also follow selection changes after you open or
  start a scene.
- **Pre-selection for single UVs, edges and faces** (#264): in the UV Editor the UV, UV edge or UV face a click
  would pick is drawn in the pre-selection red under the mouse, like Maya, not only whole UV shells. The add-on
  preference UV Pre-selection (formerly UV Shell Pre-selection) turns it off.
- **Straighten UVs and Randomize Shells work like Maya** (#264): UV Editor > Modify > Straighten UVs lines up the
  selected UV edges that run within 30 degrees of U or V (each connected run on its own line) instead of putting
  every selected UV on one line, and Randomize Shells moves, turns and scales each shell within the ranges of its
  option window (by default it moves shells up to 0.1 along U and V). Both have their option windows.
- **Bevel at box corners with tilted faces** (#213): Edit Mesh > Bevel on two edges that meet at a corner with one
  more edge now places the new corner, the new vertex on the third edge and both far ends like Maya when the side
  faces lean in or out, as long as the two edges' face angles differ by up to about 10.9 degrees (the same
  point where Maya changes how it builds the corner). Steeper differences keep the previous result for now.
  With Offset As Fraction off (an absolute Offset) such corners follow Maya at any face angle when the faces are
  flat. A side face that is not flat (the third edge leaning along a bevelled edge) now gives Maya's result too,
  in both modes: with Offset As Fraction on, the new vertex on the third edge goes at most one bevel width below
  the top face; with an absolute Offset, the width along each edge follows the bent face's average slope.
  A corner where three bevelled edges meet (all three edges of a box corner) now gets Maya's width and puts
  each face's new corner where Maya does when the corner's face angles stay close (their half-angle sines
  within 10% of each other), whatever the mesh's vertex numbering, also next to a bent side face.
  When the third edge leans far over, the width now grows until a far-end vertex reaches the limit of the edge it
  slides along, like Maya (it used to stop early, leaving the whole bevel narrower).
  Still different from Maya: corners where the faces' angles differ strongly (the new corner can sit up to a few
  percent of the bevel width away), corners whose third edge leans far over (Maya can switch to its other corner
  shape there even when the face angles differ less, and the new corner can sit about 1% of the width away) and
  three-edge corners whose face angles differ by more than about 10%.
- **Bevel with Segments 2 or more** (#213): every profile is now a circle that touches both faces, cut in equal
  angle steps, like Maya. The same holds where the faces are not at a right angle (a triangle prism's side
  edge) and on inner (concave) edges, where the circle becomes a fillet. Depth moves each point straight toward
  the line between the profile's ends (0 = on that line, -1 = mirrored), as in Maya, with any number of
  segments. A corner where three or more bevelled edges meet (all edges of a box) is closed with one polygon
  through the profiles' ends (a hexagon with 2 segments) instead of a rounded patch. Where two bevelled edges
  meet, their profiles join in the plane between them with any Depth. Where three or more meet at other angles
  (a pyramid tip, a prism's corner), each profile now stands in Maya's plane through its ends and bends toward
  the corner along the faces' other edges, like Maya. Still different from Maya: such a corner where a face
  holds an unbevelled edge at a sharp tip.
- **Bevel hard edges, UVs and fan corners** (#213): the new edges of a bevel are hard or soft like Maya: an edge
  is hard when its two faces meet at more than the Smoothing angle (default 30 degrees, a new field of the Bevel
  option window), and the edges the bevel only shortens keep their hardness. With Segments 2 or more the end of
  a bevelled cap rim edge is closed with one polygon through the profile and the fan's spoke point, like Maya
  (it was split into triangles). The points the bevel makes in the old faces get each face's own UVs at their
  place, and the bevel's strip shares the UVs of the two faces next to the edge, so Segments 1 bevels keep
  Maya's UVs. A bevel that leaves soft edges gives the object Maya's smooth normals (each face weighted by its
  area and its corner angle; Blender weights by the corner angle only): a "Maya Normals" Weighted Normal
  modifier that is display only like Smooth Mesh Preview (Delete History keeps it, the Channel Box INPUTS don't
  list it). Still different from Maya: the UVs of the profile points inside a rounded bevel (Segments 2 or
  more) and of the polygon closing a corner, corners where two
  bevelled edges meet beside two or more unbevelled ones (Maya merges those into one vertex), Offset As
  Fraction where three bevelled edges meet at other angles than 90 degrees (Maya's widths differ per edge
  there), and edges whose faces meet at exactly the Smoothing angle.
- **Bevel Chamfer and Offset space** (#213): the Bevel option window has Maya's Offset space (World, ignoring
  the object's scale, on by default) and Chamfer settings, and Chamfer is a row of the polyBevel node in the
  Channel Box and the In-View Editor. With Chamfer off the old corner stays: the new points run from one face
  over the corner to the other in equal steps. With an absolute Offset longer than an edge the bevel slides
  along, the new vertex goes on past that edge's end like Maya (it used to stop there and merge), and on the
  edges of a cap's centre fan it always sits one width from the corner.
  Merge Vertices joins every group of new vertices that lie within 0.0001 of each other, also through each
  other, like Maya (Fraction 1 on a zero-length extrusion's cap now meets in one vertex in the middle).

### Fixed
- **Booleans with three or more objects** (#284): Mesh > Booleans > Union, Difference and Intersection now
  work with more than two meshes selected, like Maya: the first selected object meets all the others together.
  Union joins them all into one mesh, Difference (A - B) cuts every other object out of the first, Difference
  (B - A) cuts the first out of the others, and Intersection keeps the part of the first inside any of the
  others. Before, three or more objects only printed "select what it works on first".
- **Assign Existing Material lists the materials in the marking menu** (#283): in the right-click marking
  menu, moving onto Assign Existing Material now opens a submenu with the scene's materials, like Maya;
  pick one to assign it. Before, the list only came up as a separate popup after a click.
- **Blender's Sculpting tab after Maya mode** (#282): in a Maya Workflow Kit scene, switching to Blender left
  Maya's Sculpting, UV Editing and Animation workspaces under Blender's names, so the Sculpting tab opened a
  mix of Maya panels and Blender's sculpt tools. Those Maya workspaces are now called "Sculpting (Maya)" and
  so on, and the scene gets Blender's own Sculpting, UV Editing and Animation workspaces (from your startup
  file if it has them). A Maya workspace picked from Windows > Workspaces is no longer left behind when you
  switch back to Blender either.
- **No TypeError with Preferences open** (#281): opening Preferences or another window with a temporary screen
  no longer prints a TypeError from the joint overlay and switch timers.
- **Box and Lasso select pick joints with nothing selected** (#276): in the Maya layout a box or lasso drawn over
  joints in Object Mode now selects them even when nothing was selected before, like Maya; one Ctrl+Z undoes the
  selection.
- **Auto Key keys only values that change** (#276): a channel changed while Auto Key was off is no longer keyed
  later when you turn Auto Key on and only change the selection; like Maya, Auto Key keys a channel when its value
  changes while it is on.
- **Lattice points on a bent lattice are picked where you see them** (#274): when a Bend or another deformer
  bends a lattice, a click or a marquee in lattice edit mode now picks the points where they are drawn, not where
  they were before the deformer (Shift toggles, Ctrl removes, Ctrl+Shift adds; one Ctrl+Z undoes a marquee).
- **UV commands keep to the picked mesh** (#264): with several meshes in edit mode, Unfold, Layout, Texel
  Density Get / Set, Stack, Orient, Distribute, Unstack, Layout Along and Stack Similar work only on the shells you
  picked; the other meshes' UVs are left alone (all shells are used only when nothing is picked).
- **No face centre dots in UV mode** (#264): switching from face mode to UV mode (F12) no longer leaves Blender's
  face centre dots in the 3D View in wireframe or X-ray; the view shows only the UVs as points. F11 goes back to
  face mode.
- **w / e / r anywhere in the Graph Editor** (#270): the keys now pick the Move / Rotate / Scale key tool with the
  mouse over the Graph Editor's outliner, menu bar, toolbar row or sidebar too, not only over the curves.
- **One undo for a snapped key move** (#270): with time snap on, moving a key that sat between two frames in the
  Graph Editor puts it on a whole frame as part of the move, so one Ctrl+Z undoes it (it took two before).
- **Default In / Out Tangent on Blender's own keys** (#267): keys made with Blender's Insert Keyframe (the I key,
  the Insert Keyframe menu and button, the Graph Editor / Dope Sheet insert) now get the Default In / Out Tangent
  too, like the kit's keys. A key set again on a frame that already had one keeps its tangents.
- **Time Slider ticks for blendShape keys** (#271): keys on a mesh's blendShape target weights now show as ticks
  in the Time Slider when the mesh is selected, with the rest of its keys.
- **Hotkeys imported with Maya mode off wait for it** (#275): Import Settings with Maya mode off now keeps the
  file's kit hotkeys and gives them the next time Maya mode starts, instead of leaving them out.
- **Room for other add-ons' top-bar menus** (#221): the Maya menu bar now keeps as much room for other add-ons'
  menus as their names take, instead of a fixed width each, so short ones stay in the bar and long ones no longer
  run past its end.
- **Help opens the Blender 5.2 manual**: the main Help menu, the Layer Editor and Outliner help, and the Help menus
  of the UV Editor, UV Toolkit, Graph Editor, Dope Sheet and the other Maya editor windows pointed at the Blender 4.5
  manual, API and release notes; the Component Editor's help page link is fixed.

## [0.9.0] — 2026-11-01

FX, rendering and lighting run Blender's own features from the Maya menus, S keys components, blend shape weights
are channels, settings can be exported and imported, and the fixes from your reports. Supported: Blender 5.2 LTS.
Other versions are not tested (the extension still installs on 5.0 and 5.1). Files saved with older versions are tidied once when they are
opened (see Changed).

### Added
- **Export / Import Settings** (#275): save the kit's settings to one JSON file and load them again after a
  reinstall, in a new Blender or on another computer — the kit preferences (option window values included), the
  hotkeys you changed in the Hotkey Editor, your shelves and your marking menus. The buttons are in Preferences >
  Add-ons > Maya Workflow Kit and in the Preferences window's Edit menu (Windows > Settings/Preferences >
  Preferences); the import dialog lets you pick which parts to load. The Hotkey Editor has an Export button for the
  hotkeys alone, and its Import also reads such a file. Updating the kit already keeps these settings; the file is
  for when the kit is removed and installed again or Blender starts without its previous settings.
- **Scale Keys manipulator in the Graph Editor** (#270): with the Scale Keys tool (r) a box with handles is drawn
  around the selected keys. Drag a left / right side to scale the keys in time (speed up or slow down an animation),
  the bottom / top side to scale their values, or a corner for both; the opposite side stays where it is, time snap
  lands the keys on whole frames, and one undo takes the drag back. Turn it off in the preferences (Graph Editor >
  Scale Keys Manipulator).
- **Edge / Surface slide with the Move tool** (#262): Ctrl+Shift+middle-drag slides the selected vertices along
  their edges (edges and faces with Edge Slide). The Move tool's **Transform Constraint** (Tool Settings, Modeling
  Toolkit, and the W + left-click menu > Transform Constraints) turns every Move handle and the plain middle-drag
  into Edge Slide or Surface Slide until you set it back to Off.

- **UV shell pre-selection** (#264): in the UV Editor the shell under the mouse is highlighted while clicks pick
  whole shells, so you see what a click will select.
- **Type in the Attribute Editor** (#258): the type tab has Maya's Text section (the text itself, font, size,
  alignment, tracking, leading, word spacing, slant) and Geometry (extrude distance and offset, bevel distance and
  divisions, curve resolution); Generator, Texturing and Animation say what to use in Blender instead.
- **polyCylinder attributes** (#259): Height Baseline (−1 puts the bottom on the origin, 1 the top), Create UVs
  (None turns the UVs off) and Round Cap Height Compensation (round caps stay inside the height) in the Channel Box
  INPUTS and the Attribute Editor, in Maya's order, next to Subdivisions Caps and Round Cap.
- **More Fields/Solvers items** (#123): Set Rigid Body Interpenetration (Blender's Generic rigid body constraint with
  Disable Collisions between the selected bodies and the active one) and Use Selected as Source (Blender's force
  field on the selected object).
- **Set Key on components** (#272): S in component mode keys the selected points' X / Y / Z at the current time,
  like Maya — mesh vertices (selected edges and faces key their vertices), NURBS curve and surface CVs, Bezier
  points with their handles, and lattice points. Keyed vertices follow the time in edit mode too, and one undo
  removes the keys. In object mode S keys the object's channels as before.

### Changed
- **FX, Rendering and lighting run Blender's own features**: the Maya FX and Rendering menus stay where a Maya user
  looks for them, and each item now calls Blender's own simulation, light or render operator or opens the Blender
  editor for it; items Blender has nothing for are greyed with a note. Modeling, animation, rigging, UV, texturing,
  the Hypershade, lambert1 and the Channel Box Intensity / Decay rows of lights are unchanged. See
  [Maya FX and Rendering in Blender](docs/fx_render_concepts.md) for every item.
- **Render items call Blender's render**: Render > Render Current Frame / Redo Previous Render / Render Sequence,
  the Status Line Render button and the Render View's Render button run Blender's Render Image / Render Animation
  through the scene camera at the Output properties size. A scene without a camera still renders through persp,
  placed where the view looks from, like Maya (#277).
  Render > Batch Render renders the frame range in this session, Show Batch Render opens Blender's Render window and
  Test Resolution sets Blender's Resolution % (the size of every render). F12 / Ctrl+F12 and Ctrl+Alt+Enter are Blender's own
  render keys again (F12 over the 3D View and the UV Editor stays Maya's UV selection mask).
- **Light linking uses Blender's light linking**: Lighting/Shading > Make / Break Light Links and Make / Break Shadow
  Links link the selected objects to the **active** light (Make = Include, Break = Exclude; once one object is
  included, the light reaches only the included objects), Select Objects Illuminated / Shadowed by Light select the
  active light's linked objects. The Light Linking Editor (Lighting/Shading and Windows > Relationship Editors >
  Light Linking) opens Blender's Light Linking panel (Object Properties > Shading).
- **Light Editor** (Windows > Rendering Editors and the Status Line) opens an Outliner window that lists only the
  scene's lights; **Render Settings** opens Blender's Properties > Render in a window of its own.
- **FX menus call Blender's simulations at real size**: nCloth > Create nCloth / Create Passive Collider and
  nParticles > Emit from Object / Make Collide add Blender's Cloth / Collision modifier or particle system to every
  selected mesh, Create Active / Passive Rigid Body are Blender's rigid bodies, the Fields/Solvers fields are
  Blender's force fields (Gravity and Uniform = a Wind field turned down / along X), Fluids > 3D Container and
  Effects > Fire / Smoke are Blender's Quick Smoke (meshes that already are fluids are left out; when every selected
  mesh is one, a warning says so instead of a Python error), nConstraint > Transform Constraint is Blender's Hook to New
  Object, Fluids > Add/Edit Contents > Emitter makes the selected meshes smoke flows and Effects > Flow > Create
  Curve Flow a Curve Guide field. Nothing is rescaled: Blender simulates one unit as one metre, so FX works in metre
  scenes (the creating items say so in their tooltip).
- **Files saved with older versions** are tidied once when they are opened: a leftover `defaultLight` goes, the
  World's "Maya Ambient" nodes are taken out, old Ambient / Volume Lights become point lights with the same intensity and a Light Editor
  Isolate left on is undone. FX goes back to real size: a scene gravity the kit had scaled to the centimetre layout
  (0.098) goes back to Blender's 9.81 unless it was changed by hand, and kit nCloth stiffness and damping lose their
  rescale.
- **Prevent Negative Scale on every Scale handle** (#261): in component mode the centre handle and the plane
  handles stop at zero too, so a selection scales onto its pivot (ready to merge) or onto a line through it
  without flipping. Object Mode still scales past zero.

### Removed
- **Default light for renders**: a scene without lights no longer gets a light from the camera while it renders
  (Render Settings > Render Options > Enable Default Light and the Preferences row are gone); add a light to the
  scene instead.
- **Batch Render in a background Blender**, Cancel Batch Render (greyed: Esc stops a running render) and the Render
  Sequence / Batch Render option windows (camera choice, All Render-Enabled Cameras, alternate output folder,
  processors); the camera **Renderable** check went with them. Render Options > Skip existing frames is now Blender's
  own Overwrite / Placeholders.
- **Test Resolution** preference (a separate size for kit renders): Blender's Resolution % sets the size of every
  render.
- **Ambient Light and Volume Light** (Create > Lights, the Hypershade's Create > Lights, the Rendering shelf): greyed
  with a note, Blender has neither (raise the World colour, or use a Point Light).
- **Kit light linking rules**: making links for several lights at once, Illuminates by Default and Select Lights
  Illuminating / Shadowing Object (greyed: each light's Light Linking panel lists its objects).
- **Kit Light Editor and Render Settings windows**: the Light Editor's list with Isolate, and the Render Settings
  window's Common tab, image size presets and its Edit / Presets / Help menus.
- **FX unit scaling and the nucleus**: the kit no longer scales gravity, cloth stiffness and damping, collision
  distances, particle sizes, field strengths or fluid containers to the Maya unit, and the Attribute Editor's
  nucleus1 tab (Gravity, Space Scale, Substeps) is gone; Blender's Scene > Gravity and each object's Physics
  settings are the controls.
- **Kit-only FX items** (greyed with a note on what to use in Blender): nParticles > Create Emitter (the one-point
  emitter; use Emit from Object on a mesh) and Create Options, Initial State (Set for Selected / All Dynamic, Clear
  Initial State, Set From Mesh) and nCache > Transfer Cache To Input Mesh (apply the Cloth modifier instead), the
  other nConstraint items, Set Rigid Body Collision, Assign to Selected and Effects > Flow > Delete Selected Flow;
  the FX shelf's Emitter follows Create Emitter and 3D Fluid Container with Emitter runs Fluids > 3D Container.

### Fixed
- **One undo per move with Auto Key on** (#276): moving or rotating a keyed control with the Time Slider's Auto Key
  on made two undo steps (the move, then its key), so the first Ctrl+Z only took the key away and the pose seemed not
  to change. Now, like Maya, one Ctrl+Z takes back the move together with its key and one Shift+Z brings both back —
  for manipulator drags, rotations, Blender's own transforms and Rigify controls alike.
- **Time Slider keys follow the selection** (#277): after deselecting everything the Time Slider no longer shows
  the keys of the last selected object; like Maya it shows the keys of the selected objects only.
- **Smaller current-frame key mark** (#277): a key at the current frame is marked one frame wide (red above and
  below the current-frame box) instead of a red frame around the whole box, so the keys of nearby frames stay
  visible.
- **Tool Box Outliner button** (#277): the button shows and hides the Outliner like Maya's: in the Maya layout it
  hides the docked Outliner and the next click docks it back beside the Tool Box, instead of opening a second
  Outliner in a new window. It looks pressed while an Outliner is shown.
- **Lattice points get the Maya manipulator** (#274): in lattice edit mode the Move (w) and Scale (r) tools show
  the same Maya-style manipulator as objects and mesh components, at the selected points, instead of Blender's
  transform gizmo.
- **Channel Box middle-drag after a tool change** (#273): channels picked in the Channel Box change with a
  middle-drag in a view only until you pick another tool (Q / W / E / R or the toolbar), like Maya. The channels stay
  highlighted, but the middle-drag is the tool's own again (W moves, E rotates); click a channel to drive it again.
  To deselect channels, Ctrl+click a selected one, click the empty space under the channels, or deselect everything.
- **Graph Editor key drags with Auto Key on** (#270): dragging keys in the Graph Editor no longer sometimes adds a
  key at the current time (with the value the curve had before the drag), and one undo takes the whole drag back.
  Editing the curves themselves is not a channel change, like Maya; changing a keyed channel still sets its key.
- **Keying blend shape weights** (#271): the target weights of a blendShape node in the Channel Box INPUTS are
  channels now, like Maya: click to select them, Channels > Key Selected / Breakdown / Mute / Delete and Cut / Copy /
  Paste act on them, typed values and the middle-drag slider change every selected mesh with that target, and the
  row shows its keyed / animated state. The keys go on the mesh's shape keys, so the Graph Editor shows the curve.
- **Project autosave in the Maya layout** (#254): the autosave copy is written in the Maya layout too; before,
  the Channel Box's own scroll handling counted as a running tool and the copy never got written there. Auto,
  Clamped and Plateau tangents also keep Maya's shape again after an edit in the Maya layout.
- **Non-weighted tangents in the Graph Editor** (#267): dragging a tangent handle of a non-weighted curve only turns
  it, like Maya: the tangent stays a third of the way to the next key while you drag (it used to follow the mouse in
  length), and the rule also holds after every other edit. Curves made with Blender's own keying (the I key, Insert
  Keyframe, Blender's auto keying) get Curves > Default Tangent Weight too (non-weighted unless set to Weighted);
  animation loaded from a file, imported or appended keeps its tangents.
- **Joints inside a mesh in wireframe** (#266): a wireframe view (4) shows every joint and bone again, also the ones
  inside a mesh, like Maya; X-Ray shading draws them through the surfaces too. In a shaded view a mesh hides the
  joints inside it, as in Maya — Shading > X-Ray Joints shows them.
- **Smart Extrude / Smart Duplicate on Linux and macOS** (#265): a Shift+drag on a manipulator handle extrudes (or
  duplicates) every time, also when the mouse stays still for a moment before the drag; before, the extrusion was
  often taken back as if it had been a Shift+click and the drag only moved the faces.
- **Translated tooltips** (thanks to @RIPTIDE-z for spotting it in #260): the tooltips of the kit's own buttons and
  menu items now follow the interface language too (Japanese, Simplified Chinese).
- **Vertex size** (#263): edit-mode vertices follow Blender's theme Vertex Size (selected ones one pixel larger)
  instead of a fixed 3 px.
- **Pivot after component mode** (#263): a pivot moved or turned with D / Insert in Edit Mode no longer stays on
  the object in Object Mode — Center Pivot and the Move manipulator work on the object pivot again.
- **F12 UV mode when the UV Editor window reopens at its last place**: F12 in component mode now always ends in
  Maya's UV mode (UV Sync Selection off), and F9 / F10 / F11 afterwards bring back the vertices / edges / faces
  selected before. Before, once a UV Editor window had been closed somewhere else, the next F12 opened it there with
  UV Sync Selection still on and the earlier mesh selection was lost.

## [0.8.0] — 2026-10-31

Maya 2026 marking menus, Hypershade and shelves, the Marking Menu Editor from @TMouraille, Quad Draw from
@youngmin2k, Channel Box value dragging from Tom Pilott, and the fixes from your reports. Supported on Blender 5.2
LTS; 5.0 and 5.1 install but are not tested.

### Added
- **Marking Menu Editor** from @TMouraille (#239) — thank you! (Windows > Settings/Preferences > Marking Menu
  Editor): edit the kit's marking menus in Maya's 3×3 grid plus the list under it — label, command (Blender operator,
  Maya menu item, Python like a shelf button, submenu, or the kit's own item), option box, move, add or remove items,
  open submenus in place; Restore Default puts a kit menu back. **Your own marking menus** (New / Duplicate) open
  with a hotkey the Maya way: hold the key and press LMB, drag and release. Saved at once in the extension's user
  folder, so they survive kit updates; untouched items of an edited kit menu keep following the kit. Both styles
  (Maya Engine / Blender Pies).
- **Render Sequence with All Render-Enabled Cameras** (#252): every camera has a Renderable check (Attribute Editor
  camera tab > Output Settings, and Render Settings > Common > Renderable Cameras), on for new cameras and for
  persp, off for top / front / side, like Maya. Render > Render Sequence ❒ > All Render-Enabled Cameras renders the
  animation once per renderable camera; with more than one camera each camera's frames go into a folder named after
  the camera inside the output folder (for example `images/camFront/shot_0001.png`). The output path, render camera
  and render size come back afterwards.
- **Skip existing frames** (#252) in Render Settings > Common > Render Options: animation renders leave frames that
  already exist and mark the frame in progress with an empty file (Blender's Overwrite off, Placeholders on), so a
  stopped render picks up where it stopped and several computers can render the same frame range into one folder.
- **Project autosave** (#254): Windows > Settings/Preferences > Preferences > Files/Projects > AutoSave (also in the
  add-on preferences) saves a copy of the scene every few minutes into the current project's `autosave` folder,
  like Maya, instead of only Blender's recovery file in the system temp folder. Copies are named
  `<scene>.0001.blend`, `<scene>.0002.blend` ... (`untitled` for a scene never saved) and follow the project when
  you set another one; a Named Folder can be chosen instead. Limit Autosaves keeps only the newest copies of each
  scene. The scene's own file and its unsaved state are left alone, and nothing is written while the scene is
  unchanged or a tool drag / render is running. Blender still writes its own `.blend1` backups next to the file.
- **Sweep Mesh stays editable** (#238): Create > Sweep Mesh now keeps a live sweepMeshCreator1 node, like Maya.
  Its tab in the Attribute Editor sets the profile (Poly circle or star with sides and inner radius, Rectangle with
  corner radius and segments, Line, Arc, Wave), Scale Profile (also X / Y), Rotate / Translate Profile, Twist,
  Taper, Caps, Reverse Normals and the interpolation along the curve (Start to End, EP to EP, Distance, Precision);
  the Channel Box INPUTS show Profile Poly Sides, Scale / Rotate Profile, Twist, Taper, the interpolation values and
  Caps. Editing or moving the curve updates the mesh. Delete History (or Construction History off) makes it a plain
  mesh, and deleting the curve keeps the mesh.
- **Graph Editor key tools and value lines** (#211): w / e / r over the Graph Editor pick what a middle-mouse drag
  does to the selected keys — move them, turn their tangents, or scale them around the point where you pressed —
  instead of starting a move / rotate / scale at once; the toolbar shows the current one, and Edit >
  Transformation Tools > Move Keys Tool / Scale Keys Tool pick it too. l shows the value lines: the zero line and
  the lowest / highest value of the selected curves (also in Blender's View menu). The toolbar's new Unconstrained
  drag button (on by default) lets middle drags move keys in time and value; off, the first move picks one of them.
- **Japanese and Simplified Chinese** (#197): the kit's own labels and tooltips follow Blender's Preferences >
  Interface > Language. With Japanese (ja_JP) or Simplified Chinese (zh_HANS) chosen, the Maya menu bar and every
  Maya menu, the Graph Editor / Dope Sheet / UV Editor / Hypershade menu bars, the viewport panel menus, marking
  menus and the hotbox, the shelf tabs, the dock tabs, the "not in Blender" notes and many window and preference
  labels are shown in that language. Blender's Translate switches decide: Interface for labels, Tooltips for
  tooltips. Menu hotkeys and option boxes stay lined up with the translated labels. `tools/i18n_strings.py` lists
  every translatable string and the coverage of each language; corrections from native speakers are welcome.
- **Hypergraph: Hierarchy** (#232): Windows > General Editors > Hypergraph: Hierarchy (and the viewport's
  Panels > Hypergraph Panel, the hotbox's Hypergraph) opens a window with the scene hierarchy as a graph of nodes,
  like Maya: children in the row below their parent, lines from parent to child, an icon for groups, meshes,
  joints, cameras, lights, curves and locators, and each node filled with its display layer's colour. Click a node
  to select it (Shift toggles, Ctrl removes, Ctrl+Shift adds), drag on empty space for a marquee; the selection
  follows the scene both ways. Middle-mouse drag a node onto another to parent it there (the whole selection when
  the dragged node is selected), onto empty space to unparent it; world positions stay. Double-click a node to
  collapse or expand its children. Alt+middle-mouse tracks, Alt+right-mouse dollies, the wheel zooms, F / A frame
  the selection / everything; the strip at the top and the right-click menu hold Frame All, Frame Selection,
  Expand All and Collapse All. Nothing is stored in the scene file.
- **More Maya FX and Rendering menu items run Blender's own systems** (#123): 75 items that were greyed now
  work, each with a tooltip naming the Blender feature it uses. nParticles: Fill Object, Instancer, Create Options.
  Fluids: Add/Edit Contents > Emitter, Edit Fluid Resolution. nCloth: Rest Shape, Paint Vertex Properties (Input
  Attract, Stretch, Compression, Bend, Rest Length Scale on the cloth's vertex groups). nConstraint: Transform
  Constraint (pinned vertices hooked to a dynamicConstraint empty), Disable Collision, Add / Remove / Replace / Select
  Members, Remove Dynamic Constraint. nCache: Create Particle Disk Cache, Transfer Cache To Input Mesh, cache settings.
  Fields/Solvers: Volume Curve, Initial State, Set Active / Passive Key, Break Rigid Body Connections, Create Rigid
  Body Solver and its attributes. Effects: Create / Delete Selected Flow, Collide with Effect. Rendering: Transfer
  Maps (Cycles Bake), Toon > Assign Fill Shader (seven EEVEE toon materials), Set Camera Background Color, Reverse
  Surfaces, Stereo > Create. Hypershade: volume, hair, USD Preview Surface and Shading Map materials, Env Fog, UV
  chooser, particle sampler, environment and sky textures, colour / float correct and composite, Image Plane,
  Connection Editor. The new page docs/fx_render_concepts.md lists which Blender system stands for each Maya one.
- **Skin Tools** (#127): skin weight layers on a skinned mesh, like Maya's Skin Tools. Open it from the Skin
  Clusters card of Paint Skin Weights' Tool Settings and click Initialize Skin Layers: the current weights become
  the base layer. Add, duplicate, delete, reorder, rename, switch off and fade layers; each layer has its own
  weights and a Mask (painted like a joint) that sets where it covers the layers below. The skin's weights are
  always the stack's result. Pick a joint (or the Mask) in Influences and click Paint to weight paint that layer
  (Ctrl+click on a joint switches joints); Set Weights (Replace / Add / Scale / Smooth with an intensity) works on
  the selected vertices, Mirror copies one side of the layer onto the other (joints paired by label, then by place),
  Assign from Closest Joint gives a layer starting weights. Layers are saved with the file and every edit is one
  undo step. Once a mesh has layers, Skin > Paint Skin Weights opens Skin Tools; Delete Skin Layers goes back to the
  classic tool.
- **Time Slider middle-mouse drag** (#255): a middle-mouse click or drag on the Time Slider moves the time
  without updating the scene, like Maya: everything keeps its current pose, so S keys that pose at the new frame.
  The next ordinary time change (left-click, playback, arrow keys) shows the animation again.
- **Interactive Creation** (#225; the first notice change from @A2wkiller, #234 — thank you!): turn on Create > Polygon Primitives > Interactive Creation and the Create menu,
  shelf and option boxes let you draw a polygon primitive in a view, like Maya: drag to place it and size its base,
  then drag again for its height (torus: section radius; pipe: height and thickness; helix: height and coils).
  Perspective views draw on the grid; orthographic views draw on their own plane with the primitive's Axis facing
  you. A single click makes a default-size primitive centred there, a click on a later step leaves that size at its
  default, Esc drops an unfinished primitive and keeps the tool. Shift gives equal sides (a cylinder or cone in one
  drag), Ctrl grows a cube or plane from its centre. The result is the usual pCube1 with its polyCube1 node, one
  undo step each. Exit On Completion (on) ends the tool after one primitive; turn it off to draw several.
- **Hotkey Editor > Import...** (#219): read a hotkey set exported from Maya's Hotkey Editor (.mhk). Its keys
  replace the kit keys of the same commands; keys that are already Maya's stay, and commands the kit doesn't bind
  are listed in the system console. Only the key bindings are read — nothing in the file is run. Restore puts the
  Maya keys back.
- **RMB marking menu over a lattice** (from @A2wkiller, #236 — thank you! #227): Lattice Point enters lattice edit
  mode so its points can be moved, Object Mode goes back, and the usual object list follows, in object and lattice
  edit mode, instead of Blender's own context menu.
- **Shift+W / E / R from any editor** (#212): key Translate / Rotate / Scale from the Graph Editor, Dope Sheet,
  Outliner, Channel Box / Attribute Editor or Time Slider; edit, paint and sculpt modes keep their own keys. The
  Attribute Editor's Translate / Rotate / Scale fields show the Channel Box key colours.
- **UV Editor Shaded shows flipped UVs** (#246): 5 or View > Shaded colours front-facing UV faces blue and
  flipped (clockwise) ones red, like Maya's shaded UV display; 4 or View > Wireframe turns the faces off.
- **Channel Box value dragging** from Tom Pilott (#224) — thank you! Left-drag a Channel Box value sideways to change
  it: Ctrl snaps to whole displayed units, Shift is 10× finer, Alt 100× finer; the wheel adjusts the value during a
  drag and Ctrl+wheel over a value steps it. Esc or right-click puts the starting values back, one drag is one undo
  step, and Auto Key keys channels that already have keys. Clicking a value still edits it, a drag down the values
  still selects channels, and the middle-mouse virtual slider is unchanged.
- **Viewport extras** from Tom Pilott (#224) — thank you!
  - **Alt+B gradient**: the background cycle is now grey, light grey, Maya's blue gradient, black (#216). The kit
    draws the gradient itself in Solid and Wireframe shading, per view and saved with the file; your Blender theme
    is never changed.
  - **ViewCube**: a softer perspective, shaded faces and hover controls — Home, roll arrows on a face-aligned view,
    small orbit arrows and a menu.
  - **Selected wire**: a selected object's back edges no longer show through its faces, also when zoomed far
    out in a centimetre scene (#243, #229).

### Changed
- **Channel Box INPUTS attributes work like channels** (#230, #222): click a history attribute's name (polyCube1
  Subdivisions Height, a Subdivision's Levels, a Bevel's Width ...) to select it, then middle-drag in the viewport
  (Maya's virtual slider) or left-drag its value sideways to change it on every selected object with the same node.
  Whole-number attributes step by whole numbers, and a drag stops at the attribute's usual range (typing can go
  further). Modifier attributes can be keyed and show their key state like Translate X.
- **Joint Tool feedback** (#230): hold the button after a click and drag to position the new joint — the bone from
  the previous joint follows, release fixes it. While the tool runs the placed joints are drawn as joint circles
  with bones between them (the joint the next click attaches to in green), a ghost joint and bone show where the next
  click goes, pointing at an existing joint before the first click highlights the joint you would branch from, the
  cursor is a crosshair over the views and the Help Line shows the Joint Tool's help.
- **Double-click a vertex or face** selects its whole shell (the connected piece), like Maya 2026; an edge still
  selects its loop. Pick a face, then Shift+double-click its neighbour to select the whole face loop through both
  (a face further along still selects only the faces between) (#222).
- **Quad Draw options (Ctrl+Shift+RMB)** are Maya's marking menu: Multi-Cut Tool, Auto-weld, Clear Dots,
  Soften/Harden Edges, Relax and Extend submenus, then Snap to Backfaces and Reset Settings (#89).
- **Quad Draw strip width by Tab + middle-drag** (#89): hold Tab and middle-drag in empty space; dragging right
  widens the quad strip and dragging left narrows it, like Maya. A preview strip of the new width shows while you
  drag, the width stays for the next Tab + left-drag strips and is the Quad Strip Width in Tool Settings; Esc puts
  the old width back.
- **Display > Polygons is Maya's submenu** (from @TMouraille, #240 — thank you!) instead of opening Blender's overlay popover. Face Normals, Vertex Normals,
  Backface Culling, Crease Edges, Texture Border Edges (seams), Face Centers and Hard Edges (color) are check boxes
  that show and change the overlays of the 3D View (the largest one when the menu is in the top bar); Standard Edges /
  Soft/Hard Edges turn the sharp edge display off / on. Normals Size... is a small window whose slider (down to 0.001)
  changes the normal length while you drag and stays open until OK, Reset Display puts these back to Blender's
  defaults, and Custom Polygon Display opens the full overlay popover. Blender draws normals and edge display on
  meshes in edit mode. Vertex Size... and Edge Width... open the theme preferences searched for that setting; the
  other items are greyed with a note on the closest Blender feature.
- **Menus follow Maya 2026**: the Rigging menu set lists the Bifrost rigging menu and the FX set no longer lists
  Bifrost Fluids / Boss; Stereo > Create opens a submenu with Stereo Camera and Multi Stereo Rig; Select > Components
  shows the keys Multi-Component F7, Vertex F9, Edge F10, Face F11, UV F12 and UV Shell Alt+F12.
- **Marking menus follow Maya 2026**: the Move / Rotate / Scale / Select tool option menus (q / w / e / r hold,
  Ctrl+Shift+RMB) have Maya's Select submenu (pre-selection, Marquee, Camera-Based Selection, Clear Selection, Soft
  Select), the Custom axis submenu (Set to Component / Point / Edge / Face / Object, Reset), Rotate / Scale Center,
  Tweak Mode, Relative and the Shift Extrude / Shift Duplicate check boxes; the Select tool menu is Paint Select (W),
  Lasso (E), Symmetry (N) and Select (S). The hotbox centre shows Right View and New Camera, its south zone Sets;
  Lattice Point sits at N over a lattice; RMB over empty space puts Select All at S and Complete Tool at N; the a-hold
  menu has Reset Transforms. The Shift+RMB lists have Maya's full lists (Offset Edge Loop Tool, Remesh, Retopologize,
  Transform Component, Mapping with Planar Map X / Y / Z, Polygon Display ...), and RMB in the UV Editor lists the UV
  Editor's menus like Maya.
- **Space tap maximizes any panel** (#214): a Space tap over a panel of the four view keeps that panel alone
  whatever editor it shows (Graph Editor, render view, Outliner), and the next tap brings the four panels back with
  each panel's editor kept.
- **Ctrl first, then drag a Move manipulator handle** (#215): an axis arrow moves along its axis with grid snapping,
  and plane / centre handles move with snapping instead of starting a box select.
- **Graph Editor tangents** (#210): Spline, Clamped, Plateau and Flat each give Maya's own slope, with handles at a
  third of each interval, and keep their type when Blender edits the curve.
- **Joints draw like Maya's** in the Maya layout, and marquee / lasso selection picks them.
- **Reset Pivot Position puts an object's pivot on its centre**, like Maya: the pivot-edit RMB menu (D held) has
  Maya's Center Position on Reset (the default) and Zero Position on Reset, which puts the pivot back on the
  object's own origin as before. The Move / Rotate / Scale Tool Settings Reset button follows the same choice.
- **Hypershade > Create follows Maya 2026**: Math Utilities and Math Linear Utilities create the matching Blender
  Math / Vector Math / Map Range / Mix / Clamp / Vector Rotate node with its operation set (Sum, Cross Product, Sin
  ...); Multiply Divide, Plus Minus Average, Distance Between, Vector Product and the Double Linear nodes moved there
  like in Maya.
- **Graph Editor toolbar in Maya 2026 order**: the curve sculpting buttons (Smooth Keys, Reduce Keys) after the
  Retime tool and the drag constraint button before Time snap; the w / e / r key tools stay on their keys and in
  Edit > Transformation Tools.
- **Animation shelf** has Maya's Ghost Selected, Unghost Selected and Open Ghosting Editor buttons; Mesh > Booleans >
  Difference, the UV menu's Auto Seams / Cut UV Edges / Delete UVs / UV Set Editor and Visualize > Ghosting Editor /
  Unghost All use their shelf pictures, like Maya.

### Fixed
- **Surfaces like Maya**: Extrude (Tube) turns a profile drawn clockwise the right way round and turns it about the
  path's start when the path doesn't start at the profile; Extrude (Distance) uses the best-fit plane of a non-planar
  profile; Boundary / Square give each direction the mean parameter range of its two sides; Birail 1 with two
  different curved rails follows the rails exactly.
- **Loft > Polygons** UVs run along the curves (u) and across them (v), like Maya's Loft. Before, the UV layout came out turned a quarter turn.
- **UV > Normalize** with UVs or edges selected scales every face those UVs belong to, like Maya, instead of only
  the picked UVs.
- **Alt+LMB tumble with Emulate 3 Button Mouse on** (#242): Blender turns Alt+left drag into a middle drag when
  that preference is on; on Windows the kit now tumbles on it anyway (a real middle drag is left alone).
- **Panels > Tear Off / Tear Off Copy** (#255) opened nothing (an error in the console): they now open a copy of
  the view in a new window, with the same camera and display.
- **Graph Editor drags** (#211): Shift+left-drag that starts on an already selected key moves the selected keys
  along time or value only (before, the key was toggled off and a box started); a Shift+click still toggles it. A
  plain middle drag now counts from where you pressed, like Maya, instead of from a few pixels later.
- **Bevel, more cases like Maya** (#213): a lone rim edge of an n-gon cap with many sides gets the narrower
  width Maya gives it; a lone edge next to a non-planar face bevels with one width along the whole edge; border
  edges in the selection are left as they are, so a loop that runs along a mesh border bevels only its inner
  edges; vertex numbers stay in Maya's order after Merge Vertices joins new vertices to old ones; and faces come
  in Maya's order at the ends of open chains and lone edges too. Still different: the corner points where a
  bevelled spoke of a flat cap meets bevelled rim edges, and the corners of chains on meshes whose faces don't
  meet at right angles.
- **Undo while the Joint Tool runs** (#256): z / Ctrl+Z take back the last joint placed and the tool keeps
  running (undoing the first joint removes the new skeleton); Shift+Z / Ctrl+Y place it again. Before, Ctrl+Z
  undid the whole skeleton and the tool stopped with an error.
- **Group a joint, move the group, the skin follows** (#230): Edit > Group / Ctrl+G with a skeleton's root joint
  selected (in the viewport or the Outliner) puts the skeleton under `group1` and selects the group, like Maya.
  A skinned mesh now moves with its skeleton however the skeleton moves — its root joint, the skeleton itself or a
  group above it — while the mesh keeps its own place in the hierarchy and its own channel values. Grouping a joint
  inside a chain warns and changes nothing (Blender can't put a group between two joints of one skeleton).
  Unbind Skin and Delete History remove the skin's link to the skeleton with it. Skins bound with an older version
  get the link when their skeleton is grouped.
- **A group's pivot moves and snaps in pivot editing** (from @TMouraille, #253 — thank you!): D + V (or X / C) then a drag, or a middle-mouse drag, left
  a group's pivot where it was, because Blender's Affect Only Origins skips Empties. It now moves and snaps onto
  any vertex, its own children's included; the children, the group's channels and the pivot edit stay as they were.
- **Quad Draw workflow** from @youngmin2k (#231) — thank you!
  - **Quad Draw surface inference and symmetry**: rank candidate quads in 3D as well as screen space; resolve
    competing snap targets across multi-point strips. Pick Reference Seam supports posed live meshes away from an
    axis, with a mirrored Topology fill preview matching committed points and shared, bounded correspondence caches.
    Paired cuts skip duplicate topology replay; deletes capture local rings while retaining full native rollback.
  - **Component shading after reopening Quad Draw files**: save native viewport settings instead of temporary
    Retopology overrides; restore each owned view on tool/mode/workspace changes and failed saves. Shading >
    Restore Modeling Display repairs the affected viewport in older files without editing the mesh or materials.
  - **Quad Draw symmetry**: World/Object and bound Topology symmetry cover drawing, extensions, cuts, relaxation,
    deletion and welding. Seam captures share vertices; Ctrl loop cuts pair source edges before live projection,
    preventing valid cuts from being cancelled on slightly asymmetric references.
  - **Quad Draw gestures**: complete-loop Ctrl+Shift delete/tweak previews, continuous-border relaxation,
    Soft Selection influence preview and reversible Shift+MMB relaxation share the Modeling Toolkit settings.
  - **Quad Draw connections**: Shift previews use boundary edges and reject overlapping faces, skipped boundary
    vertices and non-manifold edges. Auto-weld previews vertex/edge targets while dragging, then welds the same targets
    on release, including Tab extensions. Escape cancels without merging; tolerance uses actual screen pixels.
  - **Quad Draw drag preview**: dragging a vertex or dot no longer leaves its cyan hover marker at the original position.
  - **Quad Draw**: activating the tool opens its options in the Modeling Toolkit. Retopology has a temporary cyan
    face tint with editable wire color, opacity and surface offset, without changing materials or the theme.
    Component drags keep their cursor offset and stay on the live surface when the cursor leaves its silhouette;
    view projection avoids jumping to hidden sheets during relax and extension. With no live surface, dots use the grid.
    Relax includes All Vertices, Auto-Lock keeps its choice for the stroke, and Extend distinguishes Loop from Border.
- **Frame Selection (F)** (from @youngmin2k, #237 — thank you!): Object and mesh component modes keep Maya's
  framing shortcut ahead of another add-on's mode-specific F menu. Turning Maya mode off restores that menu without changing its binding.
- **Hiding a group from the Outliner hides its children** (from @A2wkiller, #235 — thank you, and thanks @Kevorama for the report, #223). Ctrl+H, Shift+H,
  Ctrl+Shift+H, h and Alt+H in the Outliner run Maya's visibility commands like in the viewport, and a node hidden
  with Blender's own hide (or parented under one) hides everything below it.
- **Torn-off menus read like the menu** (from @TMouraille, #241 — thank you!): the items' text starts at the left edge instead of being centred, with
  the hotkeys and option boxes still lined up on the right.
- **Hypershade Delete Unused Nodes no longer crashes Blender** (#251, thanks @DAI3rd for the report and the crash
  logs). Shader Editors showing a deleted material let go of it first, and a material that only a deleted object's
  leftover data still held counts as unused, like Maya.
- **Target Weld skips hidden components in shaded mode** (#233, thanks @Troyzerk for the report and the fix idea):
  the press and the drop only pick vertices / edges you can see, like the pre-selection highlight; with X-ray or
  wireframe they pick through the mesh again.
- **Bind Skin keeps the mesh where it is** (#230): binding to joints that are posed, or bent by an IK handle / pole
  vector, no longer moves the mesh — like Maya, the current pose is the bind pose.
- **Other add-ons' keys no longer run before the kit's Maya keys** when both could take the same key press (#218,
  #250). Switching between Maya and Blender stops playback first; the Maya button while Maya mode is on puts the Maya
  keys back and opens the Maya layout.
- **UV Shell picks show in the UV Editor** with UV Sync Selection on, instead of the faces picked before (#245).
- **Tool Box column on Retina displays** is wide enough for the toolbar without widening it by hand (#248).
- **Translated menu bar labels** (Japanese and others) fit instead of being cut off (#249).
- **Channel Box**: a Shift or Ctrl click on a value (without a drag) selects like a click on the channel name, and a
  node the Show menu hides as a type doesn't hide its children.
- **View > Select Camera** in a view that doesn't look through a camera picks that panel's own Maya camera — persp,
  top, front or side — in scenes made with File > New Scene, instead of doing nothing (#229).

## [0.7.0] — 2026-10-29

Modeling and animation fixes from your reports, pivot editing / Smart Extrude / Make Live from @youngmin2k, and
Supported on Blender 5.2 LTS only for now; 5.0 and 5.1 still install but are untested and may have problems (0.6.2
stays the version for Blender 4.5 LTS).

### Changed
- **Supported on Blender 5.2 LTS only, for now.** The extension needs Blender 5.0 or newer to install, but only 5.2 is
  tested; on 5.0 and 5.1 there may be problems. 0.6.2 is the last version for Blender 4.5 LTS: keep using 0.6.2
  there. Versions after 5.2 are added once they are tested.

### Added
Pivot editing, component scale, Smart Extrude and Make Live from @youngmin2k (#207) — thank you!
- **Pivot editing (D)**: tap D (or Insert) to keep pivot editing on; hold D for a temporary edit as before. While
  editing, click a vertex, edge or face to move the pivot there and turn it to that component (Ctrl = turn only,
  Shift = move only); Move and Rotate handles follow the edited pivot, and the Rotate rings turn it live. Hold J for
  step snapping during pivot drags. Choosing a transform tool (Q / W / E / R) ends a latched pivot edit, like Maya.
  See [component picking](docs/pivot_component_picking.md).
- **Prevent Negative Scale**: the Scale tool option (on by default, as in Maya; Tool Settings, the tool popup and the
  R marking menu) stops a single-axis component scale at zero instead of flipping the selection.
  See [scope and behavior](docs/component_scale.md).
- **Smart Extrude**: Edit Mesh > Smart Extrude, the Polygons shelf button and the face marking menu grow or carve the
  selected faces inside a closed mesh; pushed through the mesh it cuts a hole, and where it meets another part of the
  same mesh the two are joined. The result keeps the existing edge loops and, like Maya, has no extra points on
  straight edges (a hole through a cube has quad walls). Move / Rotate / Scale handles, J snapping, typed values,
  Esc, Undo / Redo and G. Ordinary Extrude (Ctrl+E) and Shift+drag extrusion are unchanged.
  See [usage and limits](docs/smart_extrude.md).
- **Make Live**: several meshes can be live at once. The Status Line magnet makes the selection live and, while
  something is live, turns Make Live off; its arrow lists recent live surfaces. Live meshes can't be picked in the
  viewport or edited as components, show a dark green wire and Outliner name, and the Move centre / plane handles
  and Quad Draw snap only onto them. A deleted live mesh is let go (it no longer stays in the file).
  See [usage and limits](docs/make_live.md).
- **Blender navigation gizmo instead of the ViewCube** (#209): the add-on preference Viewport Navigation (also on the
  ViewCube page of Windows > Settings/Preferences > Preferences) switches the Maya views between the Maya ViewCube
  (default) and Blender's navigation gizmo, at once in every open view; saved files keep the Maya view. Thanks to
  @invader-zimm for the suggestion.
- **Snapping in the curve tools** (#208): while the EP / CV Curve Tool or a circular arc tool places or drags a
  point, hold X for the grid, C for the nearest curve or edge (drag to slide along it) or V for the nearest CV,
  vertex or pivot, like Maya. Middle drag moves the last point; Ctrl+click inverts Blender's scene snapping for that
  click. Thanks to @Oxiidus for the report.
- **Create > Lights > Dome Light** (#201): an image-based dome light (Blender World environment texture) with a
  domeLight1 locator in the Outliner; its Rotate turns the image and its Intensity sets the strength. Thanks to
  @leo2ard for the suggestion.

### Fixed
- **Scale manipulator like Maya** (#200): the centre handle scales uniformly by the horizontal drag, axis and plane
  handles scale along them, Ctrl+drag on an axis scales the other two axes, middle drag is half speed and each
  object scales about its own pivot. Thanks to @Fizkefaaz for the report.
- **Kit windows remember their size and place** (#203): Hypershade, Render Settings, the editor windows and the
  other kit windows open again where you left them. Thanks to @leo2ard for the report.
- **Set Driven Key on one channel twice** (#186): two driven keys on the same transform channel no longer show a
  stale value; files made with an earlier version are updated when opened.
- **Graph Editor, first week** (#192): selected objects without keys are listed, the tangent buttons sit on their
  own row, only selected keys show handles, S sets keys, F / A frame like Maya and Shift+middle drag locks to time or
  value. Thanks to @swarnava05 for the report.
- **IK on chains of three or more bones** (#181): a Rotate Plane IK handle splits the bend between the joints like
  Maya.
- **Bevel part of a cylinder cap rim** (#182): the ends of an open edge chain bevel like Maya; Delete History can be
  undone and brings the node back.
- **Skin weights from a Maya FBX** (#189): imported joint weights add up to 1 per vertex, like Maya's own import of
  the same file (Maya's FBX export leaves out weights of 0.001 and below; the mesh already matched).
- **Scene updates with many objects** (#191): moving, editing or selecting no longer makes the kit go over every
  object; on a 620-object scene an update costs about 0.6 ms more than plain Blender (was 2.9 ms).
- **Shift+drag duplicate and the Outliner** (#217): a duplicate goes last among its siblings, like Maya, and the
  Outliner rows no longer swap back and forth. Thanks to @Weeliano for the report and the video.
- **Settings kept when the add-on is switched off and on**: Blender drops an add-on's preferences when it is unticked
  in Preferences > Add-ons; the kit now keeps a copy in its own user folder and puts it back when it is ticked again
  (Remove still resets everything).
- **Maya operations in the Channel Box INPUTS** (#204): Edit Mesh > Bevel, Extrude and Mesh > Smooth (main menu,
  hotbox and shelf) leave their node (polyBevel1, polyExtrudeFace1, polySmoothFace1 …) in INPUTS in object mode too,
  and typing a new value there rebuilds the operation, as long as it is the latest kit operation and the mesh hasn't
  been changed since. A blend shape shows as blendShape1 with a weight per target. The shelf Smooth button now runs
  Mesh > Smooth. Thanks to @Fizkefaaz for the report.
- **Marquee with Move / Rotate / Scale** (#205): a drag off the manipulator draws a marquee even when the tool's Drag
  setting in a saved file is Tweak; nothing moves and the file isn't changed. Thanks to @Kevorama for the report, the
  analysis and the test scenario.
- **Maya menus and switching back on Blender 5.1** (#199, #198): when one part of Maya mode fails to start, the kit now
  takes back everything it had started and stays in plain Blender, and says why (console, a message and the add-on
  preferences) instead of leaving a Maya menu bar whose menus don't open. Switching back to Blender always removes the
  Maya menu bar, the Workspace menu and the Tool Box tools. A menu whose command is missing still draws. Thanks to
  @Zhadowcode99 for the reports.
- **Commands on a hidden object** (#187): component modes (F7 / F9 / F10 / F11), F8, the component marking menu,
  the Status Line selection mode, the Tool Box joint modes and menu / shelf / marking-menu items no longer print
  Blender's "Cannot edit hidden object" or a Python error when the active object is hidden; they warn
  "<name> is hidden: show it (Display > Show) first" and change nothing. Thanks to @youngmin2k for the component-mode
  fix and its tests (#196).
- **Maya mode at Blender startup** (#207): a saved Maya mode now starts completely when Blender opens.
- **Select > Similar with nothing selected** and other component commands Blender refuses now give Blender's message
  instead of a Python error.
- **Effects > Fire / Smoke with a fluid container selected**: the other selected meshes become the emitters instead of
  the command failing inside Blender.
- **Quad Draw behind many back faces** (#207): drawing keeps looking past stacked back faces to the first front face.
- **Pivot editing keeps the selection**: starting or ending a pivot edit in edge or face mode no longer selects
  extra components.

## [0.6.2] — 2026-10-28

Fixes and small additions for the reports after 0.6.1. Blender 4.5 LTS through 5.2.x (the last version for Blender 4.5).

### Fixed
- **G after an extrude** (#184): dragging the extrude manipulator and then pressing G extrudes the new selection
  again, like Maya, instead of rebuilding the first extrusion.
- **Switching back to Blender** (#185): after starting in the Maya layout, switching to Blender brings back the
  workspaces of your own startup file (read only, nothing is written) and shows the one you had open, without a
  restart.
- **Taller Time Slider** (#190): the frame numbers stay at the top in their normal size, the ticks grow only in the
  lower part and the current frame number stays at the bottom, as in Maya.
- **Attribute Editor sections** (#194): an open section draws its controls in a framed area that starts under the
  section arrow, so the hierarchy reads like Maya's Attribute Editor.

### Added
- **Shift+drag extrudes vertices** (#183): with vertices selected, Shift+drag on the Move / Rotate / Scale
  manipulator extrudes them like Maya, and the new vertices move with the drag (faces and edges already did).
- **Quad Draw corner fill** (#180): Tab+drag from a border vertex in an inner corner makes the quad from that vertex,
  its two border neighbours and the point under the mouse, with a preview while dragging.
- **Panels > Perspective > New** (#193): makes `persp1`, `persp2` … with the settings and starting place of the
  scene's persp camera, selects it, looks through it in that panel and lists it in the menu; one undo removes it.

## [0.6.1] — 2026-10-28

A small update to 0.6.0. Blender 4.5 LTS through 5.2.x.

### Fixed
- **Time Slider frame numbers** keep their size when the timeline is made taller and follow the UI scale instead
  (#179, pull request #188 by @LSKianhao).

### Added
- `CONTRIBUTING.md`: the ways to help (reports, "this feels different from Maya" notes, pull requests). Tests that
  need reference data a fresh clone doesn't have are reported as skipped instead of failing.

## [0.6.0] — 2026-10-28

The rigging release: joints, IK, skinning and constraints follow Maya 2026, a
rig made in the kit reaches a game engine and Maya 2026 the way a Maya rig does, and the reports that came in after
0.5.0 are fixed. Reference data (hotkeys, shelves, editor menus) now follows Maya 2026. Blender 4.5 LTS through 5.2.x.

### Added
- **Four View as four real panels** (#148): each panel has its own shading, Show menu, camera and menu bar like
  Maya's; Space taps between Four View and the panel under the mouse, the layout survives save / open, and switching
  to Blender folds it back to one view.
- **Joints move after placement** (#156, #160): with the Move tool an unskinned skeleton is edited like Maya's joint
  translate (children follow, every joint keeps its orientation; Preserve Children keeps the children where they are);
  the Channel Box shows the lead joint's Translate for typing. Skin > **Move Skinned Joints** moves joints of a bound
  skeleton without moving the mesh.
- **Skeleton menu with Maya's meaning** (#163): Insert Joints is a click-and-drag tool; Remove Joints, Disconnect
  Joint and Connect Joint (connect / parent mode) work like Maya's; Mirror Joints defaults to the XY plane.
- **Skinning methods** (#167): Classic Linear, Dual Quaternion and Weight Blended, chosen in the Bind Skin options or
  the Attribute Editor skinCluster tab (all three as in Maya 2026).
- **Bind Skin options** (#164): skinning method, dropoff rate, Maintain max influences and Closest in hierarchy;
  Mirror Skin Weights gets Normalize and works from component mode.
- **Spline IK Twist and Roll** (#166): the Spline IK handle is a selectable `ikHandleN` with Twist, Roll and Twist
  Type (Linear / Ease In / Ease Out / Ease In Out) in the Channel Box.
- **Constraint Interp Type and aim world up types** (#168): orient / parent constraints with several targets have
  Maya's Interp Type (No Flip, Average, Shortest, Longest, Cache) as a Channel Box drop-down; Aim has every Maya world
  up type and a World up object.
- **Joint display** (#165): the Channel Box shows a joint's Radius; Display > Local Rotation Axes and Display >
  Animation > Joint Size work.
- **UV Shell selection** (#172): RMB > UV > UV Shell, Select > Components > UV Shell or Alt+F12 select whole UV shells
  by click, box or lasso in the 3D View and the UV Editor (Shift / Ctrl / Ctrl+Shift as Maya).
- **UV Automatic history** (#150): the command leaves a polyAutoProj node in the Channel Box INPUTS and the Attribute
  Editor (Planes, Optimize, Percentage Space), editable afterwards and removed by Delete History.
- **Game Exporter as a window** (#154): File > Game Exporter stays open while you work, starts with Maya 2026's
  first-open presets per tab, and shows Maya's file-name hints and export errors.
- **Animation layers on joints** (#143): Create Layer from Selected / Add / Remove Selected take the picked joints, S
  keys joints (quaternion joints too) on the selected layer, and Bake Simulation bakes to BaseAnimation with the
  layers combined so the result looks the same as before baking.
- **Received Rigify rigs to the engine** (#145): FBX export writes only the deforming joints (re-chained through the
  DEF bones), Maya-safe names (no `FBXASC`), and leaves the metarig out; pick walk on Rigify controls follows the rig's
  hierarchy (upper_arm_fk.L ↑ → shoulder.L). New FBX options "Deforming Joints Only" and "Maya-Safe Names" (on).
- **Blend shapes next to deformers in FBX** (#144): in-between targets are written as Maya blendShape in-betweens
  (Maya 2026 reads `blendShape1` like its own FBX), and other deformers are paused while the file is written.
- **Dope Sheet keys from Maya 2026**: g frames the playback range, t centres the current time, h / j lock / unlock the
  selected channels.

### Changed
- **Joint orientation like Maya 2025+** (#161): the Joint Tool and Skeleton > Orient Joint orient with Maya's
  auto orient secondary axis; new joints have Segment Scale Compensate on and Maya's joint radius.
- **IK RP like Maya** (#162): a new RP handle gets a pole vector like Maya, Pole Vector X / Y / Z and Twist channels;
  Constrain > Pole Vector turns the plane to the target, and straight chains bend by their preferred angle like Maya.
- **Skin commands** (#164): Prune Small Weights, Set Max Influences, Go to Bind Pose and Mirror Skin Weights follow
  Maya 2026 (Mirror Skin Weights takes the closest surface point and writes only the selected destination vertices).
- **Pick walk order** (#165): arrows follow Maya's child order (Down = first child, Left / Right = siblings in
  creation order, wrapping), for joints and for objects.
- **Joint orientation the Maya way** (#141): a plain click on Orient Joint / Mirror Joints runs at once with the saved
  options (❒ opens the window); FBX joints carry Maya's jointOrient.
- **Constraints on child joints** (#142) move the joint like Maya: position constraints detach only that joint, and
  rotation-following joints get Maya's axes (a 90° offset is gone).
- **Game Exporter clips** (#140) are written as timeline takes: Maya scale, IK arms in place, only the clip takes in
  the file, and several clips in one file keep their own names and ranges.
- **Kit FBX back into the kit** (#144): File > Import of a kit FBX puts skinned meshes at the file's world position and
  sets the Time Slider to the take's range, like Maya.
- **Maya's vertex and face order** (#149): Create > Cylinder / Cube, Edit Mesh > Extrude and Edit Mesh > Bevel number
  their vertices, edges and faces like Maya 2026, so a cylinder → extrude → bevel chain matches Maya by index.
- **UV Automatic layout** (#150) uses Maya's "Into square" packing and "Fewer pieces" plane rule.
- **Auto tangents** (#151): keys the kit sets (S, Channel Box, Auto Key, scripts) get Maya 2026's auto tangents, and
  neighbouring keys are recomputed when a key is added or deleted.
- **Step Snap per tool** (#153): Move, Rotate and Scale keep their own Step Snap Relative / Absolute; Move offers
  Absolute only with World axes, like Maya.
- **Maya errors on wrong selections** (#152): commands run on a selection they don't apply to print Maya 2026's own
  error text (Bind Skin, constraints, Remesh / Reduce / Conform, Move IK to FK and more) instead of a Python error or
  nothing; cases Maya handles silently work silently.
- **Fresh-eye polish** (#155): F / A / Shift+F frame like Maya in perspective; Status Line snap toggles are no undo
  step; the Symmetry box opens its drop-down; the Maya layout views show no redo panel; the layout no longer re-flows
  after Four View or a dialog; a root joint's Translate shows its position and the Outliner names skeletons after
  their root joint.
- **Rig and animation polish** (#146): Enable IK Solver shows its check mark; the first Paint Skin Weights entry picks
  the first influence in hierarchy order; importing an animation FBX sets the Time Slider to the file's range; typing a
  value in the Set Driven Key window is no longer overwritten before Key.
- **Hotkeys, shelves and editor menus follow Maya 2026**: the Hotkey Editor lists Maya 2026's standard hotkeys;
  shelves have the 2026 tabs (Curves, Surfaces, UV Editing) and buttons; Graph Editor and Dope Sheet menu bars and icon
  rows follow Maya 2026.
- **Alt navigation with Emulate 3 Button Mouse** (#177): the preferences and the welcome dialog explain that Blender's
  Emulate 3 Button Mouse turns Alt+LMB into a middle drag (the kit never changes Blender preferences); the welcome
  dialog comes back once at the next start when it was closed without turning Maya mode on.

### Fixed
- **Shift+drag on the manipulator** runs Smart Duplicate / Smart Extrude again (it did nothing in 0.5.0) (#175, #183).
- **Hotbox** (#174): a click on a hotbox menu name opens the menu instead of running the row under the pointer (Edit >
  Cut deleted the selection), and a held Space keeps the hotbox up instead of cycling Four View.
- **UV Editor freeze and crash** (#172, #170): clicking faces, dragging a shell or Cut UV Edges on a large mesh froze
  Blender for seconds, and moving UVs in the UV Editing workspace could crash Blender.
- **Top menus not responding after install** (#170): the welcome dialog no longer opens over the menu bar.
- **Install error on Blender builds with Python 3.14** (some Linux distributions) (#176).
- **Rigify controls keep Pose mode** (#171): clicking a control no longer drops the rig into Object or Edit mode; a
  click just off a control clears the selection and stays in Pose, like Maya.
- **Show > Selection Highlighting** turns the highlight off (#173); Show > NURBS Curves also hides curve-shaped bone
  controls, and picking a control bone no longer highlights the meshes under the rig.
- **D pivot edit** grabs the manipulator at once (also the X / C / V snap holds), and another add-on that binds the
  same key no longer takes it from the kit in Maya mode (#178).
- **Skeleton menu and P with the Move tool** act on the joints you clicked, not their whole subtree; Set IK/FK Key also
  keys the handle's Twist and Pole Vector (#169).
- **Bevel on a cylinder cap rim** gives Maya's width (it was a sixth of it) (#124).
- **Delete History** also removes the kit's Extrude / Bevel history (the Channel Box INPUTS emptied like Maya) (#124).
- Step Snap stays off when the last grid / point snap is turned off; Circularize works from object mode; UV Pin works
  in edit mode; undo keeps the current time like Maya; the Game Exporter's default path exists; the Outliner stays fast
  with hundreds of objects (#147).

## [0.5.0] — 2026-10-27

The animation release. Blender 4.5 LTS through 5.2.x.

### Added
- **Joints feel like Maya objects** (PR #125 by @cnzim): clicking a joint selects that joint (Shift toggles,
  Ctrl removes, Ctrl+Shift adds), clicking another object or empty space releases the skeleton, Alt+D clears
  everything (Maya SelectNone), F8 switches a skeleton between joint editing and posing, Q/W/E/R finish Joint Tool
  placement and switch tools, and selecting a skeleton enters joint picking (Pose) directly.
- **Live Channel Box** while dragging the manipulator, and Channel Box wheel / trackpad scrolling that never changes
  values or moves the Layer Editor (PR #125 by @cnzim).
- **Paint Skin Weights workspace** in Tool Settings: influence list with sort / lock menus, brush, mask, flood that
  respects locks and the current operation, weight actions and display; Q/W/E/R leave painting with the mesh kept
  selected (PR #125 by @cnzim).
- Tool Box **Search** button under the layout / Outliner buttons, as in Maya 2022.1+ (PR #125 by @cnzim).
- **Rig controls from NURBS curves** (#136): parenting a curve shape to a joint draws it as the joint's control (clicks
  hit the drawn wire, exports leave the shapes out), Maya Wireframe Color / Drawing Overrides colour index, Match to a
  joint.
- **Constraints**: several targets blend as Maya's weighted average (#136); Normal / Tangent constraints, Remove
  Target, Set Rest Position, Modify Constrained Axis (#106); UV Pin / Proximity Pin (#112).
- **Set Driven Key** with Maya's auto tangents; a second driver adds to the first like Maya's blendWeighted (#136).
- **Blend shapes** (#137): Shape Editor in-between targets, combination targets (multiply / lowest / smooth) and
  corrective shapes; **Pose Space Deformation** with a Pose Interpolator on a joint's swing and a Pose Editor window.
- **Paint Skin Weights numbers** (#134 #126): Visualization > Numeric shows each vertex's weight; Brush Profile, Weight
  Type, Normalize Weights and Min / Max follow Maya 2026; a second Bind Skin asks Maya's question; the Skin Clusters
  list shows every skin on the mesh.
- **Skin tools**: Move Weights to Influences, the three Normalize Weights modes, Export / Import Weight Maps,
  Substitute Geometry, Bake Deformation to Skin Weights (#106); Add Influence with Maya's distance weights (#109).
- **Rig FBX round trip with Maya** (#132 #133): exports write joint orientation the way Maya does (joints and
  skinned vertices open in Maya 2026 where they were); imports rebuild Maya's curves, tangents, Euler keys and
  the frame range without converting the skeleton.
- **IK / FK switching** (#133): IK handles get Ik Blend; Set IK/FK Key, Enable IK Solver and Move IK to FK work like
  Maya. IK Spline can use an existing curve, and a cluster on curve CVs moves exactly those CVs (#129).
- **Quaternion bones** in received rigs show Maya's Rotate X / Y / Z in the Channel Box and key with S, Shift+E and
  Auto Key (#131).
- **Game Exporter** (#135): Maya's clip list, one FBX take per clip or one file per clip, the same defaults as Maya.
- **Motion Trail Editor** (#135) with Maya's settings, and **motion paths** (#138): Attach to Motion Path with Maya's
  offset keys, Set Motion Path Key, Flow Path Object, Loft with polygon output.
- **Preferences window and Hotkey Editor** (#121): Maya's categories with the kit's settings in Maya's pages;
  Maya's standard hotkeys with search and rebinding.
- **Component, Shape and Connection Editors** (#119) with Maya's menu bars: editable skin weights and vertex
  positions, blend shape targets, attribute connections as drivers.
- **Reference Editor** (#116): reload, unload / load, replace, import, remove, duplicate, lock, clean up and offline
  edits on Blender links, with Maya's reference node names.
- **Graph Editor** (#105 #110): Retime Tool, buffer curves, weighted tangents, Add Key Tool; Load / Add Selected
  Objects, Pin Channel, Show filters, Change Rotation Interp, Key Sync and Peak Removal.
- **Animation layers** (#111): Extract, Duplicate, Empty, Delete Empty Layers, Zero / Full Weight keys, Zero Key Layer,
  Merge Layers; several layers selected with their curves drawn in the Graph Editor.
- **Deform** (#112): Tension, Solidify, Sculpt, Morph and Jiggle deformers with Channel Box inputs, Attribute Editor
  tabs, option windows and Paint Weights; Display / Hide Intermediate Objects, Wrap influences.
- **UV Editor** (#113): Cycle, Split, Create Shell (Grid), Auto Seams, UV set commands and Maya's three heads-up
  displays. **Curves** (#114): Bend, Curl, Scale Curvature, Lock Length, CV Hardness, Fit B-spline, Align, Duplicate
  Surface Curves, Intersect.
- **Lights**: Ambient Light and Volume Light (#120).
- **Command Line / Script Editor** `maya.cmds` (#115 #122): parenting, grouping, keys, files, constraints, joints,
  connections, sets and more; Script Editor History options.
- **34 Maya option windows** for primitives, character sets, curves and UV commands (#103); Mesh > Cleanup with its
  Cleanup Options window (#104).

### Changed
- **Menus follow Maya 2026** (#130): renamed items, dropped items gone, new items open the Blender counterpart
  (Unsmooth, Smart Extrude, Zero Pivot, Bifrost Graph = Geometry Nodes ...) or explain what's missing.
- **Bake Simulation follows Maya 2026** (#128): constraints are muted, never deleted. The Joint Tool ends on the new
  chain's root and branches only from a joint clicked while it runs; picking a skeleton selects its root joint; pick
  walk skips hidden bone collections.
- **Paint Skin Weights**: flood uses Maya 2026's Replace / Add / Scale / Smooth with locks (#129), the Influences
  menu has Maya's items, Alt+F and Maya's paint keys work; the Channel Box keeps showing channels while painting.
- Reorder Deformers follows Maya's rule; Set Blend Shape Target Weight Keys keys the targets (#129).
- **Renders match Maya's brightness** (#120): lambert-family materials render like Maya Software; F12 adds the default
  light, like Maya.
- **Names and scenes like Maya** (#117): sets, layers, characters and bookmarks number one past the highest; Ctrl+V
  pastes `pasted__` copies under a new group; new scenes have Maya's hidden startup cameras; the Outliner lists
  objects in creation order; Attribute Editor tabs stay in one row.
- Docks are Maya's grey and the Time Slider's current-time cell looks like Maya's.
- Channel Box wheel scrolls 3 lines per notch.
- Select Priority off now only steps in for joint picking; other clicks are Blender's own pick.
- The armature mode picker and its highlight are optional (add-on preferences, off by default).

### Fixed
- Snapping works again after Step Snap Off; scenes saved in that state snap again (#139).
- The RMB marking-menu ring stays at the press point, so flicks pick the right item everywhere.
- Animation layer keys show in the Channel Box, Time Slider, Graph Editor and Dope Sheet.
- Non-Deformer History keeps the kit's wire and skin deformers; Delete removes constraint helpers; the Time Slider
  height follows the UI scale; the Channel Box menu bar wraps instead of cutting (#109).
- Morph / Jiggle deformers on Blender 5.2; Blender 5.x test passes (#107 #118).
- Stale Undo / Redo text in the result field; the Attribute Editor wraps instead of cutting (#104).
- Component highlight refreshes on selection changes Blender doesn't report to the depsgraph (PR #125 by @cnzim).
- Timers and watchers added by PR #125 no longer keep window / area references across ticks (closing a window could
  crash Blender, #36 class); the Channel Box redraws only when values change.
- Edit Mesh no longer lists "Split Faces by Edges" (not a Maya item; use Detach).

## [0.4.1] — 2026-10-25

A Maya parity release. Blender 4.5 LTS through 5.2.x. Quad Draw leftovers (#89) stay in
0.5.0.

### Added
- **Polygon primitives**: Pipe, Helix, Gear, Soccer Ball, Super Ellipse, Spherical Harmonics and Ultra Shape with
  Maya's geometry, names and Channel Box INPUTS.
- **Surfaces menu** on Blender NURBS surfaces: Loft, Revolve, Extrude, Birail 1, Boundary, Square, Attach, Detach,
  Insert Isoparms, Duplicate NURBS Patch, Reverse Direction, Rebuild, with Maya option windows.
- **UV Editor**: Map / Straighten Border, Match Grid, Layout Along, Stack Similar Shells, Distribute UVs; Back- /
  Front-Facing, Texture Borders, Non-Overlapping and Unmapped selection, Filter Connected / Contained, Isolate Add /
  Remove.
- **Light Linking**: Make / Break Light and Shadow Links, Select Objects / Lights, Light Linking Editor.
- **Animation Layers** on NLA tracks with the Layer Editor's Anim tab (Lock / Solo / Mute, Weight, Add to / Remove
  From Selected Layers, layered Auto Key).
- **Character Sets** on Keying Sets: create, add / remove members, merge, select, set current; S keys the current
  character; Time Slider character field.
- **Mesh Display**: Set Vertex Normal, Lock / Unlock Normals on the selection, Maya's Average and Set to Face, Apply
  Color, Rename / Modify Current Set, colour keys, Prelight with vertex bake sets, Select Shared Instances.
- **Status Line**: Construction History toggle (off = new primitives, extrusions and bevels keep no history node).
- Repeat Last (G) repeats menu, shelf, marking-menu and option-window commands too.

### Changed
- Component mode keeps the transform tool (Q / W / E / R) like Maya.
- Maya Time Slider ruler (ticks, labels, current frame) in the Maya layout.
- Selected faces / edges and manipulator planes look like Maya; four-view camera labels.
- The RMB marking menu list stays under the ring; near the window bottom the whole menu moves up.
- Undo / Redo show what they undid in the Command Line result field.
- Viewport panel Show menu: IK Handles and Image Planes work; more panel items explained or connected.
- Main UV > Delete UVs and nHair > Modify Curves Smooth / Straighten work like their twins elsewhere.

### Fixed
- Clicking a Maya menu item's option box (❒) opens its window (#82).
- Insert Isoparms' option box opens Maya's window instead of a generic one.
- Alt+RMB zoom in the UV / Image Editor works again (broken since the camera tools change).
- A quick marking-menu flick near the window bottom picks the direction you flicked, not the higher-drawn box.

## [0.4.0] — 2026-10-25

A Maya parity release. Blender 4.5 LTS through 5.2.x. Quad Draw leftovers (#89) move to
0.5.0.

### Added
- **Modeling tools** (#30 #31): Quad Draw, Create Polygon and Append to Polygon are Maya-style kit tools with Maya's
  clicks, modifier keys and Tool Settings; Insert Edge Loop inserts where you click, Offset Edge Loop drags two loops,
  Slide Edge slides with the middle mouse button.
- **Deform menu** (#34): Maya-like deformers (Lattice fitted around the selection, Delta Mush, Wrap, ShrinkWrap,
  Nonlinear with handles, Cluster, Soft Modification, Texture, Curve Warp, Wire with dropoff locators) with Maya option
  windows, Channel Box INPUTS attributes, Paint Weights on the deformer's own weights, Wire / ShrinkWrap / Lattice
  edit items, Prune Membership, Point On Curve; Export / Import Deformer Weights (Maya XML).
- **UV Editor shell tools**: Stack, Orient, Snap, Distribute, Normalize, Move and Sew, Create Shell, Delete UVs,
  Unstack with Maya's results; display keys, shell / texture borders, Ctrl+1 isolate, Move UV Shell.
- **Curves**: CV / EP Curve Tool, three / two point arcs, Rebuild, Attach, Detach, Cut, Fillet, Straighten, Move Seam
  with Maya's results.
- **Skeleton / skin**: joint labelling (Left / Right / types, Label pairs for mirroring), Enable / Disable IK Handles,
  closest-distance Bind Skin like Maya (#94).
- **Workspaces** (#81): Maya's standard workspaces (Maya Classic, Modeling, Sculpting, UV Editing, Rigging, Animation,
  Rendering) in Windows > Workspaces and the Status Line dropdown, Reset Current Workspace.
- **Render and display** (#101): the default light (like Maya) for kit renders, Render Sequence / Batch Render windows, Test
  Resolution, Batch Render in the background, Display > Grid options.
- **Visualize**: Create Animation Snapshot / Update Snapshot and Maya ghosting (Ghost Selected / Unghost Selected /
  Unghost All, Ghosting Editor) with Maya's frames, colours and opacity.
- **Modify menu**: Smooth Mesh Preview to Polygons keeps skinning, Default Object Manipulator, Align Tool, Position
  Along Curve, Geometry to Bounding Box, Evaluate Nodes.
- **Shelves and menus**: Ctrl+Shift+click adds a menu item to the shelf, double-click a shelf button opens its option
  box, shelves wrap into rows with Maya's scroll bar; Hypershade swatch middle-drag assigns a material; option windows
  for Toggle Show/Hide and Non-Deformer History.

### Changed
- **Option boxes open with a click** (#82): the ❒ part of a menu item opens the Maya window without a hold.
- **One undo step per Maya command, no Blender redo panel** (#86 #88 #92).
- **Channel Box** (#83 #85 #87 #95 #97): Maya's Channels / Edit menus on RMB anywhere in the Channel Box, rows that fit
  the narrow dock, Maya numbers (lattice Scale, light Intensity / Color), skinCluster names, SHAPES channels, component
  mode shows the shape and CVs; RMB node submenus (Inputs / Outputs / DG Traversal).
- **Graph Editor in Maya terms** (#96): Maya channel names, joint / blend shape nodes, highlight, scroll, View / Show
  items, Maya key commands (mute, select masks, default tangents), Maya selection modifiers in the Graph Editor, Dope
  Sheet, UV Editor and Outliner.
- **Marking menus and manipulators** (#98 #99 #100): Maya's ring size, Maya's extrude manipulator, no Blender tooltips
  on manipulators, no Blender report texts in the status bar; results go to the Command Line field.
- **Views**: Maya orthographic cameras and grid in the four-view layout, hierarchy highlight, one-column RMB list.
- **Parents act like Maya** (DAG): hiding a parent hides its children, Delete / Export Selection / Isolate take the
  hierarchy.
- Greyed menu items that work elsewhere under the same name now work everywhere.

### Fixed
- The selection wire follows skinned / simulated meshes while playing (#91).
- A new cube after Delete is pCube1 again (#93).
- Paint Skin Weights option window on Blender 5.x (#90).

## [0.3.0] — 2026-10-24

A Maya parity release. Blender 4.5 LTS through 5.2.x. Quad Draw, the
edge-loop tools and the Deform menu move to 0.4.0 (#30 #31 #34).

### Changed
- **Viewport looks like Maya without a theme** (#58 #59 #61 #75 #76): kit-drawn lead green / white selection,
  Maya component colours, Maya grid, no 3D cursor in the Maya layout, Maya Move / Scale manipulator axis colours and
  dark-blue dormant wireframe; no redo panel after display / mode keys; Smooth Mesh Preview shades smooth.
- **Dock and Channel Box** (#55 #60 #78): INPUTS collapsed until clicked, Layer Editor always visible, wheel scroll;
  Maya's vertical tab strip with a dock as narrow as Maya's (Channel Box) that widens for the Attribute Editor.
- **Marking menus** (#56 #62 #74): stay inside the window, 128 → 73 greyed entries (the rest explain why), Ctrl+RMB
  convert menu on meshes.
- **Animation / render** (#66 #67 #71): Graph Editor values in centimetres, Render Current Frame through the view
  camera or Maya's persp, Maya Blinn / Phong / light decay and render size defaults.
- **Scenes and files** (#57 #63 #64 #69): Save / Don't Save / Cancel on New Scene, the Maya layout after Open, tool
  settings kept across New / Open, FBX / OBJ / Alembic / USD round trips with Maya's axes, scale and names.
- **Edit Mesh / UV** (#16 #68 #70): Connect, Merge, Symmetrize and Smooth give Maya's results; Ctrl+B and Ctrl+E on
  edges / vertices act at once and stay editable; UV Automatic / Contour Stretch from object mode.
- **Maya option windows** (#32 #33 #35): 26 more windows with Maya 2022's fields and defaults (Create Joints,
  IK Handle, Bind / Unbind / Copy / Paint Skin Weights, Blend Shape, Parent, Cut / Copy / Paste / Delete / Snap / Scale
  Keys, Connect, Circularize, Make Hole, Insert Edge Loop, Aim / Pole Vector / Scale constraints, Duplicate Special);
  Aim aims +X with world up Y like Maya; Key > Scale Keys is new.
- **Keys and selection** (#65 #72 #73): Ctrl+A switches Attribute Editor / Channel Box in every mode, UV Editor
  Alt+RMB dolly, 13 Select / Ctrl+RMB conversions (Grow / Shrink Along Loop, perimeters, To Face Path, To UVs ...),
  joint names restart at joint1, Gravity / Newton fields with Maya magnitudes; an undo-depth hint (Blender keeps 32
  steps unless you raise it).
- **UI fit and icons** (#54 #77): the menu bar folds into » at 150 % UI scale, Set Driven Key fits, 485 more Maya menu
  icons.
- Store media, marketing images and clips retaken in Blender's own theme (#41).

### Fixed — reported by users
- Maya mode failed to switch on when another add-on's Render panel module had a non-list `classes` (#79).
- Double-click edge loop select raised an error in Blender 5.1 / 5.2 (#84).
- After extruding, Q / W / E / R bring the Move manipulator back; F12 no longer leaves UV sync on for F9–F11 (#80).

### Known issues
- Menu option boxes (❒) open on press-and-hold → Option Box, not on a click (#82, 0.4.0).
- Narrow dock truncates a few labels at 125 % (#85); Channel Box spacing at 150 % (#83); redo panel over the shelf
  after Create Joints (#86); Channel Box channel-name RMB shows Blender's menu (#87).

## [0.2.1] — 2026-10-21

A bug-fix and store-compliance release. Blender 4.5 LTS through 5.2.x.

**Thank you** to everyone who used the kit in real work and reported what felt wrong — most fixes below come from
those reports (labelled `user-report` on GitHub).

### Changed — store review (extensions.blender.org, #40)
- **Nothing outside the extension changes any more** (#40, #42, #43, #46): no theme is shipped or applied, Blender
  preferences and your active keymap are never written (Maya keys are add-on keymap items that disappear when Maya mode
  or the extension is off), no app template is copied into your scripts folder, no `exec` / `eval` or import hooks
  (scripts run as Text blocks through Blender's Run Script). Disabling or removing the extension is a plain unregister.
  Recommended theme / navigation settings are listed in the README instead.
- Alt+RMB dolly works without Blender's zoom preference (#51); Maya menu items that used to write preferences open
  Blender's Preferences instead (#43).
- Store tags: User Interface only.
- **Renamed to Maya Workflow Kit**: store / display
  name "Maya Workflow Kit" (no "Blender" in the store name), repository "Maya Workflow Kit for Blender"
  (`maya-workflow-kit-for-blender`), release zip `maya-workflow-kit-<version>.zip`, default project folder
  `Documents/Maya Workflow Kit/projects/default`. Unchanged: extension id `allset` (updates keep working), package
  `src/allset`, `allset.` / `ALLSET_` prefixes, tagline. README rewritten for GitHub.

### Fixed — reported by users
- Soft Select: middle-mouse drag changes the falloff radius, soft select is off by default (#1); vertices are coloured
  by influence (#2).
- Tool Box: double-clicking a tool opens its Tool Settings (#3).
- Torn-off panels open at a size that fits their content (#4).
- Marking menus no longer close while dragging or over the Time Slider (#5).
- Channel Box: drag over value fields to select channels; one typed value goes into all of them (#6).
- Layer Editor rows, V / P boxes, toolbar icons and tabs follow Maya (#7).
- Quick Layout: Single Perspective shows the perspective view; Four View back to persp works (#8).
- F frames with the camera you look through (#9).
- Viewport panel toolbar buttons toggle on and off and all do something (#10).
- Primitives show their creation INPUTS in the Channel Box (#11) and use Maya's topology (cap fans, Subdivisions
  Caps) (#12).
- UV Editor checker toggles off again (#13).
- Material colour changes show in shaded mode (#14).
- Double-click loop selection and "pick two, select the run between" for edges / vertices / faces (#22).
- **Icons**: every shelf button, Status Line / panel toolbar glyph, Tool Box tool, Layer Editor button and Outliner
  set / camera row is redrawn after Maya 2022's icons (kit-drawn, one picture per button, sharp at 100 / 125 / 150 %);
  190 Maya menu items show icons (#23).
- **Hypershade** opens as its own window in Maya's layout: Browser, Create, Material Viewer, Graph with Maya's toolbar,
  Property Editor (#25).
- Multi-Cut works like Maya's (click / drag points, Shift snap %, Ctrl loop cut, Backspace, RMB finish) (#27); tools
  have Maya Tool Settings (#28).
- Auto Key button (#37) and key ticks on the Time Slider (#38).
- Crash when closing an editor window opened from a Maya menu within 2 s (#36).

### Fixed — found by our own audit
- Soft Select shared between object and component mode (#15); Ctrl+D in component mode duplicates the object (#17);
  Delete History works in component mode (#18); Edit menu items work in component mode (#39).
- Switching Maya → Blender leaves no empty Maya strips (#19).
- Paint Skin Weights normalizes like Maya (#20).
- Torn-off Display menu: Hide / Show work (#21).
- Status Line IPR off restores the previous shading (#24).
- One Maya visibility: h, Channel Box Visibility and display layer V agree (#26).
- Select / Lasso / Paint Selection Tool Settings have Maya's sections (#29).
- Viewport background / selection colours without the kit theme (#45), Hypershade opening (#47), top-bar test and
  dogfood session after the store changes (#48, #49, #50).
- Blender 4.5 crashed on quit with the new Tool Box vector icons (fixed before release).
- Ctrl+N (New Scene) opens a new scene in the Maya layout again, like File > New Scene (#44).
- At 125 % UI scale, opening and closing Tool Settings no longer narrows the viewport (#53).
- The viewport panel toolbar folds the groups that don't fit into a Maya-style » menu, so every button is reachable at 125 % / 150 % (#52).

## [0.2.0] — 2026-10-19

The first version prepared for extensions.blender.org. Blender 4.5 LTS (4.5.x).

### Added
- **Navigate & Select**: framing in the visible part of the view (17), Maya mesh keys and convert selection (18), edit-mode
  selection through occluded elements and pre-selection (30, 74), selection priority (76), component pick-walk and
  axis lock (39), Move / Scale manipulator with Maya pivot editing (59, 77, 94), soft select and symmetry (36, 63),
  selection masks (93), snap holds (95).
- **Hotbox & Marking Menus**: menus kept inside the view (33), whole-window drawing and RMB fidelity (52), more
  marking menus (78, 94).
- **Channel Box & Attribute Editor**: text entry with `+=` / `*=` (38), joints and pose bones (55), constraints, Set
  Driven Key (62), extrusion history tab (65, 106), default material and shading groups (100), Maya docking model with
  tear-off panels and floating windows (116).
- **Menu Sets & Shelves**: every factory shelf button in its Maya slot (109), menu hotkeys in the labels (108), honest
  greyed items with notes (54, 101), Graph Editor / Dope Sheet / UV Editor / Hypershade / Render Settings / Script
  Editor menus (104, 105), Time Slider and Range Slider (20, 56, 73), Modeling Toolkit (63), Tool Settings (106), Maya
  top area (113), tear-off menus (116).
- **Maya concepts**: Maya length units (21), Smooth Mesh Preview (15), visibility (16), Combine / Separate / Mirror /
  Boolean (63), editable extrude history (65), UV tools (66, 79), render and look-dev (67), FX scale (68), projects and
  references (69), playblast (70), sets (96), file import / export (102), rigging (57, 58, 110).
- **Option windows** with the same defaults as Maya, Save / Reset Settings and Apply (103).
- **Listing package** (117): form fields, long description, media captions, technical
  disclosure, `docs/distribution/media/` (icon, featured image, six workflow screenshots; `tools/make_listing_media.py`).

### Changed
- **Opt-in**: enabling changes nothing until you choose Maya; no automatic preference saves; the layout template holds
  no code and is removed on disable (115). Maya | Blender switch (60).
- Supported Blender is now **4.5.x** (was 4.2.0 – 5.2.x): Blender 4.2.23 fails 25 of 869 headless tests and 5.0.1
  fails 19 (layered actions, layout template dock), so the manifest offers 4.5.0 – 4.5.x only until a 5.x update (117).
- Permission reason: "Layout template, settings backup, shelves, Maya project folders"; tag Rigging added (117).
- Extension guidelines: no `sys.modules` entries, CC0 assets, no `bl_info` in the extension build (114); the
  moderation ruff command passes on the extension source (117).
- **Renamed to Allset for Maya Users**: extension id `allset`, tagline "The whole Maya
  workflow in Blender, in one install", Python package `src/allset`, operator / class prefixes `allset.` /
  `ALLSET_`, app template `Allset` (an old `MayaKit` template install is removed), keymap "Maya-style", theme
  "Studio Grey (Maya-inspired)", Help > Blender Extensions; trademark notice in the README and the preferences.

## [0.1.0] — 2026-10-16

First release (Blender 4.2+, built and tested on Blender 4.5.4 LTS).

### Added
- **Packaging**: Blender extension `maya_kit` plus a legacy add-on zip from the same source
  (`tools/build.py`); `blender --command extension validate` passes; GPL-3.0-or-later `LICENSE`;
  `tools/release_check.py` (build → validate → clean-config install + enable → screenshot set).
- **Maya keymap**: "Maya" keyconfig generated from Industry Compatible data with Maya patches, Maya selection
  modifiers, 4/5/6/7 display modes, Ctrl+G group, keymap mapping document.
- **Hold / tap keys**: X/C/V/J snapping while held, D/Insert pivot editing, B soft select, A tap, arrow pick-walk.
- **Camera and view feel**: Maya navigation preferences preset with backup/restore, ortho tumble lock,
  Shift+F/Shift+A framing in all views, view undo, Space four views, 1/2/3 smooth preview, F7–F11 component modes.
- **Layout and theme**: Maya General layout application template, Maya grey theme.
- **Channel Box and Layer Editor**: multi-object editing, viewport MMB virtual slider, Channels menu,
  display layers on collections.
- **Top UI**: Maya menu bar and menu sets, Status Line, Python command line with a `cmds` shim, Help Line.
- **Marking menus** and **hotbox / marking menu engine**: Maya radial layouts, gestures, click mode,
  in-place submenus, option boxes; Space-hold hotbox.
- **Scene concepts**: Freeze Transformations (pivot kept), Reset Transformations, Center Pivot, Delete History
  and Delete (All) by Type, Maya-style parenting (P / Shift+P), Duplicate Special / with Transform, Maya creation names
  and defaults, optional Maya units.
- **Outliner and Attribute Editor**: sidebar Outliner (DAG, shapes, rename), Attribute Editor node tabs with
  Maya template sections, Ctrl+A dock toggle, Ctrl+Shift+A / Alt+D selection keys.
- **Shelf**: Status Line + Shelf strip, Maya's standard shelves as Blender operators, user Python shelves.

### Fixed (found by the clean-install release check)
- Installing and enabling from the command line left the first GUI start on the Blender keymap.
- Installing the layout in a brand-new config did not run the template's script until a restart, so loading the layout
  dropped the Maya keymap.

### Known limitations
- Things Blender only allows in C++ (Y-up, MMB-drag on fields, gizmo extension, new region types, Outliner tree drawing,
  timeline drawing, separate pivots, MEL) — see README "Limits".
