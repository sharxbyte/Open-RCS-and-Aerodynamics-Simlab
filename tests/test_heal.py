"""Deleting parts and closing the skin over them, curved panels, chamfers, lofts, and outlines on very fine meshes."""
import time
from dataclasses import replace

import numpy as np
import pytest
import trimesh as T

from rcsrange import heal, openings as O, panels
from rcsrange.model import Model, new_shape, round_some, sharp_edges
from test_sketch import win  # noqa: F401  the window, shared


def rod(at, r=.08, long=.8):
    c = T.creation.cylinder(r, long, sections=24).subdivide_to_size(.06)
    c.apply_translation(at)
    return c


def craft(joined=True, side=0.0, inner=True):
    """A ball of radius 1 with a leg under it, or one on each side, and a box inside."""
    ball, legs = T.creation.icosphere(5, 1.0), [rod([0, y, -1.1]) for y in ({side, -side})]
    t = T.boolean.union([ball, *legs], engine="manifold") if joined else T.util.concatenate([ball, *legs])
    if inner:
        b = T.creation.box((.5, .5, .2))
        b.apply_translation([0, 0, -.4])
        t = T.util.concatenate([t, b])
    return Model(1, "craft", t.vertices, t.faces)


def in_box(m, half=.25, y=0.0):
    c = m.V[m.F].mean(1)
    return np.nonzero((abs(c[:, 0]) < half) & (abs(c[:, 1] - y) < half))[0]


def from_below(m, col):
    from rcsrange.model import Surface
    s, c = Surface(m), m.V[m.F].mean(1)
    o = c[col].copy()
    o[:, 2] = -5
    return col[(s.n[col, 2] < 0) & (s.hit(o, [0, 0, 1]) == col)]


def test_leg_is_deleted_and_the_curve_goes_on():
    m = craft()
    col = in_box(m)
    chosen = heal.hidden_sides(m, from_below(m, col), col)
    new, info = heal.delete(m, chosen, column=col)
    assert info["solid"] and new.mesh().is_watertight and info["left"] == 0
    r = np.linalg.norm(new.V, axis=1)
    low = new.V[:, 2] < -.9
    assert abs(r[low] - 1).max() < 5e-3                # the ball's own curve, where the leg was
    assert abs(new.mesh().volume - T.creation.icosphere(5, 1.0).volume - .05) < 2e-3       # the box inside is still there
    solid, info = heal.delete(m, chosen, inside="solid", column=col)
    assert info["inner"] == 1 and abs(solid.mesh().volume - T.creation.icosphere(5, 1.0).volume) < 2e-3
    assert len(heal.delete(m, chosen, holes="open")[0].F) == len(m.F) - len(np.unique(chosen))


def test_both_sides_of_a_symmetrical_model():
    m = replace(craft(side=.4, inner=False), mirror=(0, 1, 0, 0))
    col = in_box(m, .2, .4)
    new, info = heal.delete(m, heal.hidden_sides(m, from_below(m, col), col), column=col)
    assert info["solid"] and new.V[:, 2].min() > -1.01


def test_sheet_with_an_opening_gets_a_plate():
    ball = T.creation.icosphere(4, 1.0)
    c = ball.triangles_center
    keep = ~((abs(c[:, 0]) < .25) & (abs(c[:, 1]) < .25) & (c[:, 2] < 0)) & ~((c[:, 2] > .95))
    sheet = T.Trimesh(ball.vertices, ball.faces[keep])
    t = T.util.concatenate([sheet, rod([0, 0, -1.2])])
    m = Model(1, "sheet", t.vertices, t.faces)
    leg = np.arange(len(sheet.faces), len(t.faces))
    thin, a = heal.delete(m, leg)
    thick, b = heal.delete(m, leg, inside="thick", thick=.02)
    assert a["closed"] == b["closed"] == 1 and b["plate"] and not a["plate"]
    low = thick.V[(abs(thick.V[:, :2]) < .1).all(1) & (thick.V[:, 2] < 0)]
    assert np.ptp(np.linalg.norm(low, axis=1)) == pytest.approx(.02, abs=2e-3)


