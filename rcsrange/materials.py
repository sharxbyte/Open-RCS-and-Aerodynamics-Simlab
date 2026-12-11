"""Material library. Values come only from the CSV tables or from the user.

Convention: e^{+jwt}, eps = eps' - j eps'', so loss is a negative imaginary part.
"""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np

from .const import data_dir

AIR, PEC = "Air", "Perfect conductor"
_TYPED = ("density", "sound_speed", "sound_loss", "shear_speed", "shear_loss", "crush_pa", "heat_k", "heat_c", "emissivity")
# columns of thermal.csv -> (name here, words, unit). Expansion is the mean from room temperature, in millionths per degree
THERMAL = {"density_kg_m3": ("density", "Density", "kg/m³"), "heat_k_w_mk": ("heat_k", "Heat conductivity", "W/mK"), "heat_c_j_kgk": ("heat_c", "Heat capacity", "J/kgK"),
           "emissivity": ("emissivity", "Infrared emissivity", ""), "expansion_1e6_k": ("expansion", "Expansion", "millionths/°C"),
           "expansion_through_1e6_k": ("expansion_through", "Expansion through the thickness", "millionths/°C"),
           "modulus_gpa": ("modulus", "Stiffness", "GPa"), "poisson": ("poisson", "Poisson's ratio", ""), "yield_mpa": ("yield", "Yield strength", "MPa"),
           "strength_mpa": ("strength", "Breaking strength", "MPa"), "elongation_pct": ("elongation", "Stretch at break", "%"),
           "limit_c": ("limit", "Highest working temperature", "°C"), "soften_c": ("soften", "Softens at", "°C"), "melt_c": ("melt", "Melts at", "°C"),
           "conductivity_ratio": ("conductivity_ratio", "Electrical conductivity against that at room temperature", "×"),
           "permittivity_ratio": ("permittivity_ratio", "Permittivity against that at room temperature", "×")}
_PLAIN_CONDITIONS = re.compile(r"^(\d+ C(, .*)?|linear fit.*|)$")


@dataclass
class Material:
    name: str
    points: list = field(default_factory=list)   # (f_hz, eps', tan d or None, mu', mu'')
    fits: list = field(default_factory=list)     # (a, b, c, d, fmin_hz, fmax_hz)
    density: float | None = None                 # kg/m3
    source: str = ""
    status: str = "missing"
    water: str = "not rated"
    custom: bool = False
    sound_speed: float | None = None             # m/s
    sound_loss: float | None = None              # dB per wavelength
    shear_speed: float | None = None             # m/s; None = no shear data, treated as a fluid
    shear_loss: float | None = None              # dB per wavelength
    crush_pa: float | None = None                # pressure at which it crushes
    heat_k: float | None = None                  # W/mK
    heat_c: float | None = None                  # J/kgK
    emissivity: float | None = None              # 0 to 1, for the infrared bands shown
    thermal: dict = field(default_factory=dict)  # property -> [(degrees C or None, value)], see THERMAL
    thermal_source: dict = field(default_factory=dict)           # property -> source and status

    @property
    def is_pec(self):
        return self.name == PEC

    def range_hz(self):
        fs = [p[0] for p in self.points] + [f for t in self.fits for f in t[4:6]]
        return (min(fs), max(fs)) if fs else None

    def props(self, f: float):
        """(eps, mu, warnings) at f in Hz. Values are held constant outside the data."""
        if self.name == AIR:
            return 1 + 0j, 1 + 0j, []
        warn = []
        if self.points:
            pts = sorted(self.points, key=lambda p: p[0])
            lf = np.log([p[0] for p in pts])

            def at(v):
                return float(np.interp(np.log(f), lf, v))
            mu = at([p[3] for p in pts]) - 1j * at([p[4] for p in pts])
            if any(p[2] is None for p in pts):
                warn.append(f"{self.name}: loss is missing, treated as lossless")
            eps = at([p[1] for p in pts]) - 1j * at([p[1] * (p[2] or 0.0) for p in pts])
        elif self.fits:
            t = min(self.fits, key=lambda t: max(t[4] - f, f - t[5], 0))
            g = min(max(f, t[4]), t[5]) / 1e9
            eps = t[0] * g ** t[1] - 1j * 17.98 * t[2] * g ** t[3] / g
            mu = 1 + 0j
        else:
            raise ValueError(f"{self.name} has no radar data")
        r = self.range_hz()
        if not self.custom and (f < r[0] * 0.5 or f > r[1] * 2):
            warn.append(f"{self.name}: no data near {f/1e9:.3g} GHz "
                        f"(data covers {r[0]/1e9:.3g} to {r[1]/1e9:.3g} GHz)")
        return eps, mu, warn

    def has_sound(self):
        return bool(self.density and self.sound_speed)

    def has_heat(self):
        return bool(self.density and self.heat_k and self.heat_c)

    def hot(self, what, celsius=20.0):
        """A property at a temperature in degrees C, or None where no table or typed value has it. Ends are held constant."""
        rows = self.thermal.get(what)
        if rows:
            return float(np.interp(celsius, [20.0 if t is None else t for t, _ in rows], [v for _, v in rows]))
        return getattr(self, what, None) if what in _TYPED else None

    def known_to(self, what, celsius):
        """Whether the values of a property reach this temperature, give or take 50 degrees."""
        rows = self.thermal.get(what)
        return bool(rows) and max(20.0 if t is None else t for t, _ in rows) + 50 >= celsius

    def to_dict(self):
        return dict(name=self.name, points=[list(p) for p in self.points], fits=[list(p) for p in self.fits],
                    source=self.source, water=self.water, thermal={k: [list(r) for r in v] for k, v in self.thermal.items()}, **{k: getattr(self, k) for k in _TYPED})

    @staticmethod
    def from_dict(d):
        return Material(d["name"], [tuple(p) for p in d["points"]], [tuple(p) for p in d.get("fits", [])],
                        source=d.get("source", "Entered by the user"), status="custom",
                        water=d.get("water", "not rated"), custom=True, thermal={k: [tuple(r) for r in v] for k, v in d.get("thermal", {}).items()},
                        **{k: d.get(k) for k in _TYPED})


