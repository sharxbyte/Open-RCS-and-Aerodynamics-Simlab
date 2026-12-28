"""Larger dialogs of the Model tab: materials, S-parameters, stack plots and the design search."""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QImage, QPixmap
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout

from .. import design, presets, sparam, sweep
from ..const import C0
from ..heal import HOLES, INSIDE
from ..materials import AIR, PEC, Material
from ..panels import SIDES
from ..tile import pattern_heights
from .plots import XYPlot
from .widgets import Choice, Number, Panel, button, check, height_image, label, row

WATER = ["waterproof", "absorbs some water", "must stay dry", "depends on product", "not rated"]


def _ok(d, lay, text=None, fn=None):
    b = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
    go = b.addButton(text or "OK", QDialogButtonBox.ButtonRole.AcceptRole)
    b.accepted.connect(fn or d.accept)
    b.rejected.connect(d.reject)
    lay.addWidget(b)
    return go


class SweepDialog(QDialog):
    """Which way to extrude or cut, and how far.

    n: the direction straight out of the faces or the sketch. normal: what that direction is called. size: of the model.
    sketch: also asks whether material is added or cut away."""

    def __init__(self, parent, n, normal, size, distance, sketch=False):
        super().__init__(parent)
        self.setWindowTitle("Extrude or cut" if sketch else "Extrude")
        self.setMinimumWidth(480)                      # the longest direction fits
        self.n, self.size = np.asarray(n, float), size
        v = QVBoxLayout(self)
        P = Panel()
        v.addWidget(P)
        self.what = P.field("Do", Choice([("Extrude: add material", False), ("Cut: take material away", True)], False, lambda take: self.all.setEnabled(take))) if sketch else None
        self.way = P.field("Direction", Choice([(normal, None), ("Along the length, X", 0), ("Along the width, Y", 1), ("Along the height, Z", 2)]))
        self.way.setToolTip("Extruding goes out from the face it starts on, and cutting goes in")
        self.far = P.field("Distance", Number(distance, "mm", 1000, -1e7, 1e7, 3))
        self.far.setToolTip("A distance below 0 goes the other way")
        if sketch:
            self.all = P.add(check("Cut all the way through", False, lambda on: self.far.setEnabled(not on)))
            self.all.setEnabled(False)
        _ok(self, v, "Do it" if sketch else "Extrude")

    def take(self):
        return self.what is not None and bool(self.what.value())

    def direction(self):
        """Out from the faces, along the direction chosen."""
        k = self.way.value()
        return self.n if k is None else np.eye(3)[k] * (-1 if self.n[k] < -1e-9 else 1)

    def distance(self):
        return 4 * self.size if self.take() and self.all.isChecked() else self.far.value() / 1000


class HealDialog(QDialog):
    """What to do with the holes that deleting faces leaves, and with what lies behind them.

    boxed: whether the faces were chosen with an outline, so that what it covered out of sight is known."""

    def __init__(self, parent, boxed, thick):
        super().__init__(parent)
        self.setWindowTitle("Delete and close")
        self.setMinimumWidth(520)
        v = QVBoxLayout(self)
        P = Panel()
        v.addWidget(P)
        self.deep = P.add(check("Also delete the hidden sides of what is in the box", boxed, None,
                                "Takes the backs of the parts too, and everything in the box that would stick out of the new skin.\n"
                                "What lies behind the new skin is kept whole"))
        self.deep.setEnabled(boxed)
        self.holes = P.field("Holes", Choice([(t, k) for k, t in HOLES.items()], "follow", lambda _: self.fit()))
        self.inside = P.field("Behind them", Choice([(t, k) for k, t in INSIDE.items()], "leave", lambda _: self.fit()))
        self.inside.setToolTip("Only separate parts that cannot be seen from outside are removed to make it solid")
        self.thick = P.field("Thickness", Number(thick, "mm", 1000, 1e-3, 1e6, 3))
        _ok(self, v, "Delete")
        self.fit()

    def fit(self):
        shut = self.holes.value() != "open"
        self.inside.setEnabled(shut)
        self.thick.setEnabled(shut and self.inside.value() == "thick")


