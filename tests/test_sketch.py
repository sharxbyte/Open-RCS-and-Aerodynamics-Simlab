"""Sketching on a flat plane or on the faces, joining drawn lines, and extruding or cutting along a direction."""
import numpy as np
import pytest

from rcsrange import openings as O
from rcsrange.model import extrude, new_shape


def volume(m):
    return m.mesh().volume


def top(m, w=.3, h=.2, x=0.0, y=0.0, **k):
    s = np.ptp(m.V, axis=0)
    c = (m.V.min(0) + m.V.max(0)) / 2
    return O.new_feature("Window", [c[0] + x * s[0], c[1] + y * s[1], m.V[:, 2].max()], [0, 0, 1], "Rectangle", w * s[0], h * s[1], **k)


@pytest.fixture(params=["solid", "mesh"])
def box(request):
    m = new_shape(1, "Box")
    return m if request.param == "solid" else m.edited()


def test_sweep_adds_and_cuts_exact_volume(box):
    from dataclasses import replace
    m = replace(box, mirror=None)
    s = np.ptp(m.V, axis=0)
    a, h = .06 * s[0] * s[1], .25 * s[2]
    up = O.sweep(m, top(m), [0, 0, h])
    assert volume(up) - volume(m) == pytest.approx(a * h, rel=1e-3) and up.mesh().is_watertight
    down = O.sweep(m, top(m), [0, 0, -h], True)
    assert volume(m) - volume(down) == pytest.approx(a * h, rel=1e-3) and down.mesh().is_watertight
    through = O.sweep(m, top(m), [0, 0, -9 * s[2]], True)
    assert volume(m) - volume(through) == pytest.approx(a * s[2], rel=1e-3)
    assert (up.cad is None) == (m.cad is None)


def test_sweep_outline_past_the_model_and_mirror(box):
    from dataclasses import replace
    m = replace(box, mirror=None)
    s = np.ptp(m.V, axis=0)
    out = O.sweep(m, top(m, y=.5), [0, 0, -9 * s[2]], True)      # half of it hangs over the side
    assert volume(m) - volume(out) == pytest.approx(.03 * s[0] * s[1] * s[2], rel=1e-3)
    c = (m.V.min(0) + m.V.max(0)) / 2
    both = O.sweep(replace(m, mirror=(0.0, 1.0, 0.0, float(c[1]))), top(m, y=.5), [0, 0, -9 * s[2]], True)
    assert volume(m) - volume(both) == pytest.approx(.06 * s[0] * s[1] * s[2], rel=1e-3)


def test_sweep_says_why_it_cannot(box):
    s = np.ptp(box.V, axis=0)
    with pytest.raises(ValueError, match="along the sketch"):
        O.sweep(box, top(box), [s[0], 0, 0])
    with pytest.raises(ValueError, match="does not meet"):
        O.sweep(box, top(box), [0, 0, s[2]], True)


def test_extrude_along_a_direction(box):
    from dataclasses import replace
    m = replace(box, mirror=None)
    s, z = np.ptp(m.V, axis=0), m.V[:, 2].max()
    f = np.nonzero((np.abs(m.V[m.F][:, :, 2] - z) < 1e-9).all(1))[0]
    way = np.array([1.0, 0, 1]) / np.sqrt(2)
    new = extrude(m, f, .1 * np.sqrt(2) * s[2], way)
    assert np.ptp(new.V, axis=0) == pytest.approx([s[0] + .1 * s[2], s[1], 1.1 * s[2]], rel=1e-6)
    with pytest.raises(ValueError, match="along the faces"):
        extrude(m, f, .1, [1, 0, 0])


