# Release notes 0.27.1 (GitHub release)

Text for the GitHub release of v0.27.1. Full list: the 0.27.1 section of `CHANGELOG.md`.

---

**0.27.1 — UV Editor, Hypergraph and hidden skeletons** (Blender 5.2 LTS and 5.3)

Hello everyone. This version is the reports that came in after 0.27.0: the UV Editor's drag selection, snap keys and
framing, the Hypergraph's zoom, keys and hidden nodes, and a few things on macOS and Linux. While fixing them we
checked the same features in their other modes and editors and fixed what we found there too. Thank you for every
report behind them.

Install it over 0.27.0 (or 0.8.0 – 0.26.0) as usual; shelves, hotkeys, scenes and the kit's settings are kept.
(Removing the kit before installing deletes them: use Export Settings first.)
Supported: Blender 5.2 LTS and 5.3. Other versions are not tested: the extension still installs on Blender 5.0 and
5.1, but they may have problems. For Blender 4.5 LTS keep using 0.6.2.

## UV Editor

- **Drag selection after C or D (#602):** C and D over the UV Editor no longer switch Blender's tool, so a drag
  still selects. C and D switch no tool in curve edit and the paint modes either (#612).
- **UVs in object mode (#603):** the selected meshes' UVs are drawn at full strength, and right-click works there.
- **Shift+RMB edge and vertex marking menus (#604)** with the UV Editor tool list below, like Maya.
- **UV Statistics □ (#604):** turn the counts off one by one and add the percentage of used UV space.
- **X / V / J snap the UVs while held (#611)**, and **A / F frame the UVs on screen (#613)**, also in object mode.

## Hypergraph and skeletons

- **Zoom (#606, #619):** Alt+LMB+MMB zooms whichever button goes down first; the zoom follows left / right movement at
  a gentler speed and Blender's Invert Zoom setting.
- **Keys over the graph (#607, #615, #617):** the 3D View's object keys, Q / W / E / R, Ctrl+T, the Space hold,
  Ctrl+C and [ / ] for the graph's own zoom history.
- **Hidden objects (#608, #620):** a hidden object picked in the graph counts as selected, and a middle-mouse drag
  parents the whole selection, hidden nodes included.
- **Hidden skeletons (#616, #625, #626):** Ctrl+H on a skeleton in Object Mode hides its root joint, like Maya, so its
  joints can still be picked; showing a joint brings the joints below it back; Delete deletes joints picked in the
  viewport with the joints below them.

## Viewport, menus and other systems

- **Show > Lights off keeps the lighting (#605)** in Material Preview and Rendered views lit by the scene lights.
- **Mirror (#600):** Mirror Plane Rotate with rotate rings on the manipulator, and In-View Editor choice rows like
  Maya.
- **Move manipulator (#601):** no axis line in the other drags either (C, snap buttons, Ctrl, Shift, middle drag, X /
  J in front / side / top views).
- **macOS and Linux (#609, #627):** Ctrl+Shift+click adds a menu item to the shelf and Shift / Ctrl+click opens its
  option box, in the menu bar and the hotbox. Alt+LMB tumbles with Emulate 3 Button Mouse on, as on Windows
  (#629).

## Contributors

No pull requests were merged or ported in this version.

## Thank you

Thank you, truly. Every fix in this version started with someone who took the time to report a problem, and the kit
only gets closer to Maya because you tell us where it falls short. Thank you, every one of you:

- @psokk: UV drag selection after C / D (#602) and UVs in object mode (#603).
- @Sddtx: the UV Editor's edge / vertex menus, UV area border and used UV space (#604).
- @andych56: Show > Lights and the 8 key (#605).
- @Nichosen: the Hypergraph's zoom (#606), its hotkeys (#607) and picking hidden objects (#608).
- @lucafrancescoorlandi: Ctrl+Shift+click and the option box on macOS / Linux, with a proposed fix (#609).
- @GUYVERZERO: the Mirror options (#600).
- @envwarby: the axis line during a move (#601), and for trying the UV Editor snap keys with their own hotkeys
  (#611).

There is still a lot to improve, and your reports are what move it forward. Please keep telling us what breaks or
feels off in real work: an issue or a Discussion post is always welcome, and every one is read with thanks.