class CoverDialog(QDialog):
    """A panel over an outline: what it is, its thickness, where that lies, and how far it bulges."""

    def __init__(self, parent, thick):
        super().__init__(parent)
        self.setWindowTitle("Cover with a panel")
        self.setMinimumWidth(480)
        v = QVBoxLayout(self)
        P = Panel()
        v.addWidget(P)
        self.what = P.field("It is", Choice([("Window glass", "Window"), ("Part of the body", "Body")]))
        self.thick = P.field("Thickness", Number(thick, "mm", 1000, 1e-3, 1e6, 3))
        self.side = P.field("It lies", Choice([(t, k) for k, t in SIDES.items()], "both"))
        self.bulge = P.field("Bulge", Number(0, "mm", 1000, -1e6, 1e6, 3))
        self.bulge.setToolTip("How much further out the middle lies than the outline alone would give. Below 0: further in")
        self.smooth = P.add(check("Smooth curve through the points", False, None, "Otherwise straight lines run from point to point"))
        _ok(self, v, "Add the panel")


class MaterialDialog(QDialog):
    """Values of one material, starting from the one in use. 0 stands for unknown where the heading says so."""
    EXTRA = (("density", "Density", "kg/m³", 1, 25_000, 1), ("sound_speed", "Sound speed", "m/s", 1, 20_000, 1),
             ("sound_loss", "Sound loss", "dB per wavelength", 1, 100, 3), ("shear_speed", "Shear wave speed", "m/s", 1, 15_000, 1),
             ("shear_loss", "Shear wave loss", "dB per wavelength", 1, 100, 3), ("crush_pa", "Crush pressure", "MPa", 1e-6, 1e5, 4),
             ("heat_k", "Heat conductivity", "W/mK", 1, 5000, 4), ("heat_c", "Heat capacity", "J/kgK", 1, 20_000, 1),
             ("emissivity", "Infrared emissivity", "", 1, 1, 3))
    HOT = (("expansion", "Expansion", "millionths/°C", 1000, 3), ("modulus", "Stiffness", "GPa", 2000, 5), ("poisson", "Poisson's ratio", "", .499, 3),
           ("yield", "Yield strength", "MPa", 1e5, 2), ("strength", "Breaking strength", "MPa", 1e5, 2), ("elongation", "Stretch at break", "%", 5000, 2),
           ("limit", "Highest working temperature", "°C", 4000, 0), ("soften", "Softens at", "°C", 4000, 0), ("melt", "Melts at", "°C", 4000, 0))

    def __init__(self, parent, m: Material, f):
        super().__init__(parent)
        self.setWindowTitle("New material")
        self.resize(440, 640)
        self.old = m
        v = QVBoxLayout(self)
        P = Panel()
        v.addWidget(P)
        self.name = P.field("Name", QLineEdit())
        self.source = P.field("Source", QLineEdit())
        self.source.setPlaceholderText("Paper, datasheet or your own measurement")
        known = not m.is_pec and (m.points or m.fits)
        e, u = m.props(f)[:2] if known else (3 + 0j, 1 + 0j)
        P.head("Radar")
        self.table = None
        self.r = dict(f=Number(f, "GHz", 1e-9, .001, 1000, 4), e=Number(e.real, "", 1, -1e5, 1e5, 4), t=Number(abs(e.imag / e.real), "", 1, 0, 1e4, 6),
                      u=Number(u.real, "", 1, -1e4, 1e4, 4), uu=Number(-u.imag, "", 1, 0, 1e4, 4))
        if known and len(m.points) + len(m.fits) > 1:
            self.table = P.add(check(f"Keep the radar table of {m.name[:34]}", True, lambda on: [w.setEnabled(not on) for w in self.r.values()]))
        for t, k in (("Frequency", "f"), ("Permittivity ε′", "e"), ("Loss tangent", "t"), ("Permeability μ′", "u"), ("Magnetic loss μ″", "uu")):
            P.field(t, self.r[k]).setEnabled(self.table is None)
        P.head("Other values. 0 means unknown")
        self.x = {k: P.field(t, Number(getattr(m, k) or 0.0, unit, s, 0, hi, dig)) for k, t, unit, s, hi, dig in self.EXTRA}
        P.head("Heat and strength, at 20 °C. 0 means unknown")
        self.h = {k: P.field(t, Number(m.hot(k) or 0.0, unit, 1, 0, hi, dig)) for k, t, unit, hi, dig in self.HOT}
        if any(len(v) > 1 for v in m.thermal.values()):
            P.add(label(f"Values of {m.name} at other temperatures are kept for every figure you do not change.", "muted"))
        P.add(label("For sonar, a layer with a shear wave speed is treated as a solid, and one without as a fluid.", "muted"))
        self.water = P.field("In water", Choice(WATER, m.water if m.water in WATER else "not rated"))
        _ok(self, v, "Add")

    def material(self):
        n = self.name.text().strip()
        if not n:
            return None
        g = {k: w.value() / w.k for k, w in self.r.items()}
        keep = self.table is not None and self.table.isChecked()
        typed = {k: (w.value() / w.k) or None for k, w in self.x.items()}
        hot = {}
        for k, v in {**typed, **{k: w.value() or None for k, w in self.h.items()}}.items():
            was = self.old.hot(k)
            if k in self.old.thermal and v is not None and abs(v - was) <= 1e-3 * abs(was) + 1e-9:
                hot[k] = list(self.old.thermal[k])
            elif k in self.h and v is not None:
                hot[k] = [(None, v)]
        for k in ("expansion_through", "conductivity_ratio", "permittivity_ratio"):
            if k in self.old.thermal and (k != "expansion_through" or hot.get("expansion") == self.old.thermal.get("expansion")) and (keep or k == "expansion_through"):
                hot[k] = list(self.old.thermal[k])
        e = g["e"] if abs(g["e"]) > 1e-6 else 1e-6
        return Material(n, list(self.old.points) if keep else [(g["f"], e, g["t"] * (1 if e > 0 else -1), g["u"], g["uu"])],
                        list(self.old.fits) if keep else [], custom=True, status="custom", water=self.water.value(),
                        source=self.source.text().strip() or ("Entered by the user" + (f"; radar table from {self.old.source}" if keep else "")),
                        thermal=hot, **typed)


