"""Windows, thrust ports and intakes in the Shape panel: adding, listing, editing and sketching them."""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, QTimer
from PySide6.QtWidgets import QLineEdit

from .. import openings as O
from ..grid import F117, Grid, response
from ..model import face_geometry
from .widgets import Choice, Number, button, check, label, row


class Openings:
    """Belongs to the Model tab. sel: number of the opening being edited, or None. sketch: points clicked so far, or None.

    free: the kind of outline while the sketch is a new one for choosing faces, or None while it is an opening's outline.
    """

    def __init__(self, tab):
        self.tab, self.sel, self.sketch, self.at = tab, None, None, None
        self.kind, self.free, self.normals = O.KINDS[0], None, []

    # ------------------------------------------------------------ changes
    def put(self, name, features, sel):
        """Runs once the control that asked for it is done, because the panel is built again."""
        mid = self.tab.mid

        def run():
            m0 = self.tab.m
            if m0 is None or m0.id != mid:
                return
            self.tab.do(name, lambda x: O.set_openings(x, features))
            if self.tab.m is not m0:
                self.sel = sel
            self.tab.refresh()
        QTimer.singleShot(0, run)

    def change(self, name="Change opening", **k):
        fs = O.painted(self.tab.m)
        fs[self.sel] = {**fs[self.sel], **k}
        self.put(name, fs, self.sel)

    def place(self):
        """Where a new opening goes: the clicked point, or the middle of the chosen faces."""
        m, f = self.tab.m, sorted(self.tab.faces)
        t, n, a = face_geometry(m.V, m.F)
        if self.at is not None and self.at[0] in self.tab.faces:
            return self.at[1], self.at[2], a[f].sum()
        c = np.average(t[f].mean(1), axis=0, weights=a[f])
        i = f[int(np.argmin(np.linalg.norm(t[f].mean(1) - c, axis=1)))]
        return c - n[i] * ((c - t[i, 0]) @ n[i]), n[i], a[f].sum()

    def add(self, kind, outline):
        m = self.tab.m
        at, n, area = self.place()
        if m.mirror is not None:                       # close to the centre line means on it
            p = np.asarray(m.mirror[:3])
            h = at @ p - m.mirror[3]
            if abs(h) < .02 * m.size() and abs(n @ p) < 1e-3:
                at = at - h * p
        s = .3 * float(np.sqrt(area))
        names, i = {f["name"] for f in m.features}, 1
        while (name := kind if i == 1 else f"{kind} {i}") in names:
            i += 1
        pts = [[-.5 * s, -.3 * s], [.5 * s, -.3 * s], [.5 * s, .3 * s], [-.5 * s, .3 * s]] if outline in ("Polygon", "Free curve") else []
        f = O.new_feature(kind, at, n, outline, s, s if outline == "Circle" else .6 * s, name=name, points=pts)
        self.put(f"Add {kind.lower()}", [*O.painted(m), f], len(m.features))

    def remove(self):
        self.put("Remove opening", [f for i, f in enumerate(O.painted(self.tab.m)) if i != self.sel], None)

    # ------------------------------------------------------------ clicking on the model
    def click(self, face, pt):
        """A click on the surface. Returns True if it was used for a sketch."""
        m = self.tab.m
        if face is None:
            self.at = None
            return self.sketch is not None
        o, d = self.tab.view.ray(pt)
        n = np.cross(*(m.V[m.F[face]][1:] - m.V[m.F[face]][0]))
        n = n / np.linalg.norm(n)
        x = o + d * (((m.V[m.F[face]][0] - o) @ n) / (d @ n))
        if self.sketch is None:
            self.at = face, x, n
            if m.opens[face] >= 0:
                self.sel = int(m.opens[face]) // 16
            return False
        self.sketch.append(x)
        self.normals.append(n)
        if self.free in ("Circle", "Rectangle") and len(self.sketch) == 2:
            self.finish()
            return True
        self.draw()
        return True

    def drawn(self, loop):
        """A line drawn freely over the model: its points are put down on the surface."""
        if self.free in ("Circle", "Rectangle"):
            self.tab.win.message("Click two points for this outline, or choose Polygon to draw it freely", "warn")
            return
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.vstack([loop, loop[:1]]), axis=0), axis=1))]
        if s[-1] < 20:
            return
        at = np.linspace(0, s[-1], int(np.clip(s[-1] / 8, 8, 120)), endpoint=False)
        x = np.interp(at, s, np.r_[loop[:, 0], loop[0, 0]]), np.interp(at, s, np.r_[loop[:, 1], loop[0, 1]])
        self.sketch, self.normals = [], []
        for p in zip(*x):
            q = QPointF(*map(float, p))
            f = self.tab.face_at(q)
            if f is not None:
                self.click(f, q)
        self.tab.later()

    def start(self, free=None):
        self.sketch, self.normals, self.free = [], [], free
        self.tab.win.message({"Circle": "Click the middle of the circle, then a point on its rim", "Rectangle": "Click two opposite corners"}.get(
            free, "Click the corners of the outline on the model, in order, or draw it with the left button held down. Then press Finish"))
        self.tab.later()

    def outline(self, pts):
        """The sketch as an outline lying on the surface."""
        P, n = np.array(pts), O.unit(np.sum(self.normals, 0))
        if self.free == "Circle":
            return O.new_feature("Window", P[0], n, "Circle", 2 * np.linalg.norm(P[1] - P[0]), 1)
        f = O.new_feature("Window", P.mean(0), n)
        q, _ = O.flat(f, P)
        if self.free == "Rectangle":
            (a, b), (c, d) = q.min(0), q.max(0)
            q = np.array([[a, b], [c, b], [c, d], [a, d]])
        return {**f, "outline": "Free curve" if self.free == "Free curve" and len(q) < 40 else "Polygon", "points": q.tolist()}

    def finish(self, use=True):
        pts, self.sketch = self.sketch, None
        if self.free is not None:
            if use and len(pts) < (2 if self.free in ("Circle", "Rectangle") else 3):
                self.tab.win.message("An outline needs at least three points", "warn")
            elif use:
                got = []

                def cut(x):
                    new, on = O.imprint(x, self.outline(pts))
                    got.append(on)
                    return new
                before = self.tab.m
                self.tab.do("Sketch on the surface", cut)
                if self.tab.m is not before:
                    self.tab.mode, self.sel = "Face", None
                    self.tab.faces = set(map(int, got[0]))
                    self.tab.win.message("The sketch is chosen. Say what these faces are, extrude them, or give them layers")
            self.free = None
            self.tab.later()
            return
        if use and len(pts) < 3:
            self.tab.win.message("An outline needs at least three points", "warn")
        elif use:
            f = self.tab.m.features[self.sel]
            q, _ = O.flat(f, np.array(pts))
            self.change("Draw outline", points=[[float(a), float(b)] for a, b in q])
        self.tab.later()

    def draw(self):
        """The points of a sketch, and the outline of the chosen opening."""
        v, m = self.tab.view, self.tab.m
        v.remove("o_")
        if m is None or self.tab.tabs.index():
            return
        if self.sketch:
            P = np.array(self.sketch)
            v.points("o_pts", P, "weak", 11)
            i = np.arange(len(P))
            if len(P) > 1:
                v.lines("o_line", P, np.c_[i, np.roll(i, -1)], "weak", 3, front=True)
            v.redraw()
        elif self.sel is not None and self.sel < len(m.features):
            on = (m.opens >= 0) & (m.opens // 16 == self.sel)
            F = m.F[on]
            e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
            role = np.tile(m.opens[on], 3)
            k, i, c = np.unique(np.c_[np.sort(e, 1), role], axis=0, return_index=True, return_counts=True)
            if (c == 1).any():
                v.lines("o_line", m.V, e[i[c == 1]], "weak", 4, front=True)
        v.redraw()

    # ------------------------------------------------------------ the panel
    def build(self, P):
        m = self.tab.m
        if self.sel is not None and self.sel >= len(m.features):
            self.sel = None
        P.head("Sketch on the surface")
        if self.sketch is not None and self.free is not None:
            P.add(label("Click the middle, then a point on the rim." if self.free == "Circle" else "Click two opposite corners." if self.free == "Rectangle" else
                        "Click the corners in order, or draw the outline with the left button held down.", "muted"))
            two = self.free in ("Circle", "Rectangle")
            P.add(row(*([] if two else [button("Finish", self.finish, primary=True)]), button("Cancel", lambda: self.finish(False))))
            return
        P.add(row(*(button(k, lambda k=k: self.start(k), "Draw this outline on the model. The faces inside it become a patch of their own, which is then chosen") for k in O.OUTLINES[::-1])))
        P.head("Windows, ports and intakes")
        if m.features:
            def pick(i):
                self.sel, self.sketch = i, None
                self.tab.later()
            P.field("Opening", Choice([("None chosen", None)] + [(f["name"], i) for i, f in enumerate(m.features)], self.sel, pick))
        if self.sel is not None:
            self.settings(P, m.features[self.sel])
        elif self.tab.faces and self.tab.mode in ("Face", "Area"):
            kind, shape = Choice(list(O.KINDS), self.kind, lambda v: setattr(self, "kind", v)), Choice(list(O.OUTLINES))
            P.add(row(kind, shape, button("Add", lambda: self.add(kind.value(), shape.value()), "Placed where you clicked. Its size and shape can be changed afterwards")))
        else:
            P.add(label("If the model already has them, choose their faces and say what they are. To cut a new one, choose Face and click where it should go.", "muted"))

    def settings(self, P, f):
        mm = lambda k, lo=0.0, **q: Number(f[k], "mm", 1000, lo, 1e6, 3, fn=lambda v: self.change(**{k: v}), **q)
        deg = lambda k, lo, hi: Number(f[k], "°", 1, lo, hi, 2, fn=lambda v: self.change(**{k: v}))
        name = QLineEdit(f["name"])

        def rename():
            if name.text().strip() and name.text().strip() != f["name"]:
                self.change("Rename opening", name=name.text().strip())
        name.editingFinished.connect(rename)
        P.field("Name", name)

        def outline(v):
            a, b = f["wide"] / 2, f["high"] / 2
            self.change(outline=v, points=f["points"] or [[-a, -b], [a, -b], [a, b], [-a, b]])
        P.field("Outline", Choice(list(O.OUTLINES), f["outline"], outline))
        if f["outline"] == "Rectangle":
            P.field("Width, height", row(mm("wide", .01), mm("high", .01)))
        elif f["outline"] == "Circle":
            P.field("Diameter", mm("wide", .01))
        else:
            t = QLineEdit("; ".join(f"{x * 1000:.4g}, {y * 1000:.4g}" for x, y in f["points"]))
            t.setToolTip("Points in mm from the opening's position, as x, y; x, y; …")

            def points():
                try:
                    q = [[float(c) / 1000 for c in s.split(",")] for s in t.text().split(";") if s.strip()]
                    if any(len(x) != 2 for x in q):
                        raise ValueError
                except ValueError:
                    self.tab.win.message("Write the points as x, y; x, y; …", "error")
                    return
                if not (len(q) == len(f["points"]) and np.allclose(q, f["points"], atol=1e-6)):
                    self.change("Draw outline", points=q)
            t.editingFinished.connect(points)
            P.field("Points, mm", t)
            if self.sketch is None:
                P.add(button("Draw on the model", lambda: self.start(), "Replace the outline by clicking its corners on the surface"))
            else:
                P.add(row(button("Finish outline", self.finish), button("Cancel", lambda: self.finish(False))))
        P.field("Position x, y, z", row(*(Number(f["at"][i], "mm", 1000, -1e7, 1e7, 2, fn=lambda v, i=i: self.change(
            "Move opening", at=[v if j == i else x for j, x in enumerate(f["at"])])) for i in range(3))))
        P.field("Turned by", deg("turn", -360, 360))
        if self.tab.m.mirror is not None:
            P.add(check("On both sides", f["both"], lambda on: self.change(both=on), "One on the centre line is made once"))
        if f["kind"] == "Window":
            P.field("Behind it", Choice(["Metal", "Absorber", "Open"], f["behind"], lambda v: self.change(behind=v))).setToolTip(
                "Metal: right behind the last layer. Absorber: nothing comes back. Open: radar passes through, and is not followed further")
            P.add(label("The glass and any film on it are a stack in the Layers tab. It starts as 5 mm of window glass. For a metal film, add a layer of gold window film.", "muted"))
        else:
            self.duct(P, f, mm, deg)
        P.add(button("Remove", self.remove, "The surface closes again"))

    def duct(self, P, f, mm, deg):
        if f["kind"] == "Thrust port":
            P.field("Depth", mm("depth")).setToolTip("0 is flush with the surface")
            P.field("Rim width", mm("rim"))
        else:
            P.add(check("Covered with a grid", f["covered"], lambda on: self.change(covered=on)))
            if f["covered"]:
                P.field("Grid set back by", mm("inset"))
            P.field("Duct depth", mm("depth")).setToolTip(f"0 uses {O.DEEP:g} times the width")
            P.add(check("S-shaped duct", f["s_shape"], lambda on: self.change(s_shape=on), "The engine face ends one width to the side, out of direct sight"))
            P.field("Engine face", Number(f["engine_db"], "dB", 1, -100, 0, 1, fn=lambda v: self.change(engine_db=v))).setToolTip(
                "How strongly it reflects, against a flat metal plate of the same area")
        P.field("Tilted by", row(deg("tilt", 0, 80), label("toward", wrap=False), deg("aim", -360, 360))).setToolTip(
            "Direction of the port or duct. 0° toward is the outline's width direction")
        if f["kind"] == "Intake" and f["covered"]:
            self.grid(P, f)
        P.add(label(f"Open area {1e4 * O.open_area(f):.4g} cm²" + (" each" if O.mirrored(self.tab.m.bare, f) else "") + ".", "muted"))
        if f["kind"] == "Intake":
            P.add(label("<br>".join(x[len(f["name"]) + 2].upper() + x[len(f["name"]) + 3:] if ": " in x else x for x in O.notes(self.tab.m) if x.startswith(f["name"])), "muted"))
        P.add(label("Its " + ("rim, walls and back" if f["kind"] == "Thrust port" else "duct walls") + " have stacks of their own in the Layers tab.", "muted"))

    def grid(self, P, f):
        g, film = f["grid"], f["grid"]["front_ohm"] is not None

        def put(**k):
            self.change("Change grid", grid={**g, **k})
        mm = lambda k, lo=.001: Number(g[k], "mm", 1000, lo, 1e4, 3, fn=lambda v: put(**{k: v}))
        P.head("Grid")
        P.add(button("F-117: 1.5 cm spacing", lambda: put(**F117.to_dict()), "Only the spacing is known. Bars of 1 mm and a depth of 30 mm are assumptions"))
        P.field("Cells", Choice([("Upright", False), ("Diamonds, turned 45°", True)], g["slant"], lambda v: put(slant=v)))
        P.field("Spacing", row(mm("wide"), mm("high")))
        P.field("Bar width", mm("bar"))
        P.field("Depth", mm("depth"))
        P.field("Bars", Choice([("Metal", False), ("Resistive film", True)], film, lambda v: put(front_ohm=1000.0 if v else None, back_ohm=200.0 if v else None)))
        if film:
            ohm = lambda k: Number(g[k], "Ω per square", 1, .1, 1e6, 1, fn=lambda v: put(**{k: v}))
            P.field("At the front", ohm("front_ohm"))
            P.field("At the back", ohm("back_ohm")).setToolTip("A lower value at the back absorbs more toward the inside")
        x, hz = Grid(**g), self.tab.freq()
        r, t = response(x, hz, 0.0)
        P.add(label(f"Openings {x.opening()[0] * 1000:.4g} × {x.opening()[1] * 1000:.4g} mm. Radar passes through above {x.passes_above() / 1e9:.3g} GHz.<br>"
                    f"At {hz / 1e9:.4g} GHz, straight on: reflects {100 * np.mean(np.abs(r) ** 2):.1f}%, lets {100 * np.mean(np.abs(t) ** 2):.2g}% through.", "muted"))
