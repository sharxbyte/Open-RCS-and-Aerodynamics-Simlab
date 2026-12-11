"""Control surfaces marked on the model: where their hinge is, and the shape, airflow and echo with them turned."""
from dataclasses import replace

import numpy as np
import pytest

from rcsrange import flight, section
from rcsrange import parts as G
from rcsrange import surfaces as S
from rcsrange import wind as W
from rcsrange.model import Model, face_geometry, refine
from tests.aircraft import wing


def flapped(side="both", both=True, sweep=0.0, inner=.3, outer=1.2, ny=40, at=.75, **k):
    """A wing of 3 m span and 1 m chord whose last quarter is marked between two places along the span."""
    P = section.naca("0012")
    m = Model(1, "Wing", *wing(P, 1.5, 1.0, 1.0, sweep, ny), mirror=(0.0, 1.0, 0.0, 0.0))
    c, n = m.V[m.F].mean(1), face_geometry(m.V, m.F)[1]
    u = -(c[:, 0] + np.abs(c[:, 1]) * np.tan(np.radians(sweep)))
    on = (u > at) & (np.abs(c[:, 1]) > inner) & (np.abs(c[:, 1]) < outer) & (np.abs(n[:, 1]) < .9)
    if side != "both":
        on &= c[:, 2] > 0 if side == "top" else c[:, 2] < 0
    m = G.mark(m, np.nonzero(on)[0], "Control surface")
    return replace(m, marks=[{**m.marks[0], **k}])


@pytest.mark.parametrize("side", ["both", "top", "bottom"])
@pytest.mark.parametrize("sweep", [0.0, 30.0])
def test_the_hinge_is_the_front_edge_in_the_middle_of_the_wing(side, sweep):
    m = flapped(side, sweep=sweep)
    ps = S.panels(m, 0)
    assert sorted(p.side for p in ps) == [-1, 1] and all(p.edge for p in ps)
    cut = -m.V[m.F[m.tags[:, 1] == 0]][..., 0] - np.abs(m.V[m.F[m.tags[:, 1] == 0]][..., 1]) * np.tan(np.radians(sweep))
    for p in ps:
        a, b = p.line()
        for q in (a, b):
            assert abs(q[2]) < .004 and abs(-q[0] - abs(q[1]) * np.tan(np.radians(sweep)) - cut.min()) < .01
        assert a[1] < b[1] and np.isclose(sorted(abs(x[1]) for x in (a, b)), [.3, 1.2], atol=.08).all() and np.isclose(p.chord, 1 - cut.min(), atol=.02)
        assert p.low < -.02 and p.high > .02


def test_turning_keeps_the_mesh_closed_and_lowers_the_trailing_edge():
    for sweep in (0.0, 25.0):
        m = flapped(sweep=sweep, angle=20.0)
        x = S.moved(m)
        assert x.mesh().is_watertight and x is not m and x.mirror is not None and abs(x.mesh().volume / m.mesh().volume - 1) < .02
        p = next(p for p in S.panels(m, 0) if p.side > 0)
        assert x.V[:, 2].min() == pytest.approx(-np.sin(np.radians(20)) * p.chord, abs=.015)
        area = lambda q: face_geometry(q.V, q.F[q.tags[:, 1] == 0])[2].sum()
        assert area(x) == pytest.approx(area(m), rel=.12)
    roll = S.moved(flapped(angle=20.0, opposite=True))
    left, right = (roll.V[np.sign(roll.V[:, 1]) == s][:, 2] for s in (1, -1))
    assert left.min() < -.07 and right.max() > .07 and roll.mirror is None
    assert S.moved(flapped()) is not None and S.moved(flapped()).mirror is not None


def test_quick_method_agrees_with_the_typed_strip_and_the_turned_shape():
    m = flapped(angle=8.0, ny=60)
    q = W.Quick(W.prepare(m.V, m.F, 1800), .1)
    ks = flight.settings(m)["controls"]
    assert len(ks) == 1 and ks[0].pieces and ks[0].limit == 25
    p = S.panels(m, 0)[0]
    r0, r = q.run(2, re=3e6), q.run(2, 0, ks, 3e6)
    strip = q.run(2, 0, [W.Control("Flap", .2, .8, p.chord, 8.0)], 3e6)
    assert r.lift - r0.lift == pytest.approx(strip.lift - r0.lift, rel=.15) and r.pitch < r0.pitch
    assert r.hinge["Control surface"] < 0                                  # the air pushes a lowered surface back up
    one = q.run(2, 0, [replace(ks[0], opposite=True)], 3e6)
    assert abs(one.roll) > .01 and one.lift == pytest.approx(r0.lift, abs=.02)


