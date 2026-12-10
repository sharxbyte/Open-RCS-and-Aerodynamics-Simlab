"""Relief on metal and sheets, new pattern shapes, sealed holes, cardboard, published patterns and side lobes in bounces."""
from dataclasses import replace

import numpy as np
import pytest

from rcsrange import presets as P, rcs as R
from rcsrange.const import C0
from rcsrange.materials import AIR, PEC, Material, library
from rcsrange.model import Model, new_shape, refine
from rcsrange.project import Project
from rcsrange.rcs import Body, dbsm, direction, scatter
from rcsrange.stack import Layer, Stack, flat_response, sound_response
from rcsrange.tile import pattern_heights, raw_heights, tile_table

F = 10e9
LAM = C0 / F


@pytest.mark.parametrize("deep", [.1, .2, .35])
def test_grooves_in_metal(deep):
    """Narrow grooves: shorted waveguides for E across them, and nearly a flat top for E along them."""
    k, d = 2 * np.pi / LAM, deep * LAM
    t = tile_table(Stack(tile=.06 * LAM, layers=[Layer(PEC, d, pattern="ribs", depth=d)]), F)
    up = np.exp(-2j * k * d / 2)                       # the table's phase is at the mean surface, the theory's at the top
    z = .5j * np.tan(k * d)
    assert t.r[0, 1, 0] * up == pytest.approx((z - 1) / (z + 1), abs=.2)
    assert abs(t.r[0, 0, 0] * up + 1) < .2
    assert np.allclose(t.scattered[:, :, :8], 1, atol=.02)             # metal absorbs nothing
    assert not any("level" in w for w in t.warnings)


def test_sheet_over_relief():
    """A sheet over very fine relief acts as a level one, and absorbs."""
    sheet = Layer(AIR, 0.0, sheet_ohm=377.0)
    flat = flat_response(Stack(layers=[Layer(AIR, LAM / 4), sheet]), F, np.array([0.]))["r"][:, 0]
    s = Stack(tile=.3 * LAM, layers=[Layer(AIR, LAM / 4, pattern="waves", depth=.04 * LAM), sheet])
    t = tile_table(s, F)
    assert np.abs(t.r[:, :, 0] - flat).max() < .19 and t.scattered[:, :, 0].max() < .05
    assert any("coat" in w for w in t.warnings)


def test_new_shapes():
    p = Layer("Nylon", 5e-3, pattern="cut-off pyramids", depth=4e-3, top=.5)
    h = raw_heights(p, 200)
    assert (h > .999).mean() == pytest.approx(.25, abs=.02)
    assert raw_heights(replace(p, top=0.0)) == pytest.approx(raw_heights(replace(p, pattern="pyramids")))
    c = Layer("Nylon", 5e-3, pattern="honeycomb", depth=4e-3, top=.25, foot=.25)
    assert raw_heights(c, 400).mean() == pytest.approx(1 - .75 ** 2, abs=.01)          # area of six-sided openings
    tall = raw_heights(replace(c, foot=.5), 400)
    assert (tall > .999).mean() == pytest.approx(1 - .75 ** 2, abs=.02) and (tall > 0).mean() == pytest.approx(.75, abs=.02)
    assert abs(pattern_heights(c).mean()) < 1e-12
    s = Stack(tile=.04, layers=[c])
    assert np.allclose(tile_table(s, F).period, (.04, .04 * 3 ** .5))


def test_honeycomb_is_alike_both_ways():
    """Six-sided cells have no preferred direction when small, unlike a square tile stretched to the same size."""
    lossless = dict(library(), L=Material("L", [(F, 3, 0, 1, 0)], custom=True))
    r = tile_table(Stack(tile=.1 * LAM, layers=[Layer("L", 4e-3, pattern="honeycomb", depth=4e-3 * .98, top=.4, foot=.4)]), F, lossless).r
    assert r[0, 0, 0] == pytest.approx(r[1, 0, 0], abs=.02)


# ------------------------------------------------------------------------------ sonar

