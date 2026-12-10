"""Shapes used by the wind tunnel tests."""
import numpy as np
import trimesh

from rcsrange import openings as O
from rcsrange.model import Model


def wing(P, half, root, taper=1.0, sweep=0.0, ny=40):
    """A closed wing from a section, nose at x = 0. half: half the span; sweep of the leading edge in degrees."""
    P, V, F = P[:-1], [], []
    k = len(P)
    for s in np.linspace(-1, 1, ny + 1):
        c = root * (1 - (1 - taper) * abs(s))
        V.append(np.c_[-(P[:, 0] * c + abs(s) * half * np.tan(np.radians(sweep))), np.full(k, s * half), P[:, 1] * c])
    for j in range(ny):
        for i in range(k):
            a, b = j * k + i, j * k + (i + 1) % k
            F += [[a, b, b + k], [a, b + k, a + k]] if j < ny // 2 else [[a, b, a + k], [b, b + k, a + k]]
    for j in (0, ny):
        for i in range(k // 2):
            q = [j * k + i, j * k + i + 1, j * k + (k - i - 1) % k, j * k + (k - i) % k]
            F += [t for t in ([q[0], q[1], q[2]], [q[0], q[2], q[3]]) if len(set(t)) == 3]
    m = trimesh.Trimesh(np.concatenate(V), F)
    m.fix_normals()
    return np.array(m.vertices), np.array(m.faces)


def hull(P):
    m = trimesh.Trimesh(P).convex_hull
    return np.array(m.vertices), np.array(m.faces)


def delta(sweep=65, t=.034, root=1.0, bevel=.12):
    """A flat delta wing with sharp, bevelled edges."""
    h = root / np.tan(np.radians(sweep))
    o = np.array([[0, 0, 0], [-root, h, 0], [-root, -h, 0.]])
    c = np.array([-.67 * root, 0, 0])
    i = c + (o - c) * (1 - bevel * 2)
    i[0, 0] = -.25 * root
    return hull(np.vstack([o, i + [0, 0, t / 2], i - [0, 0, t / 2]]))


def wedge(half=10, w=.2):
    h = np.tan(np.radians(half))
    return hull(np.array([[x, y, z] for y in (-w / 2, w / 2) for x, z in ((0, 0), (-1, h), (-1, -h))], float))


def jet(hover=False):
    """A thick delta with an intake on top, and either one port blowing back or two blowing down."""
    V, F = delta(55, .7, 8)
    top, f = V[:, 2].max(), []
    f.append(O.new_feature("Intake", (-3.2, 0, top), (0, 0, 1), wide=.5, high=.4, depth=.2, both=False))
    if hover:
        f += [O.new_feature("Thrust port", (x, 0, -top), (0, 0, -1), outline="Circle", wide=.4, depth=.1, both=False, name=n, jet=dict(ratio=3.0, temp=900))
              for n, x in (("Front port", -3.5), ("Rear port", -6.6))]
    else:
        f.append(O.new_feature("Thrust port", (-7, 0, top), (0, 0, 1), wide=.8, high=.25, depth=.1, both=False, jet=dict(ratio=3.0, temp=900, tilt=75, aim=180)))
    m = O.build(Model(1, "Delta", V, F), f)
    m.air = dict(mass=2500.0, cg=[-4.9, 0.0, 0.0], controls=[dict(name="Elevons", inner=.2, outer=.9, chord=.2)])
    return m
