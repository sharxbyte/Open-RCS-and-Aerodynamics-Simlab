"""Deleting part of a model and closing the skin over the hole it leaves, such as where landing gear stuck out.

It works on meshes that are not closed too: a skin of single sheets with structure inside. Each hole is closed by itself.
Where its rim can be laid flat without crossing itself, the new skin is a height over that plane, bent as little as possible
(a thin plate) through the rim and the skin round it, so that it carries on the curve of the body. Any other rim gets the
triangles of least area, or a fan to its middle if it is very long.
"""
from dataclasses import replace

import numpy as np

from .model import Model, Surface, _adjacency, _compact, _side, face_geometry, mirror_half, pieces

HOLES = {"follow": "Close them, following the shape round them", "flat": "Close them straight across", "open": "Leave them open"}
INSIDE = {"leave": "Leave the inside as it is", "thick": "Give the new skin a thickness", "solid": "Make it solid: remove the parts inside behind it"}
SEEN = .05                            # share of the directions in front of a face that must be free for it to count as outside
SCRAP = .02                           # pieces cut off by deleting that are smaller than this share of what is deleted go with it
MOST = 800                            # new nodes inside one closed hole
RAYS = 48
BENDS = np.radians([12, 6])            # largest angle between faces of one skin. Bevelled edges join gear and skin at the usual 30 degrees


# ---------------------------------------------------------------- what is outside

def exposure(s: Surface, faces):
    """Share of the directions in front of each face that lead away from the model. Faces of an open model have two fronts."""
    k = np.arange(RAYS) + .5
    z, a = 1 - 2 * k / RAYS, np.pi * (1 + 5 ** .5) * k
    D = np.stack([np.sqrt(1 - z * z) * np.cos(a), np.sqrt(1 - z * z) * np.sin(a), z], 1)
    faces = np.asarray(faces, int)
    c, n = s.t[faces].mean(1), s.n[faces]
    free, of = np.zeros((2, len(faces))), np.zeros((2, len(faces)))
    for d in D:
        x = n @ d
        for side in (0, 1) if s.open else (0,):
            i = np.nonzero((x if side == 0 else -x) > .1)[0]
            if len(i):
                away = n[i] * (1 if side == 0 else -1) * 2e-5 * s.size
                free[side, i] += s.hit(c[i] + away, d) < 0
                of[side, i] += 1
    return (free / np.maximum(of, 1)).max(0)


def _joined(F, ids):
    """A number for each of these faces, the same for those joined over shared edges among them."""
    import scipy.sparse as sp
    f = F[ids]
    e = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1)
    k = np.unique(e[:, 0] * (int(F.max()) + 1) + e[:, 1], return_inverse=True)[1].reshape(-1)
    n = len(ids)
    g = sp.coo_matrix((np.ones(len(k)), (np.tile(np.arange(n), 3), n + k)), (n + k.max() + 1,) * 2)
    return sp.csgraph.connected_components(g, directed=False)[1][:n]


def _flood(F, start, allowed):
    """Faces reached from some faces over shared edges, through allowed faces only."""
    ids = np.nonzero(allowed | start)[0]
    lab = _joined(F, ids)
    out = np.zeros(len(F), bool)
    out[ids[np.isin(lab, np.unique(lab[start[ids]]))]] = True
    return out


def hidden_sides(m: Model, chosen, column):
    """The chosen faces, with the sides of the same parts that could not be seen when the box was drawn.

    column: every face in the box, however deep. Structure inside the body stays: only what can be seen from somewhere
    outside is taken, and small loose parts between the chosen ones that would be left hanging outside the new skin."""
    chosen, column = np.unique(np.asarray(chosen, int)), np.unique(np.asarray(column, int))
    start, on = np.zeros(len(m.F), bool), np.zeros(len(m.F), bool)
    start[chosen] = True
    rest = np.setdiff1d(column, chosen)
    if not len(chosen) or not len(rest):
        return chosen
    on[rest] = exposure(Surface(m), rest) > SEEN
    got = _flood(m.F, start, on)
    if got.all():
        return np.nonzero(got)[0]
    lab, area = pieces(m), face_geometry(m.V, m.F)[2]
    rest = np.nonzero(~got & np.isin(lab, np.unique(lab[got])))[0]
    if len(rest):                                      # scraps left in crevices, cut off from everything else
        part = _joined(m.F, rest)
        small = np.bincount(part, area[rest]) < SCRAP * area[got].sum()
        got[rest[small[part]]] = True
    if got.all():
        return np.nonzero(got)[0]
    X = m.V[m.F[chosen]].reshape(-1, 3)
    lo, hi, tol = X.min(0), X.max(0), 1e-6 * m.size()
    fits = np.zeros(len(m.F), bool)
    fits[column] = True
    fits &= ((m.V >= lo - tol) & (m.V <= hi + tol)).all(1)[m.F].all(1) & ~got
    n = np.bincount(lab)
    loose = np.nonzero((np.bincount(lab, fits, len(n)) == n) & (n > 0))[0]
    if len(loose):
        try:
            new, info = delete(replace(m, mirror=None), np.nonzero(got)[0])
        except ValueError:
            return np.nonzero(got)[0]
        old = np.nonzero(~got)[0]                      # kept faces come first and in order
        i = np.nonzero(np.isin(lab[old], loose))[0]
        x = exposure(Surface(new), i)
        w = np.bincount(lab[old[i]], x, len(n)) / np.maximum(np.bincount(lab[old[i]], minlength=len(n)), 1)
        got |= np.isin(lab, loose[w[loose] > SEEN])
    return np.nonzero(got)[0]


