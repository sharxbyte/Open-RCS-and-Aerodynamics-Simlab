"""The Wind Tunnel tab, and the parts of a path it marks on the Test Range."""
import numpy as np
import pytest
from PySide6.QtWidgets import QFileDialog, QLabel

from rcsrange import gpu, section
from rcsrange.project import Project
from rcsrange.ui.report_tab import Table
from rcsrange.ui.widgets import Choice
from tests.aircraft import jet
from tests.test_ui import app, spin, wait, win  # noqa: F401
from tests.test_ui_range import choose, field, tick  # noqa: F401


@pytest.fixture
def wind(win):  # noqa: F811
    win.replace_project(Project(models=[jet()]))
    win.show_tab(2)
    t = win.wind_tab
    t.opt.update(mach=.3, detail="Quick")
    t.build()
    spin(.1)
    return t


def words(w):
    spin(.05)                                                    # new labels appear on the next pass of the event loop
    return " | ".join(x.text() for x in w.findChildren(QLabel) if x.isVisibleTo(w))


def test_quick_run_shows_saves_and_goes_out_of_date(wind, win, tmp_path, monkeypatch):  # noqa: F811
    wind.go.click()
    wait(win)
    r, fresh = wind.result("wind", wind.wind_key())
    assert fresh and r["lift"] > 0 and "w_air" in wind.view.actors and "w_force" in wind.view.actors
    assert "Lift" in words(wind.out) and "quick method" in words(wind.out) and "Estimated stall" in words(wind.out)
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(tmp_path / "a.csv"), ""))
    wind.export()
    assert "alpha_deg,lift,drag,pitch" in (tmp_path / "a.csv").read_text(encoding="utf-8")
    wind.keep()
    wind.keep()
    assert any(t.rowCount() == 2 and t.columnCount() == 7 for t in wind.out.findChildren(Table))
    win.collect_view()
    win.p.save(tmp_path / "p.rcsproj")
    wind.put("alpha")(9.0)
    spin(.1)
    assert "Out of date" in words(wind.out) and "w_air" not in wind.view.actors     # old pressures are not shown as new ones
    win.dirty = False
    win.open(tmp_path / "p.rcsproj")
    assert win.tabs.index() == 2 and win.wind_tab.result("wind", win.wind_tab.wind_key())[1]


def test_only_the_detailed_method_above_mach_07(wind):
    assert "Detailed (shock waves)" in [c.itemText(i) for c in wind.top.findChildren(Choice) for i in range(c.count())]
    wind.put("mach")(.85)
    spin(.1)
    spin(.05)                                                    # new controls appear on the next pass of the event loop
    kinds = [c.itemText(i) for c in wind.top.findChildren(Choice) if c.isVisibleTo(wind.top) for i in range(c.count())]
    assert "Quick (seconds)" not in kinds and "Detailed (shock waves)" in kinds
    assert "shock waves that follow" in words(wind.top) and "million cells" in words(wind.top) and "GB" in words(wind.top)


@pytest.mark.skipif(gpu.device() is None, reason="needs a graphics card")
def test_detailed_run_can_be_stopped_and_shows_shocks(wind, win):  # noqa: F811
    wind.opt.update(mach=1.6, height=12000.0, curve=False)
    wind.build()
    spin(.1)
    wind.go.click()
    spin(.5)
    win.stop()
    wait(win)
    assert win.msg.text() == "Stopped" and wind.result("wind", wind.wind_key())[0] is None
    wind.run()
    wait(win)
    r, fresh = wind.result("wind", wind.wind_key())
    assert fresh and r["method"] == "Detailed" and len(r["shocks"]) and "w_shock" in wind.view.actors
    wind.run_flight()
    wait(win)
    assert "first calculate the airflow" in win.msg.text()       # one angle is not enough for flight