def test_drawn_line_joins_the_nearest_point():
    P = np.array([[0, 0], [400, 0], [400, 400], [0, 400]], float)
    detour = O.splice(P, [[390, 20], [600, 100], [600, 200]], 40)             # begins at 1, which is not the last one
    assert detour.tolist() == [0, 1, 4, 5, 6, 2, 3]
    other = O.splice(P, [[395, -15], [300, -200], [200, -200]], 40)           # begins at 1 and heads back toward 0
    assert other.tolist() == [0, 6, 5, 4, 1, 2, 3]
    between = O.splice(P, [[15, 15], [-200, 200], [-15, 390]], 40)            # from 0 to 3 takes the short way's place
    assert not O._crosses(np.vstack([P, [[15, 15], [-200, 200], [-15, 390]]])[between]) and sorted(between) == list(range(7))
    assert O.splice(np.zeros((0, 2)), [[0, 0], [1, 1]], 40).tolist() == [0, 1]
    ring = np.stack([200 * np.cos(np.linspace(0, 2 * np.pi, 80, False)), 200 * np.sin(np.linspace(0, 2 * np.pi, 80, False))], 1)
    bump = O.splice(ring, [[205, 15], [300, 80], [150, 145]], 40)             # a bump on a dense ring replaces what it spans
    assert len(bump) < 80 and {80, 81, 82} <= set(bump) and not O._crosses(np.vstack([ring, [[205, 15], [300, 80], [150, 145]]])[bump])


def test_outline_that_almost_follows_the_mesh_edges():
    import trimesh
    from scipy.spatial import ConvexHull
    from rcsrange.model import Model
    parts = [trimesh.creation.icosphere(4, 1.0), trimesh.creation.box((.3, .3, 3))]
    t = trimesh.boolean.union(parts, engine="manifold")
    m, rng = Model(1, "x", np.asarray(t.vertices), np.asarray(t.faces)), np.random.default_rng(1)
    for noise in (1e-7, 1e-5, 1e-5, 1e-5, 1e-5, 1e-5):
        f = O.new_feature("Window", [0, 1.05, -.5], O.unit([.1 * rng.normal(), 1, .1 * rng.normal()]), "Polygon", both=False)
        q, h = O.flat(f, m.V)
        q = q[(np.abs(q) < .8).all(1) & (h > -.9)]
        q = q[rng.choice(len(q), 60)]
        q = q[ConvexHull(q).vertices]
        new, on = O.imprint(m, {**f, "points": (q + rng.normal(size=q.shape) * noise).tolist()})
        assert new.mesh().is_watertight and len(on)


# ------------------------------------------------------------ in the window
@pytest.fixture(scope="module")
def win(tmp_path_factory):
    from PySide6.QtCore import QSettings, Qt
    from PySide6.QtWidgets import QApplication
    from rcsrange.project import demo
    from rcsrange.ui.window import Window
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    app = QApplication.instance() or QApplication([])
    w = Window(demo(), settings=QSettings(str(tmp_path_factory.mktemp("s") / "s.ini"), QSettings.Format.IniFormat))
    w.resize(1500, 950)
    w.show()
    app.processEvents()
    yield w
    w.dirty = False
    w.close()
    app.processEvents()


@pytest.fixture
def tab(win):
    from PySide6.QtWidgets import QApplication
    t = win.model_tab
    m = new_shape(900 + len(win.p.models), "Box")
    from dataclasses import replace
    t.add_model(replace(m.edited(), mirror=None), "Box")
    t.tabs.set(0)
    t.home()
    QApplication.processEvents()
    return t


def on_top(t, x, y):
    """Widget position of a place on the top, in shares of its size from its middle."""
    from PySide6.QtCore import QPointF
    m = t.m
    s, c = np.ptp(m.V, axis=0), (m.V.min(0) + m.V.max(0)) / 2
    p = t.view.project([[c[0] + x * s[0], c[1] + y * s[1], m.V[:, 2].max()]])[0][0]
    return QPointF(*map(float, p))


