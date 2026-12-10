"""Windows, thrust ports, intakes and their grids."""
from dataclasses import replace

import numpy as np
import pytest

from rcsrange import openings as O
from rcsrange.const import C0
from rcsrange.grid import F117, Grid, _metal, _resistive, response
from rcsrange.model import extrude, face_geometry, morph, new_shape
from rcsrange.project import Project
from rcsrange.rcs import Body, dbsm, direction, scatter
from rcsrange.stack import Stack

PTS = [[-.06, -.05], [.07, -.04], [.02, .0], [.06, .06], [-.05, .05]]
LOOK = direction(np.arange(0, 46, 3.0), 0)


def box():
    return new_shape(1, "Box", length=.8, width=.6, height=.4)


def nose(**k):
    return O.new_feature("Intake", (.4, 0, 0), (1, 0, 0), **{**dict(wide=.12, high=.12, depth=.3), **k})


def role_area(m, role):
    a = face_geometry(m.V, m.F)[2]
    return a[(m.opens >= 0) & (m.opens % 8 == role)].sum()


# ---------------------------------------------------------------- grids

def test_grid_keeps_power_and_closes():
    for g in (Grid(.015, .015, .001, .03), Grid(.04, .02, .003, .01)):
        for th in (0, .6):
            r, t, other = _metal(g, 9e9, th, .4)
            assert np.allclose(np.abs(r) ** 2 + np.abs(t) ** 2 + other, 1, atol=2e-3)
    r, t = response(Grid(.015, .015, .015, .03), 9e9, np.array([0, .5]))
    assert np.allclose(r, -1) and np.allclose(t, 0)


def test_thin_fine_grid_matches_the_formula_for_strips():
    """Marcuvitz' inductive strips, X = p/lambda ln csc(pi w / 2p), the long-wave limit used by Ulrich 1967."""
    f = 10e9
    for p, w in ((.003, .001), (.004, .0015), (.003, .0006)):
        x = p * f / C0 * np.log(1 / np.sin(np.pi * w / 2 / p))
        r = np.abs(_metal(Grid(p, p, w, 1e-7), f, 0, 0, 60, 18)[0])
        assert np.allclose(r, 1 / np.hypot(1, 2 * x), atol=.012)


def test_deep_cells_block_below_their_cut_off():
    g = Grid(.016, .016, .001, .04)                    # 15 mm openings: 10 GHz
    assert g.passes_above() == pytest.approx(9.993e9, rel=1e-3)
    f = 8e9
    fade = 2 * np.pi * np.sqrt((1 / .03) ** 2 - (f / C0) ** 2)
    a, b = (np.abs(_metal(replace(g, depth=d), f, 0, 0)[1][0]) for d in (.03, .04))
    assert np.log(a / b) / .01 == pytest.approx(fade, rel=.01)
    assert np.abs(_metal(g, 12e9, 0, 0)[1][0]) > .5


def test_resistive_bars_absorb_and_grading_lowers_the_echo():
    f, p, d = 10e9, .005, .03
    r, t = _resistive(Grid(p, p, .0001, d, 3000, 3000), f, 0.0)
    assert np.abs(t[0]) == pytest.approx(np.exp(-376.73 / 2 / 3000 / p * d), rel=.02)      # weak sheets along the field
    even = _resistive(Grid(p, p, .0001, .06, 300, 300), f, 0.0)[0]
    graded = _resistive(Grid(p, p, .0001, .06, 10000, 200), f, 0.0)[0]
    assert np.abs(graded[0]) < .5 * np.abs(even[0])


# ---------------------------------------------------------------- cutting