# library name fragment -> row in coverage.csv that gives its water rating
_WATER = [("cardboard", "Cardboard"), ("tile rubber", "Silicone and other rubbers"), ("carbonyl iron", "Carbonyl iron in rubber"),
          ("black iron oxide", "Black iron oxide (magnetite)"), ("carbon fibre", "Carbon fibre composite"),
          ("nanotube", "Carbon nanotubes in epoxy"), ("silicon carbide", "Silicon carbide fibre composite"),
          ("honeycomb", "Aramid honeycomb"), ("laminate", "Radome laminates"), ("resin", "Epoxy and polyester resin"),
          ("gold", "Gold, solid"), ("copper", "Copper"), ("titanium alloy", "Titanium alloy"), ("nickel alloy", "Nickel alloys"),
          ("ceramic tile", "Ceramic tile"), ("glazed tile", "Ceramic tile"), ("window glass", "Glass"),
          ("borosilicate", "Glass, borosilicate"), ("pvb", "PVB interlayer"), ("glass", "Glass"),
          ("concrete", "Concrete"), ("alumina", "Ceramic, alumina"), ("silicon nitride", "Ceramic, silicon nitride"),
          ("aluminium nitride", "Ceramic, aluminium nitride"), ("zirconia", "Ceramic, zirconia"),
          ("porcelain", "Ceramic, porcelain and mullite"), ("mullite", "Ceramic, porcelain and mullite"),
          ("nylon", "Nylon"), ("acrylic", "Acrylic (PMMA)"), ("polystyrene", "Polystyrene, solid"),
          ("ptfe", "PTFE"), ("pvc", "PVC"), ("marble", "Marble, granite"), ("granite", "Marble, granite"),
          ("plywood", "Birch plywood"), ("chipboard", "Birch plywood"), ("wood", "White oak"), ("metal", "Aluminium"),
          ("aluminium", "Aluminium")]
_WOODS = "beech ash walnut mahogany sycamore birch pine alder oak cherry".split()


