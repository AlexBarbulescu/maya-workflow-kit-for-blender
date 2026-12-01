"""#585 #586 #587: a Ctrl+right-click flick (released before the menu is drawn, the pointer moving along the stroke)
runs only the item of one of the eight directions, like Maya: To Edges, Grow, To UVs, To Edge Loop, To Faces,
To Edge Ring, To Vertices, Shrink.
- However quick it is (#586): a flick released 40 ms after the press still converts.
- A flick down that ends on the list under the ring converts to faces, never a list row (#585).
- A small hook at the end of a flick left is still To Vertices, not To Vertex Perimeter (#587); a real second stroke
  of a zig-zag mark still picks in the submenu.
- A pointer that jumps and is released at once still runs nothing. Engine only."""

import math
from importlib import import_module

import kit

engine = import_module(kit.MODULE + ".marking.engine")
mm = import_module(kit.MODULE + ".marking.menus")

B = (0.0, 0.0, 1400.0, 1200.0)
O = (700.0, 600.0)
P = engine.Params()
WANT = {"N": "To Edges", "NE": "Grow", "E": "To UVs", "SE": "To Edge Loop", "S": "To Faces", "SW": "To Edge Ring",
        "W": "To Vertices", "NW": "Shrink"}
# Maya's eight directions: wide N / S sectors, narrow E / W ones (the boxes' centres)
WOBBLE = {k: ((-15, 0, 15) if k in ("N", "S") else (-5, 0, 5)) for k in WANT}
ANGLE = {"E": 0, "NE": 45, "N": 90, "NW": 135, "W": 180, "SW": 225, "S": 270, "SE": 315}   # y up


def _session():
    return engine.Session(mm.CTRL_CONVERT, O, 100.0, lambda text: 7.0 * len(text), None, None, B)


def _flick(points, held, steps=None):
    """A stroke through ``points`` (offsets from the press), the pointer moving evenly, released at ``held`` s."""
    s = _session()
    path = []
    prev = (0.0, 0.0)
    for p in points:
        n = steps or max(2, int(math.hypot(p[0] - prev[0], p[1] - prev[1]) // 12))
        path += [(prev[0] + (p[0] - prev[0]) * k / n, prev[1] + (p[1] - prev[1]) * k / n) for k in range(1, n + 1)]
        prev = p
    for i, (dx, dy) in enumerate(path[:-1], 1):
        s.move(O[0] + dx, O[1] + dy, 100.0 + held * i / len(path))
    dx, dy = path[-1]
    return s, s.release(O[0] + dx, O[1] + dy, 100.0 + held)


def _ray(way, length, wobble=0.0):
    a = math.radians(ANGLE[way] + wobble)
    return (length * math.cos(a), length * math.sin(a))


def _label(res):
    return res[1].label if res is not None and res[0] == "RUN" else res


def test_every_direction_converts_however_quick():
    for way, want in WANT.items():
        for length in (25, 60, 120, 220):
            for held in (0.04, 0.07, 0.095, 0.13):
                for wobble in WOBBLE[way]:
                    _s, res = _flick([_ray(way, length, wobble)], held)
                    assert _label(res) == want, (way, length, held, wobble, _label(res))


def test_a_flick_down_onto_the_list_converts_to_faces():
    s = _session()
    rows = [it for it in s.layout.items if it.kind == "list" and it.sub is None and it.enabled]
    assert rows
    for row in rows:
        r = row.rect
        end = ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)
        if abs(math.degrees(math.atan2(end[1], end[0])) + 90) > 20:
            continue     # rows far to the side of straight down
        for held in (0.06, 0.12, 0.14):
            _s, res = _flick([end], held)
            assert _label(res) == "To Faces", (row.label, held, _label(res))


def test_a_hook_at_the_end_of_a_flick_left_is_still_to_vertices():
    s = _session()
    r = s.layout.radial["W"].rect
    cx = (r[0] + r[2]) / 2
    for over in (10, 30, 50):
        for hook in (-25, -12, 12, 25):
            end = (cx - over, hook)
            _s, res = _flick([(cx - over * 0.5, 0), end], 0.08)
            assert _label(res) == "To Vertices", (over, hook, _label(res))


def test_a_zig_zag_mark_still_picks_in_the_submenu():
    s = _session()
    r = s.layout.radial["W"].rect
    corner = ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)
    second = P.radius * 1.3 / math.sqrt(2)
    _s, res = _flick([corner, (corner[0] - second, corner[1] + second)], 0.12)
    assert _label(res) == "To Vertex Perimeter", _label(res)


def test_a_jump_released_at_once_runs_nothing():
    s = _session()
    s.move(O[0] - 120, O[1], 100.02)
    assert s.release(O[0] - 120, O[1], 100.05) == ("CANCEL", None, False)


def test_a_drawn_menu_still_reaches_the_list():
    s = _session()
    row = next(it for it in s.layout.items if it.label == "To Shell")
    r = row.rect
    end = (O[0] + (r[0] + r[2]) / 2, O[1] + (r[1] + r[3]) / 2)
    s.move(O[0] + 30, O[1], 100.05)
    s.move(O[0] + 60, O[1] - 40, 100.1)
    s.move(*end, 100.2)
    assert s.visible(100.2)
    assert _label(s.release(*end, 100.25)) == "To Shell"
