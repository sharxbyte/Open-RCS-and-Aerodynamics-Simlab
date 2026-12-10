"""Run the test range over time: who detects what, and why not."""
from __future__ import annotations

import numpy as np

from . import air, ocean
from .const import C0
from .physics import SEAWATER_DENSITY, beam_loss, detection_chance, radar_snr, ridge_loss, snr_needed
from .project import Project
from .rcs import Body, scatter, unit

DETECTED, WEAK, HIDDEN, OUTSIDE, NO_PATH = range(5)
STATES = ["Detected", "Too weak", "Hidden", "Outside beam", "No path"]
SIM_RAYS = 20_000
BENT = 41                        # points kept of each bent sound path


class Cancelled(Exception):
    pass


def pairs(p: Project):
    """(emitter, receiver) pairs. Every emitter hears its own echo."""
    out = [(e, e) for e in p.emitters()]
    for r in p.items:
        if r.kind == "receiver":
            out += [(e, r) for e in p.emitters() if not r.listens or e.id in r.listens]
    return out


def _off_beam(it, v, t):
    """Angle between an item's beam and the direction v, split into bearing and elevation, degrees."""
    if it.aim == "track":
        return np.zeros(len(v)), np.zeros(len(v))
    el = np.degrees(np.arcsin(np.clip(v[:, 2], -1, 1))) - it.elevation
    if it.aim == "rotate":                          # the beam passes every bearing once per turn
        return np.zeros(len(v)), el
    b = np.degrees(np.arctan2(v[:, 0], v[:, 1]))
    h = it.bearing + (it.headings(t) - it.heading if it.path["kind"] != "still" else 0)
    return (b - h + 180) % 360 - 180, el


def _beam_db(it, v, t):
    a, b = _off_beam(it, v, t)
    return beam_loss(a, it.beam_az) + beam_loss(b, it.beam_el)


def _bent(site, a, x, f):
    """Bent paths from a to x: (loss, time, direction leaving a, direction from x back along the path, points), or None."""
    ps = ocean.find_paths(site, a, x, f)
    if not ps:
        return None
    best = ps[0]                                    # the strongest sets the angles; echoes add their power
    h = (x - a)[:2] / max(np.hypot(*(x - a)[:2]), 1e-9)
    out, back = np.radians(best.leave), np.radians(best.arrive)
    s = np.linspace(0, best.r[-1], BENT)
    pts = np.c_[a[:2] + s[:, None] * h, np.interp(s, best.r, best.z)]
    return (-10 * np.log10(sum(10 ** (-p.loss / 10) for p in ps)), best.time, np.r_[h * np.cos(out), np.sin(out)],
            -np.r_[h * np.cos(back), np.sin(back)], pts.astype(np.float32))


def run(p: Project, progress=None, stop=None):
    """Returns a dict of plain values and arrays, ready to save with the project."""
    t = np.linspace(0, p.sim["duration"], int(p.sim["samples"]))
    objs = [o for o in p.items if o.kind == "object" and p.model(o.model)]
    prs = pairs(p)
    bodies = {o.model: Body.of(p.model(o.model)) for o in objs}
    rows, warn = [], []
    total = max(1, len(objs) * len(prs))
    for a, o in enumerate(objs):
        X, R = o.position(t), o.rotations(t)
        under = p.site.has_water() & (X[:, 2] < 0)
        for b, (e, r) in enumerate(prs):
            done = a * len(prs) + b

            def tick(x, done=done):
                if stop and stop():
                    raise Cancelled
                if progress:
                    progress((done + x) / total)
            tick(0)
            rows.append(_pair(p, t, o, X, R, under, e, r, bodies[o.model], tick, warn))
    if not objs:
        warn.append("There is no object on the range to look at")
    if not prs:
        warn.append("There is no radar or sonar on the range")
    return dict(t=t, rows=rows, warnings=sorted(set(warn)))