# ---------------------------------------------------------------- a box drawn on the view

def _before(s, h, o, d, far):
    """Whether the face that each ray hits lies nearer than a distance."""
    with np.errstate(divide="ignore", invalid="ignore"):
        r = ((s.t[h, 0] - o) * s.n[h]).sum(1) / (d * s.n[h]).sum(1)
    return (h >= 0) & np.isfinite(r) & (r < far)


class Box:
    """An outline drawn on a view, as the space it covers. It holds on its own once the view has turned.

    A: the view's 4 x 4 projection. loop: the outline, from -1 to 1 across the view and up it. deep: take hidden faces too."""

    def __init__(self, A, loop, deep=False):
        self.A, self.deep = np.asarray(A, float), deep
        loop = np.asarray(loop, float)
        self.loop = loop[np.unique(np.linspace(0, len(loop) - 1, min(len(loop), 72)).astype(int))]
        self.size = float(np.linalg.norm(np.ptp(self.loop, axis=0)))

    def at(self, P):
        """Places on the view, and which points are in front of it."""
        q = np.c_[P, np.ones(len(P))] @ self.A.T
        ok = q[:, 3] > 0
        return q[:, :2] / np.where(ok, q[:, 3], 1)[:, None], ok

    def holds(self, P):
        """Which points lie in it."""
        from .openings import inside
        x, ok = self.at(P)
        i = np.nonzero(ok & (x >= self.loop.min(0)).all(1) & (x <= self.loop.max(0)).all(1))[0]
        return i[np.concatenate([inside(self.loop, x[i[k:k + 50_000]]) for k in range(0, len(i), 50_000)])] if len(i) else i

    def faces(self, m):
        """(faces chosen, every face it covers however deep), by their middles."""
        s = Surface(m)
        c = s.t.mean(1)
        all_ = i = self.holds(c)
        if self.deep or not len(i):
            return i, all_
        o, d, back = self.sight(c[i], s.size)
        front = np.ones(len(i), bool) if s.open else (d * s.n[i]).sum(1) < 0
        i, o, d, back = i[front], o[front], d[front], back[front]
        h = s.hit(o, d)
        return i[~_before(s, h, o, d, back - 1e-3 * s.size)], all_

    def sight(self, P, size):
        """The line of sight to each point: (start, direction, distance to the point)."""
        eye = np.linalg.svd(self.A[[0, 1, 3]])[2][3]   # the point that the view sees everything from, or a direction
        if abs(eye[3]) > 1e-9:
            o = np.tile(eye[:3] / eye[3], (len(P), 1))
            far = np.linalg.norm(P - o, axis=1)
            return o, (P - o) / np.maximum(far, 1e-300)[:, None], far
        d = eye[:3] * np.sign(self.A[2, :3] @ eye[:3]) / np.linalg.norm(eye[:3])
        return P - 2 * size * d, np.tile(d, (len(P), 1)), np.full(len(P), 2 * size)

    def over_skin(self, m):
        """Whether the model shows behind most of the outline, so that the box lies on it and not beside it."""
        s, B, hits, n = Surface(m), self.A, 0, 48
        R = np.vstack([self.loop, self.loop[:1]])
        far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(R, axis=0), axis=1))]
        t = np.linspace(0, far[-1], n, endpoint=False)
        eye = np.linalg.svd(B[[0, 1, 3]])[2][3]
        for x, y in np.stack([np.interp(t, far, R[:, k]) for k in (0, 1)], 1):
            a, b = B[0] - x * B[3], B[1] - y * B[3]     # the two planes that meet in the line of sight
            d = np.cross(a[:3], b[:3])
            d *= np.sign((B[3, :3] if abs(eye[3]) > 1e-9 else B[2, :3]) @ d) / np.linalg.norm(d)
            o = eye[:3] / eye[3] if abs(eye[3]) > 1e-9 else np.linalg.lstsq(np.array([a[:3], b[:3]]), -np.array([a[3], b[3]]), rcond=None)[0] + d * (m.V @ d).min() - d * s.size
            hits += int(s.hit(o[None], d[None])[0] >= 0)
        return hits > n / 2

    def cut(self, m):
        """The model with its larger faces cut along the outline, so that what the box takes ends where it was drawn. The shape stays."""
        from .openings import _put_back
        lo, hi = self.loop.min(0) - .02 * self.size, self.loop.max(0) + .02 * self.size
        x, ok = self.at(m.V)
        t = x[m.F]
        core = ok[m.F].all(1) & (t.max(1) > lo).all(1) & (t.min(1) < hi).all(1)
        if not core.any():
            return m
        near = np.zeros(len(m.V), bool)
        near[m.F[core]] = True
        under = near[m.F].any(1)                       # with the faces beside them, which share the edges that are cut
        used, F = np.unique(m.F[under], return_inverse=True)
        F, V, src = F.reshape(-1, 3), m.V[used], np.nonzero(under)[0]
        whole = len(F)
        for p, q in zip(self.loop, np.roll(self.loop, -1, 0)):
            V, F, src = self._along(V, F, src, p, q)
        if len(F) == whole:
            return m
        new = _compact(m, V, F, src, np.r_[m.locked[used], np.zeros(len(V) - len(used), bool)])
        return _put_back(m, under, new)

    def _along(self, V, F, src, p, q):
        """Cut the faces that one side of the outline crosses."""
        L = np.linalg.norm(q - p)
        if L < 1e-9 * self.size:
            return V, F, src
        d = (q - p) / L
        g = np.c_[V, np.ones(len(V))] @ self.A.T
        w = g[:, 3]
        h = -d[1] * g[:, 0] + d[0] * g[:, 1] + (d[1] * p[0] - d[0] * p[1]) * w       # which side, straight in space
        along = d[0] * g[:, 0] + d[1] * g[:, 1] - (p @ d) * w
        h = np.where(np.abs(h) < 1e-6 * self.size * np.abs(w), 0, h)
        a, b = F, np.roll(F, -1, 1)                    # edge k runs from corner k to the next
        x = h[a] * h[b] < 0
        s = np.where(x, h[a] / np.where(x, h[a] - h[b], 1), 0)
        with np.errstate(divide="ignore", invalid="ignore"):
            at = (along[a] + s * (along[b] - along[a])) / (w[a] + s * (w[b] - w[a]))
        zero = h[a] == 0
        with np.errstate(divide="ignore", invalid="ignore"):
            at0 = along[a] / w[a]
        most = np.maximum(np.where(x, at, -np.inf).max(1), np.where(zero, at0, -np.inf).max(1))
        least = np.minimum(np.where(x, at, np.inf).min(1), np.where(zero, at0, np.inf).min(1))
        flat = g[:, :2] / np.where(w > 0, w, 1)[:, None]
        wide = np.linalg.norm(np.ptp(flat[F], axis=1), axis=1)
        on = x.any(1) & (most > 0) & (least < L) & (w[F] > 0).all(1) & (wide > .01 * self.size)
        if not on.any():
            return V, F, src
        n = len(V)
        key = np.minimum(a, b) * n + np.maximum(a, b)
        k = np.unique(key[on][x[on]])
        lo, hi = k // n, k % n
        r = h[lo] / (h[lo] - h[hi])
        V = np.vstack([V, V[lo] + r[:, None] * (V[hi] - V[lo])])
        i = np.minimum(np.searchsorted(k, key), len(k) - 1)
        mid = np.where(k[i] == key, n + i, -1)         # the new node on each edge
        many = (mid >= 0).sum(1)
        out, of = [F[many == 0]], [src[many == 0]]
        one = np.nonzero(many == 1)[0]
        j = (mid[one] >= 0).argmax(1)
        A, B, C, M = F[one, j], F[one, (j + 1) % 3], F[one, (j + 2) % 3], mid[one, j]
        out += [np.c_[A, M, C], np.c_[M, B, C]]
        two = np.nonzero(many == 2)[0]
        j = (mid[two] < 0).argmax(1)                   # the edge that is whole, from A to B; C is alone on its side
        A, B, C, M, K = F[two, j], F[two, (j + 1) % 3], F[two, (j + 2) % 3], mid[two, (j + 1) % 3], mid[two, (j + 2) % 3]
        out += [np.c_[A, B, M], np.c_[A, M, K], np.c_[K, M, C]]
        return V, np.vstack(out), np.concatenate([*of, src[one], src[one], src[two], src[two], src[two]])


