# SPDX-License-Identifier: GPL-3.0-or-later
"""UV > Automatic: projection planes, the plane of each face, shells and the "Into square" layout, bpy-free.

Planes (``PLANE_SETS``): the same planes and projection directions as Maya for 3, 4, 5, 6, 8 and 12 planes (Maya
object axes). With 3 planes a face and its back share one plane.

Plane of a face: the plane whose normal is closest to the face's normal (the polygon's own normal, not a corner
normal); on a tie the plane whose normal points most along X, then Y, then Z. Faces on the same plane that share
an edge form one shell. Fewer pieces (``optimize``) gives the same shells as Less distortion in the kit.

Layout (``layout``): the shells keep one common scale and are packed in rows (tallest first) into the smallest
square found, then scaled into 0-1 with ``spacing`` percent of it between shells.
"""

import math

FRAMES = {
    3: (
        ((0.000000, 0.000000, -1.000000), (0.000000, 1.000000, 0.000000)),
        ((1.000000, 0.000000, 0.000000), (0.000000, 0.000000, -1.000000)),
        ((1.000000, 0.000000, 0.000000), (0.000000, 1.000000, 0.000000)),
    ),
    4: (
        ((-0.333333, 0.000000, -0.942811), (0.000000, 1.000000, 0.000000)),
        ((0.666667, -0.577351, 0.471405), (-0.577351, 0.000000, 0.816497)),
        ((0.666666, 0.577350, 0.471406), (0.577351, 0.000000, -0.816497)),
        ((1.000000, 0.000000, 0.000000), (0.000000, 1.000000, 0.000000)),
    ),
    5: (
        ((0.000000, 0.000000, -1.000000), (0.000000, 1.000000, 0.000000)),
        ((0.750001, 0.433012, 0.500000), (0.433013, 0.250001, -0.866027)),
        ((0.750001, -0.433012, 0.500000), (-0.433013, 0.250001, 0.866027)),
        ((1.000000, 0.000000, 0.000000), (0.000000, -1.000000, 0.000000)),
        ((1.000000, 0.000000, 0.000000), (0.000000, 1.000000, 0.000000)),
    ),
    6: (
        ((0.000000, 0.000000, -1.000000), (0.000000, 1.000000, 0.000000)),
        ((0.000000, 0.000000, 1.000000), (0.000000, 1.000000, 0.000000)),
        ((1.000000, 0.000000, 0.000000), (0.000000, 1.000000, 0.000000)),
        ((1.000000, 0.000000, 0.000000), (0.000000, 0.000000, -1.000000)),
        ((1.000000, 0.000000, 0.000000), (0.000000, 0.000000, 1.000000)),
        ((1.000000, 0.000000, 0.000000), (0.000000, -1.000000, 0.000000)),
    ),
    8: (
        ((0.788675, -0.211326, -0.577351), (-0.211326, 0.788675, -0.577351)),
        ((0.211326, -0.788675, 0.577351), (-0.788675, 0.211326, 0.577351)),
        ((0.788675, 0.211326, 0.577351), (0.211324, 0.788675, -0.577350)),
        ((0.211324, 0.788675, 0.577350), (0.788675, 0.211326, -0.577351)),
        ((0.788675, 0.211324, -0.577350), (0.211326, 0.788675, 0.577351)),
        ((0.211326, 0.788675, -0.577351), (0.788675, 0.211324, 0.577350)),
        ((0.788675, -0.211324, 0.577350), (-0.211324, 0.788675, 0.577350)),
        ((0.211324, -0.788675, -0.577350), (-0.788675, 0.211324, -0.577350)),
    ),
    12: (
        ((0.276394, 0.447214, 0.850651), (0.447215, 0.723607, -0.525731)),
        ((0.276394, -0.447214, 0.850651), (-0.447215, 0.723607, 0.525731)),
        ((0.276394, -0.447214, -0.850651), (-0.447215, 0.723607, -0.525731)),
        ((0.276394, 0.447214, -0.850651), (0.447215, 0.723607, 0.525731)),
        ((-0.850649, 0.000000, -0.525730), (0.000000, 1.000000, 0.000000)),
        ((0.850649, 0.000000, 0.525730), (0.000000, 1.000000, 0.000000)),
        ((-0.850650, 0.000000, 0.525730), (0.000000, 1.000000, 0.000000)),
        ((0.850649, 0.000000, -0.525730), (0.000000, 1.000000, 0.000000)),
        ((1.000000, 0.000000, 0.000000), (0.000000, -0.525730, 0.850650)),
        ((1.000000, 0.000000, 0.000000), (0.000000, -0.525730, -0.850649)),
        ((1.000000, 0.000000, 0.000000), (0.000000, 0.525730, 0.850649)),
        ((1.000000, 0.000000, 0.000000), (0.000000, 0.525730, -0.850650)),
    ),
}


