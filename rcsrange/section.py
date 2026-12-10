"""Wing sections: lift, drag, pitching moment and stall of a two-dimensional outline.

Pressure comes from vortex panels of linearly varying strength (Kuethe and Chow), friction from boundary-layer
formulas marched along that pressure: Thwaites (laminar), Michel (transition), Head (turbulent), and Squire and Young
for the drag left in the wake. Air that has left the surface is handled by Kirchhoff's lift factor.
An outline is (n, 2) points from the trailing edge, along the lower side to the nose, and back along the upper side.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

SEPARATED = 1.8                    # shape factor taken as separated: the low end of the 1.8 to 2.4 usually given for Head's method
TAIL = .975                         # share of the chord where the friction is read; the last panels are not trusted


def naca(code, n=160):
    """A standard four-digit NACA section with a closed trailing edge, e.g. "0012"."""
    code = "".join(c for c in str(code).upper().replace("NACA", "") if c.isalnum())
    if len(code) != 4 or not code.isdigit():
        raise ValueError("Type a four-digit NACA section, such as 0012 or 2412")
    m, p, t = int(code[0]) / 100, int(code[1]) / 10, int(code[2:]) / 100
    if t <= 0:
        raise ValueError("The last two digits are the thickness in percent, and cannot be 00")
    x = (1 - np.cos(np.linspace(0, np.pi, n // 2 + 1))) / 2
    y = 5 * t * (.2969 * np.sqrt(x) - .126 * x - .3516 * x ** 2 + .2843 * x ** 3 - .1036 * x ** 4)
    y[-1] = 0
    if m and p:
        c = np.where(x < p, m / p ** 2 * (2 * p * x - x ** 2), m / (1 - p) ** 2 * (1 - 2 * p + 2 * p * x - x ** 2))
        a = np.arctan(np.where(x < p, 2 * m / p ** 2 * (p - x), 2 * m / (1 - p) ** 2 * (p - x)))
    else:
        c, a = 0 * x, 0 * x
    up, lo = np.stack([x - y * np.sin(a), c + y * np.cos(a)], 1), np.stack([x + y * np.sin(a), c - y * np.cos(a)], 1)
    return np.vstack([lo[::-1], up[1:]])


def normal(P, n=160):
    """An outline made ready: chord from (0, 0) to (1, 0), right order, closed trailing edge and even spacing."""
    from scipy.interpolate import PchipInterpolator
    P = np.asarray(P, float).reshape(-1, 2)
    P = P[np.r_[True, np.linalg.norm(np.diff(P, axis=0), axis=1) > 1e-9 * np.ptp(P)]]
    if len(P) < 6:
        raise ValueError("A wing section needs at least six points")
    tail = int(np.argmax(P[:, 0]))
    if np.linalg.norm(P[0] - P[-1]) < .02 * np.ptp(P[:, 0]) and abs(P[0, 0] - P[tail, 0]) < .02 * np.ptp(P[:, 0]):
        te = (P[0] + P[-1]) / 2
        Q = P if np.linalg.norm(P[0] - P[-1]) > 1e-9 * np.ptp(P) else P[:-1]
    else:
        Q = np.roll(P, -tail, 0)
        te = Q[0]
    x, y = Q.T
    if (x * np.roll(y, -1) - y * np.roll(x, -1)).sum() > 0:       # anticlockwise: the upper side came first
        Q = Q[::-1]
    nose = int(np.argmax(np.linalg.norm(Q - te, axis=1)))
    c = te - Q[nose]
    size = np.hypot(*c)
    c = c / size
    R = (Q - Q[nose]) @ np.array([[c[0], -c[1]], [c[1], c[0]]]) / size
    x = (1 - np.cos(np.linspace(0, np.pi, n // 2 + 1))) / 2
    sides = []
    for s in (R[:nose + 1][::-1], R[nose:]):
        s = np.vstack([s, [[1, 0]]]) if s[-1, 0] < 1 - 1e-9 else s
        arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(s, axis=0), axis=1))]
        arc, at = np.unique(arc, return_index=True)
        new = np.stack([PchipInterpolator(arc, s[at, k])(x * arc[-1]) for k in (0, 1)], 1)
        gap = new[-1, 1]
        new[:, 1] -= gap * np.clip(new[:, 0], 0, 1) ** 4 if abs(gap) < .02 else 0
        new[-1] = [1, 0]
        sides.append(new)
    return np.vstack([sides[0][::-1], sides[1][1:]])


def read(path):
    """A section file: two columns of x and y, in either common order."""
    rows = []
    for line in open(path, encoding="utf-8", errors="replace"):
        try:
            v = [float(w) for w in line.replace(",", " ").split()]
        except ValueError:
            continue
        if len(v) == 2:
            rows.append(v)
    P = np.array(rows).reshape(-1, 2)
    if len(P) and (P[0] > 1.5).all():                             # a line giving the number of points on each side
        k = int(P[0, 0])
        P = np.vstack([P[1:k + 1][::-1], P[k + 1:]])
    if len(P) < 6:
        raise ValueError("No wing section was found in this file. It needs two columns, x and y")
    half = np.flatnonzero(np.diff(P[:, 0]) < -.5 * np.ptp(P[:, 0]))
    if len(half) == 1:                                           # both sides run from nose to tail
        P = np.vstack([P[:half[0] + 1][::-1], P[half[0] + 1:]])
    return normal(P)


def with_nose(P, radius):
    """The same section with another leading-edge radius, in chords (NACA's rule for changed noses: the change is carried
    by the root term of the thickness and fades out along the chord)."""
    P = np.asarray(P, float)
    nose = int(np.argmin(P[:, 0]))
    r0 = nose_radius(P)
    if radius < 0:
        raise ValueError("The radius of the leading edge cannot be negative")
    x = np.clip(P[:, 0], 0, 1)
    gain = (np.sqrt(2 * radius) - np.sqrt(2 * r0)) * np.sqrt(x) * (1 - x) * np.exp(-6 * x)
    Q = P.copy()
    Q[:nose, 1] -= gain[:nose]
    Q[nose + 1:, 1] += gain[nose + 1:]
    return Q


def nose_radius(P):
    """Leading-edge radius in chords, from the root term of the thickness near the nose."""
    P = np.asarray(P, float)
    n = int(np.argmin(P[:, 0]))
    x = np.array([.002, .005, .01, .02])
    lo, up = P[:n + 1][::-1], P[n:]
    t = (np.interp(x, up[:, 0], up[:, 1]) - np.interp(x, lo[:, 0], lo[:, 1])) / 2
    a = np.linalg.lstsq(np.stack([np.sqrt(x), x], 1), t, rcond=None)[0][0]
    return float(max(a, 0) ** 2 / 2)


# ---------------------------------------------------------------- pressure

def _panels(P):
    """(normal, tangential) velocity at each panel middle from unit vortex strength at each corner."""
    A, B = P[:-1], P[1:]
    m = len(A)
    d = B - A
    S, th = np.hypot(*d.T), np.arctan2(d[:, 1], d[:, 0])
    X = (A + B) / 2
    dt = th[:, None] - th[None]
    r = X[:, None] - A[None]
    c, s = np.cos(th), np.sin(th)
    a = -r[..., 0] * c - r[..., 1] * s
    b = (r ** 2).sum(-1)
    C, D = np.sin(dt), np.cos(dt)
    e = r[..., 0] * s - r[..., 1] * c
    with np.errstate(divide="ignore", invalid="ignore"):
        F = np.log1p(S * (S + 2 * a) / b)
    G = np.arctan2(e * S, b + a * S)
    t2 = th[:, None] - 2 * th[None]
    p = r[..., 0] * np.sin(t2) + r[..., 1] * np.cos(t2)
    q = r[..., 0] * np.cos(t2) - r[..., 1] * np.sin(t2)
    N2 = D + .5 * q * F / S - (a * C + D * e) * G / S
    N1 = .5 * D * F + C * G - N2
    T2 = C + .5 * p * F / S + (a * D - C * e) * G / S
    T1 = .5 * C * F - D * G - T2
    i = np.arange(m)
    N1[i, i], N2[i, i], T1[i, i], T2[i, i] = -1, 1, np.pi / 2, np.pi / 2
    An, At = np.zeros((m + 1, m + 1)), np.zeros((m, m + 1))
    An[:m, :m] += N1
    An[:m, 1:] += N2
    At[:, :m] += T1
    At[:, 1:] += T2
    An[m, 0] = An[m, m] = 1                                      # air leaves the trailing edge smoothly
    return X, S, th, An, At, N1 + N2, T1 + T2


@dataclass
class Flow:
    X: np.ndarray          # panel middles
    V: np.ndarray          # speed along the surface over the wind's, positive clockwise
    cp: np.ndarray
    cl: float
    cm: float              # about a quarter of the chord


def pressures(P, alphas, mach=0.0, push=0.0, ready=None):
    """Pressure, lift and moment at each angle in degrees. push (panels, angles) is the speed, over the wind's, at which
    the slowed air near the surface pushes the outer flow away. Without it there is no friction."""
    X, S, th, An, At, En, Et = ready or _panels(P)
    al = np.radians(np.atleast_1d(alphas).astype(float))
    q = np.zeros((len(X), len(al))) + push
    source = q / (2 * np.pi)                                     # a source is a vortex with its flow turned a quarter round
    g = np.linalg.solve(An, np.vstack([np.sin(th[:, None] - al) + q - Et @ source, 0 * al]))
    V = np.cos(th[:, None] - al) + At @ g - En @ source
    out = []
    beta = np.sqrt(max(1 - mach ** 2, .05))
    for k, a in enumerate(al):
        cp = 1 - V[:, k] ** 2
        if mach:                                                  # Karman and Tsien
            least = -2 / (1.4 * mach ** 2)                       # no air left at all; the formula breaks down before that
            low = beta + mach ** 2 / (1 + beta) * cp / 2
            cp = np.maximum(np.where(low > .1 * beta, cp / np.where(low > .1 * beta, low, 1), least), least)
        dx, dy = S * np.cos(th), S * np.sin(th)
        fx, fy = cp * dy, -cp * dx                               # clockwise order: outward normal is (-sin, cos)
        cl = fy.sum() * np.cos(a) - fx.sum() * np.sin(a)
        cm = -((X[:, 0] - .25) * fy - X[:, 1] * fx).sum()
        out.append(Flow(X, V[:, k], cp, float(cl), float(cm)))
    return out


# ---------------------------------------------------------------- friction

def _laminar(s, U, re):
    """Thwaites: momentum thickness and pressure-gradient number along one side from the stagnation point."""
    U5 = np.maximum(U, 1e-6) ** 5
    I = np.r_[0, np.cumsum((U5[1:] + U5[:-1]) / 2 * np.diff(s))]
    I += U5[0] * s[0] / 6
    th = np.sqrt(.45 * I / (re * np.maximum(U, 1e-6) ** 6))
    lam = np.clip(th ** 2 * re * np.gradient(U, s), -.12, .25)
    return th, lam


def _h1(H):
    """Head's link between shape factors, in the usual two pieces."""
    return np.where(H <= 1.6, 3.3 + .8234 * np.maximum(H - 1.1, 1e-4) ** -1.287, 3.3 + 1.5501 * np.maximum(H - .6778, 1e-4) ** -3.064)


