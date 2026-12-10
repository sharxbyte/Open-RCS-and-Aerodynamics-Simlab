"""Cardboard, published patterns and the new pattern shapes in the Layers tab, and STEP export."""
import numpy as np
from PySide6.QtWidgets import QFileDialog, QLabel

from rcsrange.ui import model_tab
from rcsrange.ui.dialogs import BoardDialog, PresetDialog
from rcsrange.ui.widgets import Choice, Number
from tests.test_ui import app, spin, win  # noqa: F401
from tests.test_ui_model import coat, press, tab  # noqa: F401
from tests.test_ui_range import choose, field


def test_cardboard(coat, monkeypatch):                                     # noqa: F811
    def run(d):
        choose(d.kind, "double corrugated")
        assert not d.flute.isEnabled() and "C and a B" in d.note.text()
        choose(d.kind, "corrugated")
        d.t.setValue(.4)
        assert not d.go.isEnabled()
        d.t.setValue(5)
        return d.go.isEnabled()
    monkeypatch.setattr(BoardDialog, "exec", run)
    coat.layer_i, coat.detail = 1, 0
    coat.build()
    press(coat.layer_panel, "Cardboard…")
    s = coat.s
    assert len(s.layers) == 6 and s.tile == 7.8e-3 and abs(sum(l.thickness for l in s.layers[1:]) - 5e-3) < 1e-9
    coat.win.undo()
    assert len(coat.s.layers) == 2


def test_published_pattern(tab, monkeypatch):                              # noqa: F811
    tab.tabs.set(1)

    def run(d):
        names = [p["name"] for p in d.all]
        assert "Chamber pyramids, 12 inch" in names and "Plain tile, full size" not in names
        d.list.setCurrentRow(names.index("Chamber pyramids, 12 inch"))
        assert "NASA" in d.note.text() and "6 to 18 GHz" in d.note.text()
        d.scale.setValue(2)
        assert "not tested" in d.note.text()
        d.scale.setValue(1)
        return True
    monkeypatch.setattr(PresetDialog, "exec", run)
    monkeypatch.setattr(model_tab.QInputDialog, "getItem", lambda *a, **k: ("Published pattern…", True))
    tab.new_stack()
    spin(.1)
    said = lambda: " ".join(w.text() for w in tab.layer_panel.findChildren(QLabel))
    assert tab.s.preset and "measured" in said() and "changed" not in said()
    tab.layer_i = 0
    tab.put_layer("Change thickness", True, thickness=.3)
    tab.layer_i = None
    tab.build()
    spin(.1)
    assert "changed from the published" in said()


def test_honeycomb_controls(coat):                                         # noqa: F811
    coat.layer_i, coat.detail = 1, 1
    coat.build()
    choose(field(coat.layer_panel, "Pattern", Choice), "honeycomb")
    field(coat.layer_panel, "Wall at the top", Number).setValue(10)
    field(coat.layer_panel, "Wall at the bottom", Number).setValue(45)
    spin(.1)
    l = coat.s.layers[1]
    assert (l.pattern, round(l.top, 3), round(l.foot, 3)) == ("honeycomb", .1, .45) and np.isfinite(l.depth)


def test_step_export(tab, tmp_path, monkeypatch):                          # noqa: F811
    f = tmp_path / "box.step"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(f), "STEP solid (*.step)"))
    assert tab.m.cad
    tab.win.export_model()
    assert f.stat().st_size > 1000 and "ISO-10303" in f.read_text(errors="ignore")[:200]