def test_each_kind_of_flight_has_its_own_settings(wind, win):  # noqa: F811
    assert "Pressure ratio" in words(wind.panel) and "Height above the ground" not in words(wind.panel)
    wind.put("flight")("gliding")
    spin(.1)
    w = words(wind.panel)
    assert "Pressure ratio" not in w and "Pressure kept" not in w and "Share of the chord" in w
    wind.run_flight()
    wait(win)
    assert "Best glide" in words(wind.out) and "stable" in words(wind.out)
    wind.put("flight")("hover")
    spin(.1)
    w = words(wind.panel)
    assert "Height above the ground" in w and "Pressure ratio" in w and "Share of the chord" not in w
    win.p.models[0] = jet(True)
    wind.build()
    wind.run_flight()
    wait(win)
    assert "It can hover" in words(wind.out) and "From hover to flight" in words(wind.out)


def test_aerodynamics_only_shows_volume_centre_without_thrust(wind, win):  # noqa: F811
    model = win.p.models[0]
    model.air.update(mass=0.0, cg=None)
    wind.build()
    assert "uniform density by volume" in words(wind.panel)
    wind.put("flight")("aerodynamics")
    spin(.1)
    assert "Mass" not in words(wind.panel) and "Pressure ratio" not in words(wind.panel)
    wind.run_flight()
    wait(win)
    assert "Lift coefficient" in words(wind.out) and "Thrust needed" not in words(wind.out)
    assert "centre of gravity" in words(wind.out)


def test_flight_settings_can_be_undone(wind, win):  # noqa: F811
    wind.change("mass")(4000.0)
    spin(.1)
    assert win.p.models[0].air["mass"] == 4000
    wind.feature(1, "ratio")(2.0)
    spin(.1)
    assert win.p.models[0].features[1]["jet"]["ratio"] == 2
    win.undo()
    assert win.p.models[0].features[1]["jet"]["ratio"] == 3 and win.p.models[0].air["mass"] == 4000
    win.undo()
    assert win.p.models[0].air["mass"] == 2500
    wind.feature(1, "ejector")(8.0)
    spin(.1)
    assert "Mixing duct area" in words(wind.panel)


def test_edges_have_their_own_key(wind):
    wind.put("edges")(True)
    spin(.1)
    assert any(k.startswith("w_edge") for k in wind.view.actors) and "dBsm" in wind.key_text.text()
    wind.put("freq", False)(3e9)
    spin(.1)
    assert "3 GHz" in wind.key_text.text()


def test_wing_sections(wind, win, tmp_path, monkeypatch):  # noqa: F811
    wind.put("what")("section")
    spin(.1)
    assert not wind.side.isVisibleTo(wind)
    wind.run_section()                                           # cut through the model
    wait(win)
    assert "Radius of the leading edge" in words(wind.out)
    wind.opt.update(source="naca", code="abcd")
    wind.build()
    wind.run_section()
    assert win.msg.text() and not win.job
    f = tmp_path / "s.dat"
    f.write_text("\n".join(f"{x:.6f} {y:.6f}" for x, y in section.naca("2412")))
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (str(f), ""))
    wind.opt["source"] = "file"
    wind.open_section()
    wind.run_section()
    wait(win)
    r, fresh = wind.result("wind_section", wind.section_key())
    assert fresh and np.interp(0, r["polar"]["alpha"], r["polar"]["cl"]) > .15


def test_range_marks_paths_it_cannot_fly(wind, win):  # noqa: F811
    wind.change("mass")(5000.0)
    spin(.1)
    wind.run_flight()
    wait(win)
    wind.run_envelope()
    wait(win)
    it = win.p.add_item("object", 0, 0, model=1)
    it.pos[2], it.path = 500.0, dict(it.path, kind="waypoints", points=[[2000, 0, 500, 5.0]])
    win.show_tab(0)
    r = win.range_tab
    r.sel = it.id
    r.tabs.set(1)
    r.refresh()
    spin(.1)
    assert f"path{it.id}bad0" in r.view.actors and f"path{it.id}why0" in r.view.actors
    assert "cannot fly this path" in words(r)
    win.p.models[0].air["mass"] = 6000.0
    r.refresh()
    spin(.1)
    assert f"path{it.id}bad0" not in r.view.actors and "not checked" in words(r)


def test_empty_project(win):  # noqa: F811
    win.replace_project(Project())
    win.show_tab(2)
    spin(.1)
    assert "Make or import a shape" in words(win.wind_tab) and not win.wind_tab.go.isEnabled()