def _h(H1):
    return np.where(H1 <= 3.32, 3.0, np.where(H1 < 5.3, .6778 + 1.1536 * np.maximum(H1 - 3.3, 1e-4) ** -.326,
                                              1.1 + .86 * np.maximum(H1 - 3.3, 1e-4) ** -.777))


def side_layer(s, U, re, trip=None):
    """Boundary layer of one side: distances s in chords from the stagnation point, speeds U there.
    Returns dict(theta, H, cf, turn, gone): turn is the index of transition, gone of separation, or None."""
    n = len(s)
    th, lam = _laminar(s, U, re)
    rs, rt = re * U * s, re * U * th
    with np.errstate(divide="ignore", invalid="ignore"):
        michel = rt > 1.174 * (1 + 22400 / rs) * rs ** .46
    lam_sep = (lam < -.09) & (np.arange(n) > 2)                 # a short bubble, after which the air is turbulent
    hit = np.flatnonzero((michel & (rs > 1e4)) | lam_sep | ((s >= trip) if trip is not None else False))
    turn = int(hit[0]) if len(hit) else n
    z = .25 - lam
    H = np.clip(2 + 4.14 * z - 83.5 * z ** 2 + 854 * z ** 3 - 3337 * z ** 4 + 4576 * z ** 5, 2, 3.7)
    l = np.clip(lam + .09, 0, None) ** .62
    cf = 2 * l / np.maximum(rt, 1)
    theta, gone = th.copy(), None
    if turn < n:
        U_, ds = np.maximum(U, 1e-4), np.diff(s)
        G = np.gradient(U, s)
        t, h1 = max(th[turn], 1e-9), float(_h1(np.array(1.4)))

        def rate(t, h1, u, g):
            h = float(_h(np.array(h1)))
            r = max(re * u * t, 10.0)
            c = .246 * 10 ** (-.678 * h) * r ** -.268
            return c / 2 - (h + 2) * t / u * g, (.0306 * max(h1 - 3, 1e-4) ** -.6169 * u - h1 * (t * g + u * (c / 2 - (h + 2) * t / u * g))) / (u * t), c, h
        for i in range(turn, n):
            _, _, c, h = rate(t, h1, U_[i], G[i])
            theta[i], H[i], cf[i] = t, h, c
            if h1 <= 3.32 or h > SEPARATED:
                gone = i
                theta[i:], H[i:], cf[i:] = t, h, 0
                break
            if i == n - 1:
                break
            steps = int(np.clip(np.ceil(ds[i] / (4 * t)), 4, 200))
            for k in range(steps):
                w = (k + .5) / steps
                u, g = U_[i] + w * (U_[i + 1] - U_[i]), G[i] + w * (G[i + 1] - G[i])
                a, b, *_ = rate(t, h1, u, g)
                hs = ds[i] / steps / 2
                a, b, *_ = rate(max(t + hs * a, 1e-9), max(h1 + hs * b, 3.05), u, g)
                t, h1 = max(t + 2 * hs * a, 1e-9), float(np.clip(h1 + 2 * hs * b, 3.05, 12))
    return dict(theta=theta, H=H, cf=cf, turn=turn if turn < n else None, gone=gone, s=s)


