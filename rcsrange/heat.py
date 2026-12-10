"""Temperature through a stack while it absorbs power: one-dimensional conduction, solved exactly in time."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .materials import AIR, Material, library
from .stack import Stack, absorbed_at_depth

# dry air near 300 K: Incropera, Fundamentals of Heat and Mass Transfer, Table A.4 (entered from memory)
STILL_AIR = Material(AIR, density=1.161, heat_k=.0263, heat_c=1007.0)
COOLING = 10.0                           # W/m2K, typical for still air and radiation together


@dataclass
class Heating:
    z: np.ndarray                        # middle of each slice, m from the body
    edges: np.ndarray
    t: np.ndarray                        # s
    rise: np.ndarray                     # K, (time, slice)
    steady: np.ndarray                   # K
    layer: np.ndarray                    # layer number of each slice
    absorbed: float                      # W/m2
    lost: float                          # W/m2 given off at steady state
    settle: float                        # s, time to 95% of the final warming at the outside


def missing(stack: Stack, mats=None):
    """Materials in the stack that lack density, heat conductivity or heat capacity."""
    lib = {**(mats or library()), AIR: STILL_AIR}
    return sorted({l.material for l in stack.layers if not l.sheet_ohm and not (l.material in lib and lib[l.material].has_heat())})


def warm(stack: Stack, f, density=1.0, theta=0.0, duration=None, mats=None, h=COOLING, steps=61, parts=40) -> Heating:
    """Warming under a steady beam of density W/m2. The body behind is taken to let no heat through, the worst case.

    With air behind the stack, its back is cooled like its front. Metal layers are not slices of their own.
    """
    lack = missing(stack, mats)
    if lack:
        raise ValueError("Heat conductivity, heat capacity or density is missing for " + ", ".join(lack))
    lib = {**(mats or library()), AIR: STILL_AIR}
    edges, dens, lay, sheets = absorbed_at_depth(stack, f, theta, mats, parts)
    if not len(dens):
        raise ValueError("The stack has no layer with a thickness")
    d = np.diff(edges)
    m = [lib[stack.layers[i].material] for i in lay]
    k, c = np.array([x.heat_k for x in m]), np.array([x.density * x.heat_c for x in m]) * d
    q = dens * d
    for i, w in sheets.items():                        # a thin sheet warms the slices it touches
        near = [j for j in (np.searchsorted(lay, i) - 1, np.searchsorted(lay, i)) if 0 <= j < len(d)]
        q[near] += w / len(near)
    n = len(d)
    G = np.zeros((n, n))
    if n > 1:
        g = 1 / (d[:-1] / 2 / k[:-1] + d[1:] / 2 / k[1:])
        i = np.arange(n - 1)
        G[i, i] += g
        G[i + 1, i + 1] += g
        G[i, i + 1] -= g
        G[i + 1, i] -= g
    out = 1 / (1 / h + d[-1] / 2 / k[-1])
    G[-1, -1] += out
    back = 1 / (1 / h + d[0] / 2 / k[0]) if stack.base == AIR else 0.0
    G[0, 0] += back
    r = 1 / np.sqrt(c)
    lam, V = np.linalg.eigh(r[:, None] * G * r)
    a = V.T @ (r * q) * density / lam
    at = lambda t: (r[:, None] * V * a) @ (1 - np.exp(-np.outer(lam, np.atleast_1d(t))))
    steady = r * (V @ a)
    outer = lambda t: at(t)[-1, 0]
    lo, hi = 0.0, 100 / lam[0]
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if outer(mid) < .95 * steady[-1] else (lo, mid)
    t = np.linspace(0, duration or 1.5 * hi, steps)
    return Heating((edges[1:] + edges[:-1]) / 2, edges, t, at(t).T, steady, lay, float(q.sum() * density),
                   float(out * steady[-1] + back * steady[0]), hi)


def faces(body, stacks, f, toward, density=1.0, mats=None, h=COOLING):
    """Steady warming of every face for a beam from one direction, with shadows. Heat does not spread sideways."""
    from .stack import flat_response
    cos = body.n @ toward
    use = body.model.face_stack
    lit = np.where(body.open, np.abs(cos), cos) > 1e-6
    c = body.t.mean(1)
    side = np.where(cos < 0, -1.0, 1.0)[:, None] * body.n
    lit &= body.hit(c + side * 1e-5 * body.size, toward) < 0
    out = np.zeros(len(cos))
    for i in np.unique(use):
        s = (use == i) & lit
        if s.any() and stacks[i].layers:
            a = flat_response(stacks[i], f, np.arccos(np.clip(np.abs(cos[s]), 0, 1)), mats)["A"].mean(0)
            out[s] = density * a * np.abs(cos[s]) / h
    return out