@pytest.mark.parametrize("solid", [True, False])
def test_chamfer_takes_the_exact_volume(solid):
    m = new_shape(1, "Box")
    m = m if solid else m.edited()
    e = m.wire[:, :2] if solid else sharp_edges(m)
    s = np.ptp(m.V, axis=0)
    k = e[(abs(m.V[e][:, :, 2] - m.V[:, 2].max()) < 1e-6).all(1) & (m.V[e][:, :, 0] > .49 * s[0]).all(1)]
    x = round_some(m, k, [], .02, flat=True)
    assert m.mesh().volume - x.mesh().volume == pytest.approx(.02 ** 2 / 2 * s[1], rel=1e-6) and x.mesh().is_watertight


def test_rounding_leaves_other_parts_alone():
    a, b = T.creation.box((1, 1, 1)), T.creation.icosphere(3, .2)
    b.apply_translation([3, 0, 0])
    t = T.util.concatenate([a, b])
    m = Model(1, "two", t.vertices, t.faces)
    x = round_some(m, sharp_edges(m)[:1], [], .1)
    assert x.mesh().is_watertight and len(x.V[x.V[:, 0] > 2]) == len(b.vertices)


def test_glass_follows_a_curved_frame():
    m = new_shape(1, "Box").edited()
    a = np.linspace(0, 2 * np.pi, 20, endpoint=False)
    P = np.c_[.1 * np.cos(a), .08 * np.sin(a), .12 - .8 * (.08 * np.sin(a)) ** 2]
    x, on = panels.cover(m, P, [0, 0, 1], .004, bulge=.01)
    g = x.mesh().submesh([on], append=True)
    assert g.is_watertight and g.volume == pytest.approx(g.area / 2 * .004, rel=.08)
    y = np.sort(g.vertices[:, 1])
    assert abs(y + y[::-1]).max() < 1e-9               # the same on both sides
    flat, on = panels.cover(m, P, [0, 0, 1], .004)
    middle = lambda s: s.vertices[(abs(s.vertices[:, :2]) < .02).all(1), 2].max()
    assert middle(g) - middle(flat.mesh().submesh([on], append=True)) == pytest.approx(.01, abs=1e-3)
    two, on = panels.cover(m, P * [1, .4, 1] + [0, .08, 0], [0, 0, 1], .004)
    assert two.mesh().submesh([on], append=True).body_count == 2


@pytest.mark.parametrize("smooth", [True, False])
def test_loft_joins_two_parts(smooth):
    a, b = T.creation.box((.4, .3, .2)), T.creation.cylinder(.08, .2, sections=40)
    b.apply_transform(T.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))
    b.apply_translation([.8, 0, .1])
    t = T.util.concatenate([a, b])
    c, n = t.triangles_center, t.face_normals
    f = np.nonzero((abs(c[:, 0] - .2) < .01) & (n[:, 0] > .9) | (abs(c[:, 0] - .7) < .01) & (n[:, 0] < -.9))[0]
    x = panels.loft(Model(1, "t", t.vertices, t.faces), f, smooth).mesh()
    assert x.is_watertight and x.is_winding_consistent and x.body_count == 1 and x.volume > t.volume + .01


def test_outline_on_a_very_fine_mesh_is_quick():
    b = T.creation.icosphere(7, 1.0)                   # 327,680 faces
    m = Model(1, "fine", b.vertices, b.faces)
    f = O.new_feature("Window", [0, 0, 1], [0, 0, 1], "Rectangle", .2, .1)
    t = time.perf_counter()
    new, on = O.imprint(m, f)
    assert time.perf_counter() - t < 6 and new.mesh().is_watertight
    assert new.mesh().submesh([on], append=True).area == pytest.approx(.02, rel=.02)


def wait(win, secs=30):
    from PySide6.QtWidgets import QApplication
    end = time.monotonic() + secs
    while win.job is not None and time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(.01)
    QApplication.processEvents()