def strength(p, e, rt, rr, ze, zo, zr, s10, tl=None, r=None, warn=None):
    """Received signal above what can just be detected, dB, before terrain, beams and the receiver's own noise.

    rt, rr: distances from the object to emitter and receiver. ze, zo, zr: their heights. s10: echo area in dB of a square metre.
    tl: loss of both sound paths when they were followed, otherwise straight lines are used.
    """
    warn = [] if warn is None else warn
    r, S, site = r or e, e.sens, p.site
    need = snr_needed()
    if e.kind == "sonar":
        alpha = ocean.absorption(site, e.freq, max(0.0, -float(np.mean(zo))))
        if tl is None:
            tl = 20 * np.log10(rt) + alpha * rt + 20 * np.log10(rr) + alpha * rr
        tl = np.where(np.isfinite(tl), tl, 400.0)
        ts = s10 - 10 * np.log10(4 * np.pi)
        if S["mode"] == "range":
            warn.append(f"{e.name}: sensitivity is an assumption. It just detects a target strength of {S['ref']:g} dB at {S['range_m'] / 1000:g} km")
            return 40 * np.log10(S["range_m"]) + 2 * alpha * S["range_m"] - tl + ts - S["ref"]
        noise = S["noise_db"]
        if S.get("sea_noise"):
            noise = ocean.noise_in_beam(e.freq, S.get("bandwidth_hz", 100.0), r.beam_az, r.beam_el, site.wind, site.shipping)
            warn.append(f"{e.name}: the sea's background noise is {noise:.0f} dB in the beam, for {site.wind:g} m/s of wind. Noise "
                        "from the ship that carries the receiver is not included")
        return S["source_db"] - tl + ts - noise - need
    pr = e.pol if r is e or r.rx_pol == "same" else r.rx_pol
    ge, we = air.path_loss(e.freq, ze, zo, rt, site.weather, e.pol)
    gr, wr = air.path_loss(e.freq, zr, zo, rr, site.weather, pr)
    lost = ge + gr + we + wr
    if S["mode"] == "range":                           # the published range already includes the loss in clear air
        warn.append(f"{e.name}: sensitivity is an assumption. It just detects {S['ref']:g} m² at {S['range_m'] / 1000:g} km")
        z0 = float(np.ravel(ze)[0])
        ref = 2 * float(air.path_loss(e.freq, z0, z0, S["range_m"], None, e.pol)[0])
        return 40 * np.log10(S["range_m"] / np.sqrt(rt * rr)) + s10 - 10 * np.log10(max(S["ref"], 1e-12)) + ref - lost
    return radar_snr(S["power_w"], S["gain_db"], e.freq, 10 ** (s10 / 10), rt, rr, S["bandwidth_hz"],
                     S["noise_fig_db"], S["loss_db"], S["pulses"]) - need - lost