@pytest.mark.parametrize("mesh", [False, True])
@pytest.mark.parametrize("body, at, n", [("Box", (.1, .1, .2), (0, 0, 1)), ("Cylinder", (.3, 0, 0), (1, 0, 0)), ("Sphere", (0, .4, 0), (0, 1, 0))])
def test_openings_fit_every_kind_of_body(body, at, n, mesh):
    size = {"Box": dict(length=.8, width=.6, height=.4), "Cylinder": dict(radius=.3, height=1.0), "Sphere": dict(radius=.4)}[body]
    m = new_shape(1, body, **size)
    m = m.edited() if mesh else m
    both = 1 if body == "Cylinder" else 2
    v0 = m.mesh().volume
    for k in (dict(), dict(outline="Circle"), dict(outline="Polygon", points=PTS), dict(outline="Free curve", points=PTS)):
        f = O.new_feature("Window", at, n, **k)
        x = O.build(m, [f])
        assert x.mesh().is_watertight and bool(x.cad) == (not mesh)
        assert x.mesh().volume == pytest.approx(v0, rel=1e-3)
        assert role_area(x, O.WINDOW) == pytest.approx(both * O.area(O.ring(f)), rel=.03)
    f = O.new_feature("Thrust port", at, n, outline="Circle", depth=.1)
    x = O.build(m, [f])
    assert x.mesh().is_watertight
    assert v0 - x.mesh().volume == pytest.approx(both * .1 * O.area(O.ring(f)), rel=.08)
    assert role_area(x, O.BACK) == pytest.approx(both * O.area(O.ring(f)), rel=.02)
    assert role_area(x, O.RIM) == pytest.approx(both * (O.area(O.ring(f, f["rim"])) - O.area(O.ring(f))), rel=.05)
    x = O.build(m, [O.new_feature("Intake", at, n, depth=.15, s_shape=True)])
    assert x.mesh().is_watertight and role_area(x, O.WALL) > 0


def test_opening_over_several_faces_and_places_it_cannot_go():
    m = new_shape(1, "Faceted aircraft", length=8.0)
    x = O.build(m, [O.new_feature("Window", (1.2, 0, m.V[:, 2].max()), (0, 0, 1), wide=1.2, high=.4)])
    n = face_geometry(x.V, x.F)[1][x.opens >= 0]
    assert len(np.unique(n.round(3), axis=0)) >= 2 and x.mesh().is_watertight
    for f, text in ((O.new_feature("Window", (.35, 0, .2), (0, 0, 1), wide=.3), "over the edge"),
                    (O.new_feature("Intake", (.4, 0, 0), (1, 0, 0), depth=2.0), "does not fit"),
                    (O.new_feature("Window", (0, .02, .2), (0, 0, 1)), "overlaps"),
                    (O.new_feature("Window", (0, .1, .2), (0, 0, 1), outline="Polygon", points=[[-.1, -.1], [.1, .1], [.1, -.1], [-.1, .1]]), "crosses")):
        with pytest.raises(ValueError, match=text):
            O.build(box(), [f])


def test_symmetry_edits_and_removal():
    m = box()
    side = O.new_feature("Window", (0, .15, .2), (0, 0, 1))
    x = O.build(m, [side])
    assert len(np.unique(x.opens[x.opens >= 0])) == 2                # both sides
    assert len(np.unique(O.build(m, [{**side, "both": False}]).opens)) == 2      # this side and the body
    mid = O.build(m, [O.new_feature("Window", (0, 0, .2), (0, 0, 1))])
    assert (np.unique(mid.opens[mid.opens >= 0]) < 8).all()          # once on the centre line
    # the body can still be edited, and the openings follow
    top = np.nonzero((x.opens < 0) & (face_geometry(x.V, x.F)[1][:, 0] > .9))[0]
    y = O.through(x, lambda b, n, f, e: extrude(b, f, .1), faces=top)
    assert np.ptp(y.V[:, 0]) == pytest.approx(.9) and y.cad and len(y.features) == 1 and role_area(y, O.WINDOW) == pytest.approx(role_area(x, O.WINDOW))
    with pytest.raises(ValueError, match="belongs to an opening"):
        O.through(x, lambda b, n, f, e: morph(b, n, [0, 0, .01]), nodes=np.unique(x.F[x.opens >= 0])[:1])
    big = O.scaled(x, 2)
    assert role_area(big, O.WINDOW) == pytest.approx(4 * role_area(x, O.WINDOW)) and big.features[0]["wide"] == pytest.approx(.2)
    gone = O.set_openings(x, [])
    assert np.array_equal(gone.V, m.V) and not gone.features


