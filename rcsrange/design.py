"""Search for layer orders and thicknesses that reflect least, within limits on thickness, weight and materials."""
from __future__ import annotations

from itertools import product

import numpy as np

from .const import C0, ETA0
from .materials import AIR, PEC, library
from .simulate import Cancelled
from .stack import Layer, Stack, _admittance, _nz, flat_response, gather

SHEET = "Resistive sheet"
OHMS = (20.0, 3000.0)
THINNEST = 1e-4
TRY, KEEP, POP, ROUNDS = 80, 12, 48, 70


def _reflect(order, d, ohm, freqs, angles, props, base):
    """Mean reflected power (candidates, frequencies) over angles and both polarizations. d, ohm: (candidates, layers)."""
    out = np.empty((len(d), len(freqs)))
    s2 = np.sin(np.asarray(angles)) ** 2
    for i, f in enumerate(freqs):
        k0, tot = 2 * np.pi * f / C0, 0.0
        for p in (0, 1):
            y0, _ = _admittance(1 + 0j, 1 + 0j, s2, p)
            below = None if base == PEC else np.broadcast_to(_admittance(*props[base][i], s2, p)[0], (len(d), len(s2)))
            for j, m in enumerate(order):
                if m == SHEET:
                    below = None if below is None else below + ETA0 / ohm[:, j:j + 1]
                    continue
                y, q = _admittance(*props[m][i], s2, p)
                r = -1.0 if below is None else (y - below) / (y + below)
                rt = r * np.exp(-2j * k0 * q * d[:, j:j + 1])
                below = y * (1 - rt) / _nz(1 + rt)
            tot = tot + (1.0 if below is None else np.abs((y0 - below) / (y0 + below)) ** 2)
        out[:, i] = np.mean(tot * np.ones((len(d), len(s2))), -1) / 2
    return out


def search(f1, f2, materials, most_layers=3, max_thickness=.02, max_weight=None, base=PEC, angles=(0.0,), worst=True,
           mats=None, outer=None, progress=None, stop=None, n_freq=9, seed=0, results=8):
    """Best stacks found, as [dict(stack, level (dB), thickness, weight)], and notes.

    materials: names, which may include Air and the resistive sheet. max_weight: kg/m2.
    outer: names allowed on the outside. worst: judge by the worst frequency instead of the average.
    """
    lib, rng, notes = mats or library(), np.random.default_rng(seed), []
    freqs = np.geomspace(f1, f2, n_freq) if f2 > f1 else np.array([f1])
    use = list(dict.fromkeys(materials))
    if max_weight:
        lack = [m for m in use if m not in (AIR, SHEET) and not lib[m].density]
        if lack:
            notes.append("Left out, because their density is missing and weight is limited: " + ", ".join(lack))
            use = [m for m in use if m not in lack]
    props, bad = {}, []
    for m in {*use, base} - {SHEET, PEC}:
        try:
            got = [lib[m].props(f) for f in freqs]
        except ValueError:
            bad.append(m)
            continue
        props[m] = [g[:2] for g in got]
        notes += [w for g in got for w in g[2]]
    if base in bad:
        raise ValueError(f"{base} has no radar data")
    use = [m for m in use if m not in bad]
    notes += [f"{m} is left out, because it has no radar data" for m in bad]

    def sensible(o):
        return (all(a != b for a, b in zip(o, o[1:])) and o[-1] != AIR and not (o[0] == SHEET and base == PEC)
                and any(m not in (AIR,) for m in o) and (outer is None or o[-1] in outer))
    orders = [o for k in range(1, most_layers + 1) for o in product(use, repeat=k) if sensible(o)]
    if not orders:
        raise ValueError("No order of these materials is possible. Choose more materials")
    if len(orders) > 1500:
        notes.append(f"{len(orders)} orders are possible. 1500 of them, chosen at random, were tried")
        orders = [orders[i] for i in rng.choice(len(orders), 1500, replace=False)]
    rho = {m: (lib[m].density or 0.0) if m not in (AIR, SHEET) else 0.0 for m in use}

    def decode(o, x):
        """Numbers from 0 to 1 into thicknesses and sheet resistances that keep to the limits."""
        slab = np.array([m != SHEET for m in o])
        d = np.where(slab, THINNEST + x * (max_thickness - THINNEST), 0.0)
        tot = d.sum(1, keepdims=True)
        d = d * np.minimum(1, max_thickness / np.maximum(tot, 1e-12))
        if max_weight:
            w = (d * [rho[m] for m in o]).sum(1, keepdims=True)
            d = np.where([rho[m] > 0 for m in o], d * np.minimum(1, max_weight / np.maximum(w, 1e-12)), d)
        return d, OHMS[0] * (OHMS[1] / OHMS[0]) ** x

    def score(o, x):
        d, ohm = decode(o, x)
        r = _reflect(o, d, ohm, freqs, angles, props, base)
        return r.max(1) if worst else r.mean(1)

    def tell(x):
        if stop and stop():
            raise Cancelled
        if progress:
            progress(x)
    first = []
    for i, o in enumerate(orders):
        x = rng.random((TRY, len(o)))
        s = score(o, x)
        first.append((float(s.min()), i, x[np.argsort(s)]))
        tell(.4 * (i + 1) / len(orders))
    first.sort(key=lambda a: a[0])
    found = []
    for k, (_, i, x) in enumerate(first[:KEEP]):       # differential evolution on the most promising orders
        o, x = orders[i], x[:POP]
        s = score(o, x)
        for _ in range(ROUNDS):
            a, b, c = (x[rng.permutation(len(x))] for _ in range(3))
            lead = x[np.argmin(s)]
            v = a + .6 * (b - c) + .4 * (lead - a) * (rng.random((len(x), 1)) < .5)
            v = np.where(rng.random(x.shape) < .85, v, x)
            v = np.where((v < 0) | (v > 1), rng.random(x.shape), v)
            t = score(o, v)
            x, s = np.where((t < s)[:, None], v, x), np.minimum(s, t)
        j = int(np.argmin(s))
        d, ohm = decode(o, x[j:j + 1])
        layers = [Layer(AIR, 0.0, sheet_ohm=float(np.round(ohm[0, q], 1))) if m == SHEET
                  else Layer(m, float(np.round(d[0, q], 6))) for q, m in enumerate(o)]
        st = Stack("Design", base, layers)
        r = np.array([flat_response(st, f, np.asarray(angles, float), lib)["R"].mean() for f in freqs])
        found.append(dict(stack=st, level=float(10 * np.log10(max(r.max() if worst else r.mean(), 1e-12))), thickness=st.thickness(),
                          weight=float(sum(l.thickness * rho.get(l.material, 0) for l in layers)),
                          unweighed=sorted({m for m in o if m not in (AIR, SHEET) and not lib[m].density})))
        tell(.4 + .6 * (k + 1) / min(KEEP, len(first)))
    found.sort(key=lambda a: a["level"])
    return found[:results], gather(notes)
