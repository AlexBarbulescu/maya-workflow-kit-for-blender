# Custom pivot editing

With a mesh selected in Object Mode or mesh Edit Mode (or curve / surface CVs or
lattice points in Edit Mode), tap **D** or **Insert** to enter custom pivot editing. Tap either key again to finish. Holding **D**
and using the mouse keeps the existing temporary workflow: releasing **D** exits.
A tap is an unused press shorter than 0.3 seconds.
Choosing a transform tool (**Q / W / E / R**) also finishes a tapped pivot edit.

The pivot is edited with the Move, Rotate or Scale tool, like Maya (with the
Select tool **D / Insert** do nothing, in Object Mode and in mesh Edit Mode).
In mesh Edit Mode the tool stays and its
manipulator shows the pivot handles: the arrows, planes and centre move the
pivot, the small rings turn its axes, and the components stay where they are.
Clicking empty space puts the pivot back on the centre of the selection with
world axes.

While editing, click a visible vertex, edge or face to place and align the pivot,
on the selected objects or on any other visible mesh (the pre-selection highlight
shows the component under the mouse; the selection never changes).
Vertices use their exact position, edges their midpoint, and faces their median
centre. Vertex and edge hits take priority near their screen positions.
The manipulator handles retain priority on their own pixels. Press and drag to
slide the pivot over the meshes under the mouse: it sits on a vertex, on the
closest point of an edge or on the point of a face, taking that component's
orientation (with **Shift** the orientation stays); one undo step takes the
whole slide back.

The pivot orientation rings show their front halves only, and the arrows, plane
handles and centre win where they cross a ring, so grabbing the pivot does not
turn it by accident.

- **Click:** position and orientation, respecting Snap Pivot Position/Orientation.
- **Shift-click:** position only.
- **Ctrl-click:** orientation only.
- **Ctrl+Shift-click:** aim the active manipulator axis at the component.

Mesh Edit Mode temporarily enables vertex, edge and face picking together and
restores the original selection mode and selection on exit. Picking leaves the selected
components and world geometry intact. The resulting custom pivot remains available for transforms.
Object Mode preserves transform channels, world geometry and child positions.

The picked orientation is shared by **Move (W)** and **Rotate (E)**. With Rotate
active in Object Mode, **D / Insert** temporarily shows the pivot move/orientation
handles so the rotation rings do not intercept component picks. Finishing pivot
editing restores the normal Rotate rings at the picked pivot, using its new axes.
In mesh Edit Mode, Rotate and Scale also show the pivot move/orientation handles
while editing, and the tool stays when editing ends.

## Curve and surface CVs, lattice points

**D / Insert** edit the pivot of selected curve CVs, surface CVs and lattice points
the same way as mesh components: the Move / Rotate / Scale tool stays, its handles
move and turn the pivot, and the points stay where they are. Afterwards Rotate and
Scale turn and scale the points about the placed pivot, a Move drag takes it
along, and a new selection drops it. A click on a vertex, edge or face of a visible
mesh places the pivot there; a click on the CVs, the curves, the lattice or empty
space changes neither the pivot nor the selection, like Maya.

## Undo

Each component pivot edit is one undo step, like Maya's: a drag of the pivot
handles, a component pick (or slide) and Reset Pivot. **Ctrl+Z** puts the pivot
back where it was and **Shift+Z** brings it forward again.

## UV Editor

With the UV Editor's Move, Rotate or Scale tool, hold **D** (or tap it, or press
**Insert**, to toggle) to edit the UV manipulator's pivot. The Move handles show at
the pivot whichever tool is active: the U and V arrows drag it along U or V, the
centre square drags it freely, and the UVs stay. Hold **X** (before or during the
drag) to put the pivot on the UV grid point nearest the mouse. With the centre square,
hold **V** to put the pivot on the nearest UV; the U and V arrows ignore **V**, and
**J** doesn't change a pivot drag, like Maya. Tap **D** / **Insert** again, or
click away from the manipulator, to finish; that click selects as usual.

The placed pivot is the UV Editor's 2D cursor with the Pivot Point set to the 2D
cursor. The manipulator sits on it, Rotate and Scale turn and scale the UVs about
it, a Move drag of the UVs takes it along, and a new UV selection drops it (the
manipulator goes back to the selection's centre). Each pivot drag is one undo
step, and Ctrl+Z after a Move drag takes the UVs and the pivot back together. With
the Select tool **D** and **Insert** do nothing.

## The component pivot follows the components

Like Maya with Pin Component Pivot off, a placed component pivot moves with the
components: drag them with the Move manipulator (soft selection included) and
the pivot moves by the same amount, so it keeps its offset. Rotate and Scale turn
and scale the components about the pivot and leave it in place, and a typed move
leaves it too. Undo and Redo take the pivot back and forward together with the
move. With Pin Component Pivot on, the pivot stays where it is; with it off, a
new selection drops the custom pivot.

In Object Mode, the pivot orientation rings and move arrows use the same custom
frame. Dragging a ring rotates the arrows immediately, including after a component
has aligned the pivot. Repeated rotations accumulate from the displayed axes;
releasing the mouse keeps the last preview. **Esc / right-click** cancels the drag
and restores its initial frame. Object channels, mesh geometry and children stay
fixed throughout the gesture. **J** step snapping and numeric angle entry in
degrees are supported while rotating the pivot.

Hold **J** before or during a pivot handle drag to enable discrete steps; release
**J** during the drag to return to free movement. Translation steps are one scene
length unit along the pivot axes, relative to the starting pivot (or absolute
world steps when Move Absolute is selected). Rotation uses the configured angular
increment. The temporary J state preserves the previous snap preferences. Cursor
dragging in mesh component pivot editing also supports J translation steps.

The component frame is Maya's: X along the surface normal, Y along an edge (an
edge's own direction, a face's first edge, a vertex's first edge) and Z = X x Y.
It stays right-handed under nonuniform object scale.

This follows Autodesk Maya 2026's documented D/Insert workflow and modifier clicks:

- [Activate custom pivot editing](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Basics/files/GUID-6BCE41D8-07CB-4A99-99CD-1D3986896157.htm)
- [Change the pivot point](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Basics/files/GUID-150B390E-840B-4FE3-B8E9-8DEBCE7CEC97.htm)
