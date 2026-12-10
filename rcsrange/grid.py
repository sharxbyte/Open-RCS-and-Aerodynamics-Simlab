"""How an intake grid reflects radar and lets it through.

Metal bars: mode matching between the plane waves outside and the waveguide modes inside a rectangular cell. It is exact
for perfect metal, apart from the number of modes. Resistive bars: the lowest mode between resistive walls, solved slice by slice through the
depth, so the resistance can change from front to back.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from functools import lru_cache

import numpy as np

from .const import C0, ETA0
from .stack import csqrt

ANGLES = np.radians([0, 10, 20, 30, 40, 50, 60, 70, 80, 88])


@dataclass(frozen=True)
class Grid:
    wide: float = .015                    # m, spacing of the cells, centre to centre
    high: float = .015
    bar: float = .001                     # m, thickness of the bars
    depth: float = .03                    # m
    front_ohm: float | None = None        # ohm per square of the bars at the front; None = metal
    back_ohm: float | None = None         # the same at the back
    slant: bool = False                   # cells turned by 45 degrees (diamonds)

    def opening(self):
        return max(self.wide - self.bar, 0.0), max(self.high - self.bar, 0.0)

    def open_share(self):
        """Share of the area between the bars."""
        a, b = self.opening()
        return a * b / (self.wide * self.high)

    def passes_above(self):
        """Frequency above which waves travel through the cells, Hz."""
        a = max(self.opening())
        return C0 / (2 * a) if a > 0 else np.inf

    def to_dict(self):
        return asdict(self)


# 1.5 cm spacing is the user's figure. Bar and depth are assumptions: no source gives them
F117 = Grid(.015, .015, .001, .03)


def _modes(a, b, n):
    """(TM?, p, q) of the waveguide modes with the lowest cut-offs."""
    out = [(0, p, q) for p in range(12) for q in range(12) if p + q] + [(1, p, q) for p in range(1, 12) for q in range(1, 12)]
    return sorted(out, key=lambda m: (m[1] / a) ** 2 + (m[2] / b) ** 2)[:n]


def _metal(g: Grid, f, th, ph, modes=40, waves=14):
    """Reflection and transmission of the tangential field, (2,) each for TE and TM, and the power that leaves in other directions."""
    a, b = g.opening()
    k = 2 * np.pi * f / C0
    if a <= 0 or b <= 0:
        return np.array([-1 + 0j, -1 + 0j]), np.zeros(2, complex), np.zeros(2)
    n = np.arange(-waves, waves + 1)
    M, N = [x.ravel() for x in np.meshgrid(n, n, indexing="ij")]
    zero = len(M) // 2
    M, N = np.r_[0, np.delete(M, zero)], np.r_[0, np.delete(N, zero)]
    kx = k * np.sin(th) * np.cos(ph) + 2 * np.pi * M / g.wide
    ky = k * np.sin(th) * np.sin(ph) + 2 * np.pi * N / g.high
    kt = np.hypot(kx, ky)
    ux, uy = np.where(kt > 1e-9, kx / np.maximum(kt, 1e-300), np.cos(ph)), np.where(kt > 1e-9, ky / np.maximum(kt, 1e-300), np.sin(ph))
    kz = csqrt(k * k - kt ** 2)
    kz = np.where(np.abs(kz) < 1e-6 * k, 1e-6 * k, kz)
    Y = np.r_[kz / k, k / kz]                          # TE waves, then TM waves

    def part(x, L):
        return L * np.exp(.5j * x * L) * np.sinc(x * L / 2 / np.pi)
    C, Yg, kg = [], [], []
    for tm, p, q in _modes(a, b, modes):
        A, B = p * np.pi / a, q * np.pi / b
        cx, sx = (part(kx + A, a) + part(kx - A, a)) / 2, (part(kx + A, a) - part(kx - A, a)) / 2j
        cy, sy = (part(ky + B, b) + part(ky - B, b)) / 2, (part(ky + B, b) - part(ky - B, b)) / 2j
        ex, ey = (A * cx * sy, B * sx * cy) if tm else (B * cx * sy, -A * sx * cy)
        size = np.sqrt((A * A + B * B) * a * b / 4 * (2 if p == 0 or q == 0 else 1) * g.wide * g.high)
        C.append(np.r_[-uy * ex + ux * ey, ux * ex + uy * ey] / size)
        c = csqrt(k * k - A * A - B * B)
        kg.append(c if abs(c) > 1e-6 * k else 1e-6 * k)
        Yg.append(k / kg[-1] if tm else kg[-1] / k)
    C, Yg, kg = np.array(C).T, np.array(Yg), np.array(kg)
    d = np.maximum((1j * kg * g.depth).real, 0) + 1j * (1j * kg * g.depth).imag
    d = np.where(np.abs(d) < 1e-9, 1e-9, np.minimum(d.real, 300) + 1j * d.imag)
    outside = C.conj().T @ (Y[:, None] * C)
    even, odd = np.diag(Yg * np.tanh(d / 2)), np.diag(Yg / np.tanh(d / 2))      # both faces alike, or opposite
    r, t, other = np.zeros(2, complex), np.zeros(2, complex), np.zeros(2)
    half = len(kt)
    for pol in (0, 1):
        i = pol * half
        rhs = 2 * Y[i] * C[i].conj()
        ve, vo = np.linalg.solve(outside + even, rhs) / 2, np.linalg.solve(outside + odd, rhs) / 2
        top, low = C @ (ve + vo), C @ (ve - vo)
        r[pol], t[pol] = top[i] - 1, low[i]
        P = (np.abs(top) ** 2 + np.abs(low) ** 2) * Y.real / Y[i].real
        P[i] = 0
        other[pol] = P.sum()
    return r, t, other


def _resistive(g: Grid, f, th, slices=40):
    """The same for bars of resistive film."""
    k, n = 2 * np.pi * f / C0, slices
    s = (np.arange(n) + .5) / n
    lo, hi = g.front_ohm, g.back_ohm if g.back_ohm is not None else g.front_ohm
    ohm = np.exp(np.log(lo) + (np.log(hi) - np.log(lo)) * s)
    share, out = [], []
    for gap in (g.high, g.wide):                       # walls along the electric field, this far apart
        x = np.full(n, 1e-3 + 1e-3j)                   # kappa gap / 2, from x tan x = y
        y = 1j * k * gap / 4 * ETA0 / ohm
        x = np.sqrt(y / (1 + y / 2.4674))              # a start that is right for weak and for strong walls
        for _ in range(60):
            F = x * np.sin(x) - y * np.cos(x)
            dx = F / (np.sin(x) + x * np.cos(x) + y * np.sin(x))
            x = x - dx
            if np.abs(dx).max() < 1e-12:
                break
        share.append(1 - (2 * x / gap / k) ** 2)       # the average layer these walls act like
        over = np.sin(x) / x
        out.append(over ** 2 / ((1 + np.sin(2 * x) / (2 * x)) / 2))          # how well its field matches a plane wave
    r, t = np.zeros(2, complex), np.zeros(2, complex)
    si, c = np.sin(th), max(np.cos(th), 1e-6)
    for e, e2, fit in ((share[0], share[1], out[0]), (share[1], share[0], out[1])):
        ez = e + e2 - 1
        for pol in (0, 1):
            q = csqrt(e - si ** 2) if pol == 0 else csqrt(e - e / ez * si ** 2)
            Y, Y0 = (q if pol == 0 else e / q) / fit, c if pol == 0 else 1 / c
            d = k * q * g.depth / n
            d = d.real + 1j * np.maximum(d.imag, -30 / n)
            E, H = 1 + 0j, Y0 + 0j
            for i in range(n - 1, -1, -1):
                co, sn = np.cos(d[i]), np.sin(d[i])
                E, H = co * E + 1j * sn / Y[i] * H, 1j * sn * Y[i] * E + co * H
            r[pol] += (Y0 * E - H) / (Y0 * E + H) / 2
            t[pol] += 2 * Y0 / (Y0 * E + H) / 2
    return r, t


@lru_cache(maxsize=256)
def _table(g: Grid, f):
    """Reflection and transmission at ANGLES, averaged over the two directions along the bars."""
    R, T = np.zeros((2, len(ANGLES)), complex), np.zeros((2, len(ANGLES)), complex)
    turns = (np.pi / 4,) if g.slant else (0.0, np.pi / 2)
    for i, th in enumerate(ANGLES):
        if g.front_ohm is None:
            for ph in turns:
                r, t, _ = _metal(g, f, th, ph)
                R[:, i] += r / len(turns)
                T[:, i] += t / len(turns)
        else:
            R[:, i], T[:, i] = _resistive(g, f, th)
    return R, T


def response(g: Grid, f, theta):
    """(r, t), each (2, ...) for TE and TM."""
    R, T = _table(g, float(f))
    th = np.clip(np.asarray(theta, float), 0, ANGLES[-1])
    return tuple(np.stack([np.interp(th, ANGLES, X[p].real) + 1j * np.interp(th, ANGLES, X[p].imag) for p in (0, 1)]) for X in (R, T))


def notes(g: Grid, f):
    out, lam = [], C0 / f
    if f > g.passes_above():
        out.append(f"Radar above {g.passes_above() / 1e9:.3g} GHz travels through the cells of the intake grid")
    if max(g.wide, g.high) > lam / 2:
        out.append("The intake grid's cells are wider than half a wavelength, so it also reflects into side directions, which are left out")
    if g.front_ohm is not None and min(g.front_ohm, g.back_ohm or g.front_ohm) < 60:
        out.append("The intake grid's bars are between metal and resistive film, where the result is approximate")
    return out