def _on_skin(m, box, thick):
    """Which faces to delete where a box lies on skin that goes on past it, or None where it does not.

    The skin is what can be seen in the box and goes on smoothly past it. Over its openings a new skin is laid, and what is
    outside that goes. Beside them everything goes that is in front of the skin. What lies behind the skin stays whole."""
    import scipy.sparse as sp
    if not box.over_skin(m):
        return None
    seen, column = box.faces(m)
    if not len(seen):
        return None
    inbox, sight, node = np.zeros(len(m.F), bool), np.zeros(len(m.F), bool), np.zeros(len(m.V), bool)
    inbox[column], sight[seen], node[m.F[seen]] = True, True, True
    ids = np.nonzero(node[m.F].any(1) & (sight | ~inbox))[0]         # those seen, and those beside them past the box
    _, n, area = face_geometry(m.V, m.F)
    pair, _, _, _ = _adjacency(Model(0, "", m.V, m.F[ids]))
    turn = (n[ids[pair[:, 0]]] * n[ids[pair[:, 1]]]).sum(1)
    for bend in BENDS:
        p = pair[turn > np.cos(bend)]
        lab = sp.csgraph.connected_components(sp.coo_matrix((np.ones(len(p)), p.T), (len(ids),) * 2), directed=False)[1]
        past = np.zeros(lab.max() + 1, bool)
        past[lab[~inbox[ids]]] = True
        skin = np.zeros(len(m.F), bool)
        skin[ids[past[lab]]] = True
        if area[seen[~skin[seen]]].sum() > .02 * area[seen].sum():
            break
    else:
        return None                                    # what is in the box runs smoothly into the rest
    # the skin goes on out of sight, behind what stands on it: there only where it is nearly flat, so as not to run into the parts
    c = m.V[m.F[column]].mean(1)
    o, d, far = box.sight(c, m.size())
    hide = column[~sight[column] & ((d * n[column]).sum(1) < 0)]
    ids = np.r_[np.nonzero(skin)[0], hide]
    pair, _, _, _ = _adjacency(Model(0, "", m.V, m.F[ids]))
    p = pair[(n[ids[pair[:, 0]]] * n[ids[pair[:, 1]]]).sum(1) > np.cos(np.radians(2))]
    lab = sp.csgraph.connected_components(sp.coo_matrix((np.ones(len(p)), p.T), (len(ids),) * 2), directed=False)[1]
    skin[ids[np.isin(lab, np.unique(lab[skin[ids]]))]] = True
    s = Surface(Model(0, "", m.V, m.F[skin]))
    gone = np.zeros(len(m.F), bool)
    gone[column] = ~_before(s, s.hit(o, d), o, d, far - 1e-4 * m.size())
    gone &= ~skin
    first = inbox & ~skin                              # the skin's own rims, whatever is joined to them
    on = np.zeros(len(m.V), bool)
    on[m.F[skin]] = True
    loops = [q for q, touched in _rims(m.F, first)[0] if touched and on[q].mean() > .8]
    loops = [q for q in loops if _laid(m.V, q)[3] is not None]
    gone = _split_by_skin(m, gone, column[~skin[column]], thick, loops)
    on[:] = False
    if loops:
        on[np.concatenate(loops)] = True
    return gone | first & on[m.F].any(1), loops        # nothing else stays joined to those rims


