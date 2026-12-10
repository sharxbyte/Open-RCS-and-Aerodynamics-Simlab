"""Sound in water that changes with depth: bent paths, echoes off the surface and seabed, and background noise."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .physics import sound_absorption, sound_speed

RAYS, STEPS, STEEPEST = 1200, 400, 75.0


@dataclass
class Path:
    """One way for sound to get from one place to another."""
    loss: float              # dB, spreading, absorption and bounces
    time: float              # s
    leave: float             # degrees above level, at the start
    arrive: float            # degrees above level, at the end
    surface: int             # number of reflections
    bottom: int
    r: np.ndarray            # distance along the ground, m
    z: np.ndarray            # height, m; negative under water


def water_at(site, depth):
    """(temperature, salinity) at a depth, from the table of depths when there is one."""
    if not site.layers:
        return site.water_temp, site.salinity
    q = np.array(sorted(site.layers), float)
    return np.interp(depth, q[:, 0], q[:, 1]), np.interp(depth, q[:, 0], q[:, 2])


def speed_at(site, depth):
    t, s = water_at(site, depth)
    return sound_speed(t, s, depth)


def find_paths(site, a, b, f, most=6):
    """Paths from a to b, strongest first. Empty when sound bends away from b.

    A fan of rays is followed in steps (Snell's law in the speed profile). Neighbouring rays with the same
    bounces that pass either side of b enclose a path, and how far they have spread gives its strength.
    """
    a, b = np.asarray(a, float), np.asarray(b, float)
    R = float(np.hypot(*(b - a)[:2]))
    if R < 1:
        d = abs(float(b[2] - a[2])) + R
        c = float(speed_at(site, -(a[2] + b[2]) / 2))
        e = 90.0 * np.sign(b[2] - a[2])
        return [Path(20 * np.log10(max(d, 1)) + absorption(site, f, -(a[2] + b[2]) / 2) * d, d / c, e, e, 0, 0,
                     np.array([0, R]), np.array([a[2], b[2]]))]
    s = np.linspace(0, 1, STEPS + 1)
    bed = np.minimum(site.height(a[0] + (b - a)[0] * s, a[1] + (b - a)[1] * s), -.1)
    h = R / STEPS
    slope = np.arctan(np.gradient(bed, h))
    zg = np.linspace(min(bed.min(), a[2], b[2]) - 1, 0, 600)
    cg = speed_at(site, -zg)
    gg = np.gradient(cg, zg)
    steep = np.degrees(np.arctan2(abs(b[2] - a[2]), R))
    lim = np.radians(min(max(STEEPEST, steep + 8), 89))
    # rays crowded around the straight line, where the direct path lies
    t0 = np.arctan2(b[2] - a[2], R)
    u = np.linspace(-1, 1, RAYS // 2) ** 3
    th0 = np.unique(np.r_[np.linspace(-lim, lim, RAYS // 2), np.clip(t0 + u * .25, -lim, lim)])
    z, th = np.full(len(th0), a[2]), th0.copy()
    time, length = np.zeros_like(z), np.zeros_like(z)
    top, bot = np.zeros(len(z), int), np.zeros(len(z), int)
    Z = np.empty((STEPS + 1, len(z)))
    Z[0] = z

    def turn(x):                                      # d(angle)/d(distance along the ground)
        return -np.interp(x, zg, gg) / np.interp(x, zg, cg)
    alive = np.ones(len(z), bool)
    for i in range(STEPS):
        mid = z + np.tan(th) * h / 2
        tm = th + turn(z) * h / 2
        dz = np.tan(np.clip(tm, -1.55, 1.55)) * h
        n, tn = z + dz, th + turn(mid) * h
        ds = np.hypot(h, dz)
        time += ds / np.interp(z + dz / 2, zg, cg)
        length += ds
        for _ in range(8):                            # several bounces can fall in one step in shallow water
            up, low = n > 0, n < bed[i + 1]
            if not (up | low).any():
                break
            n = np.where(up, -n, np.where(low, 2 * bed[i + 1] - n, n))
            tn = np.where(up, -tn, np.where(low, -tn + 2 * slope[i + 1], tn))
            top += up
            bot += low
        alive &= (np.abs(tn) < 1.5) & (n <= 0) & (n >= bed[i + 1])
        z, th = np.clip(n, bed[i + 1], 0), np.clip(tn, -1.5, 1.5)
        Z[i + 1] = z
    d = z - b[2]
    ok = alive[:-1] & alive[1:] & (top[:-1] == top[1:]) & (bot[:-1] == bot[1:]) & (d[:-1] * d[1:] <= 0) & (d[:-1] != d[1:])
    out = []
    alpha = absorption(site, f, -(a[2] + b[2]) / 2)
    for i in np.nonzero(ok)[0]:
        w = d[i] / (d[i] - d[i + 1])
        mix = lambda v: float(v[..., i] * (1 - w) + v[..., i + 1] * w)
        spread = abs(d[i + 1] - d[i]) / (th0[i + 1] - th0[i])
        strength = np.cos(mix(th0)) / (R * max(spread, 1e-9) * np.cos(mix(th)))
        loss = -10 * np.log10(strength) + alpha * mix(length) + site.bed_loss * int(bot[i])
        out.append(Path(float(loss), mix(time), np.degrees(mix(th0)), np.degrees(mix(th)), int(top[i]), int(bot[i]),
                        s * R, Z[:, i] * (1 - w) + Z[:, i + 1] * w))
    return sorted(out, key=lambda p: p.loss)[:most]


def absorption(site, f, depth):
    """dB per metre."""
    t, s = water_at(site, depth)
    return float(sound_absorption(f, float(t), float(s), float(max(depth, 0)))) / 1000


def ambient_noise(f, wind=5.0, shipping=.5):
    """Background noise in dB re 1 uPa^2/Hz: turbulence, shipping (0 to 1), wind in m/s and heat.

    Coates' fit to the Wenz curves.
    """
    f = np.asarray(f, float) / 1000
    parts = (17 - 30 * np.log10(f), 40 + 20 * (shipping - .5) + 26 * np.log10(f) - 60 * np.log10(f + .03),
             50 + 7.5 * np.sqrt(wind) + 20 * np.log10(f) - 40 * np.log10(f + .4), -15 + 20 * np.log10(f))
    return 10 * np.log10(sum(10 ** (p / 10) for p in parts))


def noise_in_beam(f, bandwidth, width_deg, height_deg, wind, shipping):
    """Noise level heard through a beam, for noise arriving equally from all directions."""
    gain = 10 * np.log10(max(41_253 / max(width_deg * height_deg, 1e-9), 1))
    return float(ambient_noise(f, wind, shipping) + 10 * np.log10(bandwidth) - gain)
