"""Where an object's reflection lands: the signal a receiver would get at every spot on the ground, the sea, the seabed or a level slice."""
from __future__ import annotations

import numpy as np

from . import ocean, rcs
from .const import C0
from .physics import SEAWATER_DENSITY, ridge_loss
from .project import need_waterproof
from .rcs import Body, unit
from .simulate import Cancelled, _beam_db, strength

DETAIL = {"Quick": 32, "Normal": 56, "Fine": 100}
ABOVE = 2.0                       # m, height of the receiver over the ground or sea
BLOCKED = 45.0                    # dB lost behind a ridge from which a spot counts as fully dark
SURFACES = {"surface": "Sea surface", "seabed": "Seabed", "slice": "Level slice"}


def spots(p, e, n, where="surface", depth=50.0):
    """(x, y, heights (n, n), usable (n, n)) of the receivers: a square round everything on the range, seen from emitter e."""
    t = np.linspace(0, p.sim["duration"], 25)
    P = np.concatenate([i.position(t) for i in p.items])
    c, half = (P.min(0) + P.max(0))[:2] / 2, max(float(np.ptp(P[:, :2], axis=0).max()) * .7, 4 * float(np.abs(P[:, 2]).max()), 200.0)
    half = min(half, 1.5 * e.limit)
    x, y = c[0] + np.linspace(-half, half, n), c[1] + np.linspace(-half, half, n)
    X, Y = np.meshgrid(x, y, indexing="ij")
    if e.kind != "sonar":
        return x, y, p.site.surface(X, Y) + ABOVE, np.ones(X.shape, bool)
    bed = p.site.height(X, Y)
    z = np.full(X.shape, -1.0) if where == "surface" else bed + 1 if where == "seabed" else np.full(X.shape, -float(depth))
    return x, y, z, (bed < -2) & (z > bed)


def _shade(site, a, G, lam, radar):
    """Loss over ridges from a to every point, and whether the straight line is blocked."""
    n, s = len(G), np.linspace(0, 1, 121)
    D = np.maximum(np.hypot(*(G[:, :2] - a[:2]).T), 1e-3)
    x, y = a[0] + (G[:, :1] - a[0]) * s, a[1] + (G[:, 1:2] - a[1]) * s
    h = (site.surface if radar else site.height)(x, y)
    loss, hid = np.zeros(n), np.zeros(n, bool)
    for i in range(n):
        loss[i], hid[i] = ridge_loss(D[i] * s, h[i], a[2], G[i, 2], lam, curved=radar)
    return loss, hid


def _bent_loss(site, a, G, f):
    """Loss along bent sound paths from a to every point, from fans at 12 bearings, joined by straight lines between."""
    d = G - a
    D, b = np.hypot(d[:, 0], d[:, 1]), np.arctan2(d[:, 1], d[:, 0])
    far = max(float(D.max()), 10.0)
    R = np.r_[2.0, np.geomspace(max(far / 60, 5), far, 16)]
    B = np.arange(12) * np.pi / 6
    T = np.zeros((12, len(R)))
    for i, q in enumerate(B):
        near = np.argmin(np.abs(np.angle(np.exp(1j * (b[:, None] - q)))) + 10 * np.abs(D[:, None] - R) / far, axis=0)      # depth of the nearest spots
        for j, r in enumerate(R):
            ps = ocean.find_paths(site, a, np.r_[a[:2] + r * np.array([np.cos(q), np.sin(q)]), G[near[j], 2]], f)
            T[i, j] = -10 * np.log10(sum(10 ** (-x.loss / 10) for x in ps)) if ps else 200.0
    u = (b % (2 * np.pi)) / (np.pi / 6)
    i, w = u.astype(int) % 12, u % 1
    v = np.array([np.interp(D, R, T[k]) for k in range(12)])
    k = np.arange(len(D))
    return v[i, k] * (1 - w) + v[(i + 1) % 12, k] * w


