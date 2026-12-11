"""Choosing with the mouse, the live preview of fewer faces, sketches, the front and the size, and marking faces."""
import numpy as np
import pytest
import trimesh
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QSlider

from rcsrange.model import Model, new_shape
from rcsrange.project import Project
from rcsrange.ui.widgets import Choice
from tests.test_ui import app, pixel, spin, wait, win  # noqa: F401
from tests.test_ui_range import choose, field

L, R, M = Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton, Qt.MouseButton.MiddleButton
CTRL, SHIFT = Qt.KeyboardModifier.ControlModifier, Qt.KeyboardModifier.ShiftModifier


def open_model(win, m):                                                    # noqa: F811
    p = Project()
    m.id = p.new_id()
    p.models.append(m)
    win.replace_project(p)
    win.show_tab(1)
    spin(.2)
    return win.model_tab


@pytest.fixture
def ball(win):                                                             # noqa: F811
    t = trimesh.creation.icosphere(5, .5)
    return open_model(win, Model(1, "Ball", t.vertices, t.faces))


@pytest.fixture
def box(win):                                                              # noqa: F811
    return open_model(win, new_shape(1, "Box", length=.4, width=.3, height=.2).edited(mirror=None))


def pull(view, button, pts, mods=Qt.KeyboardModifier.NoModifier):
    QTest.mousePress(view, button, mods, pts[0])
    for p in pts[1:]:
        QTest.mouseMove(view, p)
        spin(.01)
    QTest.mouseRelease(view, button, mods, pts[-1])
    spin(.1)


def ring(c, r=60, n=24):
    return [c + QPoint(round(r * np.cos(a)), round(r * np.sin(a))) for a in np.linspace(0, 2 * np.pi, n)]


def press(tab, text):
    next(b for b in tab.shape_panel.findChildren(QPushButton) if b.text() == text).click()
    spin(.2)


def settle(win, tab):                                                      # noqa: F811
    wait(win)
    for _ in range(600):
        if tab.tools.work is None and not tab.tools.timer.isActive():
            break
        spin(.05)
    spin(.1)
    assert tab.tools.work is None