def _layers(f, re, tripped):
    """Boundary layers of both sides of one flow, and the friction drag they leave."""
    stop = np.flatnonzero(np.diff(np.sign(f.V)) > 0)
    near = int(stop[np.argmin(f.X[stop, 0])]) if len(stop) else int(np.argmin(f.X[:, 0]))
    S = np.r_[0, np.cumsum(np.linalg.norm(np.diff(f.X, axis=0), axis=1))]
    v0, v1 = f.V[near], f.V[near + 1]
    s0 = S[near] + (S[near + 1] - S[near]) * np.clip(-v0 / (v1 - v0 if v1 != v0 else 1), .02, .98)
    sides, cd = {}, 0.0
    for name, idx in (("upper", np.arange(near + 1, len(S))), ("lower", np.arange(near, -1, -1))):
        s, U = np.abs(S[idx] - s0), np.abs(f.V[idx])
        L = side_layer(s, U, re, .05 if tripped else None)
        x = L["x"] = f.X[idx, 0]
        L["idx"], L["U"] = idx, U
        tail = int(np.argmin(np.abs(x - TAIL)))
        if L["gone"] is not None and (x[L["gone"]] > TAIL or L["gone"] >= tail > 10):
            L["gone"] = None                                     # the last panels always slow the air to a stop
        k = L["gone"] if L["gone"] is not None else tail
        L["share"] = 1.0 if L["gone"] is None else float(np.clip(x[k], 0, 1))      # share of the chord with attached air
        cd += 2 * L["theta"][k] * U[k] ** ((min(L["H"][k], 2.5) + 5) / 2)
        sides[name] = L
    return sides, cd


