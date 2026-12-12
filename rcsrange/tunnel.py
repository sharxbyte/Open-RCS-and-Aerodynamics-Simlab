"""Whole wind tunnel runs for the window: a model or a wing section in, plain numbers and arrays out, so they save with the project.

The airflow uses the model's body before windows, ports and intakes are cut. Flow inside ducts is left out.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import replace

import numpy as np

from . import flight, flow, hot, openings, section, surfaces, thrust
from . import wind as W
from .const import C0
from .materials import library

KNOT = flight.KNOT
# typical speed (Mach) and height (m) for each kind of flight, inside the ranges of data/aircraft/speeds.csv
SPEEDS = {"Approach": (.23, 0.0), "Cruise": (.85, 10700.0), "Engagement": (1.2, 9000.0), "Cruise without afterburner": (1.6, 12200.0),
          "Top speed": (2.0, 12200.0)}
CURVE = (-4.0, 0.0, 4.0, 8.0, 12.0)       # angles of a detailed curve
ENVELOPE = (.15, .2, .3, .45, .6, .7)


def outside(m):
    """The surface the air sees."""
    b = openings.outside(m)
    return b.V, b.F


def whole(V, F, pieces=20000):
    """The real surface as it is, in small faces, for the detailed method."""
    b = W.prepare(V, F, 400)
    V, F = b.skin
    size = np.ptp(V, axis=0).max()
    limit = max(1.6 * np.sqrt(W.geometry(V, F)[2].sum() / pieces * 2.3), size / 400)
    src = np.arange(len(F))
    for _ in range(40):                                          # each long face is halved on its own; only pressures are read here
        P = V[F]
        L = np.linalg.norm(np.roll(P, -1, 1) - P, axis=2)
        on = (L.max(1) > limit)
        if not on.any() or len(F) > 12 * pieces:
            break
        i, k = np.flatnonzero(on), L[on].argmax(1)
        p, q, r = F[i, k], F[i, (k + 1) % 3], F[i, (k + 2) % 3]
        mid = len(V) + np.arange(len(i))
        V = np.vstack([V, (V[p] + V[q]) / 2])
        F = np.concatenate([F[~on], np.c_[p, mid, r], np.c_[mid, q, r]])
        src = np.concatenate([src[~on], src[i], src[i]])
    tips, noses = np.unique(b.noses, return_inverse=True)         # the sharp leading edges keep their own points
    noses = noses.reshape(-1, 2) + len(V)
    V = np.vstack([V, b.V[tips.astype(int)]])
    return replace(b, V=V, F=F, noses=noses, src=src, group=np.arange(len(F)), tails=np.zeros((0, 4), int), note=[], base=0.0)


def method_for(mach, wish):
    """(method, why the wish cannot be followed or None)."""
    if mach > W.QUICK_MACH + 1e-9 and wish == "Quick":
        return "Detailed", "Above Mach 0.7 only the detailed method is offered. Air speeds up over the body and passes the speed of sound, and the shock waves that follow cannot be shown by the quick method"
    if mach < flow.LOW and wish == "Detailed":
        return "Quick", "Below Mach 0.1 the detailed method is slow and inaccurate, so the quick method is used"
    return wish, None


def _plain(r):
    out = dict(alpha=r.alpha, beta=r.beta, mach=r.mach, lift=r.lift, drag=r.drag, side=r.side, pitch=r.pitch, roll=r.roll, yaw=r.yaw,
               vortex=r.vortex, parts=dict(r.parts), force=r.force.tolist(), moment=r.moment.tolist(), method=r.method)
    return out


def d_q(air, mach):
    """Dynamic pressure, Pa."""
    return .5 * air.rho * (mach * air.a) ** 2


def dressed(m, body, mach, height, warmer=0.0, mats=None):
    """The body with the surface finish and skin temperatures of its layers, for the friction."""
    return hot.dress(body, m, mats or library(), mach, W.atmosphere(height, warmer))


def run(m, o, progress=None, stop=None, gpu=True, mats=None):
    """Airflow over a model. o: mach, alpha, beta, height, warmer, method, detail, curve (True for a range of angles)."""
    s = flight.settings(m)
    air = W.atmosphere(o["height"], o.get("warmer", 0.0))
    method, why = method_for(o["mach"], o["method"])
    mach, V, F = o["mach"], *outside(m)
    tick = progress or (lambda x: None)
    angles = [o["alpha"]]
    if method == "Quick":
        b = dressed(m, W.prepare(V, F, W.PANELS[o["detail"]]), mach, o["height"], o.get("warmer", 0.0), mats)
        re = max(W.reynolds(air, max(mach, .01), b.chord), 1e4)
        q = W.Quick(b, mach, None, stop)
        tick(.4)
        main = q.run(o["alpha"], o["beta"], s["controls"], re)
        rows = []
        if o["curve"]:
            for i, a in enumerate(flight.ALPHAS):
                if stop and stop():
                    raise W.Stopped
                rows.append(q.run(a, o["beta"], s["controls"], re))
                tick(.4 + .5 * (i + 1) / len(flight.ALPHAS))
        air_lines, jumps = surface_lines(b, main.flow), np.zeros((0, 3))
    else:
        x = surfaces.moved(m)                          # the same wing, with its control surfaces turned; its figures stay those of the straight one
        b = whole(V, F)
        if x is not m:
            b = replace(whole(*outside(x)), area=b.area, span=b.span, chord=b.chord, centre=b.centre)
        b = dressed(x, b, mach, o["height"], o.get("warmer", 0.0), mats)
        re = max(W.reynolds(air, mach, b.chord), 1e4)
        angles += [a for a in CURVE if a != o["alpha"]] if o["curve"] else []
        rows = []
        for i, a in enumerate(angles):
            cells = flow.CELLS[o["detail"]] / (1 if gpu else flow.SLOW)
            r, f = flow.solve(b, a, mach, o["beta"], o["detail"], re, lambda x, _: tick((i + x) / len(angles) * .97), stop, cells=cells, card=gpu)
            rows.append(r)
            if i == 0:
                main, air_lines, jumps = r, field_lines(b, f, o["alpha"], o["beta"]), shocks(f, b)
        rows = sorted(rows, key=lambda r: r.alpha) if o["curve"] else []
    tick(1.0)
    top, how = flight.stall_angle(b, mach, o["height"])
    notes = list(dict.fromkeys(([why] if why else []) + main.note + [n for r in rows for n in r.note]))
    if method == "Detailed" and any(k.angle and not k.pieces for k in s["controls"]):
        notes.append("Control surfaces set by shares of the span stay straight in the detailed method. Mark their faces in the Model tab to turn them there too")
    if method == "Quick" and any(k.angle for k in s["controls"]):
        notes.append("The quick method gives a control surface its full ideal effect. Real air breaks away behind it at large angles, so the effect is then smaller")
    notes += surfaces.problems(m)
    if method == "Detailed":
        notes.append("The detailed method counts friction as drag only, so its lift is a few percent too high")
    if m.features:
        notes.append("Openings are closed over, and air does not enter the ducts")
    if o["alpha"] > top:
        notes.append(f"This angle is past the estimated stall at {top:.0f}°, so the lift shown is too high")
    d = _plain(main)
    d["hinge"] = {k: float(v * d_q(air, mach)) for k, v in main.hinge.items()}
    d["friction"] = hot.friction_table(m, b, mats or library(), max(mach, .01), air)
    d.update(model=m.name, height=o["height"], speed=mach * air.a, q=float(d_q(air, mach)), re=float(re), area=b.area, span=b.span,
             chord=b.chord, centre=b.centre.tolist(), V=b.V.astype(np.float32), F=b.F.astype(np.int32), cp=main.cp.astype(np.float32),
             lines=air_lines, shocks=jumps.astype(np.float32), notes=notes, stall=top, stall_how=how, tails=b.V[b.tails[:, :2]].astype(np.float32),
             curve=dict(alpha=[r.alpha for r in rows], lift=[r.lift for r in rows], drag=[r.drag for r in rows], pitch=[r.pitch for r in rows]))
    return d


# ---------------------------------------------------------------- drawing the air

def _pack(rows):
    """Lines of different length as one array of points and their lengths."""
    rows = [np.asarray(r, np.float32) for r in rows if len(r) > 2]
    return dict(points=np.concatenate(rows) if rows else np.zeros((0, 3), np.float32), count=[len(r) for r in rows])


def surface_lines(b, speed, n=70, steps=160):
    """Paths of the air along the surface."""
    from scipy.spatial import cKDTree
    c, nn, a = W.geometry(b.V, b.F)
    size = float(np.ptp(b.V, axis=0).max())
    tree = cKDTree(c)
    front = c[:, 0] > np.quantile(c[:, 0], .35)
    rng = np.random.default_rng(1)
    start = rng.choice(len(c), min(n, int(front.sum())), replace=False, p=np.where(front, a, 0) / a[front].sum())
    P, f, h, wide = c[start].copy(), start, size / 120, np.sqrt(a)
    rows, live = [[p] for p in P], np.ones(len(P), bool)
    for _ in range(steps):
        v = speed[f]
        s = np.linalg.norm(v, axis=1)
        live &= s > .05
        if not live.any():
            break
        Q = P + h * v / np.maximum(s, 1e-9)[:, None]
        d, near = tree.query(Q, k=8)
        turn = (nn[near] * nn[f][:, None]).sum(-1) < .2           # not through to the other side of a thin wing
        near = near[np.arange(len(Q)), np.where(turn, np.inf, d).argmin(1)]
        gone = turn.all(1) | (np.where(turn, np.inf, d).min(1) > np.maximum(h, wide[near]))
        live &= ~gone
        Q -= ((Q - c[near]) * nn[near]).sum(1)[:, None] * nn[near]
        for i in np.flatnonzero(live):
            rows[i].append(Q[i] + size / 500 * nn[near[i]])
        P, f = np.where(live[:, None], Q, P), np.where(live, near, f)
    return _pack(rows)


def field_lines(b, f, alpha, beta, n=9, steps=420):
    """Paths of the air past the model, started ahead of it."""
    lo, hi = b.V.min(0), b.V.max(0)
    size = float((hi - lo).max())
    u = W.wind_vector(alpha, beta)
    y = np.linspace(lo[1], hi[1], 2 * n + 1) * .98 + .02 * b.centre[1]
    T = b.V[b.F]
    P = []
    for q in y:                                                  # just above and below the leading edge of each slice
        cut = W._slice(T, q)
        if len(cut):
            at = cut.reshape(-1, 2)[cut.reshape(-1, 2)[:, 0].argmax()]
            P += [[at[0], q, at[1]] + np.array([0, 0, k * size]) for k in (-.04, -.008, .008, .04)]
    P = np.array(P) - u * .25 * size
    h, rows, live = size / 110, [[p] for p in P], np.ones(len(P), bool)
    for _ in range(steps):
        v, _, _, ok = f.at(P)
        s = np.linalg.norm(v, axis=1)
        half, _, _, ok2 = f.at(P + h / 2 * v / np.maximum(s, 1e-6)[:, None])
        s2 = np.linalg.norm(half, axis=1)
        live &= ok & ok2 & (s2 > .03) & (P[:, 0] > lo[0] - .8 * size)
        if not live.any():
            break
        P = np.where(live[:, None], P + h * half / np.maximum(s2, 1e-6)[:, None], P)
        for i in np.flatnonzero(live):
            rows[i].append(P[i].copy())
    return _pack(rows)


def shocks(f, body, most=5000):
    """Places where the air crosses a shock: it meets a steep rise in pressure faster than sound, measured along that rise."""
    nx, ny, nz = f.box.shape
    q = f.q.reshape(5, nz, ny, nx)
    if f.mach < .5:
        return np.zeros((0, 3))
    p, c = q[4], f.box.c
    g = [np.gradient(p, c[a], axis=2 - a) if len(c[a]) > 1 else np.zeros_like(p) for a in range(3)]
    size = np.sqrt(sum(x * x for x in g))
    wide = [np.diff(e) for e in f.box.edges]
    step = sum(np.abs(g[a]) / np.maximum(size, 1e-12) * wide[a].reshape([-1 if k == 2 - a else 1 for k in range(3)]) for a in range(3))
    along = sum(q[1 + a] * g[a] for a in range(3)) / np.maximum(size, 1e-12)
    inside = f.box.link.reshape(nz, ny, nx) == -2
    beside = f.box.link.reshape(nz, ny, nx) >= 0
    on = (along / np.sqrt(1.4 * p / q[0]) > 1) & (size * step / p > .06) & ~inside & ~beside
    k = np.flatnonzero(on)
    lo, hi, far = body.V.min(0), body.V.max(0), .3 * np.ptp(body.V, axis=0).max()
    P = f.box.middle(k)
    k = k[((P > lo - far) & (P < hi + far)).all(1)]              # further out they only hide the model
    if len(k) > most:
        k = np.random.default_rng(0).choice(k, most, replace=False)
    P = f.box.middle(k)
    if f.half and len(P):
        P = np.concatenate([P, P * [1, -1, 1] + [0, 2 * f.y0, 0]])
    return P


# ---------------------------------------------------------------- echo of edges

def edge_echoes(m, f, pol="V", azimuths=(0.0,), elevation=0.0, mats=None):
    """The strongest echo of each straight sharp edge over the given directions, in m2: (ends (n, 2, 3), echo area, all edges together)."""
    from .rcs import Body, _edge_field, direction
    body = Body.of(m)
    E = body.edges
    n = len(E["a"])
    if not n:
        return np.zeros((0, 2, 3)), np.zeros(0), 0.0
    k = 2 * np.pi * f / C0
    ends = np.stack([E["a"], E["b"]], 1)
    d = ends[:, 1] - ends[:, 0]
    d /= np.linalg.norm(d, axis=1)[:, None]
    # pieces of one straight edge echo as one
    key = np.round(ends / (1e-5 * body.size)).astype(np.int64)
    at, top = {}, np.arange(n)

    def root(i):
        while top[i] != i:
            top[i] = top[top[i]]
            i = top[i]
        return i
    for i in range(n):
        for e in (0, 1):
            for j in at.setdefault(tuple(key[i, e]), []):
                if abs(d[i] @ d[j]) > .9999:
                    top[root(i)] = root(j)
            at[tuple(key[i, e])].append(i)
    group = np.unique([root(i) for i in range(n)], return_inverse=True)[1]
    best, whole_ = np.zeros(group.max() + 1), 0.0
    for a in np.atleast_1d(azimuths):
        u = np.asarray(direction(float(a), elevation), float).reshape(3)
        x = _edge_field(body, m.stacks, f, k, u, u, np.inf, np.inf, True, pol, pol, None, mats, [])
        s = np.bincount(group, x.real, len(best)) + 1j * np.bincount(group, x.imag, len(best))
        best = np.maximum(best, 4 * np.pi * np.abs(s) ** 2)
        whole_ = max(whole_, 4 * np.pi * abs(x.sum()) ** 2)
    return ends, best[group], float(whole_)


def nose_echo(radius, wedge, f, pol="V", level=True):
    """Echo area per square metre of length of a straight leading edge seen square-on: sharp (radius 0) or rounded.

    Sharp: Ufimtsev's edge wave. Rounded: the broadside echo of a cylinder, 2 pi r / wavelength, from physical optics.
    Near a wavelength over 2 pi neither holds well; the larger of the two is returned there. wedge: angle of the metal, degrees.
    """
    from .rcs import ufimtsev
    out = np.radians(360 - wedge)
    f1, g1 = ufimtsev(np.array([out / 2]), np.array([out]), phi0=np.array([out / 2]))
    along = (pol == "H") == level                                # electric field along the edge
    sharp = float(np.abs(f1[0] if along else g1[0]) ** 2 / np.pi)
    return np.maximum(sharp, 2 * np.pi * np.asarray(radius, float) * f / C0)


def nose_study(P, chord, f, pol="V", re=6e6, mach=.2, radii=None, progress=None, stop=None):
    """Lift, drag and edge echo of one section against the radius of its leading edge."""
    r0 = section.nose_radius(P)
    radii = np.array([.002, .004, .007, .011, .016, .022, .03]) if radii is None else np.asarray(radii, float)
    n = int(np.argmin(P[:, 0]))
    up, lo = P[n:], P[:n + 1][::-1]
    rise = [np.degrees(np.arctan2(abs(np.interp(.1, s[:, 0], s[:, 1]) - np.interp(.02, s[:, 0], s[:, 1])), .08)) for s in (up, lo)]
    wedge = float(np.clip(sum(rise), 2, 120))
    top, drag, echo = [], [], []
    for i, r in enumerate(radii):
        if stop and stop():
            raise W.Stopped
        d = section.polar(section.with_nose(P, r), re, mach, 0, 20, 1)
        top.append(d["stall"][1] if d["stall"] else float(d["cl"].max()))
        drag.append(float(d["cd"].min()))
        echo.append(float(nose_echo(r * chord, wedge, f, pol)))
        if progress:
            progress((i + 1) / len(radii))
    return dict(radius=radii, top=np.array(top), drag=np.array(drag), echo=np.array(echo), now=r0, wedge=wedge, chord=chord, freq=f, pol=pol)


# ---------------------------------------------------------------- flight

def fly(m, o, kind, curve=None, progress=None, stop=None, mats=None):
    """Flight figures. kind: aerodynamics, powered, gliding or hover."""
    s = flight.settings(m)
    if kind != "aerodynamics" and s["mass"] <= 0:
        raise ValueError("Type the mass first")
    cg = flight.centre_of_gravity(m, s["cg"])
    air = W.atmosphere(o["height"], o.get("warmer", 0.0))
    V, F = outside(m)
    if kind == "hover":
        j = thrust.balance(m, o["height"], 0.0, o.get("warmer", 0.0))
        b = dressed(m, W.prepare(V, F, 600), .2, o["height"], o.get("warmer", 0.0), mats)
        h = flight.hover(m, s["mass"], cg, b.centre, j, o["ground"])
        low = [flight.hover(m, s["mass"], cg, b.centre, j, g) for g in np.linspace(.2, 6, 13) * b.chord]
        t = flight.table(b, min(.2, W.QUICK_MACH), s["controls"], o["height"], progress, stop)
        c = flight.transition(t, s["mass"], air, j) if j["rows"] else None
        return dict(kind=kind, limit=j["limit"], share=j["share"], rows=_rows(j), weight=h["weight"], lift=h["lift"], change=h["change"], how=h["how"], ok=h["ok"],
                    why=h["why"], shares=None if h["share"] is None else h["share"].tolist(), ground=(np.linspace(.2, 6, 13) * b.chord).tolist(),
                    ground_lift=[x["lift"] for x in low], change_over=c and {k: (v.tolist() if hasattr(v, "tolist") else v) for k, v in c.items()}, notes=[])
    mach, notes = o["mach"], []
    b = dressed(m, W.prepare(V, F, W.PANELS["Quick"]), min(mach, W.QUICK_MACH), o["height"], o.get("warmer", 0.0), mats)
    t = flight.table(b, min(mach, W.QUICK_MACH), s["controls"], o["height"], progress, stop)
    if mach > W.QUICK_MACH:
        if not curve or len(curve["alpha"]) < 3:
            raise ValueError("Above Mach 0.7, first calculate the airflow with the detailed method and a curve against angle")
        a = np.asarray(curve["alpha"], float)
        keep = {k: np.interp(a, t.alpha, getattr(t, k)) for k in ("dlift", "ddrag", "dpitch")}
        t = replace(t, mach=mach, alpha=a, lift=np.array(curve["lift"]), drag=np.array(curve["drag"]), pitch=np.array(curve["pitch"]), top=min(t.top, float(a[-1])),
                    method="Detailed", **keep)
        if s["controls"]:
            notes.append("The effect of the control surfaces is taken from Mach 0.7, the fastest the quick method reaches. It is weaker in supersonic flight")
    notes += t.note
    stable = flight.margin(t, cg)
    if kind == "aerodynamics":
        lift, drag, pitch = t.at(o["alpha"])
        return dict(kind=kind, notes=notes, stable=stable, lift=float(lift), drag=float(drag), pitch=float(pitch))
    if kind == "gliding":
        g = flight.gliding(t, s["mass"], cg, air)
        if not g["held"]:
            notes.append("The controls cannot hold the nose at these angles, so the figures assume that something does")
        return dict(kind=kind, notes=notes, stable=stable, **{k: (v.tolist() if hasattr(v, "tolist") else v) for k, v in g.items()})
    j = thrust.balance(m, o["height"], mach, o.get("warmer", 0.0))
    p = flight.powered(t, s["mass"], cg, air, j)
    return dict(kind=kind, notes=notes, stable=stable, limit=j["limit"], share=j["share"], rows=_rows(j), intakes=j["intakes"], level=dict(p["level"].__dict__), climb=p["climb"], turn=p["turn"],
                ram=j["ram"], gross=j["gross"])


def _rows(j):
    return [{k: (v.tolist() if hasattr(v, "tolist") else v) for k, v in r.items()} for r in j["rows"]]


def shape_key(m):
    V, F = outside(m)
    h = hashlib.sha1(np.ascontiguousarray(V).tobytes() + np.ascontiguousarray(F).tobytes())
    ks = [(i, {k: v for k, v in x.items() if k != "name"}) for i, x in enumerate(m.marks) if x["part"] == surfaces.PART]
    if ks:
        h.update(json.dumps(ks, sort_keys=True).encode() + np.isin(m.tags[:, 1], [i for i, _ in ks]).tobytes())
    return h.hexdigest()[:16]


def jets_key(m):
    return [[f["name"], f.get("jet"), f.get("recovery"), openings.flow_area(f), f["at"], f["n"]] for f in thrust.every(m)]


def envelope_key(m):
    """Changes when what the model can fly may have changed."""
    return json.dumps([shape_key(m), m.air, jets_key(m), hot.key(m)], sort_keys=True, default=str)


def envelope(m, height, progress=None, stop=None, machs=ENVELOPE, mats=None):
    """What the model can fly at several speeds up to Mach 0.7, for the test range."""
    s = flight.settings(m)
    if s["mass"] <= 0:
        raise ValueError("Type the mass first")
    cg = flight.centre_of_gravity(m, s["cg"])
    b = W.prepare(*outside(m), W.PANELS["Quick"])
    tables = [flight.table(dressed(m, b, x, height, 0.0, mats), x, s["controls"], height, lambda q, i=i: progress and progress((i + q) / len(machs)), stop, (-4.0, 0.0, 4.0, 8.0, 14.0, 20.0, 25.0))
              for i, x in enumerate(machs)]
    e = flight.envelope(tables, s["mass"], cg, lambda x: thrust.balance(m, height, x), height)
    e["hover"] = flight.hover(m, s["mass"], cg, b.centre, thrust.balance(m, height), 100 * b.chord)["ok"]
    return e
