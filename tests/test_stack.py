import numpy as np
import pytest
import tmm

from rcsrange.const import C0, ETA0
from rcsrange.materials import AIR, Material, library
from rcsrange.stack import Layer, Stack, flat_response, sound_response
from rcsrange.tile import rcwa, tile_table

F = 10e9


def mats(**k):
    m = dict(library())
    for n, (e, t, u, uu) in k.items():
        m[n] = Material(n, [(F, e, t, u, uu)], custom=True)
    return m


M = mats(A=(4, .05, 1, 0), B=(2.2, .01, 1, 0), G=(6, .1, 1.8, .5))


def test_library_reads_tables():
    lib = library()
    assert lib["Nylon"].props(F)[0] == pytest.approx(3.04 * (1 - .007j))
    assert lib["Alumina 99.5%"].water == "waterproof"
    assert lib["Oak, dry"].water == "must stay dry"
    assert any("loss is missing" in w for w in lib["Polyvinyl butyral (PVB) interlayer"].props(F)[2])
    assert any("no data near" in w for w in lib["Porcelain"].props(F)[2])
    e = lib["Glass (ITU)"].props(F)[0]
    assert -e.imag / e.real == pytest.approx(0.0224, abs=.001)


def test_library_reads_conductors_and_absorbers():
    lib = library()
    for name, sigma in (("Gold, solid", 4.517e7), ("Titanium alloy A-110AT", 6.112e5)):
        r = flat_response(Stack(base=AIR, layers=[Layer(name, 1e-3)]), F, 0, lib)["R"][0]
        assert 1 - r == pytest.approx(4 * np.sqrt(np.pi * F * 4e-7 * np.pi / sigma) / ETA0, rel=.02)    # skin-effect loss
        assert lib[name].water == "waterproof" and not lib[name].props(F)[2]
    e, u, _ = lib["Black iron oxide powder in epoxy, 60% powder to epoxy by mass"].props(F)
    assert (e, u) == pytest.approx((17.791 - .2248j, 1.070 - .3613j), abs=.002)
    e, u, _ = lib["Carbonyl iron in silicone rubber, 70% iron by mass"].props(F)
    assert (e, u) == pytest.approx((6.99 - .404j, 1.44 - .617j), abs=1e-6)
    assert lib["Cardboard, corrugated"].water == "must stay dry"
    assert lib["Aluminium nitride (99%)"].source.startswith("Ferrotec")
    assert all(m.water != "not rated" for m in lib.values() if m.status == "read from figure")


@pytest.mark.parametrize("pol", ["s", "p"])
@pytest.mark.parametrize("th", [0, .4, 1.1])
def test_matches_tmm(pol, th):
    s = Stack(base=AIR, layers=[Layer("A", 3e-3), Layer("B", 7e-3)])
    o = flat_response(s, F, th, M)
    n = [1] + [np.conj(np.sqrt(M[k].props(F)[0])) for k in "BA"] + [1]          # tmm uses n + ik
    t = tmm.coh_tmm(pol, n, [np.inf, 7e-3, 3e-3, np.inf], th, C0 / F)
    p = 0 if pol == "s" else 1
    assert o["R"][p] == pytest.approx(t["R"], abs=1e-10)
    assert o["T"][p] == pytest.approx(t["T"], abs=1e-10)
    ab = tmm.absorp_in_each_layer(t)
    assert o["absorbed"][1, p] == pytest.approx(ab[1], abs=1e-9)
    assert o["absorbed"][0, p] == pytest.approx(ab[2], abs=1e-9)


def test_salisbury_and_energy():
    s = Stack(layers=[Layer(AIR, C0 / F / 4), Layer(AIR, 0, sheet_ohm=ETA0)])
    o = flat_response(s, F, 0.0)
    assert o["R"].max() < 1e-20
    assert o["absorbed"][1, 0] == pytest.approx(1)
    s = Stack(base="B", layers=[Layer("G", 2e-3), Layer("A", 5e-3), Layer(AIR, 0, sheet_ohm=200)])
    o = flat_response(s, F, np.linspace(0, 1.5, 20), M)
    assert np.allclose(o["R"] + o["T"] + o["absorbed"].sum(0), 1)


def slabs(*a):
    return [(M[n].props(F)[0], M[n].props(F)[1], t, 0.0) for n, t in a]


@pytest.mark.parametrize("th,az", [(0, 0), (.6, 0), (.9, .7)])
def test_rcwa_flat_equals_layers(th, az):
    _, out, _, _, _, i = rcwa(slabs(("A", 3e-3), ("G", 2e-3)), None, .015, F, th, az, 1, 1)
    o = flat_response(Stack(layers=[Layer("A", 3e-3), Layer("G", 2e-3)]), F, th, M)["r"]
    assert out[0][i] @ (-np.sin(az), np.cos(az)) == pytest.approx(o[0], abs=1e-5)
    assert out[1][i] @ (np.cos(az), np.sin(az)) == pytest.approx(o[1], abs=1e-5)


@pytest.mark.parametrize("pattern", ["ribs", "pyramids"])
def test_lossless_relief_conserves_energy(pattern):
    m = mats(L=(3, 0, 1, 0))
    t = tile_table(Stack(tile=.028, layers=[Layer("L", 6e-3, pattern=pattern, depth=4e-3)]), F, m)
    assert t.method.startswith("Coupled")
    assert np.allclose(t.scattered[:, :, :8], 1, atol=3e-3)


def test_small_relief_tends_to_mixture():
    # ribs far smaller than the wavelength with E along them: arithmetic average permittivity
    m = mats(L=(3, 0, 1, 0), X=(2, 0, 1, 0))
    t = tile_table(Stack(tile=3e-4, layers=[Layer("L", 3e-3, pattern="ribs", depth=2e-3)]), F, m)
    f = flat_response(Stack(layers=[Layer("L", 2e-3), Layer("X", 2e-3)]), F, np.array([0.]), m)["r"]
    shift = np.exp(2j * 2 * np.pi * F / C0 * 1e-3)
    assert t.r[0, 0, 0] == pytest.approx(f[0, 0] * shift, abs=2e-3)


def test_sound():
    r, _ = sound_response(Stack(layers=[]), 5e4, np.array([0., .5]), 1025, 1500)
    assert np.allclose(r, 1)
    m = dict(M)
    m["W"] = Material("W", density=1025, sound_speed=1500, custom=True)
    r, _ = sound_response(Stack(base="W", layers=[Layer("W", .01)]), 5e4, np.array([0., .5]), 1025, 1500, m)
    assert np.allclose(r, 0, atol=1e-9)
    w = sound_response(Stack(layers=[Layer("A", .01)]), 5e4, np.array([0.]), 1025, 1500, M)[1]
    assert any("left out" in x for x in w)