class Scene:
    """One emitter and everything its signal reflects from, ready for any time."""

    def __init__(self, p, e, n=56, where="surface", depth=50.0):
        self.p, self.e, self.warn = p, e, set()
        self.x, self.y, self.z, self.ok = spots(p, e, n, where, depth)
        X, Y = np.meshgrid(self.x, self.y, indexing="ij")
        self.G = np.stack([X, Y, self.z], -1)
        self.objs = [o for o in p.items if o.kind == "object" and p.model(o.model)]
        self.bodies = {o.model: Body.of(p.model(o.model)) for o in self.objs}
        self.cards = {}
        self.sonar = e.kind == "sonar"
        self.c = p.sound_speed(max(0.0, -float(np.mean([o.pos[2] for o in self.objs] or [0])))) if self.sonar else C0
        self.water = (SEAWATER_DENSITY, self.c) if self.sonar else None

    def _echo(self, body, d0, d1, r0, r1, tick):
        """Bistatic echo area toward many directions d1, for one emitter direction."""
        p, e, k = self.p, self.e, 2 * np.pi * self.e.freq / self.c
        m = body.model
        tab = {i: rcs.tile_table(m.stacks[i], e.freq, p.mats(), self.water) for i in np.unique(m.face_stack) if m.stacks[i].textured()}
        plain = p.use_gpu() and not any(len(t.orders) or t.rough is not None for t in tab.values()) and (self.sonar or not rcs.has_hidden(body))
        D0 = np.broadcast_to(d0, d1.shape)
        if not plain:
            r = rcs.scatter(body, e.freq, D0, d1, np.full(len(d1), r0), r1, e.pol, self.water, p.mats(), p.calc["edges"], p.calc["bounces"],
                            progress=tick, max_rays=6000, gpu=p.use_gpu())
            self.warn |= set(r.warnings)
            return r.sigma
        if id(body) not in self.cards:
            from .gpu import Tracer
            self.cards[id(body)] = Tracer(body, m.stacks, tab, list(np.unique(m.face_stack)), e.freq, self.water, p.mats())
            self.warn |= set(rcs.scatter(body, e.freq, d0, d1[:1], pol=e.pol, water=self.water, mats=p.mats(), bounces=False).warnings)
        card, w, far = self.cards[id(body)], [], 2 * body.size ** 2 * k / (2 * np.pi)
        a, out = r0 if 2 * body.size < r0 <= 4 * far else np.inf, np.zeros(len(d1), complex)
        for j, (u, r) in enumerate(zip(d1, r1)):
            if j % 32 == 0:
                tick(j / len(d1))
            b = r if r <= 4 * far else np.inf
            out[j] = card.faces(k, d0, u, a, b, e.pol, e.pol, self.water)
            if p.calc["edges"] and len(body.edges["a"]):
                out[j] += rcs._edge_field(body, m.stacks, e.freq, k, d0, u, r0, r, far, e.pol, e.pol, self.water, p.mats(), w).sum()
            if p.calc["bounces"] and not body.convex:
                x, more = card.bounces(k, d0, u, a, b, e.pol, e.pol, self.water, 60_000)
                out[j] += x
                w += more
        self.warn |= set(w)
        return 4 * np.pi * np.abs(out) ** 2

    def levels(self, o, t, G, tick=lambda x: None, floor=-80.0):
        """Signal in dB above what can just be detected, at points G, from object o at time t. Dark spots are -inf."""
        p, e, site, radar = self.p, self.e, self.p.site, not self.sonar
        X, R = o.position(t)[0], o.rotations(t)[0]
        P = e.position(t)[0]
        for _ in range(4 if self.sonar else 0):        # where the sonar was when the sound left it
            P = e.position(t - np.linalg.norm(P - X) / self.c)[0]
        out = np.full(len(G), -np.inf)
        wet = bool(site.has_water() and site.is_water(X[0], X[1]) and X[2] <= 0)
        if wet != self.sonar:
            return out
        lam, r0 = self.c / e.freq, max(float(np.linalg.norm(P - X)), 1e-3)
        r1 = np.maximum(np.linalg.norm(G - X, axis=1), 1e-3)
        beam = float(_beam_db(e, unit(X - P)[None], np.atleast_1d(t))[0])
        tl = None
        if self.sonar and site.rays:
            a, b = _bent_loss(site, P, X[None], e.freq), _bent_loss(site, X, G, e.freq)
            tl, loss = a + b, np.zeros(len(G))
        else:
            (l0,), (hid,) = _shade(site, P, X[None], lam, radar)
            l1, _ = _shade(site, X, G, lam, radar)
            loss = l0 + l1
            if hid and l0 > BLOCKED:
                return out
        near = np.nonzero((loss < BLOCKED) & (np.maximum(r0, r1) <= e.limit) if tl is None else (tl < 390) & (np.maximum(r0, r1) <= e.limit))[0]
        if not len(near):
            return out
        top = strength(p, e, np.full(len(near), r0), r1[near], np.full(len(near), P[2]), np.full(len(near), X[2]), G[near, 2], np.zeros(len(near)),
                       None if tl is None else tl[near]) - loss[near] - beam
        d0, d1 = unit(R.T @ (P - X)), unit((G[near] - X) @ R)
        s = self._echo(self.bodies[o.model], d0, d1, r0, r1[near], tick)
        v = top + 10 * np.log10(np.maximum(s, 1e-12))
        out[near] = np.where(v > floor, v, -np.inf)
        return out

    def frame(self, t, tick=lambda x: None):
        """(levels on the grid, {object id: level at its centre}) with the objects' signals added as power."""
        power, flat = np.zeros(self.ok.sum()), self.G[self.ok]
        at = {}
        for a, o in enumerate(self.objs):
            v = self.levels(o, t, flat, lambda x, a=a: tick((a + x) / len(self.objs)))
            power += np.where(np.isfinite(v), 10 ** (v / 10), 0)
            for q in self.objs:                        # what this one throws on the others
                if q is not o:
                    x = self.levels(o, t, q.position(t))[0]
                    at[q.id] = 10 * np.log10(10 ** (at.get(q.id, -np.inf) / 10) + 10 ** (x / 10)) if np.isfinite(x) else at.get(q.id, -np.inf)
        out = np.full(self.ok.shape, np.nan, np.float32)
        out[self.ok] = 10 * np.log10(np.maximum(power, 1e-30))
        out[out < -200] = -np.inf
        return out, at