def delete_boxes(m: Model, boxes, sides=True, holes="follow", inside="leave", thick=.002):
    """Delete what boxes took on the view, and close the holes. sides: the hidden sides too.

    Where a box lies on skin that goes on past it, the skin stays, and what stands on it or in it goes: so a box drawn
    round landing gear leaves just the opening of its bay to close. Elsewhere the model is cut exactly along the box."""
    mirror, m = m.mirror, replace(m.edited() if m.cad else m, mirror=None)
    if sides:
        on = [_on_skin(m, b, thick if inside == "thick" else None) for b in boxes]
        if all(g is not None for g in on):
            return delete(replace(m, mirror=mirror), np.nonzero(np.any([g for g, _ in on], axis=0))[0], holes, inside, thick,
                          sure=[q for _, k in on for q in k])
    for b in boxes:
        m = b.cut(m)
    got = [b.faces(m) for b in boxes]
    chosen, column = (np.unique(np.concatenate([g[k] for g in got])) for k in (0, 1))
    if not len(chosen):
        raise ValueError("There is nothing in the box")
    if sides:
        chosen = hidden_sides(m, chosen, column)
    return delete(replace(m, mirror=mirror), chosen, holes, inside, thick, column if sides else None)


# ---------------------------------------------------------------- the rims

