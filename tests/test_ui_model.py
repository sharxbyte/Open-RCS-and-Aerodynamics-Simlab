"""The Model tab's newer tools: single edges, even meshes, cross-section, design search and material values."""
from dataclasses import replace

import numpy as np
import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QCheckBox, QLabel, QLineEdit, QMessageBox, QPushButton

from rcsrange import openings as O
from rcsrange.model import new_shape, refine
from rcsrange.project import Project
from rcsrange.ui import model_tab
from rcsrange.ui.widgets import Choice, Number
from tests.test_ui import app, drag, pixel, spin, wait, win  # noqa: F401
from tests.test_ui_range import choose, field, has


@pytest.fixture
def tab(win):                                                              # noqa: F811
    p = Project()
    p.models.append(new_shape(p.new_id(), "Box", length=.4, width=.3, height=.2))
    win.replace_project(p)
    win.show_tab(1)
    spin()
    return win.model_tab


def press(panel, text):
    next(b for b in panel.findChildren(QPushButton) if b.text() == text).click()
    spin(.1)


def test_round_one_edge(tab):
    tab.set_mode("Edge")
    spin(.1)
    a, b = np.array([.2, -.15, -.1]), np.array([.2, -.15, .1])
    at = pixel(tab.view, (a + b) / 2)
    tab.on_click(at.toPointF(), Qt.KeyboardModifier.NoModifier)
    spin(.1)
    assert len(tab.edges) == 1 and np.allclose(np.sort(tab.m.V[list(tab.edges)[0], 2]), [-.1, .1])
    n = len(tab.m.F)
    press(tab.shape_panel, "Round edge")
    assert len(tab.m.F) > n and not tab.edges
    far = np.array([-.2, .15, .1])
    assert np.linalg.norm(tab.m.V - far, axis=1).min() < 1e-9 and np.linalg.norm(tab.m.V - b, axis=1).min() > 1e-3
    tab.win.undo()
    assert len(tab.m.F) == n


def test_drag_with_even_mesh_and_live_rcs(tab):
    tab.put(replace(refine(tab.m, .08), mirror=None))
    tab.refresh()
    tab.even_mesh = tab.live = True
    tab.reach = .05
    i = int(np.argmin(np.linalg.norm(tab.m.V - [.2, -.15, .1], axis=1)))
    tab.nodes = {i}
    tab.draw()
    at = pixel(tab.view, tab.m.V[i])
    n = len(tab.m.V)
    drag(tab.view, at, at + QPoint(60, -50))
    assert tab.quick and "dBsm" in tab.quick
    wait(tab.win)
    spin(.2)
    assert "full calculation" in tab.quick
    assert len(tab.nodes) == 1 and len(tab.m.V) != n and tab.m.mesh().is_watertight
    assert not tab.m.locked.any()


@pytest.fixture
def coat(tab):
    tab.tabs.set(1)
    tab.add_layer(tile=.01)
    tab.add_layer()
    spin(.1)
    return tab


def test_tile_controls(coat):
    coat.layer_i, coat.detail = 0, 1
    coat.build()
    P = coat.layer_panel
    choose(field(P, "Pattern", Choice), "formula")
    t = field(P, "Height", QLineEdit)
    t.setText("import os")
    t.editingFinished.emit()
    assert coat.win.msg.text() and "import" not in coat.s.layers[0].formula
    t.setText("x*(1-x)")
    t.editingFinished.emit()
    spin(.1)
    assert coat.s.layers[0].formula == "x*(1-x)"
    from rcsrange.ui.widgets import Number
    field(P, "Shift", Number)[0].setValue(25)
    spin(.1)
    assert coat.s.layers[0].offset == (.25, 0.0)
    field(P, "Pattern length").setValue(5)
    spin(.1)
    assert coat.s.tile / coat.s.layers[0].repeats == pytest.approx(.005)
    choose(field(P, "Method", Choice), "local")
    assert coat.s.method == "local"
    choose(field(P, "Pattern", Choice), "rough")
    field(P, "Correlation length").setValue(7)
    spin(.1)
    assert coat.s.layers[0].corr == pytest.approx(.007) and not has(P, "Repeats per tile")
    coat.layer_i, coat.detail = 1, 0
    coat.build()
    choose(field(P, "Measured", Choice), True)
    assert coat.s.layers[1].even


