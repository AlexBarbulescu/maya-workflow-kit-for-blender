# SPDX-License-Identifier: GPL-3.0-or-later
"""Modeling nodes on a scaled object, like Maya: Extrude (faces, edges), Duplicate Face / Extract and Circularize take
their lengths (Thickness, Offset, Local Translate, Radial / Normal Offset) in world units and their directions from
the world shape, so a node on a scaled object gives the same mesh as on the same object with its scale frozen.

The node runs on the mesh in its world shape: its points times the object's 3 x 3 transform ``A`` (with one more
mirror in X for a mirroring transform, so faces keep their winding), and sees the object as ``V`` = world matrix x
A^-1 (only a move, a turn and maybe a mirror). An object without scale (rotation, mirroring by -1) needs nothing:
``frame`` gives None there and the node runs as before."""

from contextlib import contextmanager

from mathutils import Matrix, Vector

ZERO = 1e-12


def frame(matrix_world):
    """(A, V) for an object with world matrix ``matrix_world``: A = 3 x 3 into the world shape, V = the 4 x 4 the node
    sees as the object's matrix. None when the transform has no scale (or is flat)."""
    m = matrix_world.to_3x3()
    det = m.determinant()
    if abs(det) <= ZERO:
        return None
    g = m.transposed() @ m
    if all(abs(g[i][j] - (1.0 if i == j else 0.0)) <= 1e-6 for i in range(3) for j in range(3)):
        return None
    a = m @ Matrix.Diagonal((-1.0, 1.0, 1.0)) if det < 0.0 else m.copy()
    v = matrix_world @ a.inverted().to_4x4()
    return a, v


def same(a, b):
    """Two ``frame`` A matrices (or None) are the same transform."""
    if a is None or b is None:
        return a is None and b is None
    return all(abs(a[i][j] - b[i][j]) <= 1e-7 * max(1.0, abs(a[i][j])) for i in range(3) for j in range(3))


def to_shape(bm, a):
    bm.transform(a.to_4x4())
    bm.normal_update()


def from_shape(bm, a):
    bm.transform(a.inverted().to_4x4())
    bm.normal_update()


def direction(a, d):
    """A mesh-space direction (or a tuple of them) in the world-shape space, unit length."""
    if isinstance(d, (tuple, list)):
        return type(d)(direction(a, x) for x in d)
    w = a @ Vector(d)
    return w.normalized() if w.length > ZERO else w


def normal(a, n):
    """A mesh-space surface normal in the world-shape space (inverse transpose), unit length."""
    w = a.inverted().transposed() @ Vector(n)
    return w.normalized() if w.length > ZERO else w


class Shaped:
    """``ob`` as a node sees it while it runs on the world shape: ``matrix_world`` = V, everything else from ``ob``."""

    def __init__(self, ob, matrix):
        self._ob = ob
        self.matrix_world = matrix

    def __getattr__(self, name):
        return getattr(self._ob, name)


@contextmanager
def applied(bm, ob):
    """Run a node on ``bm`` (``ob``'s mesh) in its world shape; yields the object the node should see."""
    f = frame(ob.matrix_world) if ob is not None else None
    if f is None:
        yield ob
        return
    a, v = f
    to_shape(bm, a)
    try:
        yield Shaped(ob, v)
    finally:
        from_shape(bm, a)


def wrap(build, takes_object):
    """A spec ``build`` that runs on the world shape; it is called with ``ob`` (the object it sees) only when
    ``takes_object``."""
    def shaped_build(bm, params, unit, ob=None):
        with applied(bm, ob) as seen:
            return build(bm, params, unit, ob=seen) if takes_object else build(bm, params, unit)
    shaped_build.__wrapped__ = build
    return shaped_build