def _rims(F, gone, sure=()):
    """Closed rims of the faces that stay, in the direction the new skin runs along them: [(nodes, whether the deleted faces
    touched it)], and the number of deleted faces' edges that are on no closed rim. sure: rims known already, which come first
    and are not mixed up with others that touch them."""
    n = int(F.max()) + 1
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    off = np.tile(gone, 3)
    key, back = e[:, 0] * n + e[:, 1], e[:, 1] * n + e[:, 0]
    both = np.minimum(key, back)
    k, count = np.unique(key[~off], return_counts=True)
    at = lambda q: np.where(k[np.minimum(np.searchsorted(k, q), len(k) - 1)] == q, count[np.minimum(np.searchsorted(k, q), len(k) - 1)], 0)
    left = k[at(k) > at((k % n) * n + k // n)]        # run one way more often than the other: something is missing beside it
    touched = np.isin(np.minimum(left, (left % n) * n + left // n), both[off])
    loops, runs = [], (left % n) * n + left // n
    for q in sure:
        e = q * n + np.roll(q, -1)
        if np.isin(e, runs).all():
            loops.append((q, True))
            stay = ~np.isin(runs, e)
            left, runs, touched = left[stay], runs[stay], touched[stay]
    go = {}
    for a, b, t in zip((left % n).tolist(), (left // n).tolist(), touched.tolist()):
        go.setdefault(a, []).append((b, t))
    lost = 0
    for first in list(go):
        while go.get(first):
            path, marks, where = [first], [], {first: 0}
            while path:
                if not go.get(path[-1]):               # a dead end, where faces beside each other are turned opposite ways
                    del where[path.pop()]
                    lost += bool(marks and marks.pop())
                    continue
                b, t = go[path[-1]].pop()
                marks.append(t)
                if b in where:
                    j = where[b]
                    if len(path) - j > 2:
                        loops.append((np.array(path[j:]), any(marks[j:])))
                    for q in path[j + 1:]:
                        del where[q]
                    path, marks = path[:j + 1], marks[:j]
                    if j == 0:
                        break
                else:
                    where[b] = len(path)
                    path.append(b)
    return loops, lost


# ---------------------------------------------------------------- the new skin

def _cross(a, b):
    return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]


def _flat(P, N):
    """(rim laid flat, its triangles, the two directions), or None where it would cross itself."""
    from manifold3d import triangulate
    x = np.cross(N, np.eye(3)[np.argmin(np.abs(N))])
    x /= np.linalg.norm(x)
    y = np.cross(N, x)
    Q = np.stack([P @ x, P @ y], 1)
    area = _cross(Q, np.roll(Q, -1, 0)).sum() / 2
    if area <= 1e-9:
        return None
    try:
        T = np.asarray(triangulate([Q]), int).reshape(-1, 3)
    except (RuntimeError, ValueError):                 # a rim that crosses itself
        return None
    n = len(P)
    if len(T) != n - 2:
        return None
    a = _cross(Q[T[:, 1]] - Q[T[:, 0]], Q[T[:, 2]] - Q[T[:, 0]]) / 2
    have = set(zip(T.ravel().tolist(), np.roll(T, -1, 1).ravel().tolist()))
    if (a < -1e-9).any() or abs(a.sum() - area) > 1e-6 * area or any((i, (i + 1) % n) not in have for i in range(n)):
        return None
    return Q, T, x, y


def _least(P):
    """Triangles of least area across any closed rim."""
    n = len(P)
    if n > 160:
        return None
    best, cut = np.zeros((n, n)), np.zeros((n, n), int)
    for w in range(2, n):
        for i in range(n - w):
            j, k = i + w, np.arange(i + 1, i + w)
            c = best[i, k] + best[k, j] + np.linalg.norm(np.cross(P[k] - P[i], P[j] - P[i]), axis=1) / 2
            q = int(np.argmin(c))
            best[i, j], cut[i, j] = c[q], k[q]
    T, todo = [], [(0, n - 1)]
    while todo:
        i, j = todo.pop()
        if j - i > 1:
            k = int(cut[i, j])
            T.append((i, k, j))
            todo += [(i, k), (k, j)]
    return np.array(T)


def _filled_in(Q, T, X):
    """Put points X inside a flat triangulation, and turn edges until the triangles are as even as they can be. The rim stays."""
    P, T = np.vstack([Q, X]), [tuple(t) for t in T.tolist()]
    for i in range(len(Q), len(P)):
        A = np.array(T)
        a, b, c = P[A[:, 0]], P[A[:, 1]], P[A[:, 2]]
        w = np.minimum(np.minimum(_cross(b - a, P[i] - a), _cross(c - b, P[i] - b)), _cross(a - c, P[i] - c))
        q = int(np.argmax(w))
        a, b, c = T[q]
        T[q] = (a, b, i)
        T += [(b, c, i), (c, a, i)]
    of = {}
    for t, (a, b, c) in enumerate(T):
        of[a, b] = of[b, c] = of[c, a] = t
    todo = list(of)
    for _ in range(60 * len(T)):
        if not todo:
            break
        a, b = todo.pop()
        t, u = of.get((a, b)), of.get((b, a))
        if t is None or u is None:
            continue
        c, d = sum(T[t]) - a - b, sum(T[u]) - a - b
        pa, pb, pc, pd = P[a], P[b], P[c], P[d]
        if _cross(pd - pa, pc - pa) <= 1e-14 or _cross(pc - pb, pd - pb) <= 1e-14:
            continue                                   # turning it would fold the skin
        M = np.array([[*(q - pd), (q - pd) @ (q - pd)] for q in (pa, pb, pc)])
        if np.linalg.det(M) <= 1e-12:
            continue
        T[t], T[u] = (a, d, c), (d, b, c)
        del of[a, b], of[b, a]
        of[a, d] = of[d, c] = of[c, a] = t
        of[d, b] = of[b, c] = of[c, d] = u
        todo += [(a, d), (d, b), (b, c), (c, a)]
    return P, np.array(T)


class _Beside:
    """The faces that stay near the rims, found by node, so that a hole in a very large model is as quick as in a small one."""

    def __init__(self, m, kept, loops):
        near = np.zeros(len(m.V), bool)
        if loops:
            near[np.concatenate(loops)] = True
        F = m.F[kept]
        for _ in range(4):
            f = near[F].any(1)
            near[F[f]] = True
        self.V, self.F, self.ids = m.V, F[f], kept[f]
        _, self.n, _ = face_geometry(m.V, self.F)
        o = np.argsort(self.F.ravel(), kind="stable")
        self.nodes, self.of = self.F.ravel()[o], o // 3

    def faces(self, nodes):
        a, b = np.searchsorted(self.nodes, nodes), np.searchsorted(self.nodes, nodes, "right")
        return np.unique(np.concatenate([self.of[i:j] for i, j in zip(a, b)])) if len(nodes) else np.zeros(0, int)

    def at(self, loop):
        """(faces that touch a rim, their directions, their middles)"""
        f = self.faces(loop)
        return self.ids[f], self.n[f], self.V[self.F[f]].mean(1)

    def edges(self, loop):
        """The edges of the faces that touch a rim, smaller node first."""
        F = self.F[self.faces(loop)]
        return set(map(tuple, np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1).tolist()))

    def round_about(self, loop, N, rings=3):
        """Nodes of the skin round a rim, as far as it faces the same way as the new skin."""
        on = new = np.unique(loop)
        for _ in range(rings):
            f = self.faces(new)
            x = np.unique(self.F[f[self.n[f] @ N > .9]])   # not the rounded lip of the hole, which would pull the new skin in
            new = np.setdiff1d(x, on)
            on = np.union1d(on, x)
        i = np.setdiff1d(on, loop)
        return i[:: max(1, len(i) // 300)]


def _laid(V, loop):
    """A rim laid flat: (middle, size, way out, what _flat gives or None)."""
    mid = V[loop].mean(0)
    size = max(np.ptp(V[loop], axis=0).max(), 1e-300)
    P = (V[loop] - mid) / size
    N, got = np.cross(P, np.roll(P, -1, 0)).sum(0), None
    if np.linalg.norm(N) > 1e-6:
        N /= np.linalg.norm(N)
        got = _flat(P, N)
        if got is None:                                # the plane that fits the rim best
            q = np.linalg.svd(P)[2][2]
            q = q if q @ N > 0 else -q
            got, N = (_flat(P, q), q) if q @ N > .2 else (None, N)
    return mid, size, N, got


def _known(V, close, loop, laid):
    """Places on the flat plane where the height of the new skin is known: (places, heights), the rim first."""
    mid, size, N, (Q, _, x, y) = laid
    near = (V[close.round_about(loop, N) if close else np.zeros(0, int)] - mid) / size
    near = near[(np.abs(near @ N) < 1) & (np.linalg.norm(near, axis=1) < 1.5)]
    known = np.vstack([np.c_[Q, (V[loop] - mid) / size @ N], np.c_[near @ x, near @ y, near @ N]])
    known = known[np.sort(np.unique(np.round(known[:, :2], 5), axis=0, return_index=True)[1])]
    if len(known) > 700:
        known = known[np.linspace(0, len(known) - 1, 700).astype(int)]
    return known[:, :2], known[:, 2]


def _height(at, h, X):
    """Height of the thinnest-bent plate through known heights, at places X."""
    from scipy.interpolate import RBFInterpolator
    return np.clip(RBFInterpolator(at, h, kernel="thin_plate_spline", degree=1)(X), h.min() - .35, h.max() + .35) if len(X) else np.zeros(0)


def _sag(at, h, Q):
    """How far the new skin lies, at most, below a straight line between two of its points. What is left that much behind it
    can be closed straight across without coming through it."""
    from scipy.spatial import ConvexHull, QhullError
    from .openings import inside
    a, b = Q.min(0), Q.max(0)
    g = np.stack(np.meshgrid(*(np.linspace(a[k], b[k], 32) for k in (0, 1))), -1).reshape(-1, 2)
    g = np.vstack([Q, g[inside(Q, g)]])
    z = _height(at, h, g)
    if np.ptp(z) < 1e-6:
        return 0.0
    try:
        e = ConvexHull(np.c_[g, z]).equations
    except QhullError:                                 # all in one plane, but a slanting one
        return 0.0
    e = e[e[:, 2] > 1e-9]
    over = np.min(-(g @ e[:, :2].T + e[:, 3]) / e[:, 2], axis=1)
    return float(max(0.0, (over - z).max()))


def _split_by_skin(m, gone, column, thick, loops=None):
    """Which faces to delete, once it is known where the new skin will lie: all in the box that is outside it or less than
    thick behind it, and nothing that lies further behind it. thick None: a hundredth of the hole's size. Where the new skin
    is hollow, more is cleared behind it (_sag).

    Structure inside the body is then kept whole or left alone, instead of losing the bits of it that could be seen.
    loops: the rims to lay the new skin over, if they are not simply those of what is gone."""
    from .openings import inside
    if loops is None:
        loops = [q for q, touched in _rims(m.F, gone)[0] if touched]
    if not loops:
        return gone
    kept = np.nonzero(~gone)[0]
    size = lambda q: np.linalg.norm(np.cross(m.V[q] - m.V[q[0]], np.roll(m.V[q], -1, 0) - m.V[q[0]]).sum(0))
    loops.sort(key=size, reverse=True)
    loops = [q for q in loops[:50] if size(q) > .02 * size(loops[0])]
    close, gone, used = _Beside(m, kept, loops), gone.copy(), []
    pool = np.union1d(np.nonzero(gone)[0], column)
    for q in loops:
        laid = mid, big, N, got = _laid(m.V, q)
        if got is None:
            continue
        Q, _, x, y = got
        if any(inside(R, np.array([[(mid - c) @ a / s, (mid - c) @ b / s]]))[0] for R, c, s, a, b in used):
            continue                                   # a rim of something inside another hole
        used.append((Q, mid, big, x, y))
        c = (m.V[m.F[pool]].mean(1) - mid) / big
        i = np.nonzero(((c @ np.array([x, y]).T > Q.min(0)) & (c @ np.array([x, y]).T < Q.max(0))).all(1))[0]
        i = i[inside(Q, c[i] @ np.array([x, y]).T)] if len(i) else i
        if not len(i):
            continue
        nodes, of = np.unique(m.F[pool[i]], return_inverse=True)
        W = (m.V[nodes] - mid) / big
        known = _known(m.V, close, q, laid)
        room = max(.01 if thick is None else thick / big, 1.05 * _sag(*known, Q) + .002)
        over = W @ N - _height(*known, np.clip(W @ np.array([x, y]).T, Q.min(0), Q.max(0)))
        gone[pool[i]] = (over[of.reshape(-1, 3)] > -room).any(1)
    return gone


def _apart(X, T, rim, have):
    """Put a node in the middle of every inner edge between two nodes of the rim that the model has already, so that no two skins share an edge.

    have: the edges there are, as pairs of places on the rim, smaller first."""
    X, T = [*X], [tuple(t) for t in T.tolist()]
    for a, b in have:
        on = [k for k, t in enumerate(T) if a in t and b in t]
        if len(on) != 2 or (b - a) % rim in (1, rim - 1):
            continue
        new = rim + len(X)
        X.append((a, b))
        for k in on:
            t = T[k]
            T[k] = tuple(new if v == b else v for v in t)
            T.append(tuple(new if v == a else v for v in t))
    return X, np.array(T)


def _skin(V, close, loop, how, bulge=0.0):
    """(new nodes, triangles) that close one rim. Triangles number the rim's nodes first, then the new ones.

    close: the skin round it (_Beside), or None. bulge: how much further out the middle is to lie."""
    from scipy.interpolate import RBFInterpolator
    from .openings import inside
    laid = mid, size, N, got = _laid(V, loop)
    P = (V[loop] - mid) / size
    if got is None:
        T = _least(P)
        if T is None:
            k = np.arange(len(P))
            return mid[None], np.c_[k, np.roll(k, -1), np.full(len(P), len(P))]
        return np.zeros((0, 3)), T
    Q, T, x, y = got
    if how != "follow":
        return np.zeros((0, 3)), T
    step = max(float(np.median(np.linalg.norm(Q - np.roll(Q, -1, 0), axis=1))), (_cross(Q, np.roll(Q, -1, 0)).sum() / 2 / MOST) ** .5)
    r = np.arange(-int(1.5 / step) - 1, int(1.5 / step) + 2)
    i, j = np.meshgrid(r, r)
    g = np.stack([(i + j / 2).ravel(), (j * 3 ** .5 / 2).ravel()], 1) * step
    g = g @ np.array([[np.cos(.37), np.sin(.37)], [-np.sin(.37), np.cos(.37)]])     # so that no point falls on a line of the rim
    g = g[(g > Q.min(0)).all(1) & (g < Q.max(0)).all(1)]
    g = g[inside(Q, g)] if len(g) else g
    if len(g):
        a, d = Q, np.roll(Q, -1, 0) - Q
        t = np.clip(((g[:, None] - a) * d).sum(2) / np.maximum((d * d).sum(1), 1e-300), 0, 1)
        g = g[np.linalg.norm(g[:, None] - a - t[..., None] * d, axis=2).min(1) > .5 * step]
    if not len(g):
        return np.zeros((0, 3)), T
    at, h = _known(V, close, loop, laid)
    if np.ptp(h) < 1e-6 and not bulge:
        return np.zeros((0, 3)), T                     # flat all round: no more triangles than it needs
    z = _height(at, h, g)
    if bulge:                                          # a dome over it: nothing at the rim, and the whole bulge at the middle
        far = np.linalg.norm(g[:, None] - Q, axis=2).min(1)
        z += bulge / size * RBFInterpolator(np.vstack([Q, g[[np.argmax(far)]]]), np.r_[np.zeros(len(Q)), 1.0], kernel="thin_plate_spline", degree=1)(g)
    _, T = _filled_in(Q, T, g)
    return mid + size * (g[:, :1] * x + g[:, 1:] * y + z[:, None] * N), T


def _plate(X, T, rim, thick):
    """The underside of a new skin and the walls round it: (nodes, triangles numbered after those of X)."""
    c = np.cross(X[T[:, 1]] - X[T[:, 0]], X[T[:, 2]] - X[T[:, 0]])
    n = np.zeros_like(X)
    for k in range(3):
        np.add.at(n, T[:, k], c)
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-300)[:, None]
    m, p, q = len(X), np.arange(rim), np.roll(np.arange(rim), -1)
    return X - n * thick, np.vstack([T[:, ::-1] + m, np.c_[q, p, p + m], np.c_[q, p + m, q + m]])


# ---------------------------------------------------------------- all of it

def delete(m: Model, faces, holes="follow", inside="leave", thick=.002, column=None, sure=()):
    """Delete faces, then close the holes. column: every face in the box they were chosen with, to delete by where the new skin
    lies (_split_by_skin) and not only what is named. sure: rims to close by themselves (_rims). Returns the model, and what was done:

    closed, left: holes closed, and edges beside the deleted faces that are on no closed rim. solid: whether the body is now
    closed all round, which the program counts as solid. plate: whether the new skin got its thickness; a closed body does
    not need one. inner: number of parts removed from the inside."""
    faces = np.unique(np.asarray(faces, int))
    m = m.edited() if m.cad else m
    if m.mirror is None or not len(faces):
        return _delete(m, faces, holes, inside, thick, column, sure)
    new, info = _delete(replace(m, mirror=None), faces, holes, inside, thick, column, sure)       # one side, then its image: the
    new = mirror_half(replace(new, mirror=m.mirror), _side(m, m.V[m.F[faces]]))             # meshes of the two sides may differ
    info["solid"] = bool(new.mesh().is_watertight)
    return new, info


def _delete(m, faces, holes, inside, thick, column, sure):
    from scipy.spatial import cKDTree
    gone = np.zeros(len(m.F), bool)
    gone[np.asarray(faces, int)] = True
    if gone.all():
        raise ValueError("A model needs at least one face")
    info = dict(closed=0, left=0, solid=False, plate=False, inner=0)
    if column is not None and holes != "open" and gone.any():
        gone = _split_by_skin(m, gone, column, thick if inside == "thick" else None)
    if not gone.any():
        return m, info
    kept = np.nonzero(~gone)[0]
    if holes == "open":
        return _compact(m, m.V, m.F[kept], kept, m.locked), info
    loops, info["left"] = _rims(m.F, gone, sure)
    lab = pieces(m)[gone]                              # each deleted part has its own box: two wheels do not claim what lies between
    boxes = []
    for i in np.unique(lab)[:500]:
        X = m.V[m.F[gone][lab == i]].reshape(-1, 3)
        boxes.append((X.min(0), X.max(0)))
    lo, hi = np.array([b[0] for b in boxes]), np.array([b[1] for b in boxes])
    big = np.linalg.norm(hi - lo, axis=1)

    def through(loop):
        """An opening that was there before, which a deleted part went through."""
        P = m.V[loop]
        a, b, tol = P.min(0), P.max(0), 1e-3 * big[:, None]
        return bool(((lo <= b + tol) & (hi >= a - tol)).all(1)[np.linalg.norm(b - a) < 3 * big].any())
    loops = [q for q, touched in loops if touched or through(q)]
    V, F, S, count = [m.V], [m.F[kept]], [kept], len(m.V)
    close = _Beside(m, kept, loops)
    skins, made, known = [], set(), {q.tobytes() for q in sure}
    for q in loops:                                    # with rims known, the others lie behind the skin over those, and stay straight
        X, T = _skin(m.V, close, q, holes if not known or q.tobytes() in known else "flat")
        if len(q) > 3:                                 # inner edges from rim to rim, that the model or another new skin has too
            e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
            e = np.unique(np.sort(e[(e < len(q)).all(1)], 1), axis=0)
            e = e[~np.isin(e[:, 1] - e[:, 0], (1, len(q) - 1))]
            there = close.edges(q)
            twice = [(a, b) for a, b in e.tolist() if (k := (min(q[a], q[b]), max(q[a], q[b]))) in there or k in made]
            made |= {(min(q[a], q[b]), max(q[a], q[b])) for a, b in e.tolist()}
            if twice:
                more, T = _apart(list(X), T, len(q), twice)
                X = np.array([(m.V[q[x[0]]] + m.V[q[x[1]]]) / 2 if isinstance(x, tuple) else x for x in more])
        ids = np.r_[q, count + np.arange(len(X))]
        Y = np.vstack([m.V[q], X])
        beside, n, mids = close.at(q)                  # it takes the layers of the skin round it
        c = np.cross(Y[T[:, 1]] - Y[T[:, 0]], Y[T[:, 2]] - Y[T[:, 0]]).sum(0)
        same = n @ (c / max(np.linalg.norm(c), 1e-300)) > .5
        same = same if same.any() else np.ones(len(n), bool)
        src = beside[same][cKDTree(mids[same]).query(Y[T].mean(1))[1]]
        V.append(X)
        F.append(ids[T])
        S.append(src)
        count += len(X)
        skins.append((q, Y, T, ids, src))
    info["closed"] = len(skins)
    new = Model(0, "", np.vstack(V), np.vstack(F))
    info["solid"] = bool(new.mesh().is_watertight)
    src, stay = np.concatenate(S), np.ones(len(new.F), bool)
    if inside == "solid" and skins:
        drop = _behind(new, skins, len(kept))
        stay, info["inner"] = ~np.isin(pieces(new), drop), len(drop)
    V, F, src = [new.V], [new.F[stay]], [src[stay]]
    if inside == "thick" and skins and not info["solid"]:
        for q, Y, T, ids, s in skins:
            X, W = _plate(Y, T, len(q), thick)
            F.append(np.r_[ids, count + np.arange(len(X))][W])
            V.append(X)
            src.append(np.r_[s, np.full(len(W) - len(T), s[0])])
            count += len(X)
        info["plate"] = True
    V = np.vstack(V)
    locked = np.r_[m.locked, np.zeros(len(V) - len(m.V), bool)]
    return _compact(m, V, np.vstack(F), np.concatenate(src), locked), info


def _behind(new, skins, first):
    """Separate parts behind the new skins that cannot be seen from outside. first: number of the first new face."""
    from .openings import inside
    lab, c = pieces(new), new.V[new.F].mean(1)
    under = np.zeros(len(new.F), bool)
    ways = [np.cross(Y[T[:, 1]] - Y[T[:, 0]], Y[T[:, 2]] - Y[T[:, 0]]).sum(0) for _, Y, T, *_ in skins]
    size = np.linalg.norm(ways, axis=1)
    for k in np.argsort(-size)[:50]:
        if size[k] <= .02 * size.max():                # the small ones lie behind these, or close something small
            break
        q, N = skins[k][0], ways[k] / size[k]
        x = np.cross(N, np.eye(3)[np.argmin(np.abs(N))])
        x /= np.linalg.norm(x)
        y, P = np.cross(N, x), new.V[q]
        i = np.nonzero((c - P.mean(0)) @ N < 0)[0]
        Q, G = np.stack([P @ x, P @ y], 1), np.stack([c[i] @ x, c[i] @ y], 1)
        i, G = (w[((G > Q.min(0)) & (G < Q.max(0))).all(1)] for w in (i, G))
        if len(i):
            under[i[inside(Q, G)]] = True
    ids = np.setdiff1d(np.unique(lab[under]), np.unique(lab[first:]))
    if not len(ids):
        return ids
    i = np.nonzero(np.isin(lab, ids))[0]
    seen = np.unique(lab[i[exposure(Surface(new), i) > SEEN]])
    return np.setdiff1d(ids, seen)


def words(info, holes, inside):
    """What was done, for the status line."""
    if holes == "open":
        return "Deleted. The holes are left open"
    k = info["closed"]
    out = [f"Deleted and closed {k} hole{'' if k == 1 else 's'}" if k else "Deleted. It left no hole to close"]
    if info["left"]:
        out.append(f"{info['left']} edges could not be closed, because the faces beside them do not join up. Try Repair first")
    if inside == "thick" and k and not info["plate"]:
        out.append("The body is closed all round, so what lies behind the new skin's thickness is solid, or a sealed hollow where there was one")
    if inside == "solid":
        out.append(f"{info['inner']} part{'' if info['inner'] == 1 else 's'} inside removed" if info["inner"] else "There was no separate part inside behind it")
        if not info["solid"]:
            out.append("The model still has open edges elsewhere, so it counts as thin sheets")
    return ". ".join(out)