def _pair(p, t, o, X, R, under, e, r, body, tick, warn):
    """One emitter, receiver and object. Times t are when the signal reaches the object."""
    n, sonar, site = len(t), e.kind == "sonar", p.site
    mono = r is e
    c = p.sound_speed(max(0.0, -float(np.mean(X[:, 2])))) if sonar else C0
    Te, Tr = e.position(t), r.position(t)
    if sonar and (e.path["kind"] != "still" or r.path["kind"] != "still"):       # places when the sound left, and when the echo came back
        for _ in range(4):
            Te = e.position(t - np.linalg.norm(Te - X, axis=1) / c)
            Tr = r.position(t + np.linalg.norm(Tr - X, axis=1) / c)
    ve, vr = Te - X, Tr - X
    rt, rr = np.maximum(np.linalg.norm(ve, axis=1), 1e-3), np.maximum(np.linalg.norm(vr, axis=1), 1e-3)
    ds, dr = ve / rt[:, None], vr / rr[:, None]                # from the object, toward emitter and receiver
    le, lr = -ds, -dr                                          # from emitter and receiver, along the signal
    state = np.full(n, NO_PATH)
    loss, te, tr = np.zeros(n), rt / c, rr / c
    blocked = np.zeros(n, bool)
    lam = c / e.freq
    wet = (lambda P: site.is_water(P[:, 0], P[:, 1]) & (P[:, 2] <= 0)) if site.has_water() else (lambda P: np.zeros(len(P), bool))
    dry = lambda P: ~wet(P) | (P[:, 2] >= 0)
    ok = (wet(X) & wet(Te) & wet(Tr)) if sonar else (dry(X) & dry(Te) & dry(Tr)) & ~under
    placed = e.path["kind"] == r.path["kind"] == o.path["kind"] == "still"
    still = placed and not o.spinning()
    bent = sonar and site.rays
    legs = [np.zeros((n, BENT, 3), np.float32) for _ in range(1 if mono else 2)] if bent else []
    tl = np.zeros((2, n))
    rays = np.nonzero(ok)[0]
    for i in rays:
        if placed and i > rays[0]:
            k0 = rays[0]
            loss[i], blocked[i], tl[:, i], te[i], tr[i] = loss[k0], blocked[k0], tl[:, k0], te[k0], tr[k0]
            for a in (ds, dr, le, lr, *legs):
                a[i] = a[k0]
            continue
        if bent:
            for j, q in enumerate((Te, Tr) if not mono or (Te[i] != Tr[i]).any() else (Te,)):
                b = _bent(site, q[i], X[i], e.freq)
                if b is None:
                    blocked[i] = True
                    tl[j, i] = np.inf
                    continue
                for k, v in zip(((tl[0], te, le, ds), (tl[1], tr, lr, dr))[j], b):
                    k[i] = v
                if j < len(legs):
                    legs[j][i] = b[4]
            if mono and (Te[i] == Tr[i]).all():
                tl[1, i], tr[i], lr[i], dr[i] = tl[0, i], te[i], le[i], ds[i]
            tick(.5 * i / n)
            continue
        for q, it, along in ((Te, e, le), (Tr, r, lr)) if not mono else ((Te, e, le),):
            d, g = site.profile(q[i], X[i], radar=not sonar)
            if d[-1] < 1:
                continue
            L, b = ridge_loss(d, g, q[i, 2], X[i, 2], lam, curved=not sonar)
            if site.reflect and not sonar and not b:
                off = float(_beam_db(it, along[i:i + 1], t[i:i + 1])[0])
                toward = lambda v, it=it, off=off, i=i: 10 ** ((off - float(_beam_db(it, v[None], t[i:i + 1])[0])) / 20)
                if it.aim == "track":                          # the beam points at the object, so the bounce is off its centre
                    b0 = np.degrees(np.arcsin(np.clip(along[i, 2], -1, 1)))
                    toward = lambda v, it=it, b0=b0: 10 ** (-float(beam_loss(np.degrees(np.arcsin(v[2])) - b0, it.beam_el)) / 20)
                pol = e.pol if it is e or r.rx_pol == "same" else r.rx_pol
                L -= 20 * np.log10(max(air.ground_factor(site, q[i], X[i], e.freq, pol, toward), 1e-3))
            loss[i] += L * (2 if mono else 1)
            blocked[i] |= b
    a1, b1 = _off_beam(e, le, t)
    a2, b2 = _off_beam(r, lr, t)
    beam = (beam_loss(a1, e.beam_az) + beam_loss(b1, e.beam_el) + beam_loss(a2, r.beam_az) + beam_loss(b2, r.beam_el))
    outside = (np.abs(a1) > e.beam_az / 2) | (np.abs(b1) > e.beam_el / 2) | (np.abs(a2) > r.beam_az / 2) | (np.abs(b2) > r.beam_el / 2)
    sigma = np.full(n, np.nan)
    k = np.nonzero(ok)[0]
    if len(k):
        db = np.einsum("nji,nj->ni", R[k], ds[k])
        dr_b = db if mono else np.einsum("nji,nj->ni", R[k], dr[k])
        same = still and len(k) == n
        sel = slice(0, 1) if same else slice(None)
        res = scatter(body, e.freq, unit(db[sel]), unit(dr_b[sel]), rt[k][sel], rr[k][sel], e.pol,
                      (SEAWATER_DENSITY, c) if sonar else None, p.mats(), p.calc["edges"], p.calc["bounces"],
                      progress=(lambda x: tick(.5 + .5 * x)) if bent else tick, max_rays=SIM_RAYS,
                      pol_rx=None if mono or sonar or r.rx_pol == "same" else r.rx_pol, gpu=p.use_gpu())
        sigma[k] = res.sigma if not same else res.sigma[0]
        warn += [f"{o.name}: {w}" for w in res.warnings]
    s10 = 10 * np.log10(np.maximum(np.where(np.isfinite(sigma), sigma, 1e-12), 1e-12))
    margin = strength(p, e, rt, rr, Te[:, 2], X[:, 2], Tr[:, 2], s10, tl.sum(0) if bent else None, r, warn)
    margin = margin - loss - beam - (0 if mono else r.noise)
    in_range = np.maximum(rt, rr) <= e.limit
    margin = np.where(in_range, margin, np.minimum(margin, -1.0))
    if bent:
        margin = np.where(blocked, np.minimum(margin, -1.0), margin)
        warn.append(f"{e.name}: {site.bed_loss:g} dB is assumed lost at each seabed reflection")
    elif sonar:
        warn.append(f"{e.name}: sound is assumed to travel in straight lines")
    if not sonar and site.reflect:
        warn.append("Ground reflection treats the ground as level where the signal bounces")
    hit = ok & (margin >= 0)
    state[ok] = WEAK
    state[ok & outside] = OUTSIDE
    state[ok & blocked] = HIDDEN
    state[hit] = DETECTED
    speed = lambda it, at: (it.position(at + .01) - it.position(at - .01)) / .02
    along = lambda u, v: np.einsum("ij,ij->i", u, v) / c
    vo, ee, rr_ = speed(o, t), along(le, speed(e, t - te)), along(lr, speed(r, t + tr))
    sent, heard = 1 - (along(-ds, vo) - ee) / (1 - ee), 1 + (along(-dr, vo) - rr_) / (1 + rr_)
    shift = sent / heard - 1                        # how much faster or slower the echo arrives than it was sent
    out = dict(object=o.id, emitter=e.id, receiver=r.id, sonar=sonar, state=state, rt=rt, rr=rr, sigma=sigma,
               margin=np.where(ok, margin, np.nan), chance=np.where(ok, detection_chance(margin + snr_needed()), 0.0),
               doppler=shift * e.freq, delay=te + tr)
    if o.spinning():
        V = body.hull()
        v = np.cross(o.spin_axis(), V)                         # speed of each outer point, in body axes
        q = np.einsum("nji,nj->ni", R, ds + dr)
        out["spread"] = np.abs(v @ q.T).max(0) * e.freq / c
        step = o.spin["rpm"] * 360 / 60 * (t[1] - t[0]) if n > 1 else 0
        if abs(step) > 5:
            warn.append(f"{o.name} turns {abs(step):.0f}° between steps. Use more steps or a shorter time to see each turn")
    if bent:
        out["legs"] = legs
    return out