class BoardDialog(QDialog):
    """Cardboard: flat, corrugated or double corrugated."""

    def __init__(self, parent, f):
        super().__init__(parent)
        self.setWindowTitle("Cardboard")
        self.f = f
        v = QVBoxLayout(self)
        P = Panel()
        v.addWidget(P)
        self.kind = P.field("Kind", Choice([("Flat", "flat"), ("Corrugated", "corrugated"), ("Double corrugated", "double corrugated")],
                                           "corrugated", lambda k: self.fill()))
        self.flute = P.field("Flute", Choice([(f"{k}: {h * 1000:g} mm high, {p * 1000:g} mm apart", k) for k, (h, p) in presets.flutes().items()],
                                             "C", lambda k: self.fill()))
        self.t = P.field("Thickness", Number(1e-3, "mm", 1000, .05, 100, 3, fn=lambda v: self.say()))
        self.note = P.add(label("", "muted"))
        self.go = _ok(self, v, "Use")
        self.fill()

    def fill(self):
        self.flute.setEnabled(self.kind.value() == "corrugated")
        self.t.set(presets.natural_thickness(self.kind.value(), self.flute.value()))
        self.say()

    def layers(self):
        return presets.cardboard(self.kind.value(), self.t.value() / 1000, self.flute.value())

    def say(self):
        k, t = self.kind.value(), ["Must stay dry. The paper was measured at 0.5 to 3 GHz."]
        ok = True
        if k != "flat":
            try:
                pitch = self.layers()[1]
                t.append(f"The flutes run along the tile's second side and fill the thickness. Each paper sheet is {presets.PAPER_THICK * 1000:g} mm, "
                         "worked out from the measured density of a C-flute board.")
                if k.startswith("double"):
                    t.append("A C and a B flute, side by side, both with the C flute's spacing.")
                if pitch > C0 / self.f / 2:
                    t.append("The flutes are more than half a wavelength apart here, so they send side echoes.")
            except ValueError as e:
                ok, t = False, [str(e)]
        self.note.setText(" ".join(t))
        self.go.setEnabled(ok)


