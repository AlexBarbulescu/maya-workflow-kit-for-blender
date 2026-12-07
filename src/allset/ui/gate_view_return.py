# SPDX-License-Identifier: GPL-3.0-or-later
"""tnt: a gate button in Blender's own view looks through the view's startup camera (Maya's persp / top / front / side
panel is that camera). When the last gate goes off, restore the viewport's own perspective / orthographic view at the
startup camera's pose. This restores viewport navigation independently of camera-guide visibility. Read the current
gate state from the camera so the behavior also works after reload. Views through other cameras stay in camera view.
"""

from mathutils import Vector


def _any_on(data):
    from .panel_state import FIELD_CHART, RES_GATE, SAFE
    # Gate Mask (show_passepartout) is left out: Blender cameras have it on by default
    return bool(data.show_sensor or data.get(RES_GATE) or data.get(FIELD_CHART)
                or any(data.get(flag) for flag, _attr in SAFE.values()))


def maybe_return(space, cam):
    rv3d = space.region_3d
    if rv3d is None or cam is None or cam.type != 'CAMERA' or rv3d.view_perspective != 'CAMERA':
        return
    from ..operators import startup_cameras
    if not startup_cameras.is_startup(cam) or _any_on(cam.data):
        return
    loc, rot, _scale = cam.matrix_world.decompose()
    rv3d.view_rotation = rot
    rv3d.view_location = loc + rot @ Vector((0.0, 0.0, -rv3d.view_distance))   # view pivots in front of the camera
    rv3d.view_perspective = 'ORTHO' if cam.data.type == 'ORTHO' else 'PERSP'
