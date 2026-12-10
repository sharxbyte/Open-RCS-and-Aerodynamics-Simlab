"""The Test Range tab's controls for weather, water, spin, receivers and signal."""
from PySide6.QtWidgets import QLabel

from rcsrange.ui.widgets import Choice, Number

from tests.test_ui import app, spin, wait, win  # noqa: F401


def field(panel, name, kind=Number):
    """The control beside a label."""
    for w in panel.findChildren(QLabel):
        if w.text() == name:
            f = w.parentWidget().layout()
            x = f.itemAt(f.getWidgetPosition(w)[0], f.ItemRole.FieldRole).widget()
            return x if isinstance(x, kind) else x.findChildren(kind)
    raise AssertionError(f"no field {name}: " + ", ".join(w.text() for w in panel.findChildren(QLabel)))


def has(panel, name):
    return any(w.text() == name for w in panel.findChildren(QLabel))


def tick(panel, start):
    from PySide6.QtWidgets import QCheckBox
    c = next(c for c in panel.findChildren(QCheckBox) if c.text().startswith(start))
    c.setChecked(not c.isChecked())
    spin(.1)


def choose(box, value):
    box.setCurrentIndex(next(i for i in range(box.count()) if box.itemData(i) == value))
    spin(.1)


def test_spin_receiver_and_signal(win):                                    # noqa: F811
    r, p = win.range_tab, win.p
    rx = p.add_item("receiver", 0, 0)
    o = next(i for i in p.items if i.kind == "object")
    r.tabs.set(1)
    r.select(o.id)
    spin()
    choose(field(r.obj_panel, "Spin", Choice), "roll")
    assert p.item(o.id).spin == dict(axis="roll", rpm=10.0)
    r.select(rx.id)
    spin()
    field(r.obj_panel, "Noise").setValue(4)
    choose(field(r.obj_panel, "Polarization", Choice), "H")
    assert p.item(rx.id).noise == 4 and p.item(rx.id).rx_pol == "H"
    p.sim["samples"] = 31
    r.tabs.set(2)
    r.run()
    wait(win)
    assert r.signal.isHidden()
    r.signal_b.setChecked(True)
    spin(.2)
    assert r.signal.isVisible() and len(r.signal.x) == 31
    assert "Doppler spread from spin" in r.readout.text()
    r.signal.scrubbed.emit(60.0)
    assert r.t == 60 and r.signal.mark == 60