def _push(sides, n):
    """Speed at which each side's boundary layer pushes the outer air away."""
    w = np.zeros(n)
    for L in sides.values():
        d, s = L["U"] * L["theta"] * L["H"], L["s"]
        g = np.gradient(d, s)
        end = L["gone"] if L["gone"] is not None else int(np.argmin(np.abs(L["x"] - TAIL)))
        g[end:] = g[max(end - 1, 0)] if L["gone"] is None else 0
        g[:3] = 0
        w[L["idx"]] = np.clip(g, -.02, .05)
    return w


def analyse(P, alphas, re=6e6, mach=0.0, tripped=False, rounds=8):
    """Lift, drag and moment with friction and stall. Returns one dict per angle."""
    alphas = np.atleast_1d(alphas).astype(float)
    ready = _panels(P)
    n = len(P) - 1
    smooth = pressures(P, alphas, mach, 0.0, ready)
    w, lost_ = np.zeros((n, len(alphas))), np.zeros(len(alphas), bool)
    for i in range(rounds):                                      # pressure and friction each follow the other
        flows = pressures(P, alphas, mach, w, ready)
        for k, (f, f0) in enumerate(zip(flows, smooth)):         # where the two do not settle, keep the pressure without friction
            if abs(f.cl - f0.cl) > .1 + .25 * abs(f0.cl) or not np.isfinite(f.cl):
                w[:, k], flows[k], lost_[k] = 0, f0, True
        both = [_layers(f, re, tripped) for f in flows]
        if i < rounds - 1:
            w = .5 * w + .5 * np.stack([_push(L, n) for L, _ in both], 1)
            w[:, lost_] = 0
    out, zero = [], _zero(P)
    for a, f, f0, (sides, cd) in zip(alphas, flows, smooth, both):
        g = sides["upper" if f.cl >= 0 else "lower"]["share"]
        lift = ((1 + np.sqrt(g)) / 2) ** 2                       # Kirchhoff
        cl = f.cl * lift
        # suction lost from the nose no longer pulls forward: Kirchhoff's drag of air that has left the surface
        lost = abs(f.cl * np.sin(np.radians(a - zero))) * (1 - np.sqrt(g)) ** 2
        cm = f.cm - np.sign(f.cl) * abs(cl) * .25 * (1 - g) ** 2
        out.append(dict(alpha=float(a), cl=float(cl), cd=float(cd + lost), friction=float(cd), separated=float(lost), cm=float(cm),
                        share=float(g), X=f.X, cp=f.cp, sides=sides, cl_smooth=f0.cl,
                        turn={k: None if v["turn"] is None else float(v["x"][v["turn"]]) for k, v in sides.items()}))
    return out