def test_surfaces_that_do_not_end_at_an_edge_are_named():
    m = flapped(inner=.3, outer=1.2, at=.4)
    c = m.V[m.F].mean(1)
    m = G.mark(m, np.nonzero(-c[:, 0] > .7)[0], "Body")
    assert "does not reach a trailing edge" in S.problems(m)[0]
    m = G.mark(m, np.arange(len(m.F)), "Body")
    assert S.problems(m) == [] and not S.turned(m) and S.moved(m) is m


def test_an_upright_fin_turns_left_and_right():
    m = flapped(at=.7, angle=15.0)
    R = np.array([[1, 0, 0], [0, 0, -1.0], [0, 1, 0]])                     # the wing stood on its end
    m = replace(m, V=m.V @ R.T + [0, 0, 2], mirror=None)
    ps = S.panels(m, 0)
    assert ps and all(abs(p.hinge[2]) > .99 and p.hinge[2] > 0 for p in ps)
    x = S.moved(m)
    assert x.mesh().is_watertight and x.V[:, 1].max() > m.V[:, 1].max() + .01        # trailing edge to the left


def test_the_echo_is_that_of_the_same_shape_turned():
    """The roadmap's check: a turned surface within 1 dB of the shape modelled with it turned."""
    from rcsrange.project import Project
    from rcsrange.sweep import over_frequency
    p = Project()
    m = flapped(angle=15.0)
    p.models += [m, replace(S.moved(m), id=2, marks=[], tags=None), replace(flapped(), id=3)]
    az = np.arange(-30, 31, 5.0)
    a, b, c = (over_frequency(p, i, [3e9], az, 10.0)["sigma"] for i in (1, 2, 3))
    assert np.allclose(10 * np.log10(a / b), 0, atol=.1) and np.abs(10 * np.log10(a / c)).max() > 1
    h = p.fingerprint()
    p.models[0] = replace(m, marks=[{**m.marks[0], "name": "Elevator", "limit": 30.0}])
    assert p.fingerprint() == h
    p.models[0] = replace(m, marks=[{**m.marks[0], "angle": 5.0}])
    assert p.fingerprint() != h


def test_settings_are_saved_and_openings_stay_open(tmp_path):
    from rcsrange import openings as O
    from rcsrange.project import Project
    m = flapped(angle=12.0, ny=20)
    m = O.set_openings(m, [O.new_feature("Window", [-.3, 0, .06], [0, 0, 1], "Circle", .1, .1)])
    p = Project()
    p.models.append(m)
    p.save(tmp_path / "a.rcs")
    q = Project.load(tmp_path / "a.rcs").models[0]
    x = S.moved(q)
    assert q.marks[0]["angle"] == 12 and len(x.features) == 1 and (x.opens >= 0).any() and x.V[:, 2].min() < m.V[:, 2].min() - .02


def test_the_wind_tunnel_uses_them_in_both_methods():
    from rcsrange import gpu, tunnel
    o = dict(mach=.3, alpha=2.0, beta=0.0, height=0.0, warmer=0.0, method="Quick", detail="Quick", curve=False)
    m, flat = flapped(angle=10.0), flapped()
    a, b = tunnel.run(m, o), tunnel.run(flat, o)
    assert a["lift"] > b["lift"] + .1 and a["hinge"]["Control surface"] < 0 and tunnel.shape_key(m) != tunnel.shape_key(flat)
    assert any("ideal effect" in n for n in a["notes"])
    if gpu.device() is not None:
        o["method"] = "Detailed"
        c, d = tunnel.run(m, o), tunnel.run(flat, o)
        assert c["lift"] - d["lift"] == pytest.approx(a["lift"] - b["lift"], rel=.35) and c["area"] == pytest.approx(d["area"])
        print("quick", a["lift"] - b["lift"], "detailed", c["lift"] - d["lift"])
