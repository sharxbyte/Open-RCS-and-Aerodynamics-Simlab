"""Small closed-form physics: seawater, ridges, detection, heat and infrared."""
from __future__ import annotations

import numpy as np

from .const import C0, EARTH_R_EFF, KB, SIGMA_SB, T0

SEAWATER_DENSITY = 1025.0           # kg/m3, typical; stated as an assumption in reports


# ---------------------------------------------------------------- seawater

def sound_speed(t, s=35.0, d=0.0):
    """Mackenzie 1981, m/s."""
    return (1448.96 + 4.591 * t - 5.304e-2 * t ** 2 + 2.374e-4 * t ** 3 + 1.340 * (s - 35) + 1.630e-2 * d
            + 1.675e-7 * d ** 2 - 1.025e-2 * t * (s - 35) - 7.139e-13 * t * d ** 3)


def sound_absorption(f_hz, t=10.0, s=35.0, d=0.0, ph=8.0):
    """Francois and Garrison 1982, dB/km."""
    f, k = np.asarray(f_hz, float) / 1000, t + 273.0
    c = 1412 + 3.21 * t + 1.19 * s + 0.0167 * d
    f1 = 2.8 * np.sqrt(s / 35) * 10 ** (4 - 1245 / k)
    a1 = 8.86 / c * 10 ** (0.78 * ph - 5)
    f2 = 8.17 * 10 ** (8 - 1990 / k) / (1 + 0.0018 * (s - 35))
    a2, p2 = 21.44 * s / c * (1 + 0.025 * t), 1 - 1.37e-4 * d + 6.2e-9 * d ** 2
    a3 = (4.937e-4 - 2.59e-5 * t + 9.11e-7 * t ** 2 - 1.50e-8 * t ** 3 if t <= 20
          else 3.964e-4 - 1.146e-5 * t + 1.45e-7 * t ** 2 - 6.5e-10 * t ** 3)
    p3 = 1 - 3.83e-5 * d + 4.9e-10 * d ** 2
    return a1 * f1 * f ** 2 / (f1 ** 2 + f ** 2) + a2 * p2 * f2 * f ** 2 / (f2 ** 2 + f ** 2) + a3 * p3 * f ** 2


# ---------------------------------------------------------------- ridges and the horizon

def knife_edge(v):
    """Loss in dB over one ridge (ITU-R P.526 approximation)."""
    v = np.asarray(v, float)
    x = v - 0.1
    return np.where(v > -0.78, 6.9 + 20 * np.log10(np.maximum(np.sqrt(x ** 2 + 1) + x, 1e-9)), 0.0)


def ridge_loss(dist, ground, z1, z2, lam, curved=True):
    """Deygout's method with up to three edges.

    dist: distances from the first end, increasing from 0; ground: heights there.
    Returns (loss in dB, True when the straight line is blocked).
    """
    D = dist[-1]
    h = np.asarray(ground, float).copy()
    if curved:
        h = h + dist * (D - dist) / (2 * EARTH_R_EFF)

    def worst(i, j, zi, zj):
        if j - i < 2:
            return None
        d1, d2 = dist[i + 1:j] - dist[i], dist[j] - dist[i + 1:j]
        line = zi + (zj - zi) * d1 / (d1 + d2)
        v = (h[i + 1:j] - line) * np.sqrt(2 * (d1 + d2) / (lam * d1 * d2))
        k = int(np.argmax(v))
        return i + 1 + k, float(v[k])
    n = len(dist) - 1
    main = worst(0, n, z1, z2)
    if main is None or main[1] <= -0.78:
        return 0.0, False
    k, v = main
    loss = float(knife_edge(v))
    if v > 0:
        for side in (worst(0, k, z1, h[k]), worst(k, n, h[k], z2)):
            if side and side[1] > 0:
                loss += float(knife_edge(side[1]))
    return loss, v > 0


# ---------------------------------------------------------------- detection

PFA = 1e-6


def snr_needed(pd=0.5, pfa=PFA):
    """Albersheim's equation, one pulse, dB."""
    a, b = np.log(0.62 / pfa), np.log(pd / (1 - pd))
    return 10 * np.log10(a + 0.12 * a * b + 1.7 * b)


def detection_chance(snr_db, pfa=PFA):
    """Albersheim's equation solved for the detection probability."""
    a = np.log(0.62 / pfa)
    b = (10 ** (np.asarray(snr_db, float) / 10) - a) / (0.12 * a + 1.7)
    return np.maximum(1 / (1 + np.exp(-np.clip(b, -60, 60))), pfa)


def radar_snr(power, gain_db, f, sigma, rt, rr, bandwidth, noise_fig_db, loss_db, pulses=1):
    g, lam = 10 ** (gain_db / 10), C0 / f
    pr = power * g * g * lam ** 2 * sigma / ((4 * np.pi) ** 3 * rt ** 2 * rr ** 2)
    n = KB * T0 * bandwidth * 10 ** (noise_fig_db / 10)
    return 10 * np.log10(np.maximum(pr, 1e-300) / n) - loss_db + 10 * np.log10(max(pulses, 1))


def beam_loss(off_deg, width_deg):
    """One-way loss of a Gaussian beam, limited to 35 dB by side lobes."""
    return np.minimum(12 * (np.asarray(off_deg) / np.maximum(width_deg, 1e-6)) ** 2, 35.0)


# ---------------------------------------------------------------- heat and infrared

def temperature_rise(absorbed_w_m2, h=10.0):
    """Steady rise in K for a combined convection and radiation loss of h W/m2K."""
    return absorbed_w_m2 / h


def band_emission(temp_k, lo_um=8.0, hi_um=14.0, emissivity=1.0):
    """Power radiated per square metre between two wavelengths (Planck's law)."""
    w = np.geomspace(lo_um, hi_um, 4000) * 1e-6
    h, kb = 6.62607015e-34, KB
    m = 2 * np.pi * h * C0 ** 2 / w ** 5 / np.expm1(np.minimum(h * C0 / (w * kb * temp_k), 700))
    return float(emissivity * np.trapezoid(m, w))


def spectral_emission(temp_k, wave_um, emissivity=1.0):
    """Power radiated per square metre and per micrometre of wavelength."""
    w, h, kb = np.asarray(wave_um, float) * 1e-6, 6.62607015e-34, KB
    return emissivity * 2 * np.pi * h * C0 ** 2 / w ** 5 / np.expm1(np.minimum(h * C0 / (w * kb * temp_k), 700)) * 1e-6


def total_emission(temp_k, emissivity=1.0):
    return emissivity * SIGMA_SB * temp_k ** 4