def _zero(P):
    """Angle of no lift, degrees, without friction."""
    a, b = pressures(P, [0, 4])
    return -4 * a.cl / (b.cl - a.cl) if b.cl != a.cl else 0.0


def polar(P, re=6e6, mach=0.0, lo=-6.0, hi=20.0, step=1.0, tripped=False):
    """Curves against angle, and the figures read off them."""
    R = analyse(P, np.arange(lo, hi + step / 2, step), re, mach, tripped)
    d = {k: np.array([r[k] for r in R]) for k in ("alpha", "cl", "cd", "friction", "separated", "cm", "share")}
    up = np.flatnonzero(d["alpha"] >= _zero(P))
    fall = up[:-1][np.diff(d["cl"][up]) < -.01]                   # the first loss of lift; what comes after is not relied on
    d["stall"] = (float(d["alpha"][fall[0]]), float(d["cl"][fall[0]])) if len(fall) else None
    with np.errstate(divide="ignore", invalid="ignore"):
        q = np.where(d["cd"] > 0, d["cl"] / d["cd"], 0)
    d["best"] = (float(d["alpha"][int(np.argmax(q))]), float(q.max()))
    d["notes"] = notes(P, mach, d)
    return d


def notes(P, mach, d=None):
    out = []
    low = min(float(f.cp.min()) for f in pressures(P, [0.0 if d is None else d["best"][0]], mach))
    if mach > .05 and low < critical(mach):
        out.append("Air over this section passes the speed of sound, so a shock wave may form. Wing sections leave that out")
    if nose_radius(P) < .0015:
        out.append("The leading edge is sharp. Air leaves it at small angles, and the stall shown here is too late")
    return out


def critical(mach, g=1.4):
    """Pressure coefficient at which the air reaches the speed of sound."""
    return 2 / (g * mach ** 2) * (((2 + (g - 1) * mach ** 2) / (g + 1)) ** (g / (g - 1)) - 1)


def cut(V, F, at, axis=1):
    """The section of a model on the plane where coordinate `axis` equals `at`, nose to the left. Returns (outline, chord in m)."""
    import trimesh
    n = np.zeros(3)
    n[axis] = 1
    path = trimesh.Trimesh(V, F, process=False).section(plane_origin=n * at, plane_normal=n)
    if path is None or not len(path.entities):
        raise ValueError("The model is not cut by this plane")
    loops = [x for x in path.discrete if len(x) > 3 and np.allclose(x[0], x[-1], atol=1e-6 * np.ptp(V))]
    if not loops:
        raise ValueError("The cut is not a closed outline. Repair the model first")
    other = 2 if axis == 1 else 1
    Q = max(loops, key=lambda x: np.ptp(x[:, 0]))[:-1]
    Q = np.stack([-Q[:, 0], Q[:, other]], 1)                      # the nose of a model is toward +x
    return normal(Q), float(np.ptp(Q[:, 0])), len(loops)
