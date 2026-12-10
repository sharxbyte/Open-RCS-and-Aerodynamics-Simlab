"""Measured and simulated S-parameters: Touchstone files, and eps and mu from them (Nicolson, Ross and Weir)."""
from __future__ import annotations

import csv
import re
from pathlib import Path

import numpy as np

from .const import C0
from .materials import Material


def read_touchstone(path):
    """(frequencies in Hz, S of shape (frequencies, ports, ports)). Reads versions 1 and 2, full matrices."""
    path = Path(path)
    unit, kind, fmt, ports, swap, num, data = 1e9, "S", "MA", None, None, [], True
    m = re.fullmatch(r"\.s(\d+)p", path.suffix.lower())
    if m:
        ports = int(m[1])
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.split("!")[0].strip()
        if not line:
            continue
        if line.startswith("#"):
            q = line[1:].upper().split()
            unit = next(({"HZ": 1.0, "KHZ": 1e3, "MHZ": 1e6, "GHZ": 1e9}[x] for x in q if x in ("HZ", "KHZ", "MHZ", "GHZ")), 1e9)
            fmt = next((x for x in q if x in ("MA", "DB", "RI")), "MA")
            kind = next((x for x in q if x in ("S", "Y", "Z", "G", "H")), "S")
        elif line.startswith("["):
            low = line.lower()
            if low.startswith("[number of ports]"):
                ports = int(line.split("]")[1])
            elif low.startswith("[two-port data order]"):
                swap = "12_21" in low
            elif low.startswith("[matrix format]") and "full" not in low:
                raise ValueError("Only full matrices are read from Touchstone files")
            data = not low.startswith(("[noise data]", "[end]", "[begin information]"))
        elif data:
            try:
                num.append([float(x) for x in line.split()])
            except ValueError as e:
                raise ValueError(f"{path.name}: “{line[:40]}” is not a row of numbers") from e
    if kind != "S":
        raise ValueError(f"{path.name} holds {kind}-parameters. Only S-parameters are read")
    if not ports:
        raise ValueError("The number of ports is not stated. Name the file .s1p or .s2p")
    size, rows, cur = 1 + 2 * ports * ports, [], []
    for r in num:
        if not cur and rows and r[0] <= rows[-1][0]:   # noise figures follow, starting at a lower frequency
            break
        cur += r
        if len(cur) == size:
            rows.append(cur)
            cur = []
        elif len(cur) > size:
            raise ValueError(f"{path.name} does not hold {ports} ports")
    if not rows:
        raise ValueError(f"{path.name} holds no data")
    a = np.array(rows)
    x, y = a[:, 1::2], a[:, 2::2]
    s = x + 1j * y if fmt == "RI" else (10 ** (x / 20) if fmt == "DB" else x) * np.exp(1j * np.radians(y))
    s = s.reshape(-1, ports, ports)
    return a[:, 0] * unit, s.transpose(0, 2, 1) if ports == 2 and not swap else s


def extract(f, s11, s21, thickness, width=None, magnetic=True):
    """(eps, mu, warnings) of a slab measured in free space, or filling a waveguide of the given width.

    Nicolson and Ross 1970, Weir 1974. The number of whole wavelengths inside the slab is chosen so the
    calculated delay agrees with the measured one. With magnetic=False mu is 1 and only the phase is used.
    """
    f, s11, s21 = np.asarray(f, float), np.asarray(s11, complex), np.asarray(s21, complex)
    warn = []
    cut = (1 / (2 * width)) ** 2 if width else 0.0
    if width and f.min() <= C0 / (2 * width):
        raise ValueError(f"The waveguide carries nothing below {C0 / 2 / width / 1e9:.3g} GHz")
    small = np.maximum(np.abs(s11), 1e-9) * np.exp(1j * np.angle(s11))
    K = (small ** 2 - s21 ** 2 + 1) / (2 * small)
    q = np.sqrt(K ** 2 - 1)
    g = np.where(np.abs(K + q) <= np.abs(K - q), K + q, K - q)
    T = (s11 + s21 - g) / (1 - (s11 + s21) * g)
    lam0 = C0 / f
    phase = np.unwrap(np.angle(T))
    if len(f) < 2 and thickness > C0 / f[0] / 8:
        warn.append("With one frequency, the slab is taken to be thinner than a wavelength inside")

    def solve(m):
        gam = -(np.log(np.abs(T)) + 1j * (phase - 2 * np.pi * m)) / thickness
        inv = -(gam / (2 * np.pi)) ** 2                # 1/L^2, L the wavelength inside
        L = gam / (2j * np.pi)                         # 1/L, with loss as a negative imaginary part
        mu = (1 + g) / (1 - g) * L / np.sqrt(1 / lam0 ** 2 - cut) if magnetic else np.ones(len(f), complex)
        return lam0 ** 2 * (inv + cut) / mu, mu
    best, pick = np.inf, 0
    if len(f) > 1:
        tau = -np.gradient(phase, f) / (2 * np.pi)
        for m in range(-1, 12):
            e, u = solve(m)
            calc = np.real(thickness * f * e * u / C0 ** 2 / np.sqrt(e * u * f ** 2 / C0 ** 2 - cut + 0j))
            miss = float(np.median(np.abs(calc - tau)))
            if miss < best:
                best, pick = miss, m
    e, u = solve(pick)
    if (np.abs(s11) < .05).any():
        warn.append("The slab hardly reflects at some frequencies (half a wavelength thick), so eps and mu are unreliable there")
    if (e.imag > .02 * np.abs(e)).any() or (u.imag > .02 * np.abs(u)).any():
        warn.append("Some values show gain instead of loss. Check the thickness and the calibration planes")
    return e, u, warn