def test_cad_file_needs_no_unit(tab, tmp_path, monkeypatch):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.STEPControl import STEPControl_StepModelType, STEPControl_Writer
    w = STEPControl_Writer()
    w.Transfer(BRepPrimAPI_MakeBox(50., 40., 30.).Shape(), STEPControl_StepModelType.STEPControl_AsIs)
    w.Write(str(tmp_path / "b.step"))
    monkeypatch.setattr(model_tab.QInputDialog, "getItem", lambda *a, **k: pytest.fail("asked for a unit"))
    tab.import_file(str(tmp_path / "b.step"))
    spin(.1)
    assert tab.m.cad and np.ptp(tab.m.V, axis=0) == pytest.approx([.05, .04, .03])
    assert not any(b.text() in ("Merge within", "Finer mesh", "Repair") for b in tab.shape_panel.findChildren(QPushButton))


def click(tab, P, mode):
    tab.set_mode(mode)
    spin(.05)
    tab.on_click(pixel(tab.view, P).toPointF(), Qt.KeyboardModifier.NoModifier)
    spin(.1)


def test_a_box_is_drawn_and_chosen_by_its_real_parts(tab, monkeypatch):
    m = tab.m
    assert "6 faces, 12 edges and 8 corners" in " ".join(x.text() for x in tab.shape_panel.findChildren(QLabel))
    net = tab.view.actors["e_all"].GetMapper().GetInput()
    assert net.GetNumberOfLines() == 12                                            # no diagonals
    click(tab, [.06, .03, .1], "Face")
    assert len(tab.faces) == 2 and np.allclose(m.V[m.F[sorted(tab.faces)]][..., 2], .1)
    h = field(tab.shape_panel, "Distance")
    h.setValue(50)
    press(tab.shape_panel, "Extrude")
    assert tab.m.cad and np.ptp(tab.m.V[:, 2]) == pytest.approx(.25)
    tab.win.undo()
    # four corners of a face can be dragged; one alone would bend its neighbours, so the program asks
    tab.set_mode("Node")
    tab.nodes = {int(i) for i in m.corners if m.V[i, 2] > 0}
    tab.draw()
    at = pixel(tab.view, [.2, -.15, .1])
    drag(tab.view, at, at + QPoint(0, -40))
    assert tab.m.cad and np.ptp(tab.m.V[:, 2]) > .22 and len(tab.nodes) == 4
    tab.win.undo()
    asked = []
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: asked.append(a[2]) or QMessageBox.StandardButton.Cancel)
    tab.put(replace(tab.m, mirror=None))
    tab.nodes = {int(np.argmax(tab.m.V @ [1, -1, 1]))}
    tab.refresh()
    drag(tab.view, at, at + QPoint(30, -40))
    assert len(asked) == 1 and "mesh" in asked[0] and tab.m.cad and np.allclose(tab.m.V, m.V)


