"""New surfaces made from an outline or from two faces: a curved panel with a thickness, such as a windscreen, and a loft."""
from dataclasses import replace

import numpy as np

from .heal import _plate, _rims, _skin
from .model import Model, _compact, both_faces, face_geometry, mirror_faces, reflect

SIDES = {"both": "Half to each side of the outline", "in": "Inward from the outline", "out": "Outward from the outline"}


def _dense(P, smooth, count=72):
    """A closed outline with points at even steps, its own among them unless it is made a smooth curve."""
    P = P[np.linalg.norm(P - np.roll(P, 1, 0), axis=1) > 1e-9 * max(np.ptp(P, axis=0).max(), 1e-300)]
    if len(P) < 3:
        raise ValueError("This outline needs at least three points")
    R = np.vstack([P, P[:1]])
    d = np.linalg.norm(np.diff(R, axis=0), axis=1)
    if smooth:
        from scipy.interpolate import CubicSpline
        s = np.r_[0, np.cumsum(d)]
        return CubicSpline(s, R, bc_type="periodic")(np.linspace(0, s[-1], max(count, len(P)), endpoint=False))
    step = d.sum() / count
    return np.vstack([a + np.linspace(0, 1, max(1, round(k / step)), endpoint=False)[:, None] * (b - a) for a, b, k in zip(R, R[1:], d)])


def _even(m, P):
    """The outline made the same on both sides where it crosses the middle of a symmetrical model: its larger half, mirrored."""
    if m.mirror is None:
        return P, False
    n = np.asarray(m.mirror[:3])
    h, tol = P @ n - m.mirror[3], .01 * np.ptp(P, axis=0).max()
    if h.min() > -tol or h.max() < tol:
        return P, bool(abs(h).max() > tol)             # on one side: the other side gets its own
    s = 1 if h.max() >= -h.min() else -1
    h, out = np.where(np.abs(h) < 1e-3 * tol, 0, s * h), []
    for a, b, x, y in zip(P, np.roll(P, -1, 0), h, np.roll(h, -1)):
        if x > 0:
            out.append(a)
        if (x > 0) != (y > 0):
            out.append(a + (b - a) * x / (x - y))
    out = np.array(out)
    mid = np.nonzero(np.abs(out @ n - m.mirror[3]) < 2e-3 * tol)[0]
    if len(mid) != 2:
        raise ValueError("The outline crosses the middle of the model more than twice. Draw one half only, or turn symmetry off")
    out = np.roll(out, -mid[0], 0)                     # from the middle, round one side, and back to the middle
    if mid[1] - mid[0] == 1:
        out = np.roll(out, -1, 0)
    return np.vstack([out, reflect(m.mirror, out[-2:0:-1])]), False


def cover(m: Model, P, up, thick, bulge=0.0, side="both", smooth=False):
    """(model, faces): a panel whose rim is the outline P in space, added as a closed part of its own.

    It is bent as little as possible between the points of its rim, so it follows a curved frame. up: roughly the way out.
    bulge: how much further out its middle lies. thick: its thickness, and side: where that lies from the outline."""
    if thick <= 0:
        raise ValueError("The panel needs a thickness above 0")
    P, twin = _even(m, np.asarray(P, float))
    P = _dense(P, smooth)
    if np.cross(P - P.mean(0), np.roll(P, -1, 0) - P.mean(0)).sum(0) @ np.asarray(up, float) < 0:
        P = P[::-1]
    X, T = _skin(P, None, np.arange(len(P)), "follow", bulge)
    Y = np.vstack([P, X])
    low, W = _plate(Y, T, len(P), thick)
    move = (low - Y) * {"both": -.5, "in": 0.0, "out": -1.0}[side]
    V, F = np.vstack([Y + move, low + move]), np.vstack([T, W])
    if twin:
        F = np.vstack([F, F[:, ::-1] + len(V)])
        V = np.vstack([V, reflect(m.mirror, V)])
    mid = m.V[m.F].mean(1)
    near = int(np.argmin(np.linalg.norm(mid - P.mean(0), axis=1)))
    src = np.r_[np.arange(len(m.F)), np.full(len(F), near)]
    new = _compact(m, np.vstack([m.V, V]), np.vstack([m.F, F + len(m.V)]), src, np.r_[m.locked, np.zeros(len(V), bool)])
    new.tags[len(m.F):] = -1
    return new, len(m.F) + np.arange(len(F))


