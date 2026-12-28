"""Windows, thrust ports and intakes in the Shape panel: adding, listing, editing and sketching them."""
from __future__ import annotations

from dataclasses import replace

import numpy as np
from PySide6.QtCore import QPointF, Qt, QTimer
from PySide6.QtWidgets import QInputDialog, QLineEdit

from .. import openings as O, parts as G
from ..grid import F117, Grid, response
from ..model import face_geometry
from ..panels import cover
from .dialogs import CoverDialog, SweepDialog
from .widgets import Choice, Number, button, check, label, row


class Openings:
    """Belongs to the Model tab. sel: number of the opening being edited, or None. sketch: points clicked so far, or None.

    free: the kind of outline while the sketch is a new one for choosing faces, or None while it is an opening's outline.
    flat: whether a new sketch lies on one plane (the bounding box) or follows the faces under the mouse.
    across: the axis that plane is square to, or None for the plane of the face the sketch began on.
    plane: (point, normal) of the plane the open sketch lies on, or None while it follows the faces. out: normal of the face it began on.
    past, future: the sketch before each change to it, and after each one undone, as (points, normals, plane).
    done: sketches already cut into a surface, so that undoing the cut opens them again.
    """
    CUT, ADDED, TAKEN, COVER = STEPS = "Sketch on the surface", "Extrude a sketch", "Cut a sketch", "Cover with a panel"       # undoing one opens its sketch again
    REACH = 40                                         # pixels from a point within which a drawn line ends at it
    PATCH = "Plain patch"
    WHAT = {"Plain patch, to extrude or give its own layers": PATCH, "Window": "Window", "Intake": "Intake", "Exhaust": "Exhaust", "Intake cover": "Intake cover"}

    def __init__(self, tab):
        self.tab, self.sel, self.sketch, self.at = tab, None, None, None
        self.kind, self.free, self.normals, self.what = O.KINDS[0], None, [], self.PATCH
        self.past, self.future, self.done, self.reopened, self.drag = [], [], [], False, None
        self.flat, self.across, self.plane, self.out, self.cut = True, None, None, None, None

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
        """A click on the surface, with no sketch open."""
        self.at = None
        if face is not None:
            self.at = face, *self.on(face, pt)
            if self.tab.m.opens[face] >= 0:
                self.sel = int(self.tab.m.opens[face]) // 16

    def point(self, pt):
        """A click while a sketch is open: its next point."""
        if self.two() and len(self.sketch) == 2:
            self.tab.win.message("Both points are set. Drag one to change the outline, or press Finish")
            return
        plane = self.begin([pt])
        got = self.under(pt, plane)
        if got is None:
            self.tab.win.message("Start on a face of the model" if not self.sketch else
                                 "The sketch's plane is seen edge-on from here. Turn the view" if plane else "That is beside the model")
            return
        self.mark()
        self.plane = plane
        self.sketch.append(got[0])
        self.normals.append(got[1])
        self.draw()

    # ------------------------------------------------------------ the plane of a sketch
    def begin(self, pts):
        """The plane the next points lie on, or None. The first point of a sketch that is on the model sets it."""
        if self.sketch:
            return self.plane
        for p in pts:
            f = self.tab.face_at(p)
            if f is not None:
                x, self.out = self.on(f, p)
                return (x, self.square()) if self.flat and self.free is not None else None
        return None

    def square(self):
        """Direction the sketch's plane faces, on the side of the face it began on."""
        if self.across is None:
            return self.out
        return np.eye(3)[self.across] * (-1 if self.out[self.across] < -1e-9 else 1)

    def under(self, pt, plane):
        """(point, normal) of the sketch's plane, or of the surface, under a widget position. None where there is none."""
        if plane is None:
            f = self.tab.face_at(pt) if self.sketch or not self.flat or self.free is None else None
            return None if f is None else self.on(f, pt)
        (x, n), (o, d) = plane, self.tab.view.ray(pt)
        if abs(d @ n) < .02:
            return None
        s = ((x - o) @ n) / (d @ n)
        p = o + s * d
        far = np.linalg.norm(p - x) > 10 * self.tab.m.size()
        return None if s <= 0 or far else (p, n)

    def lay(self, flat, across):
        """Another choice of what the sketch lies on. Points already there stay where they are seen."""
        old = self.flat, self.across
        self.flat, self.across = flat, across
        if self.sketch:
            plane = (self.sketch[0], self.square()) if flat else None
            if flat:
                xy, ok = self.tab.view.project(np.array(self.sketch))
                got = [self.under(QPointF(*map(float, p)), plane) for p in xy]
                if not ok.all() or any(g is None for g in got):
                    self.flat, self.across = old
                    self.tab.win.message("That plane is seen edge-on from here. Turn the view first", "warn")
                    self.tab.later()
                    return
            self.mark()
            self.plane = plane
            if flat:
                self.sketch, self.normals = [g[0] for g in got], [g[1] for g in got]
        self.tab.later()

    def on(self, face, pt):
        """(point, normal) of the surface under a widget position."""
        t = self.tab.m.V[self.tab.m.F[face]]
        o, d = self.tab.view.ray(pt)
        n = O.unit(np.cross(*(t[1:] - t[0])))
        return o + d * (((t[0] - o) @ n) / (d @ n)), n

    def two(self):
        """Whether two points make the outline."""
        return self.free in ("Circle", "Rectangle")

    # ------------------------------------------------------------ changing the sketch
    def mark(self):
        """The sketch is about to change: one undo step."""
        self.past.append((list(self.sketch), list(self.normals), self.plane))
        self.future.clear()
        self.reopened = False

    def step(self, back=True):
        """Undo or redo inside the open sketch. False when a redo belongs to the project instead."""
        a, b = (self.past, self.future) if back else (self.future, self.past)
        if not a:
            if not back and self.reopened:             # the next redo cuts it into the surface again
                self.sketch, self.reopened = None, False
                return False
            self.tab.win.message("Nothing left to undo in this sketch. Esc closes it" if back else "Nothing to redo in this sketch")
            return True
        b.append((self.sketch, self.normals, self.plane))
        self.sketch, self.normals, self.plane = a.pop()
        if self.sketch and self.free is not None:      # the choices shown follow the sketch
            self.show_plane()
            self.tab.later()
        self.draw()
        return True

    def show_plane(self):
        self.flat = self.plane is not None
        if self.flat:
            n = self.plane[1]
            self.across = None if np.allclose(n, self.out) else int(np.argmax(np.abs(n)))

    def reopen(self):
        """After the cut was undone: the sketch it came from, to go on with."""
        m = self.tab.m
        e = next((e for e in reversed(self.done) if m is not None and e["V"] is m.V), None)
        if e is not None:
            self.sketch, self.normals, self.free, self.past = list(e["sketch"]), list(e["normals"]), e["free"], list(e["past"])
            self.future, self.reopened, self.what, self.plane, self.out = [], True, e["what"], e["plane"], e["out"]
            self.show_plane()
            self.tab.win.message("The sketch is open again. Undo takes back its last point, and points can be dragged")
            self.tab.refresh()

    def near(self, pt):
        """Number of the sketch point under the mouse, or None."""
        if not self.sketch:
            return None
        P = np.array(self.sketch)
        xy, ok = self.tab.view.project(P)
        d = np.where(ok, np.hypot(xy[:, 0] - pt.x(), xy[:, 1] - pt.y()), 1e9)
        if d.min() >= 11:
            return None
        return int(np.argmin(np.where(d < 11, d + 4 * ~self.tab.seen(P), 1e9)))    # covered points too, but one in sight wins

    def mouse(self, kind, pt, buttons, mods):
        """Drags a sketch point over the surface, or over the sketch's plane. True while it has the mouse."""
        if kind == "hover":
            i = self.near(pt)
            self.tab.view.remove("o_hot")
            if i is not None:
                self.tab.view.points("o_hot", np.array([self.sketch[i]]), "text", 15)
            self.tab.view.redraw()
            return False
        if kind == "press":
            i = self.near(pt) if buttons & Qt.MouseButton.LeftButton and not mods else None
            self.drag = None if i is None else dict(i=i, at=pt, moved=False)
            return i is not None
        if self.drag is None:
            return False
        if kind == "release":
            self.drag = None
            return True
        g = self.drag
        if not g["moved"] and (pt - g["at"]).manhattanLength() < 4:
            return True
        at = self.under(pt, self.plane)
        if at is not None:                             # off the model or the plane it waits at the last place on it
            if not g["moved"]:
                self.mark()
                g["moved"] = True
            self.sketch[g["i"]], self.normals[g["i"]] = at
            self.draw()
        return True

    def drawn(self, loop):
        """A line drawn freely over the model: its points join those already there, at the point nearest to where it starts."""
        if self.two():
            if self.sketch:
                self.tab.win.message("Drag one of the points to change the outline, or press Finish")
                return
            at = loop[[0, -1]]                         # from the middle to the rim, or corner to corner
        else:
            way = loop if self.sketch else np.vstack([loop, loop[:1]])       # the first line closes on itself
            s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(way, axis=0), axis=1))]
            if s[-1] < 20:
                return
            t = np.linspace(0, s[-1], int(np.clip(s[-1] / 8, 2 if self.sketch else 8, 120)), endpoint=bool(self.sketch))
            at = np.stack([np.interp(t, s, way[:, i]) for i in (0, 1)], 1)
        at = [QPointF(*map(float, p)) for p in at]
        plane = self.begin(at)
        got = [(q, *g) for q in at if (g := self.under(q, plane)) is not None]
        if got:
            xy = lambda P: self.tab.view.project(np.array(P))[0]
            way = O.splice(xy(self.sketch) if self.sketch else np.zeros((0, 2)), [(q.x(), q.y()) for q, _, _ in got], self.REACH)
            self.mark()
            self.plane = plane
            P, N = self.sketch + [x for _, x, _ in got], self.normals + [n for _, _, n in got]
            self.sketch, self.normals = [P[i] for i in way], [N[i] for i in way]
        else:
            self.tab.win.message("Start on a face of the model" if not self.sketch else "The line missed what the sketch lies on")
        self.tab.later()

    def ask(self, free):
        """Ask what is being sketched, then begin."""
        text, ok = QInputDialog.getItem(self.tab, "Sketch on the surface", "What are you sketching?", list(self.WHAT), 0, False)
        if ok:
            self.start(free, self.WHAT[text])

    def start(self, free=None, what=PATCH):
        """free: the kind of outline, or None to draw the outline of the chosen opening. what: what its faces will be."""
        self.sketch, self.normals, self.free, self.what = [], [], free, what
        self.past, self.future, self.reopened, self.drag, self.plane, self.out = [], [], False, None, None, None
        self.tab.win.message({"Circle": "Click the middle of the circle, then a point on its rim. Then press Finish", "Rectangle": "Click two opposite corners. Then press Finish"}.get(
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

    def can_sweep(self):
        """Whether the open sketch can be extruded or cut as a flat shape."""
        return self.sketch is not None and self.free is not None and self.flat and self.what == self.PATCH

    def sweep(self):
        """Ask which way and how far, then add the space the flat sketch passes through, or cut it away."""
        t, m, pts = self.tab, self.tab.m, self.sketch
        if len(pts) < (2 if self.two() else 3):
            t.win.message(f"This outline needs at least {'two' if self.two() else 'three'} points", "warn")
            return
        n = self.plane[1]
        d = SweepDialog(t, n, "Straight out of the face the sketch began on" if self.across is None else "Straight out of the sketch's plane",
                        m.size(), m.size() * .1, True)
        if not d.exec() or t.m is not m or self.sketch is not pts:
            return
        take, self.sketch = d.take(), None
        t.do(self.TAKEN if take else self.ADDED,
             lambda x: O.sweep(x, self.outline(pts), d.direction() * d.distance() * (-1 if take else 1), take))
        if t.m is m:                                   # it could not be done: the sketch stays, to be changed
            self.sketch = pts
        else:
            self.keep(m, pts)
            self.free = self.sel = None
        t.later()

    def cover(self):
        """Ask for the thickness, then add a panel with the sketch as its rim, such as the glass of a windscreen."""
        t, m, pts = self.tab, self.tab.m, self.sketch
        if len(pts) < (2 if self.two() else 3):
            t.win.message(f"This outline needs at least {'two' if self.two() else 'three'} points", "warn")
            return
        d = CoverDialog(t, max(1e-3, 5e-4 * m.size()))
        if not d.exec() or t.m is not m or self.sketch is not pts:
            return
        P, up, what, got = self.shape(np.array(pts)) if self.two() else np.array(pts), np.sum(self.normals, 0), d.what.value(), []

        def add(b, *_):
            new, on = cover(b, P, up, d.thick.value() / 1000, d.bulge.value() / 1000, d.side.value(), d.smooth.isChecked())
            one = replace(new, mirror=None)            # both sides are there already
            one = G.mark(one, on, what)
            got.append(on)
            return replace(G.group(one, on, G.named("Glass" if what == "Window" else "Panel", (g["name"] for g in one.groups))), mirror=b.mirror)
        self.sketch = None
        t.do(self.COVER, lambda x: O.through(x, add))
        if t.m is m:
            self.sketch = pts
        else:
            self.keep(m, pts)
            self.free = self.sel = None
            if t.m.bare is None:
                t.mode, t.faces = "Face", set(map(int, got[0]))
            t.win.message("The panel is a part of its own, and is chosen. Choose Edge to round or chamfer its rim")
        t.later()

    def keep(self, before, pts):
        """Remember a sketch that was used, so that undo opens it again."""
        self.done = [e for e in self.done if e["V"] is not before.V][-30:] + [
            dict(V=before.V, sketch=pts, normals=self.normals, free=self.free, past=self.past, what=self.what, plane=self.plane, out=self.out)]

    def cut_from(self, faces):
        """If these are the faces of the last sketch: dict(near: those on its own side, n: direction of the face it began on)."""
        c = self.cut
        return c if c is not None and c["V"] is self.tab.m.V and np.array_equal(c["all"], faces) else None

    def finish(self, use=True):
        pts, self.sketch = self.sketch, None
        if self.free is not None:
            if use and len(pts) < (2 if self.two() else 3):
                self.tab.win.message(f"This outline needs at least {'two' if self.two() else 'three'} points", "warn")
            elif use:
                got = []

                def cut(x):
                    new, on = O.imprint(x, self.outline(pts))
                    if self.what != self.PATCH:
                        new = G.mark(new, on, self.what)
                    new = G.group(new, on, G.named("Sketch" if self.what == self.PATCH else self.what, (g["name"] for g in new.groups)))
                    got.append(G.both_faces(new, on))  # the other side of a symmetrical craft too
                    got.append(self.own_side(new, on, pts))
                    return new
                before = self.tab.m
                self.tab.do(self.CUT, cut)
                if self.tab.m is before:               # it could not be cut: the sketch stays, to be changed
                    self.sketch = pts
                    self.tab.later()
                    return
                else:
                    self.keep(before, pts)
                    self.cut = dict(V=self.tab.m.V, all=np.unique(got[0]), near=got[1], n=self.out)
                    self.tab.mode, self.sel = "Face", None
                    self.tab.faces = set(map(int, got[0]))
                    self.tab.win.message(f"The sketch is chosen, and is the group “{self.tab.m.groups[-1]['name']}”. Extrude it, or give it layers")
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

    def own_side(self, m, faces, pts):
        """The faces a sketch made on its own side of a symmetrical model, without their mirror image."""
        faces = np.asarray(faces, int)
        f = self.outline(pts)
        if O.mirrored(m, f) is None:
            return faces
        h = lambda X: X @ np.asarray(m.mirror[:3]) - m.mirror[3]
        on = h(m.V[m.F[faces]].mean(1)) * h(np.asarray(f["at"], float)) > 0
        return faces[on] if on.any() else faces

    def draw(self):
        """The points of a sketch, and the outline of the chosen opening."""
        v, m = self.tab.view, self.tab.m
        v.remove("o_")
        if m is None or self.tab.tabs.index():
            return
        if self.sketch:
            P = np.array(self.sketch)
            if self.plane is not None:                 # the box: the part of the plane round the sketch
                g = O.new_feature("Window", *self.plane)
                q, _ = O.flat(g, P)
                lo, hi = q.min(0), q.max(0)
                room = .1 * float((hi - lo).max()) + .02 * m.size()
                (a, b), (c, d) = lo - room, hi + room
                v.lines("o_box", O.lift(g, np.array([[a, b], [c, b], [c, d], [a, d]])), np.array([[0, 1], [1, 2], [2, 3], [3, 0]]), "muted", 1.5, front=True)
            v.points("o_pts", P, "weak", 11)
            i = np.arange(len(P))
            if len(P) > 1:
                R = self.shape(P) if self.two() else P
                i = np.arange(len(R))
                v.lines("o_line", R, np.c_[i, np.roll(i, -1)], "weak", 3, front=True)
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

    def shape(self, P):
        """The circle or rectangle that two points make, as a line in space."""
        try:
            f = self.outline(P)
            at, u, w, _ = O.frame(f)
            return at + O.ring(f) @ np.array([u, w])
        except ValueError:                             # no area yet: both points in one place or in line
            return P

    # ------------------------------------------------------------ the panel
    def build(self, P):
        m = self.tab.m
        if self.sel is not None and self.sel >= len(m.features):
            self.sel = None
        P.head("Sketch on the surface" + (f": {self.what.lower()}" if self.sketch is not None and self.free is not None else ""))
        if self.sketch is not None and self.free is not None:
            P.add(label(("Click the middle, then a point on the rim." if self.free == "Circle" else "Click two opposite corners." if self.free == "Rectangle" else
                         "Click the corners in order, or draw the outline with the left button held down.") +
                        " Drag a point to move it. Ctrl+Z takes back the last change.", "muted"))
            P.field("Draw on", Choice([("Bounding box: one flat plane", True), ("The faces under the mouse", False)], self.flat,
                                      lambda v: self.lay(v, self.across))).setToolTip(
                "Bounding box: every point stays on one plane, also beside the model.\nThe faces under the mouse: every point lies on the surface you click")
            if self.flat:
                P.field("Plane", Choice([("Of the face it began on", None), ("Across the length, X", 0), ("Across the width, Y", 1), ("Across the height, Z", 2)],
                                        self.across, lambda v: self.lay(True, v))).setToolTip("The plane goes through the first point of the sketch")
            P.add(row(button("Finish", self.finish, "The faces inside the outline become a group of their own", primary=True),
                      *([button("Extrude or cut…", self.sweep, "Asks which way and how far, then adds the outline's shape to the model or cuts it away")] if self.can_sweep() else []),
                      button("Cancel", lambda: self.finish(False))))
            P.add(button("Cover with a panel…", self.cover, "Adds a curved panel with a thickness and this outline as its rim, such as the glass of a windscreen.\n"
                         "Choose “The faces under the mouse” above, so that the points lie on the frame"))
            return
        P.add(row(*(button(k, lambda k=k: self.ask(k), "Asks what you are sketching, then you draw this outline on the model. The faces inside it become a group of their own") for k in O.OUTLINES[::-1])))
        self.leaving(P)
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

    def leaving(self, P):
        """Leaving chosen faces out of the wind or the radar, such as a propeller, or landing gear that would be stowed."""
        m, f, sel = self.tab.m, sorted(self.tab.faces), self.tab.sel
        P.head("Leave out of the wind or the radar")
        self.leave = [button(text, lambda what=what: QTimer.singleShot(0, lambda: sel.leave_out(what)), tip) for text, what, tip in (
            ("Wind", "wind", "The airflow passes as if the chosen faces were not there"),
            ("Radar", "radar", "The radar and the sonar do not see the chosen faces"),
            ("Both", "both", "Neither the airflow nor the radar meets the chosen faces"),
            ("Put back", None, "The chosen faces count again everywhere"))]
        for b in self.leave:
            b.setEnabled(bool(f))
        self.leave[3].setEnabled(bool(f) and bool((G.left_out(m, "wind") | G.left_out(m, "radar"))[f].any()))
        P.add(row(*self.leave))
        if not f:
            P.add(label("Choose faces or a group first, such as a propeller or landing gear that would be stowed. They stay in the model, drawn faintly, "
                        "and keep their weight. The hole they leave is closed for the calculation.", "muted"))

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