def make(p, emitter, times, detail="Normal", where="surface", depth=50.0, progress=None, stop=None):
    """Heat maps of one emitter's reflected signal at several times, and the strongest level over all of them."""
    e = p.item(emitter)
    if e is None:
        raise ValueError("Choose a radar or sonar first")
    if not any(o.kind == "object" and p.model(o.model) for o in p.items):
        raise ValueError("There is no object on the range to reflect the signal")
    if e.kind == "sonar" and p.site.has_water():
        need_waterproof(p, *(p.model(o.model) for o in p.items if o.kind == "object" and p.model(o.model)
                             and (o.position(np.atleast_1d(np.asarray(times, float)))[:, 2] < 0).any()))
    s = Scene(p, e, DETAIL[detail], where, depth)
    times, frames, others = np.atleast_1d(np.asarray(times, float)), [], []
    for i, t in enumerate(times):
        def tick(x, i=i):
            if stop and stop():
                raise Cancelled
            if progress:
                progress(min(.99, (i + x) / len(times)))
        tick(0)
        f, at = s.frame(float(t), tick)
        frames.append(f)
        others.append({str(k): float(v) for k, v in at.items() if np.isfinite(v)})
    w = []
    strength(p, e, np.ones(1), np.ones(1), np.zeros(1), np.zeros(1), np.zeros(1), np.zeros(1), warn=w)
    w += ["The emitter's own light on the ground is left out. Only the reflection is shown",
          "Each spot has a receiver as good as the emitter's own, pointed at the object" + ("" if s.sonar else f", {ABOVE:g} m above the surface")]
    if not s.sonar:
        w.append("A second bounce off the ground beside the receiver is left out")
    elif not p.site.rays:
        w.append(f"{e.name}: sound is assumed to travel in straight lines")
    d = s.x[1] - s.x[0]
    w.append(f"Spots are {d:.3g} m apart. Narrow echoes that fall between them are missed")
    F = np.array(frames)
    return dict(t=times, x=s.x, y=s.y, z=s.z, level=F, most=np.fmax.reduce(F, axis=0), others=others, emitter=emitter, sonar=s.sonar, where=where, depth=depth,
                warnings=sorted(s.warn) + w)


__all__ = ["make", "Scene", "spots", "DETAIL", "SURFACES"]