def test_symmetry_switch_and_question(tab, tmp_path, monkeypatch):
    sw = next(c for c in tab.shape_panel.findChildren(QCheckBox) if c.text().startswith("Symmetrical"))
    assert sw.isChecked() and "m_plane" in tab.view.actors
    sw.setChecked(False)
    spin(.1)
    assert tab.m.mirror is None and "m_plane" not in tab.view.actors
    a = new_shape(1, "Faceted aircraft", length=2)
    for k in (.03, .1):
        V = a.V.copy()
        V[V[:, 1] > 1e-6, 1] *= 1 + k
        a.edited(V=V).mesh().export(tmp_path / f"u{k}.stl")
    asked = []

    def answer(box):
        asked.append(box.text())
        monkeypatch.setattr(QMessageBox, "clickedButton", lambda self: box.buttons()[0] if box.buttons()[0].text() == "Mirror the left half" else
                            next(b for b in box.buttons() if b.text() == "Mirror the left half"))
        return 0
    monkeypatch.setattr(QMessageBox, "exec", answer)
    monkeypatch.setattr(model_tab.QInputDialog, "getItem", lambda *a, **k: ("m", True))
    tab.import_file(str(tmp_path / "u0.03.stl"))
    spin(.1)
    assert asked == ["Was this meant to be symmetrical?"] and tab.m.mirror and tab.m.cad is None
    y = tab.m.V[:, 1] - tab.m.mirror[3]
    assert y.max() == pytest.approx(-y.min()) and y.max() == pytest.approx(5.5 * 2 / 15 * 1.03, rel=1e-3)
    assert tab.view.actors["e_all"].GetMapper().GetInput().GetNumberOfLines() > 60          # a mesh shows its triangles
    tab.import_file(str(tmp_path / "u0.1.stl"))
    assert len(asked) == 1 and tab.m.mirror is None


def test_openings_are_added_edited_and_drawn_on_the_model(tab):
    tab.set_mode("Face")
    tab.on_click(pixel(tab.view, [.2, 0, 0]).toPointF() if tab.face_at(pixel(tab.view, [.2, 0, 0]).toPointF()) is not None else None, Qt.KeyboardModifier.NoModifier)
    spin(.1)
    P = tab.shape_panel
    press(P, "Add")
    m = tab.m
    assert [f["name"] for f in m.features] == ["Window"] and m.cad and (m.opens >= 0).any() and tab.op.sel == 0
    area = O.open_area(m.features[0])
    field(P, "Width, height")[0].setValue(80)
    spin(.1)
    assert tab.m.features[0]["wide"] == pytest.approx(.08) and O.open_area(tab.m.features[0]) != area
    choose(field(P, "Outline", Choice), "Polygon")
    press(P, "Draw on the model")
    x = tab.m.features[0]["at"][0]
    for y, z in ((-.05, -.05), (.05, -.05), (0.0, .05)):
        tab.on_click(pixel(tab.view, [x, y, z]).toPointF(), Qt.KeyboardModifier.NoModifier)
    press(P, "Finish outline")
    assert len(tab.m.features[0]["points"]) == 3 and O.open_area(tab.m.features[0]) == pytest.approx(.005, rel=.05)
    # editing the body keeps the opening
    n = P.findChildren(QPushButton)
    next(b for b in n if b.text() == "Scale").parent().findChildren(Number)[0].setValue(200)
    press(P, "Scale")
    assert O.open_area(tab.m.features[0]) == pytest.approx(.02, rel=.05) and tab.m.cad
    press(P, "Remove")
    assert not tab.m.features and tab.m.mesh().is_watertight
    tab.win.undo()
    assert len(tab.m.features) == 1


def test_intake_settings_show_only_what_applies(tab):
    tab.set_mode("Face")
    tab.put(O.set_openings(tab.m, [O.new_feature("Intake", (.2, 0, 0), (1, 0, 0), wide=.08, high=.08, depth=.1)]))
    tab.op.sel = 0
    tab.refresh()
    P = tab.shape_panel
    says = lambda Q, t: any(t in w.text() for w in Q.findChildren(QLabel))
    assert has(P, "Duct depth") and not has(P, "Spacing") and not has(P, "Behind it") and says(P, "reflects strongly")
    next(c for c in P.findChildren(QCheckBox) if c.text() == "Covered with a grid").click()
    spin(.1)
    assert has(P, "Spacing") and not has(P, "At the front") and says(P, "Radar passes through above") and not says(P, "reflects strongly")
    choose(field(P, "Bars", Choice), True)
    assert has(P, "At the front") and tab.m.stacks[tab.m.features[0]["stacks"]["grid"]].grid.front_ohm == 1000
    # the engine face and the grid are set here, not in the Layers tab
    tab.tabs.set(1)
    tab.stack_i = tab.m.features[0]["stacks"]["grid"]
    tab.build()
    assert says(tab.layer_panel, "comes from the settings of its opening")