def test_box_then_delete_asks_and_closes(win, monkeypatch):  # noqa: F811
    from PySide6.QtWidgets import QApplication
    from rcsrange.ui import choosing
    t = win.model_tab
    t.add_model(replace(craft(), id=970), "craft")
    win.show_tab(1)
    t.tabs.set(0)
    t.set_mode("Face")
    t.view.look((t.m.V.min(0) + t.m.V.max(0)) / 2, t.m.size() * 2.1, -50, -28)       # from below
    QApplication.processEvents()
    seen = []

    class Say(choosing.HealDialog):
        def exec(self):
            seen.append((self.deep.isEnabled(), self.deep.isChecked()))
            return True
    monkeypatch.setattr(choosing, "HealDialog", Say)
    m = t.m
    xy = t.view.project(m.V[(m.V[:, 2] < -1.05)])[0]   # a box round the end of the leg, from wherever the view is
    lo, hi = xy.min(0) - 4, xy.max(0) + 4
    from PySide6.QtCore import Qt
    t.sel.start(Qt.KeyboardModifier.NoModifier)
    t.sel.boxed(np.array([[lo[0], lo[1]], [hi[0], lo[1]], [hi[0], hi[1]], [lo[0], hi[1]]]), True)
    assert t.faces and t.sel.boxes()
    t.sel.confirm()
    t.delete()
    wait(win)
    assert seen == [(True, True)] and t.m is not m and t.m.mesh().is_watertight and t.m.V[:, 2].min() > m.V[:, 2].min() + .2
    win.undo()
    assert len(t.m.F) == len(m.F)


def test_sketch_becomes_glass(win, monkeypatch):  # noqa: F811
    from rcsrange import parts as G
    from rcsrange.ui import openings_panel
    t = win.model_tab
    t.add_model(replace(new_shape(971, "Box").edited(), mirror=None), "Box")
    t.op.start("Polygon")
    m, top = t.m, t.m.V[:, 2].max()
    t.op.sketch = [np.array([x, y, top]) for x, y in ((-.05, -.05), (.05, -.05), (.05, .05), (-.05, .05))]
    t.op.normals, t.op.plane = [np.array([0, 0, 1.0])] * 4, (t.op.sketch[0], np.array([0, 0, 1.0]))
    t.op.out = np.array([0, 0, 1.0])
    monkeypatch.setattr(openings_panel, "CoverDialog", type("Say", (openings_panel.CoverDialog,), {"exec": lambda self: True}))
    t.op.cover()
    assert len(t.m.F) > len(m.F) and set(G.part_of(t.m)[sorted(t.faces)]) == {"Window"} and t.m.groups[-1]["name"] == "Glass"
    win.undo()
    assert t.m.F is m.F or len(t.m.F) == len(m.F)
    assert t.op.sketch is not None                     # undoing opens the sketch again
    t.op.finish(False)


def test_gear_in_a_bay_leaves_the_skin_round_it():
    """As on the user's Raven (2026-12-27): the box runs over the wing's edge, and the leg is joined to parts deep in the bay."""
    def block(size, at):
        b = T.creation.box(size)
        b.apply_translation(at)
        return b
    wing, bay = block((4, 2, .4), (0, 0, 0)), block((1.6, .6, .25), (0, -.5, -.1))
    leg, foot = block((.1, .1, .9), (0, -.5, -.5)), block((.5, .7, .1), (0, -.75, -.95))        # the foot reaches past the edge at y = -1
    t = T.boolean.union([T.boolean.difference([wing, bay], engine="manifold"), leg, foot], engine="manifold")
    m = Model(1, "wing", t.vertices, t.faces)
    A = np.diag([.5, .5, -.1, 1.0])                    # from below, straight up: x and y halved, depth along z
    A[0, 0] = -.5
    x, y = -.5 * np.array([-1.0, 1.0]), .5 * np.array([-1.3, -.1])
    box = heal.Box(A * [1, 1, -1, 1], [[x[0], y[0]], [x[1], y[0]], [x[1], y[1]], [x[0], y[1]]])
    for inside in heal.INSIDE:
        new, info = heal.delete_boxes(m, [box], inside=inside)
        g = new.mesh()
        assert info["solid"] and g.is_watertight and info["left"] == 0
        assert np.allclose(g.bounds, wing.bounds)      # nothing sticks out, and nothing of the wing is missing
        assert wing.volume - .24 - 1e-6 <= g.volume <= wing.volume + 1e-6