def _rows(rel):
    with open(data_dir() / rel, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


@lru_cache(maxsize=1)
def library() -> dict[str, Material]:
    lib = {AIR: Material(AIR, status="exact", source="Definition"),
           PEC: Material(PEC, status="exact", source="Ideal metal", water="waterproof")}
    for r in _rows("materials/radar_permittivity.csv"):
        name = r["material"]
        if not _PLAIN_CONDITIONS.match(r["condition"]):
            name += ", " + r["condition"]
        m = lib.setdefault(name, Material(name))
        tan = float(r["loss_tangent"]) if r["loss_tangent"] else None
        m.points.append((float(r["frequency_ghz"]) * 1e9, float(r["eps_real"]), tan, 1.0, 0.0))
        m.source, m.status = f'{r["source"]}, {r["location"]}', r["status"]
        if r["density_g_cm3"]:
            m.density = float(r["density_g_cm3"]) * 1000
    for r in _rows("materials/itu_p2040_4_fits.csv"):
        if r["material"] == "Vacuum":
            continue
        name = r["material"] + " (ITU)"
        m = lib.setdefault(name, Material(name, source="ITU-R P.2040-4, Table 3, pp. 25-26", status="fitted"))
        m.fits.append(tuple(float(r[k]) for k in "abcd")
                      + (float(r["f_min_ghz"]) * 1e9, float(r["f_max_ghz"]) * 1e9))
    for r in _rows("materials/magnetic_absorbers.csv"):
        name = f'{r["material"]}, {r["condition"]}'
        m = lib.setdefault(name, Material(name, source=f'{r["source"]}, {r["location"]}', status=r["status"]))
        e, ee, u, uu = (float(r[k]) for k in ("eps_real", "eps_imag", "mu_real", "mu_imag"))
        m.points.append((float(r["frequency_ghz"]) * 1e9, e, ee / e, u, uu))
    for r in _rows("materials/conductors.csv"):
        name = r["material"] + (", " + r["condition"] if r["condition"] else "")
        lib[name] = Material(name, source=f'{r["source"]}, {r["location"]}', status=r["status"],
                             fits=[(1.0, 0.0, float(r["conductivity_s_m"]), 0.0,
                                    float(r["f_min_ghz"]) * 1e9, float(r["f_max_ghz"]) * 1e9)],
                             heat_k=float(r["heat_k_w_mk"]) if r["heat_k_w_mk"] else None)
    for r in _rows("materials/sound.csv"):             # speeds and losses from the stiffness
        name = r["material"] + (", " + r["condition"] if r["condition"] else "")
        E, v, rho = float(r["youngs_modulus_mpa"]) * 1e6 * (1 + 1j * float(r["loss_factor"])), float(r["poissons_ratio"]), float(r["density_kg_m3"])
        cp, cs = np.sqrt(E * (1 - v) / ((1 + v) * (1 - 2 * v)) / rho), np.sqrt(E / (2 * (1 + v)) / rho)
        loss = lambda c: 54.575 * c.imag / c.real      # dB per wavelength
        speed = lambda c: abs(c) ** 2 / c.real
        m = lib.setdefault(name, Material(name, source=f'{r["source"]}, {r["location"]}', status=r["status"]))
        m.density, m.sound_speed, m.sound_loss, m.shear_speed, m.shear_loss = rho, float(speed(cp)), float(loss(cp)), float(speed(cs)), float(loss(cs))
    for r in _rows("materials/thermal.csv"):
        what = THERMAL[r["property"]][0]
        for name in r["material"].split("; "):
            m = lib[name]
            m.thermal.setdefault(what, []).append((float(r["temperature_c"]) if r["temperature_c"] else None, float(r["value"])))
            m.thermal_source[what] = f'{r["source"]}, {r["location"]} ({r["status"]})'
    for m in lib.values():                             # the plain fields hold the value at room temperature
        for what, rows in m.thermal.items():
            rows.sort(key=lambda x: 20.0 if x[0] is None else x[0])
        for what in ("density", "heat_k", "heat_c", "emissivity"):
            if what in m.thermal and not (what == "density" and m.density):
                setattr(m, what, m.hot(what))
    water = {r["material"]: r["water_rating"] for r in _rows("materials/coverage.csv")}
    for m in lib.values():
        low = m.name.lower()
        if m.water != "not rated":
            continue
        if low.split(",")[0] in _WOODS:
            m.water = "must stay dry"
            continue
        for key, row in _WATER:
            if key in low:
                m.water = water.get(row, "not rated")
                break
    return lib


RENAMED = {"Gold": "Gold, solid"}              # library names in older projects


@lru_cache(maxsize=1)
def films() -> dict[str, list[dict]]:
    """Films far thinner than a wavelength, such as the gold on a window: name -> [dict(ohm, nm, made, source, status)], the usual one first.

    They are used as a sheet with a resistance per square, never as a slab of the solid metal, which conducts better.
    """
    out = {}
    for r in _rows("materials/films.csv"):
        out.setdefault(r["material"], []).append(dict(ohm=float(r["ohm_per_square"]), nm=float(r["thickness_nm"]), made=r["made"],
                                                      source=f'{r["source"]}, {r["location"]}', status=r["status"]))
    return out


def emissivity(name: str):
    """(broadband emissivity, source) where a table has one, else None."""
    low = name.lower()
    for r in _rows("materials/wood_panel_emissivity.csv"):
        key = r["material"].lower()
        if ("plywood" in low and key.startswith("oak veneer")) or key == low:
            return float(r["emissivity"]), f'{r["source"]}, {r["location"]}'
    return None


def import_table(path, name):
    """Read a CSV with columns: frequency in GHz, eps', eps'', and optionally mu', mu''."""
    pts = []
    with open(path, encoding="utf-8-sig", newline="") as f:
        for row in csv.reader(f):
            try:
                v = [float(x) for x in row if x.strip() != ""]
            except ValueError:
                continue                          # header
            if len(v) >= 3:
                u, uu = (v[3], v[4]) if len(v) >= 5 else (1.0, 0.0)
                pts.append((v[0] * 1e9, v[1], abs(v[2]) / v[1], u, abs(uu)))
    if not pts:
        raise ValueError("No rows with frequency, eps' and eps'' were found")
    return Material(name, pts, custom=True, status="custom", source=f"Imported from {path}")