class PresetDialog(QDialog):
    """Published patterns, with what is known about each."""

    def __init__(self, parent, water):
        super().__init__(parent)
        self.setWindowTitle("Published patterns")
        self.resize(760, 470)
        self.all = [p for p in presets.patterns() if p["kind"] == ("sonar" if water else "radar")]
        v = QVBoxLayout(self)
        self.list = QListWidget()
        self.list.setIconSize(QSize(96, 64))
        for p in self.all:
            s = presets.make(p["name"])
            it = QListWidgetItem(f"{p['name']}\n{p['evidence'].capitalize()}, {self.span(p, 1)}")
            h = pattern_heights(s.layers[-1]) if s.textured() else np.zeros((8, 8))
            im = np.ascontiguousarray(height_image(h).transpose(1, 0, 2)[::-1])
            it.setIcon(QIcon(QPixmap.fromImage(QImage(im.tobytes(), im.shape[1], im.shape[0], 3 * im.shape[1], QImage.Format.Format_RGB888).scaled(64, 64))))
            self.list.addItem(it)
        v.addWidget(self.list)
        P = Panel()
        v.addWidget(P)
        self.scale = P.field("Scale", Number(1.0, "times", 1, .01, 1000, 3, fn=lambda x: self.say()))
        self.scale.setToolTip("Twice the size works at half the frequency. A scaled pattern has not been tested")
        self.note = P.add(label("", "muted"))
        _ok(self, v, "Make stack")
        self.list.currentRowChanged.connect(lambda i: self.say())
        self.list.setCurrentRow(0)

    @staticmethod
    def span(p, k):
        u, d = ("GHz", 1e9) if p["kind"] == "radar" else ("kHz", 1e3)
        return f"{p['lo'] / d / k:.3g} to {p['hi'] / d / k:.3g} {u}"

    def say(self):
        p, k = self.all[max(self.list.currentRow(), 0)], self.scale.value()
        s = presets.make(p["name"], k)
        t = [f"<b>{p['result']}</b> ({p['evidence']}, {self.span(p, 1)}).", p["match"] + "."]
        if p["differs"]:
            t.append(p["differs"] + ".")
        if k != 1:
            t.append(f"<b>Scaled, so not tested.</b> It would suit {self.span(p, k)}.")
        t.append(f"Height {sum(l.thickness for l in s.layers) * 1000:.3g} mm on average" + (f", repeating every {s.tile * 1000:.4g} mm." if s.textured() else "."))
        self.note.setText(" ".join(t) + f"<br>Source: {p['source']}")

    def stack(self):
        return presets.make(self.all[max(self.list.currentRow(), 0)]["name"], self.scale.value())


class TouchstoneDialog(QDialog):
    """Turns the S-parameters of a slab into a material."""

    def __init__(self, parent, path, read):
        super().__init__(parent)
        self.setWindowTitle("Material from S-parameters")
        self.resize(440, 440)
        self.f, self.s = read
        self.path, self.out, self.warnings = path, None, []
        v = QVBoxLayout(self)
        P = Panel()
        v.addWidget(P)
        P.add(label(f"{len(self.f)} frequencies, {self.f[0] / 1e9:.4g} to {self.f[-1] / 1e9:.4g} GHz. Permittivity and permeability are "
                    "worked out with the Nicolson–Ross–Weir method, for a flat slab hit straight on.", "muted"))
        self.name = P.field("Name", QLineEdit(path.stem))
        self.d = P.field("Slab thickness", Number(3e-3, "mm", 1000, 1e-4, 1e4, 4))
        self.width = Number(22.86e-3, "mm", 1000, .1, 1000, 4)
        self.way = P.field("Measured in", Choice([("Free space or a simulation cell", None), ("Rectangular waveguide", 1)], None,
                                                 lambda w: self.width.setEnabled(bool(w))))
        P.field("Waveguide width", self.width).setEnabled(False)
        self.mag = P.add(check("It can be magnetic, like a ferrite", True, lambda on: None))
        P.add(label("A metamaterial becomes one even layer, as thick as the cell that was measured or simulated.", "muted"))
        self.note = P.add(label("", "warn"))
        _ok(self, v, "Add", self.go)

    def go(self):
        try:
            e, u, w = sparam.extract(self.f, self.s[:, 0, 0], self.s[:, 1, 0], self.d.value() / 1000,
                                     self.width.value() / 1000 if self.way.value() else None, self.mag.isChecked())
            if not np.isfinite(e).all() or not np.isfinite(u).all():
                raise ValueError("These S-parameters do not describe a flat slab")
        except ValueError as x:
            self.note.setText(str(x))
            return
        self.warnings = w
        self.out = sparam.to_material(self.name.text().strip() or self.path.stem, self.f, e, u, ". ".join(
            [f"{self.path.name}, Nicolson–Ross–Weir, {self.d.value():g} mm slab"] + w))
        self.accept()