def middle(tab):
    return QPoint(tab.view.width() // 2, tab.view.height() // 2)


def test_mouse_buttons(ball):
    v, c = ball.view, middle(ball)
    f, d = v.focus(), v.eye() - v.focus()
    pull(v, M, [c, c + QPoint(20, 0), c + QPoint(60, 0)])
    assert np.linalg.norm(v.focus() - f) > 0 and np.allclose(v.eye() - v.focus(), d)          # moved, not turned
    f = v.focus()
    pull(v, R, [c, c + QPoint(20, 0), c + QPoint(60, 0)])
    assert np.allclose(v.focus(), f) and not np.allclose(v.eye() - v.focus(), d) and not ball.nodes
    far = v.distance()

    def wheel(y):
        QApplication.sendEvent(v, QWheelEvent(QPointF(c), QPointF(c), QPoint(), QPoint(0, y), Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                                              Qt.ScrollPhase.NoScrollPhase, False))
    wheel(120)
    assert v.distance() < far
    wheel(-120)
    assert np.isclose(v.distance(), far)


def test_right_and_left_click_choose(ball):
    v, c = ball.view, middle(ball)
    for b in (R, L):
        ball.select_none()
        QTest.mouseClick(v, b, pos=c)
        spin(.05)
        assert len(ball.nodes) == 1 and "n_sel" in v.actors and "n_ring" in v.actors
    i = next(iter(ball.nodes))
    assert (ball.m.V[i] @ (v.eye() - v.focus())) > 0                       # on the near side


def test_ctrl_adds_and_shift_takes_the_area(box):
    box.set_mode("Face")
    v = box.view
    top = [i for i, f in enumerate(box.m.F) if (box.m.V[f][:, 2] > .09).all()]
    at = [pixel(v, box.m.V[box.m.F[i]].mean(0)) for i in top]
    QTest.mouseClick(v, R, pos=at[0])
    spin(.05)
    assert box.faces == {top[0]}
    QTest.mouseClick(v, R, CTRL, at[1])
    spin(.05)
    assert box.faces == set(top) and "x_sel" in v.actors and "x_edge" in v.actors
    QTest.mouseClick(v, R, CTRL, at[1])
    spin(.05)
    assert box.faces == {top[0]}
    box.select_none()
    QTest.mouseClick(v, R, SHIFT, at[0])
    spin(.05)
    assert box.faces == set(top)


def test_lasso_takes_what_can_be_seen(ball):
    v, c = ball.view, middle(ball)
    out = v.eye() - v.focus()
    ball.set_mode("Face")
    e = v.eye()
    pull(v, L, ring(c))
    assert np.allclose(v.eye(), e) and "lasso" not in v.actors             # the view held still
    near = set(ball.faces)
    C = ball.m.V[ball.m.F].mean(1)
    assert len(near) > 50 and (C[sorted(near)] @ out > 0).all()
    ball.flip_behind()
    pull(v, L, ring(c))
    assert near < ball.faces and (C[sorted(ball.faces - near)] @ out < 0).any()
    ball.flip_behind()
    pull(v, L, ring(c + QPoint(90, 0), 25), CTRL)
    assert len(ball.faces) > len(near)                                     # added to what was chosen
    ball.set_mode("Node")
    pull(v, L, ring(c))
    assert len(ball.nodes) > 20 and (ball.m.V[sorted(ball.nodes)] @ out > 0).all()


def test_lasso_chooses_edges(box):
    box.set_mode("Edge")
    c = middle(box)
    pull(box.view, L, ring(c, min(c.x(), c.y()) - 5))
    assert len(box.edges) == 9                                             # nine of a box's twelve edges face the eye
    box.flip_behind()
    pull(box.view, L, ring(c, min(c.x(), c.y()) - 5))
    assert len(box.edges) == 12


def test_choosing_does_not_build_the_surface_again(ball):
    body = ball.view.actors["m_body"]
    ball.select_all()
    assert ball.view.actors["m_body"] is body
    ball.do("Scale", lambda x: x.edited(V=x.V * 2))
    assert ball.view.actors["m_body"] is not body


def test_live_preview_and_apply(win, ball):                                # noqa: F811
    m = ball.m
    press(ball, "Simplify by threshold…")
    settle(win, ball)
    assert ball.tools.active() and ball.m is m
    first = ball.tools.result.after
    s = ball.shape_panel.findChildren(QSlider)[0]
    for x in (600, 700, 800):                                              # several changes while one is being worked out
        s.setValue(x)
        spin(.02)
    settle(win, ball)
    r = ball.tools.result
    assert r.after < first < len(m.F) and ball.m is m
    assert np.isclose(r.distance, ball.tools.distance) and f"{r.after:,}" in ball.tools.text.text()
    assert ball.view.actors["m_body"].GetMapper().GetInput().GetNumberOfCells() == r.after     # the view shows it
    QTest.mouseClick(ball.view, R, pos=middle(ball))
    assert not ball.nodes                                                  # nothing can be chosen meanwhile
    press(ball, "Use this")
    assert len(ball.m.F) == r.after and not ball.tools.active()
    win.undo()
    assert len(ball.m.F) == len(m.F)


def test_preview_can_be_left(win, ball):                                   # noqa: F811
    m = ball.m
    for leave in (ball.escape, lambda: press(ball, "Cancel")):
        press(ball, "Simplify by threshold…")
        settle(win, ball)
        leave()
        spin(.2)
        assert not ball.tools.active() and ball.m is m and ball.view.actors["m_body"].GetMapper().GetInput().GetNumberOfCells() == len(m.F)


def test_auto_shows_a_closed_mesh_first(win, ball):                        # noqa: F811
    ball.do("Cut", lambda x: x.edited(F=x.F[12:], face_stack=None, face_dir=None))
    press(ball, "Auto")
    settle(win, ball)
    r = ball.tools.result
    assert r.closed and r.holes and "watertight" in ball.tools.words() and not ball.m.mesh().is_watertight
    press(ball, "Use this")
    assert ball.m.mesh().is_watertight and len(ball.m.F) == r.after


def test_merge_similar_facets_of_the_chosen_faces(win, ball):              # noqa: F811
    ball.set_mode("Face")
    up = np.nonzero(ball.m.V[ball.m.F].mean(1)[:, 2] > .1)[0]
    ball.faces = set(up.tolist())
    ball.selection_changed()
    spin(.1)
    press(ball, "Merge similar facets…")
    settle(win, ball)
    assert ball.tools.job.partial and ball.tools.result.after < len(ball.m.F)
    press(ball, "Use this")
    assert ball.m.mesh().is_watertight
    assert (ball.m.V[ball.m.F][:, :, 2].max(1) < 0).sum() > 8000            # the rest is as fine as it was


def test_front_and_size(win, box):                                         # noqa: F811
    assert "l_front" in box.view.actors
    press(box, "Left")
    assert np.allclose(np.ptp(box.m.V, axis=0), [.3, .4, .2])
    field(box.shape_panel, "Length").setValue(13000)
    spin(.2)
    assert np.allclose(np.ptp(box.m.V, axis=0), [13, 13 * 4 / 3, 13 * 2 / 3])
    win.undo()
    win.undo()
    assert np.allclose(np.ptp(box.m.V, axis=0), [.4, .3, .2])


def test_mirror_plane_names_its_sides(box):
    from rcsrange.model import replace
    for n, names in (((0.0, 1.0, 0.0, 0.0), ("Left", "Right")), ((1.0, 0.0, 0.0, 0.0), ("Front half", "Back half"))):
        box.do("Symmetry", lambda x: replace(x, mirror=n))
        a = [box.view.actors[f"l_side{i}_t"] for i in (0, 1)]
        assert tuple(x.GetInput() for x in a) == names
        k = int(np.argmax(n[:3]))
        assert a[0].GetPosition()[k] > a[1].GetPosition()[k]


def test_sketch_then_mark(win, ball):                                      # noqa: F811
    c = middle(ball)
    press(ball, "Circle")
    QTest.mouseClick(ball.view, L, pos=c)
    QTest.mouseClick(ball.view, L, pos=c + QPoint(40, 0))
    spin(.2)
    assert ball.mode == "Face" and ball.faces and ball.op.sketch is None and ball.m.mesh().is_watertight
    chosen = set(ball.faces)
    choose(field(ball.shape_panel, "These faces are", Choice), "Intake")
    spin(.2)
    assert ball.m.stacks[-1].part == "Intake" and set(np.nonzero(ball.m.face_stack == len(ball.m.stacks) - 1)[0]) == chosen
    assert "green" in ball.view.corner["bl"].GetInput()


def test_draw_freely_on_the_surface(ball):
    press(ball, "Polygon")
    c, n = middle(ball), len(ball.m.F)
    pull(ball.view, L, ring(c, 50))
    assert len(ball.op.sketch) >= 8
    press(ball, "Finish")
    assert len(ball.m.F) > n and ball.faces and ball.m.mesh().is_watertight
    press(ball, "Polygon")
    QTest.mouseClick(ball.view, L, pos=c)
    press(ball, "Finish")                                                  # too few points: nothing changes
    assert ball.op.sketch is None


def test_marked_engine_in_the_wind_tunnel(win, box):                       # noqa: F811
    from rcsrange import openings as O
    from rcsrange.model import face_geometry
    _, n, _ = face_geometry(box.m.V, box.m.F)
    box.do("Mark", lambda x: O.mark(O.mark(x, np.nonzero(n[:, 0] > .9)[0], "Intake"), np.nonzero(n[:, 0] < -.9)[0], "Exhaust"))
    win.show_tab(2)
    w = win.wind_tab
    w.opt["flight"] = "powered"
    w.change("mass")(2.0)
    spin(.2)
    texts = " ".join(x.text() for x in w.panel.findChildren(QLabel))
    assert "taken to have an engine" in texts
    w.feature((2,), "ratio")(3.5)
    w.feature((1,), "recovery", False)(.9)
    spin(.2)
    m = win.p.models[0]
    assert m.stacks[2].jet["ratio"] == 3.5 and m.stacks[1].recovery == .9


def test_hover_shows_what_a_click_would_take(ball):
    v, c = ball.view, middle(ball)

    def hover(p):
        none = Qt.MouseButton.NoButton
        QApplication.sendEvent(v, QMouseEvent(QEvent.Type.MouseMove, QPointF(p), QPointF(p), none, none, Qt.KeyboardModifier.NoModifier))
    hover(c)
    assert "h_node" in v.actors
    ball.set_mode("Face")
    hover(c + QPoint(5, 5))
    assert "h_face" in v.actors and "h_node" not in v.actors


def test_solids_have_no_facets_to_merge(win):                              # noqa: F811
    tab = open_model(win, new_shape(1, "Box"))
    assert not [b for b in tab.shape_panel.findChildren(QPushButton) if b.text() == "Auto"]


def test_large_files_are_read_in_the_background(win, ball, tmp_path):      # noqa: F811
    t = trimesh.creation.icosphere(7, 500)
    t.export(tmp_path / "big.stl")
    from PySide6.QtWidgets import QInputDialog
    old, QInputDialog.getItem = QInputDialog.getItem, staticmethod(lambda *a, **k: ("mm", True))
    try:
        ball.import_file(str(tmp_path / "big.stl"))
    finally:
        QInputDialog.getItem = old
    assert win.job is not None
    wait(win)
    spin(.2)
    assert ball.m.name == "big" and len(ball.m.F) == len(t.faces) and np.allclose(np.ptp(ball.m.V, axis=0), 1, atol=1e-3)