def to_material(name, f, eps, mu, source):
    return Material(name, [(float(a), float(e.real), float(-e.imag / e.real), float(u.real), float(-u.imag))
                           for a, e, u in zip(f, eps, mu)], custom=True, status="custom", source=source)


def read_measured(path):
    """A measured curve: dict(kind "angle" or "frequency", x in degrees or Hz, y in dB).

    Reads Touchstone files (the size of S11) and CSV files with two columns, whose heading says deg, Hz, kHz, MHz or GHz.
    """
    path = Path(path)
    if re.fullmatch(r"\.s\d+p", path.suffix.lower()):
        f, s = read_touchstone(path)
        return dict(kind="frequency", x=f, y=20 * np.log10(np.maximum(np.abs(s[:, 0, 0]), 1e-12)), name=path.stem, reflection=True)
    head, pts = "", []
    with open(path, encoding="utf-8-sig", newline="") as fh:
        for r in csv.reader(fh):
            try:
                pts.append([float(r[0]), float(r[1])])
            except (ValueError, IndexError):
                if not pts:
                    head = " ".join(r).lower() or head
    if len(pts) < 2:
        raise ValueError("The file needs two columns of numbers: angle or frequency, then the level in dB")
    a = np.array(sorted(pts))
    for word, k in (("ghz", 1e9), ("mhz", 1e6), ("khz", 1e3), ("hz", 1.0)):
        if re.search(rf"(?<![a-z]){word}", head):
            return dict(kind="frequency", x=a[:, 0] * k, y=a[:, 1], name=path.stem, reflection="reflect" in head or "s11" in head)
    if "deg" in head or "°" in head or "az" in head or "angle" in head:
        return dict(kind="angle", x=a[:, 0], y=a[:, 1], name=path.stem, reflection=False)
    raise ValueError("The first line must name the first column: angle in deg, or frequency in Hz, kHz, MHz or GHz")


def compare(x, calc_db, mx, my, turn=False):
    """How far a measured curve lies from a calculated one. turn: x is an angle that repeats every 360 degrees.

    Returns dict(points, mean, rms, worst, at) in dB, measured minus calculated, where the curves overlap.
    """
    x, c, mx, my = (np.asarray(v, float) for v in (x, calc_db, mx, my))
    if turn:
        mx = (mx - x[0]) % 360 + x[0]
        if x[-1] - x[0] > 350:
            x, c = np.r_[x, x[0] + 360], np.r_[c, c[0]]
    ok = (mx >= x[0] - 1e-9 * abs(x[0])) & (mx <= x[-1] * (1 + 1e-9))
    if not ok.any():
        raise ValueError("The measured values do not overlap the calculated ones")
    d = my[ok] - np.interp(mx[ok], x, c)
    i = int(np.argmax(np.abs(d)))
    return dict(points=int(ok.sum()), mean=float(d.mean()), rms=float(np.sqrt((d ** 2).mean())), worst=float(d[i]), at=float(mx[ok][i]))