class StackPlots(QDialog):
    """Reflected, transmitted and absorbed power of the stack, taken as level."""

    def __init__(self, parent, p, stack, f):
        super().__init__(parent)
        self.setWindowTitle(f"{stack.name}: reflected, transmitted and absorbed power")
        self.resize(860, 520)
        self.p, self.stack = p, stack
        v = QVBoxLayout(self)
        kinds = [("Radar", False)] + ([("Sonar", True)] if p.site.has_water() else [])
        draw = lambda *_: self.draw()
        self.kind = Choice(kinds, False, lambda *_: self.fill(True))
        self.over = Choice([("Frequency", "f"), ("Angle", "a")], "f", lambda *_: self.fill())
        self.lo, self.hi, self.freq = (Number(x, "GHz", 1e-9, .001, 1000, 4, fn=draw) for x in (f / 2, f * 2, f))
        self.at = Number(0, "° from straight on", 1, 0, 89, 1, fn=draw)
        self.db = check("In dB", False, draw)
        self.kind.setVisible(len(kinds) > 1)
        self.bar1 = row(label("From", wrap=False), self.lo, label("to", wrap=False), self.hi, self.at)
        self.bar2 = row(label("At", wrap=False), self.freq)
        v.addWidget(row(self.kind, label("Against", wrap=False), self.over, self.bar1, self.bar2, self.db, stretch=True))
        self.plot = XYPlot()
        v.addWidget(self.plot, 1)
        self.note = label("", "muted")
        v.addWidget(self.note)
        self.fill()

    def fill(self, reset=False):
        if reset:
            son = self.kind.value()
            f = next((e.freq for e in self.p.emitters() if (e.kind == "sonar") == son), 50e3 if son else 10e9)
            for w, x in ((self.lo, f / 2), (self.hi, f * 2), (self.freq, f)):
                w.k = 1e-3 if son else 1e-9
                w.setSuffix(" kHz" if son else " GHz")
                w.set(x)
        self.bar1.setVisible(self.over.value() == "f")
        self.bar2.setVisible(self.over.value() == "a")
        self.draw()

    def draw(self):
        son, val = self.kind.value(), lambda w: w.value() / w.k
        try:
            if self.over.value() == "f":
                lo, hi = sorted((val(self.lo), val(self.hi)))
                r = sweep.stack_curves(self.p, self.stack, freqs=np.linspace(lo, max(hi, lo * 1.001), 201), theta=self.at.value(), sonar=son)
                x, lab = r["x"] * self.lo.k, "Frequency, " + ("kHz" if son else "GHz")
            else:
                r = sweep.stack_curves(self.p, self.stack, angles=np.linspace(0, 89, 179), f=val(self.freq), sonar=son)
                x, lab = r["x"], "Angle from straight on, °"
        except ValueError as e:
            self.note.setText(str(e))
            return
        ser, db = [], self.db.isChecked()
        for n, y in r["curves"].items():
            if n[0] == "T" and np.max(y) < 1e-9:
                continue                               # nothing passes through a metal body
            ser.append((n, 10 * np.log10(np.maximum(y, 1e-9)) if db else 100 * np.clip(y, 0, 1),
                        {"R": "s1", "T": "s2", "A": "s3"}[n[0]], n.endswith("TM")))
        self.plot.set(x, ser, lab, "Power, dB" if db else "Power, %", **(dict(floor=50, hi=0) if db else dict(lo=0, hi=100)))
        self.note.setText("\n".join([("" if son else "TE: the electric field runs along the surface. TM: the magnetic field does. ")
                                     + "Relief is taken as level."] + r["warnings"]))