class PlaneSet:
    """``frames``: per plane (normal, u axis, v axis); ``order``: tie order is the table order."""

    def __init__(self, rows):
        self.frames = []
        for a, b in rows:
            a = _unit(a)
            b = _unit(_sub(b, _scale(a, _dot(a, b))))
            self.frames.append((_cross(a, b), a, b))


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _scale(a, k):
    return (a[0] * k, a[1] * k, a[2] * k)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(a):
    n = math.sqrt(_dot(a, a)) or 1.0
    return (a[0] / n, a[1] / n, a[2] / n)


PLANE_SETS = {count: PlaneSet(rows) for count, rows in FRAMES.items()}
TIE = 1e-6        # normals this close to two planes count as a tie


def face_normal(points, face):
    """The polygon's normal (sum of the cross products of its corners, so every corner counts)."""
    n = (0.0, 0.0, 0.0)
    for i, k in enumerate(face):
        p, q = points[k], points[face[(i + 1) % len(face)]]
        n = (n[0] + p[1] * q[2] - p[2] * q[1], n[1] + p[2] * q[0] - p[0] * q[2], n[2] + p[0] * q[1] - p[1] * q[0])
    return _unit(n)


def plane_of(normal, planes=6):
    frames = PLANE_SETS[planes].frames
    both = planes == 3
    dots = [abs(_dot(normal, f[0])) if both else _dot(normal, f[0]) for f in frames]
    best = max(dots)
    return next(i for i, d in enumerate(dots) if d >= best - TIE)


def assign_planes(points, faces, optimize=True, planes=6, layout=True):
    """``faces`` = lists of point indices. Returns ``[(plane, [face index, ...]), ...]``: one entry per shell, in
    the order of each shell's first face."""
    label = [plane_of(face_normal(points, f), planes) for f in faces]
    parent = list(range(len(faces)))

    def root(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    edge = {}
    for fi, f in enumerate(faces):
        for i, k in enumerate(f):
            key = (min(k, f[(i + 1) % len(f)]), max(k, f[(i + 1) % len(f)]))
            other = edge.setdefault(key, fi)
            if other != fi and label[other] == label[fi]:
                parent[root(fi)] = root(other)
    shells = {}
    for fi in range(len(faces)):
        shells.setdefault(root(fi), []).append(fi)
    return [(label[group[0]], group) for group in sorted(shells.values(), key=lambda g: g[0])]


# --- layout ---------------------------------------------------------------------------------------------------------

def bbox_of(points):
    us = [p[0] for p in points]
    vs = [p[1] for p in points]
    return min(us), min(vs), max(us), max(vs)


class Layout:
    def __init__(self, boxes, places, scale):
        self.boxes = boxes
        self.places = places          # lower left corner of each shell in the packed square (shell units)
        self.scale = scale

    def rotated(self, i):
        return False

    def transform(self, i, u, v):
        b, (x, y) = self.boxes[i], self.places[i]
        return (u - b[0] + x) * self.scale, (v - b[1] + y) * self.scale

    def bbox(self, i):
        b, (x, y) = self.boxes[i], self.places[i]
        k = self.scale
        return x * k, y * k, (x + b[2] - b[0]) * k, (y + b[3] - b[1]) * k


def _rows(sizes, order, width, gap):
    """Rows left to right, a new row when the next shell would pass ``width``. Returns (places, used w, used h)."""
    places = [None] * len(sizes)
    x = y = row_h = used_w = 0.0
    for i in order:
        w, h = sizes[i]
        if x > 0 and x + w > width:
            y += row_h + gap
            x = row_h = 0.0
        places[i] = (x, y)
        x += w + gap
        used_w = max(used_w, x - gap)
        row_h = max(row_h, h)
    return places, used_w, y + row_h


def layout(boxes, spacing=0.2):
    """Pack the shell boxes ``(u0, v0, u1, v1)`` into 0-1 at one scale with ``spacing`` percent between them."""
    boxes = [tuple(map(float, b)) for b in boxes]
    if not boxes:
        return Layout([], [], 1.0)
    sizes = [(max(b[2] - b[0], 0.0), max(b[3] - b[1], 0.0)) for b in boxes]
    order = sorted(range(len(boxes)), key=lambda i: (-sizes[i][1], -sizes[i][0], i))
    area = sum(w * h for w, h in sizes)
    widest = max(w for w, _h in sizes)
    side = max(math.sqrt(area), widest, 1e-12)
    gap = side * max(0.0, spacing) / 100.0
    best = None
    for _round in range(2):           # the gap depends on the square found: settle it once more
        best = None
        start = max(widest, math.sqrt(area))
        for k in range(40):
            width = start * (1.0 + 0.05 * k)
            places, w, h = _rows(sizes, order, width, gap)
            square = max(w, h)
            if best is None or square < best[0] - 1e-12:
                best = (square, places)
        gap = best[0] * max(0.0, spacing) / 100.0
    square, places = best
    total = square + 2 * gap
    places = [(x + gap, y + gap) for x, y in places]
    return Layout(boxes, places, 1.0 / total if total > 1e-12 else 1.0)