def test_sealed_holes_match_published_formula():
    """One row of holes in endless rubber: Leroy et al. 2009, r = iKa / ((w0/w)^2 - I - iKa), written for e^{+jwt}."""
    rho, c, cs, a, d = 1020.0, 1470.0, 25.0, 2e-3, 15e-3
    m = dict(library(), G=Material("G", density=rho, sound_speed=c, shear_speed=cs, custom=True),
             W=Material("W", density=rho, sound_speed=c, shear_speed=cs, custom=True))
    for f in (2e3, 4e3, 8e3, 15e3):
        s = Stack(base="W", layers=[Layer("G", .02, hole=a, hole_gap=d)])
        got, warn = sound_response(s, f, 0.0, rho, c, m)
        w = 2 * np.pi * f
        K, w0 = 2 * np.pi / (w / c * d * d), 2 * cs / a
        want = -1j * K * a / ((w0 / w) ** 2 - (1 - K * a * np.sin(w / c * d / np.sqrt(np.pi))) + 1j * K * a)
        assert abs(got) == pytest.approx(abs(want), rel=.12), f
        assert not warn
    none = sound_response(replace(s, layers=[Layer("G", .02)]), f, 0.0, rho, c, m)[0]
    assert abs(none) < 1e-9
    fluid = dict(m, G=replace(m["G"], shear_speed=None))
    assert any("shear wave speed" in w for w in sound_response(s, f, 0.0, rho, c, fluid)[1])


# ------------------------------------------------------------------------------ cardboard

def even_eps(stack, thick, f, az):
    """Permittivity of a level board with the same reflection, for E along (az 0) or across (az 1) the flutes."""
    r = tile_table(stack, f).r[az, 0, 0]
    e = np.linspace(1.02, 2, 491)
    q = [flat_response(Stack(base=AIR, layers=[Layer("q", thick)]), f, 0.0, {"q": Material("q", [(f, x, .04, 1., 0.)], custom=True)})["r"][0] for x in e]
    return e[np.argmin(np.abs(np.array(q) - r))]


@pytest.mark.parametrize("flute", ["C", "B"])
def test_board_falls_in_the_measured_range(flute):
    t = P.natural_thickness("corrugated", flute)
    layers, tile = P.cardboard("corrugated", t, flute)
    s = Stack(base=AIR, layers=layers, tile=tile)
    assert s.thickness() == pytest.approx(t)
    along, across = even_eps(s, t, 3e9, 0), even_eps(s, t, 3e9, 1)
    assert 1.17 <= along <= 1.245 and along - .04 < across < along


def test_double_board_and_stretching():
    for thick in (6.8e-3, 12e-3):
        layers, tile = P.cardboard("double corrugated", thick)
        assert sum(l.thickness for l in layers) == pytest.approx(thick) and len(layers) == 9 and tile == pytest.approx(7.8e-3)
    with pytest.raises(ValueError):
        P.cardboard("corrugated", .5e-3)
    s = Stack(tile=.01, layers=[Layer("Nylon", 3e-3, pattern="pyramids", depth=1e-3), Layer("Nylon", 1e-3)])
    got = P.put_board(s, 1, "corrugated", 4e-3, "C", .4)
    flutes = next(l for l in got.layers if l.pattern == "formula")
    assert got.tile / flutes.repeats == pytest.approx(7.8e-3, rel=.011) and got.tile / got.layers[0].repeats == pytest.approx(.01, rel=.011)


# ------------------------------------------------------------------------------ published patterns

def test_presets_are_complete_and_say_what_changed():
    for p in P.patterns():
        s = P.make(p["name"])
        assert p["source"] and p["match"] and p["evidence"] in ("measured", "calculated") and s.layers
        mid = (p["lo"] * p["hi"]) ** .5
        assert P.notes(s, mid) == ([f"{s.name}: {p['differs']}"] if p["differs"] else [])
        assert any("outside the range" in n for n in P.notes(s, p["hi"] * 3))
        assert any("not tested" in n for n in P.notes(P.make(p["name"], 2), mid))
        changed = replace(s, layers=[replace(s.layers[0], thickness=s.layers[0].thickness * 2)])
        assert "changed from the published" in P.notes(changed, mid)[0]