def _ring(P, count):
    """Points at even steps along a closed line, and how far along it each of its own points lies, from 0 to 1."""
    R = np.vstack([P, P[:1]])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(R, axis=0), axis=1))] / np.linalg.norm(np.diff(R, axis=0), axis=1).sum()
    t = np.arange(count) / count
    return np.stack([np.interp(t, s, R[:, k]) for k in range(3)], 1), s[:-1]


def _strip(a, sa, b, sb):
    """Triangles between two closed lines of nodes that run the same way, each with its places along the line from 0 to 1."""
    i = j = 0
    n, k, out = len(a), len(b), []
    sa, sb = np.r_[sa, 1.0], np.r_[sb, 1.0]
    while i < n or j < k:
        if j >= k or i < n and sa[i + 1] <= sb[j + 1]:
            out.append((a[i], a[(i + 1) % n], b[j % k]))
            i += 1
        else:
            out.append((a[i % n], b[(j + 1) % k], b[j]))
            j += 1
    return out


def loft(m: Model, faces, smooth=True):
    """Join two separate areas of chosen faces by a skin between their rims, in place of the faces.

    smooth: it leaves each area square to it and bends across. Otherwise it goes straight. On a symmetrical model the other side gets the same."""
    faces, twin = np.unique(np.asarray(faces, int)), None
    if m.cad:
        m = m.edited()
    if m.mirror is not None:
        t = mirror_faces(m, faces)
        if not np.isin(t, faces).any():
            twin = t
        elif not np.array_equal(t, faces):
            raise ValueError("The two areas and their mirror images overlap. Choose them apart from the middle, or turn symmetry off")
    new = _loft(m, faces, smooth)
    if twin is None:
        return new
    at = np.cumsum(~np.isin(np.arange(len(m.F)), faces)) - 1       # the faces that stay come first, in order
    return _loft(new, at[twin], smooth)


def _loft(m, faces, smooth):
    gone = np.zeros(len(m.F), bool)
    gone[faces] = True
    loops, left = _rims(m.F, gone)
    loops = [q for q, touched in loops if touched]
    if len(loops) != 2 or left:
        raise ValueError("Choose two separate areas of faces, without holes in them, to loft between")
    A, B = loops[0], loops[1][::-1]
    count = max(24, min(200, max(len(A), len(B))))
    out = []
    for q in loops:                                    # the way out of each area, and how large it is
        P = m.V[q] - m.V[q].mean(0)
        n = np.cross(P, np.roll(P, -1, 0)).sum(0) / 2
        out.append(n / max(np.linalg.norm(n), 1e-300))
    Ra = _ring(m.V[A], count)[0]
    best = min(range(len(B)), key=lambda j: ((_ring(np.roll(m.V[B], -j, 0), 24)[0] - _ring(m.V[A], 24)[0]) ** 2).sum())
    B = np.roll(B, -best)
    Rb, sb = _ring(m.V[B], count)
    sa = _ring(m.V[A], count)[1]
    V, F, s = [m.V], [], np.arange(count) / count
    if smooth:
        far = np.linalg.norm(m.V[A].mean(0) - m.V[B].mean(0))
        last, sl = A, sa
        for i, t in enumerate(np.linspace(0, 1, 26)[1:-1]):
            h = 2 * t ** 3 - 3 * t ** 2 + 1, t ** 3 - 2 * t ** 2 + t, 3 * t ** 2 - 2 * t ** 3, t ** 3 - t ** 2
            V.append(h[0] * Ra + h[1] * far * out[0] + h[2] * Rb - h[3] * far * out[1])
            ids = len(m.V) + i * count + np.arange(count)
            F += _strip(last, sl, ids, s)
            last, sl = ids, s
        F += _strip(last, sl, B, sb)
    else:
        F = _strip(A, sa, B, sb)
    V, F, keep = np.vstack(V), np.array(F), np.nonzero(~gone)[0]
    beside = keep[np.isin(m.F[keep], A).any(1)]
    src = np.r_[keep, np.full(len(F), beside[0])]
    return _compact(m, V, np.vstack([m.F[keep], F]), src, np.r_[m.locked, np.zeros(len(V) - len(m.V), bool)])
