"""Whole spheres against their exact solutions: Mie 1908 for radar, Anderson 1950 for sound."""
import numpy as np
import pytest
from scipy.special import h2vp, hankel2, jv, jvp, spherical_jn, spherical_yn

from rcsrange.materials import AIR, Material, library
from rcsrange.model import new_shape
from rcsrange.rcs import Body, dbsm, direction, scatter
from rcsrange.stack import Layer, Stack

A, C0 = .2, 299792458.0
WATER = (1000.0, 1500.0)


def riccati(n, x):
    """x j_n and x h_n (the outgoing wave) with their slopes."""
    g, v = np.sqrt(np.pi * x / 2), n + .5
    j, h = g * jv(v, x), g * hankel2(v, x)
    return j, g * jvp(v, x) + j / 2 / x, h, g * h2vp(v, x) + h / 2 / x


def mie(f, core=None, coat=None, t=0.0):
    """Echo area straight back. core, coat: (eps, mu) with negative imaginary parts for loss; no core means metal."""
    k, b = 2 * np.pi * f / C0, A + t
    n = np.arange(1, int(k * b + 4 * (k * b) ** (1 / 3) + 12))
    s, ds, x, dx = riccati(n, k * b)
    out = []
    for magnetic in (True, False):                     # TM, then TE
        side = lambda m: m[0] if magnetic else m[1]    # noqa: E731
        Z = None
        if core:
            q = k * np.sqrt(complex(core[0] * core[1]))
            u, du, _, _ = riccati(n, q * A)
            Z = q / side(core) * du / u                # slope over value, continuous across a surface
        if coat:
            q = k * np.sqrt(complex(coat[0] * coat[1]))
            u, du, v, dv = riccati(n, q * A)
            g = q / side(coat)
            if Z is None:
                w = -du / dv if magnetic else -u / v
            else:
                w = -(g * du - Z * u) / (g * dv - Z * v)
            u, du, v, dv = riccati(n, q * b)
            Z = g * (du + w * dv) / (u + w * v)
        if Z is None:
            out.append(ds / dx if magnetic else s / x)
        else:
            out.append((k * ds - Z * s) / (k * dx - Z * x))
    return np.pi / k ** 2 * abs(((-1.0) ** n * (2 * n + 1) * (out[0] - out[1])).sum()) ** 2


def sound_sphere(f, kind, rho=None, c=None):
    """Echo area straight back of a hard, soft or fluid sphere. c may be complex."""
    k = 2 * np.pi * f / WATER[1]
    x = k * A
    n = np.arange(0, int(x + 4 * x ** (1 / 3) + 12))
    j, dj = spherical_jn(n, x), spherical_jn(n, x, True)
    h, dh = j - 1j * spherical_yn(n, x), dj - 1j * spherical_yn(n, x, True)
    if kind == "hard":
        a = dj / dh
    elif kind == "soft":
        a = j / h
    else:
        q = 2 * np.pi * f / c
        Z = q / rho * spherical_jn(n, q * A, True) / spherical_jn(n, q * A)
        a = (k / WATER[0] * dj - Z * j) / (k / WATER[0] * dh - Z * h)
    return 4 * np.pi / k ** 2 * abs(((-1.0) ** n * (2 * n + 1) * a).sum()) ** 2


def ball(f, stack=None, mats=None, water=None):
    m = new_shape(1, "Sphere", radius=A)
    m.stacks = [stack or Stack()]
    d = direction(np.array([11.0, 47, 133, 250]), np.array([7.0, 31, -22, 58]))
    return dbsm(scatter(Body.of(m), f, d, water=water, mats=mats).sigma.mean())


FREQ = [3e9, 5.3e9, 8e9]                               # 25, 44 and 67 wavelengths-over-2-pi around


def test_the_exact_solutions_have_their_known_limits():
    f = .05 * C0 / (2 * np.pi * A)                     # tiny metal sphere: 9 pi a^2 (ka)^4
    assert mie(f) == pytest.approx(9 * np.pi * A ** 2 * .05 ** 4, rel=.01)
    assert mie(60e9) == pytest.approx(np.pi * A ** 2, rel=.01)
    assert mie(5e9, (1, 1)) == pytest.approx(0, abs=1e-20)
    assert mie(5e9, None, (1, 1), .01) == pytest.approx(mie(5e9), rel=1e-9)       # an air coat changes nothing
    f = .05 * WATER[1] / (2 * np.pi * A)               # tiny hard sphere: 25/9 pi a^2 (ka)^4
    assert sound_sphere(f, "hard") == pytest.approx(25 / 9 * np.pi * A ** 2 * .05 ** 4, rel=.01)


@pytest.mark.parametrize("f", FREQ)
def test_metal_sphere(f):
    assert ball(f) == pytest.approx(dbsm(mie(f)), abs=.5)


@pytest.mark.parametrize("f", FREQ)
def test_lossy_sphere(f):
    """Loss is high enough that nothing crosses the ball, which the program does not follow."""
    mats = {**library(), "X": Material("X", [(f, 5, .4, 1, 0)], custom=True)}
    assert ball(f, Stack(base="X"), mats) == pytest.approx(dbsm(mie(f, (5 * (1 - .4j), 1))), abs=.5)


@pytest.mark.parametrize("f", FREQ)
@pytest.mark.parametrize("e,u,t,off", [(4 - 4j, 2 - 2j, 3e-3, .2), (6 - .6j, 1.8 - .9j, 1.5e-3, .5)])
def test_coated_metal_sphere(f, e, u, t, off):
    """Coats that absorb. A clear coat carries a wave around the ball, which the program leaves out and warns of."""
    m = Material("X", [(f, complex(e).real, -complex(e).imag / complex(e).real, complex(u).real, -complex(u).imag)], custom=True)
    got = ball(f, Stack(layers=[Layer("X", t)]), {**library(), "X": m})
    assert got == pytest.approx(dbsm(mie(f, None, (e, u), t)), abs=off)


@pytest.mark.parametrize("ka", [25, 44, 67])
@pytest.mark.parametrize("kind", ["hard", "soft", "fluid"])
def test_sphere_in_water(ka, kind):
    f, mats, st = ka * WATER[1] / (2 * np.pi * A), library(), Stack(base=AIR) if kind == "soft" else Stack()
    c = rho = None
    if kind == "fluid":
        from rcsrange.stack import _lossy
        m = Material("X", density=1300, sound_speed=1900, sound_loss=3.0, custom=True)
        mats, st, rho, c = {**mats, "X": m}, Stack(base="X"), 1300, _lossy(1900, 3.0)
    # a weak echo from the front is disturbed more by the sharp end of the lit area, which is not physical
    assert ball(f, st, mats, WATER) == pytest.approx(dbsm(sound_sphere(f, kind, rho, c)), abs=1.0 if c else .5)


def test_clear_coat_warns():
    m = new_shape(1, "Sphere", radius=A)
    for tan, said in ((.1, True), (2.0, False)):
        mats = {**library(), "X": Material("X", [(6e9, 3, tan, 1, 0)], custom=True)}
        m.stacks = [Stack(layers=[Layer("X", 3e-3 if said else 2e-2)])]
        w = scatter(Body.of(m), 6e9, direction(0, 0), mats=mats).warnings
        assert any("carry a wave" in x for x in w) == said
