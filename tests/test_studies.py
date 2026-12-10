import numpy as np
import pytest

from rcsrange import report, sweep
from rcsrange.const import C0
from rcsrange.materials import Material
from rcsrange.model import new_shape
from rcsrange.physics import band_emission, spectral_emission
from rcsrange.project import Project
from rcsrange.rcs import Body, direction
from rcsrange.stack import Layer, Stack, flat_response

RUB = Material("Rubber", [(10e9, 7, .05, 1.6, .9)], custom=True, density=3000.0, heat_k=.4, heat_c=1000.0, emissivity=.9)
MATS = {"Rubber": RUB}


# ------------------------------------------------------------------ heat


def coated():
    p = Project(materials=dict(MATS))
    m = new_shape(p.new_id(), "Box")
    m.stacks = [Stack("Coat", layers=[Layer("Rubber", 2e-3)])]
    p.models.append(m)
    p.calc["gpu"] = False
    return p, m


def test_infrared_on_the_model_and_in_the_report(tmp_path):
    p, m = coated()
    r = sweep.infrared(p, m.id, 10e9, (0, 0), 200.0, (3.0, 5.0))
    front = m.mesh().face_normals @ direction(0, 0) > .9
    a = flat_response(m.stacks[0], 10e9, 0.0, p.mats())["A"].mean()
    assert r["rise"][front] == pytest.approx(200 * a / 10, rel=1e-6) and (r["rise"][~front] == 0).all() and not r["missing"]
    want = band_emission(293.15 + 20 * a, 3, 5, .9) - band_emission(293.15, 3, 5, .9)
    assert r["extra"][front] == pytest.approx(want, rel=1e-3)
    x = np.linspace(3, 5, 2000)
    assert np.trapezoid(spectral_emission(300, x, .9), x) == pytest.approx(band_emission(300, 3, 5, .9), rel=1e-5)
    rep = report.make(p, m.id, 10e9, density=200.0, n=12)
    row = rep["heat"][-1]
    assert row["rise"] > 20 * a * .99 and set(row["infrared"]) == set(report.BANDS)
    report.to_csv(rep, tmp_path / "r.csv")
    report.to_html(rep, tmp_path / "r.html")
    assert "extra_infrared_3–5 µm_w_m2" in (tmp_path / "r.csv").read_text("utf-8-sig") and "3–5 µm" in (tmp_path / "r.html").read_text("utf-8")


# ------------------------------------------------------------------ measured data
def slab(f, e, u, d, width=None):
    cut = (1 / 2 / width) ** 2 if width else 0
    g = 2j * np.pi * np.sqrt(e * u * f ** 2 / C0 ** 2 - cut + 0j)
    g0 = 2j * np.pi * np.sqrt(f ** 2 / C0 ** 2 - cut + 0j)
    z = u * g0 / g
    G, T = (z - 1) / (z + 1), np.exp(-g * d)
    return G * (1 - T ** 2) / (1 - G ** 2 * T ** 2), T * (1 - G ** 2) / (1 - G ** 2 * T ** 2)


# ------------------------------------------------------------------ design search


# ------------------------------------------------------------------ sweeps
def test_sweeps_agree_with_each_other():
    p, m = coated()
    p.calc["bounces"] = False
    f = [8e9, 10e9]
    a = sweep.over_frequency(p, m.id, f, [0, 10, 20], 5.0)
    b = sweep.two_places(p, m.id, 10e9, (20, 5.0), [20, 60], 5.0)
    assert a["sigma"].shape == (2, 3) and a["sigma"][1, 2] == pytest.approx(b["sigma"][0], rel=1e-9)
    c = sweep.cosine_map(p, m.id, 10e9, (20, 5.0), n=21)
    assert c["sigma"][10, 10] == pytest.approx(b["sigma"][0], rel=1e-6) and np.isnan(c["sigma"][0, 0])
    right = np.cross([0, 0, 1], direction(20, 5))
    u = .3 * right / np.linalg.norm(right) + np.sqrt(1 - .09) * direction(20, 5)
    az, el = np.degrees(np.arctan2(u[1], u[0])), np.degrees(np.arcsin(u[2]))
    if not np.allclose(direction(az, el), u):
        az = -az
    assert sweep.two_places(p, m.id, 10e9, (20, 5.0), [az], el)["sigma"][0] == pytest.approx(c["sigma"][13, 10], rel=1e-6)


def test_parts_add_up():
    p, m = coated()
    p.calc["bounces"] = False
    r = sweep.parts(p, m.id, 10e9, (30, 10))
    assert len(r["faces"]) == len(m.F) and len(r["edges"]) == len(r["ends"]) == len(Body.of(m).edges["a"])
    assert r["faces"].sum() + r["edges"].sum() == pytest.approx(1, abs=1e-6)