def test_stacks_stay_with_openings_and_survive_saving(tmp_path):
    p = Project()
    m = O.build(box(), [O.new_feature("Window", (0, .15, .2), (0, 0, 1)), nose(covered=True, inset=.02)])
    paint = replace(m, stacks=[*m.stacks, Stack("Mine")])
    i = len(paint.stacks) - 1
    paint = replace(paint, face_stack=np.where((paint.opens % 8 == O.WINDOW) & (paint.opens >= 0), i, paint.face_stack))
    again = O.set_openings(paint, O.painted(paint))
    assert (again.face_stack[(again.opens >= 0) & (again.opens % 8 == O.WINDOW)] == i).all()
    p.models = [again]
    p.save(tmp_path / "a.rcsproj")
    q = Project.load(tmp_path / "a.rcsproj").models[0]
    assert np.allclose(q.V, again.V) and np.array_equal(q.face_stack, again.face_stack) and np.array_equal(q.opens, again.opens)
    assert q.features == again.features and q.stacks[q.features[1]["stacks"]["grid"]].grid == F117
    p.models = [q]
    assert Project.load(tmp_path / "a.rcsproj").fingerprint() == p.fingerprint()


# ---------------------------------------------------------------- echoes

def test_closed_grid_is_the_solid_surface_and_no_bars_is_the_open_duct():
    f, m = 10e9, box()
    s = lambda x: scatter(Body.of(x), f, LOOK).field
    assert np.allclose(s(O.build(m, [nose(covered=True, grid=Grid(.015, .015, .015, .03).to_dict())])), s(m), atol=1e-6 + 1e-3 * np.abs(s(m)).max())
    none, opened = s(O.build(m, [nose(covered=True, grid=Grid(.1, .1, 1e-7, .001).to_dict())])), s(O.build(m, [nose()]))
    assert np.abs(none - opened).max() < .03 * np.abs(opened).max()


def test_uncovered_intake_near_published_engine_figures():
    """Chung and Tuan 2021, data/aircraft/intake_echoes.csv: 60 cm radius, 2 to 10 GHz, within 6 dB."""
    m = O.build(new_shape(1, "Cylinder", radius=.62, height=6.0), [O.new_feature("Intake", (0, 0, 3.0), (0, 0, 1), outline="Circle", wide=1.2)])
    for f, want in ((2e9, 19.2), (3e9, 25.6), (4e9, 28.1), (8e9, 25.7), (10e9, 30.4)):
        r = scatter(Body.of(m), f, [[0, 0, 1.0]])
        assert dbsm(r.sigma)[0] == pytest.approx(want, abs=6)
    assert any("no grid" in w for w in r.warnings) and any("4 times its width" in w for w in r.warnings)


def test_s_shape_hides_the_engine():
    at = lambda **k: O.build(new_shape(1, "Cylinder", radius=.62, height=3.0),
                             [O.new_feature("Intake", (0, 0, 1.5), (0, 0, 1), outline="Circle", wide=.3, engine_db=-3.0, both=False, **k)])
    inner = [scatter(Body.of(replace(x, stacks=[*x.stacks[:1], *x.stacks[1:]])), 10e9, [[0, 0, 1.0]]).field[0]
             - scatter(Body.of(replace(x, stacks=[replace(s, fixed_db=-400.0) if i else s for i, s in enumerate(x.stacks)])), 10e9, [[0, 0, 1.0]]).field[0]
             for x in (at(), at(s_shape=True))]
    assert 20 * np.log10(abs(inner[1]) / abs(inner[0])) < -5


