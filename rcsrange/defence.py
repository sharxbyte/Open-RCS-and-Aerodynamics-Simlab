"""Air defences placed on the range, and the flights they meet.

Ranges are published figures (see data/defence/systems.csv). Where only a guess exists, WINDOW is added to it. Weapons that
need to see the aircraft, by light, heat or laser, lose range in fog and cloud. No time is allowed for aiming or for the
missile's flight, so the aircraft always has at least as long as shown here.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from . import air
from .const import EARTH_R_EFF, data_dir

WINDOW = 1.5                                  # added to a guessed range: 150% of it, so 2.5 times the guess
CLASSES = {"long": "Long-range missiles", "medium": "Medium-range missiles", "short": "Short-range missiles",
           "shoulder": "Shoulder-launched missiles", "turret": "Automatic turrets", "laser": "Lasers"}
WAVE = {"infrared": 4e-6, "optical": .55e-6, "laser": 1.06e-6}       # m, of the light each needs
GUIDES = {"active radar": "The missile finds the aircraft with its own radar", "radar": "Guided by radar from the ground",
          "infrared": "Homes on heat, so fog and cloud shorten its range", "optical": "Aimed by eye or camera, so fog and cloud shorten its range",
          "laser": "A laser beam, so fog and cloud shorten its range"}
CLEAR_WAY, OPEN, PASSED, TRACKED = "Clear", "In range", "Passed", "Detected"
STATES = [CLEAR_WAY, OPEN, TRACKED, PASSED]   # blue, yellow, red, green
RADAR_SYSTEM = "S-400 (40N6E missile)"        # what a radar calls on, until another is chosen


def _rows(name):
    with open(data_dir() / name, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


@dataclass(frozen=True)
class System:
    name: str
    country: str
    kind: str
    published: float                          # m
    ceiling: float | None
    guidance: str
    guess: bool
    source: str
    note: str

    @property
    def reach(self):
        return self.published * (1 + WINDOW) if self.guess else self.published

    def text(self):
        """Where the range comes from, in one sentence."""
        if not self.guess:
            return f"Published range: {self.published / 1000:g} km"
        return f"No range is published. {self.published / 1000:g} km is the best guess, and 150% is added to be safe"


@lru_cache(maxsize=1)
def systems():
    return {r["system"]: System(r["system"], r["country"], r["class"], float(r["range_m"]), float(r["ceiling_m"]) if r["ceiling_m"] else None,
                                r["guidance"], r["status"] == "guess", r["source_url"], r["note"]) for r in _rows("defence/systems.csv")}


def first(kind):
    """The most advanced system of a class, which is the default."""
    return next(s.name for s in systems().values() if s.kind == kind)


@lru_cache(maxsize=1)
def missions():
    """{mission: [flights]}. The first of each is the most advanced, and the default."""
    out = {}
    for r in _rows("aircraft/missions.csv"):
        guess = [n for n, k in (("height", "height_status"), ("speed", "speed_status")) if r[k] == "guess"]
        out.setdefault(r["mission"], []).append(dict(aircraft=r["aircraft"], country=r["country"], height=float(r["height_m"]), speed=float(r["speed_m_s"]),
                                                     guess=guess, source=r["source_url"], note=r["note"]))
    return out


def reach_of(item):
    """(range in m, system or None) an item answers with. None for an item that answers with nothing."""
    s = systems().get(item.system)
    r = item.reach if item.reach is not None else s.reach if s else None
    return r, s


def farthest(item, weather, rise, level=0.0):
    """Range in m at which the item's weapon can meet an aircraft `rise` m above it, in this weather. 0 where it cannot."""
    R, s = reach_of(item)
    if R is None or (s and s.ceiling is not None and rise > s.ceiling) or abs(rise) >= R:
        return 0.0
    if s is None or s.guidance not in WAVE:
        return R
    lo, hi = max(abs(rise), 1.0), R
    good = lambda d: _sees(s, R, d, level, level + rise, weather)
    if good(hi):
        return R
    if not good(lo):
        return 0.0
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if good(mid) else (lo, mid)
    return lo


def ring(item, weather, height, ground, limit=None):
    """Distance over level ground in m at which the item can answer an aircraft at `height` m above the sea. 0 where it cannot.

    ground: height of the ground at the item. limit: furthest distance at which its radar can detect anything.
    """
    rise = height - item.pos[2]
    R = farthest(item, weather, rise, item.pos[2])
    R = R if limit is None else min(R, limit)
    if R <= abs(rise):
        return 0.0
    s = reach_of(item)[1]
    far = float(np.sqrt(R ** 2 - rise ** 2))
    if item.kind == "defence" and s and s.guidance == "active radar":       # a radar elsewhere may see what this one cannot
        return far
    return min(far, horizon(item.pos[2] - ground, height - ground))


def horizon(a, b):
    """How far apart two heights in m above level ground still see each other by radar."""
    return float(np.sqrt(2 * EARTH_R_EFF) * (np.sqrt(max(a, 0.0)) + np.sqrt(max(b, 0.0))))


def _sees(s, R, d, z1, z2, weather):
    """Whether light over d m is no fainter than over the full range R m in clear air."""
    wave = WAVE[s.guidance]
    if s.guidance == "optical" and d > R:
        return False
    here = air.light_loss(wave, z1, z2, d, weather)
    best = air.light_loss(wave, z1, z1 + (z2 - z1) * min(R / max(d, 1e-9), 1e3) if d < R else z2, R, None)
    return here + 2 * np.log(d / R) <= best + 1e-9


def in_reach(item, X, P, weather):
    """For each position X (n, 3) of an aircraft and P (n, 3) of the item: can its weapon reach it, terrain aside."""
    R, s = reach_of(item)
    d, rise = np.linalg.norm(X - P, axis=1), X[:, 2] - P[:, 2]
    if R is None:
        return np.zeros(len(X), bool)
    ok = d <= R
    if s and s.ceiling is not None:
        ok &= rise <= s.ceiling
    if s and s.guidance in WAVE:
        for i in np.flatnonzero(ok):
            ok[i] = _sees(s, R, max(float(d[i]), 1.0), P[i, 2], X[i, 2], weather)
    return ok


def states(near, detected, reached):
    """State number at each step (see STATES), from: inside the detection range, detected, and inside the weapon's reach."""
    near, red = np.asarray(near, bool), np.maximum.accumulate(np.asarray(detected, bool) & np.asarray(reached, bool))
    been = np.maximum.accumulate(near)
    return np.where(red, 2, np.where(near, 1, np.where(been, 3, 0))).astype(np.int8)