def test_flat_sketch_stays_on_its_plane_and_cuts(tab, monkeypatch):
    from rcsrange.ui import openings_panel
    op, m = tab.op, tab.m
    z, s = m.V[:, 2].max(), np.ptp(m.V, axis=0)
    op.start("Polygon")
    assert op.flat
    for x, y in ((-.2, -.2), (.2, -.2), (.2, .8), (-.2, .8)):     # the last two lie beside the model
        tab.on_click(on_top(tab, x, y), None)
    P = np.array(op.sketch)
    assert len(P) == 4 and np.allclose(P[:, 2], z)
    q = op.near(on_top(tab, .2, .8))
    assert q == 2
    from PySide6.QtCore import QPointF, Qt
    left, none = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    a, b = on_top(tab, .2, .8), on_top(tab, .3, .9)
    assert op.mouse("press", a, left, none) and op.mouse("move", b, left, none) and op.mouse("release", b, left, none)
    assert np.allclose(op.sketch[2][2], z) and not np.allclose(op.sketch[2], P[2])
    op.step()
    assert np.allclose(op.sketch, P)

    class Asked:
        def __init__(self, *a):
            self.n = a[1]
        exec = lambda self: True
        take = lambda self: True
        direction = lambda self: self.n
        distance = lambda self: 4 * m.size()
    monkeypatch.setattr(openings_panel, "SweepDialog", Asked)
    op.sweep()
    assert op.sketch is None and volume(m) - volume(tab.m) == pytest.approx(.4 * .7 * np.prod(s), rel=1e-3)
    tab.win.undo()
    assert op.sketch is not None and np.allclose(op.sketch, P) and op.plane is not None
    op.finish(False)


def test_faces_option_and_change_of_plane(tab):
    op = tab.op
    op.start("Polygon")
    for x, y in ((-.2, -.2), (.2, -.2), (.2, .2)):
        tab.on_click(on_top(tab, x, y), None)
    seen = tab.view.project(np.array(op.sketch))[0]
    op.lay(True, 0)
    assert np.ptp(np.array(op.sketch)[:, 0]) < 1e-9 * tab.m.size() and np.allclose(tab.view.project(np.array(op.sketch))[0], seen, atol=.01)
    op.step()
    assert op.across is None and np.ptp(np.array(op.sketch)[:, 2]) < 1e-9 * tab.m.size()
    op.lay(False, None)
    n = len(op.sketch)
    tab.on_click(on_top(tab, .2, 3.0), None)                       # beside the model: nothing to put it on
    assert len(op.sketch) == n and op.plane is None
    op.finish(False)
    op.flat = True


def test_covered_point_can_be_taken_and_line_joins_nearest(tab):
    op, m = tab.op, tab.m
    op.start("Polygon")
    at = [on_top(tab, x, y) for x, y in ((-.3, -.3), (.3, -.3), (.3, .3), (-.3, .3))]
    for p in at:
        tab.on_click(p, None)
    line = np.array([[p.x(), p.y()] for p in (on_top(tab, .33, -.2), on_top(tab, .45, -.1), on_top(tab, .45, .0))])
    op.drawn(line)
    P = np.array(op.sketch)
    assert len(P) > 5
    k = int(np.argmin(np.linalg.norm(tab.view.project(P)[0] - [at[1].x(), at[1].y()], axis=1)))
    last = int(np.argmin(np.linalg.norm(tab.view.project(P)[0] - [at[3].x(), at[3].y()], axis=1)))
    assert k == 1 and last == len(P) - 1                           # joined at the second corner, not at the last
    tab.view.look((m.V.min(0) + m.V.max(0)) / 2, m.size() * 2.1, -50, -40)      # from below: the box covers the sketch
    assert not tab.seen(P).any()
    p = tab.view.project(P)[0][0]
    from PySide6.QtCore import QPointF
    assert op.near(QPointF(*map(float, p))) == 0
    op.finish(False)


def test_dialog_directions(win):
    from rcsrange.ui.dialogs import SweepDialog
    d = SweepDialog(win, [0, -1.0, 0], "Straight out", 2.0, .1, True)
    assert d.direction().tolist() == [0, -1, 0] and d.distance() == pytest.approx(.1) and not d.take()
    d.way.setCurrentIndex(2)
    assert d.direction().tolist() == [0, -1, 0]
    d.way.setCurrentIndex(3)
    assert d.direction().tolist() == [0, 0, 1]
    d.what.setCurrentIndex(1)
    d.all.setChecked(True)
    assert d.take() and d.distance() == 8.0 and not d.far.isEnabled()