def test_chamber_pyramids_meet_their_rating():
    s = P.make("Chamber pyramids, 12 inch")
    r = [np.mean(np.abs(tile_table(s, f).r[:, :, 0]) ** 2) for f in np.linspace(6e9, 18e9, 9)]
    assert 10 * np.log10(np.mean(r)) < -38


def test_presets_and_fields_are_saved(tmp_path):
    p = Project()
    s = replace(P.make("Tapered honeycomb walls", 1.5), name="T")
    s.layers[0].hole, s.layers[0].hole_gap = 1e-3, 5e-3
    p.models.append(replace(new_shape(p.new_id(), "Box"), stacks=[s]))
    p.save(tmp_path / "a.rcsp")
    q = Project.load(tmp_path / "a.rcsp").models[0].stacks[0]
    assert (q.preset, q.preset_scale) == (s.preset, 1.5) and replace(q.layers[0], offset=(0.0, 0.0)) == s.layers[0]


# ------------------------------------------------------------------------------ side lobes in bounces

def corner(stacks, half=0):
    """Two plates at a right angle, 20 cm each, open side along +x +z."""
    a = .2
    V = np.array([[0, 0, 0], [a, 0, 0], [a, a, 0], [0, a, 0], [0, a, a], [0, 0, a]], float)
    F_ = np.array([[0, 1, 2], [0, 2, 3], [0, 3, 4], [0, 4, 5]])
    m = Model(1, "corner", V, F_, stacks=stacks)
    m = refine(replace(m, face_stack=np.array([0, 0, 1, 1]), mirror=None), .05)
    return Body.of(m)


def test_a_lobe_with_no_shift_is_the_mirror_reflection(monkeypatch):
    """Metal described as a pattern whose whole reflection sits in a 'side lobe' without a sideways shift."""
    ribs = Stack(tile=.02, fade=False, layers=[Layer(PEC, 1e-3, pattern="ribs", depth=1e-4)])
    both = corner([ribs, Stack()])
    th = np.radians([0, 45, 89.])

    def fake(stack, f, mats=None, water=None):
        n = np.zeros((2, 2, 3), complex)
        return R_table(th, n, [(0, 0)], -np.ones((1, 2, 2, 3), complex))

    from rcsrange.tile import TileTable

    def R_table(th, r, orders, lobes):
        return TileTable(th, np.array([0, np.pi / 2]), r, orders, lobes, np.array([.02, .02]), "test", [], np.ones((2, 2, 3)))
    plain = scatter(corner([Stack(), Stack()]), F, direction(0, 40), edges=False, gpu=False).sigma[0]
    monkeypatch.setattr(R, "tile_table", fake)
    got = scatter(both, F, direction(0, 40), edges=False, gpu=False)
    assert dbsm(got.sigma[0]) == pytest.approx(dbsm(plain), abs=.3)


@pytest.mark.parametrize("pol", ["V", "H"])
@pytest.mark.parametrize("low", [20, 30])
def test_lobes_in_bounces_work_both_ways(monkeypatch, pol, low):
    """Swapping emitter and receiver gives the same echo, though the pattern is then hit last instead of first."""
    ribs = Stack(tile=.045, fade=False, layers=[Layer("Nylon", 8e-3, pattern="ribs", depth=6e-3)])
    b = corner([ribs, Stack()])
    high = np.degrees(np.arccos(np.cos(np.radians(low)) - LAM / .045))                 # where floor lobe and wall together send it
    tx, rx = direction(0, low), direction(0, high)
    one, two = (scatter(b, F, *d, edges=False, gpu=False, pol=pol) for d in ((tx, rx), (rx, tx)))
    assert dbsm(one.sigma[0]) == pytest.approx(dbsm(two.sigma[0]), abs=2)
    assert not any("side lobes" in w for w in one.warnings) and any("Side lobes" in m for m in one.methods)
    monkeypatch.setattr(R, "_side_lobes", lambda *a: [])
    assert dbsm(one.sigma[0]) > dbsm(scatter(b, F, tx, rx, edges=False, gpu=False, pol=pol).sigma[0]) + 8