def _box_cavity_by_modes(a, b, d, f, looks, pol):
    """Echo of the inside of a box recess in the face x = 0, from its waveguide modes (an independent calculation)."""
    from rcsrange.rcs import _pol_vectors
    k, n = 2 * np.pi * f / C0, 140
    y, z = ((np.arange(n) + .5) / n * s for s in (a, b))
    Y, Z = np.meshgrid(y, z, indexing="ij")
    P = np.stack([np.zeros(Y.size), Y.ravel() - a / 2, Z.ravel() - b / 2], 1)
    dA, inward, out = a * b / n ** 2, np.array([-1.0, 0, 0]), []
    modes = []
    for tm in (0, 1):
        for p in range(int(a * k / np.pi) + 1):
            for q in range(int(b * k / np.pi) + 1):
                A, B = p * np.pi / a, q * np.pi / b
                if A * A + B * B >= k * k or (tm and p * q == 0) or p + q == 0:
                    continue
                cy, sy, cz, sz = np.cos(A * Y), np.sin(A * Y), np.cos(B * Z), np.sin(B * Z)
                e = np.stack([0 * Y, A * cy * sz, B * sy * cz] if tm else [0 * Y, B * cy * sz, -A * sy * cz], -1).reshape(-1, 3)
                e /= np.sqrt((e ** 2).sum() * dA)
                kx = np.sqrt(k * k - A * A - B * B)
                modes.append((e, np.cross(inward, e), k / kx if not tm else kx / k, kx))
    for to in looks:
        E = np.exp(1j * k * P @ to)[:, None] * _pol_vectors(to, pol)
        H = np.cross(-to, E)
        Et, Ht = 0, 0
        for e, h, zw, kx in modes:
            v = -((E * e).sum() + zw * (H * h).sum()) * dA / 2 * np.exp(-2j * kx * d)
            Et, Ht = Et + v * e, Ht - v / zw * h
        w, n_ = np.exp(1j * k * P @ to), np.array([1.0, 0, 0])
        er = _pol_vectors(to, pol)
        out.append(1j * k / (4 * np.pi) * dA * (w * (-np.cross(n_, Et) @ np.cross(er, to) - np.cross(n_, Ht) @ er)).sum())
    return 4 * np.pi * np.abs(out) ** 2


def test_box_recess_matches_its_waveguide_modes():
    """Rays leave out how waves spread at the mouth and weaken along walls parallel to their field. They read up to about 3 dB high."""
    lam = C0 / 10e9
    looks = direction(np.arange(0, 46, 1.0), 0)
    body = replace(new_shape(1, "Box", length=.8, width=.5, height=.5), mirror=None)
    for deep in (8.3, 16.0):
        a, d = 8.3 * lam, deep * lam
        m = O.build(body, [O.new_feature("Intake", (.4, 0, 0), (1, 0, 0), wide=a, high=a, depth=d, engine_db=0.0)])
        dark = replace(m, stacks=[*m.stacks, Stack("Nothing", fixed_db=-400.0)], face_stack=np.where(m.opens >= 0, len(m.stacks), m.face_stack))
        for pol in "VH":
            k = dict(pol=pol, edges=False)
            got = 4 * np.pi * np.abs(scatter(Body.of(m), 10e9, looks, **k).field - scatter(Body.of(dark), 10e9, looks, **k).field) ** 2
            want = _box_cavity_by_modes(a, a, d, 10e9, looks, pol)
            print(deep, pol, np.c_[np.arange(46), dbsm(got), dbsm(want)].round(1)[::3].tolist())
            assert abs(dbsm(got[0]) - dbsm(want[0])) < 3.5
            assert dbsm(got[6:].mean()) == pytest.approx(dbsm(want[6:].mean()), abs=1 if pol == "V" else 3.2)
            assert dbsm(got[6:].max()) == pytest.approx(dbsm(want[6:].max()), abs=1.5 if pol == "V" else 4.5)