class DesignDialog(QDialog):
    """Asks for the limits of a design search."""

    def __init__(self, parent, p, stack, f, under):
        super().__init__(parent)
        self.setWindowTitle("Search for a design")
        self.resize(480, 700)
        v = QVBoxLayout(self)
        P = Panel()
        v.addWidget(P)
        P.add(label("Tries layer orders and thicknesses, and keeps those that reflect least radar. Layers are taken as level.", "muted"))
        self.lo = P.field("From", Number(.8 * f, "GHz", 1e-9, .001, 1000, 4))
        self.hi = P.field("To", Number(1.25 * f, "GHz", 1e-9, .001, 1000, 4))
        self.angle = P.field("Up to", Number(0, "° from straight on", 1, 0, 80, 0))
        self.judge = P.field("Judge by", Choice([("The worst frequency", True), ("The average", False)]))
        self.layers = P.field("Most layers", Number(3, "", 1, 1, 5, 0))
        self.thick = P.field("Thickest", Number(10e-3, "mm", 1000, .2, 1000, 3))
        self.weight = P.field("Heaviest (0 = any)", Number(0, "kg/m²", 1, 0, 1e4, 2))
        P.head("Materials to use")
        self.list = QListWidget()
        self.list.setMinimumHeight(240)
        lib, used = p.mats(), {l.material for l in stack.layers}
        for n in [design.SHEET, AIR] + sorted(k for k in lib if k not in (AIR, PEC) and (lib[k].points or lib[k].fits)):
            w = QListWidgetItem(n)
            w.setFlags(w.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            on = n in (design.SHEET, AIR) or n in used or n in p.materials
            w.setCheckState(Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)
            self.list.addItem(w)
        P.add(self.list)
        self.under, self.base, self.lib = under, stack.base, lib
        if under:
            P.add(label(f"{under} is under water, so only waterproof materials are tried on the outside.", "warn"))
        self.note = P.add(label("", "warn"))
        _ok(self, v, "Search", lambda: self.accept() if self.materials() else self.note.setText("Tick at least one material"))

    def materials(self):
        return [self.list.item(i).text() for i in range(self.list.count()) if self.list.item(i).checkState() == Qt.CheckState.Checked]

    def options(self):
        lo, hi = sorted((self.lo.value() * 1e9, self.hi.value() * 1e9))
        a, m = np.radians(self.angle.value()), self.materials()
        return dict(f1=lo, f2=hi, materials=m, most_layers=int(self.layers.value()), max_thickness=self.thick.value() / 1000,
                    max_weight=self.weight.value() or None, base=self.base, angles=(0.0,) if a == 0 else tuple(np.linspace(0, a, 3)),
                    worst=self.judge.value(), outer=[x for x in m if x != design.SHEET and self.lib[x].water == "waterproof"] if self.under else None)


class DesignResults(QDialog):
    """The designs found, best first."""

    def __init__(self, parent, found, notes, use):
        super().__init__(parent)
        self.setWindowTitle("Designs found")
        self.resize(640, 460)
        v = QVBoxLayout(self)
        v.addWidget(label("Reflected power, where bare metal is 0 dB. Layers are listed from the body outward.", "muted"))
        self.list = QListWidget()
        for b in found:
            ls = " | ".join(f"{l.sheet_ohm:.0f} Ω sheet" if l.sheet_ohm else f"{l.material} {l.thickness * 1000:.3g} mm" for l in b["stack"].layers)
            kg = "weight unknown" if b["unweighed"] else f"{b['weight']:.3g} kg/m²"
            self.list.addItem(f"{b['level']:.1f} dB, {b['thickness'] * 1000:.3g} mm, {kg}\n{ls}")
        self.list.setCurrentRow(0)
        v.addWidget(self.list, 1)
        if notes:
            v.addWidget(label("\n".join(notes), "muted"))
        self.use_b = button("Add as a new stack", lambda: (use(found[self.list.currentRow()]), self.accept()), primary=True)
        v.addWidget(row(self.use_b, button("Close", self.reject), stretch=True))


__all__ = ["MaterialDialog", "TouchstoneDialog", "StackPlots", "DesignDialog", "DesignResults", "WATER"]
