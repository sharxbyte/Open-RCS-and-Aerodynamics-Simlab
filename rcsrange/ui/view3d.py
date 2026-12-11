"""A small 3D view on top of VTK. Objects are set by name and replaced by setting them again."""
from __future__ import annotations

import numpy as np
import vtkmodules.qt

vtkmodules.qt.PyQtImpl = "PySide6"
import vtkmodules.vtkRenderingFreeType  # noqa: E402,F401  (registers text rendering)
import vtkmodules.vtkRenderingOpenGL2  # noqa: E402,F401  (registers the OpenGL backend)
from PySide6.QtCore import QPointF, Qt, Signal  # noqa: E402
from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor  # noqa: E402
from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray  # noqa: E402
from vtkmodules.vtkCommonCore import vtkPoints  # noqa: E402
from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkImageData, vtkPolyData  # noqa: E402
from vtkmodules.vtkCommonMath import vtkMatrix4x4  # noqa: E402
from vtkmodules.vtkRenderingCore import (vtkActor, vtkActor2D, vtkBillboardTextActor3D, vtkCoordinate, vtkPolyDataMapper,  # noqa: E402
                                         vtkPolyDataMapper2D, vtkRenderer, vtkTextActor, vtkTexture)

from . import theme  # noqa: E402


def _cells(a):
    a = np.asarray(a, np.int64)
    c = vtkCellArray()
    k = np.empty((len(a), a.shape[1] + 1), np.int64)
    k[:, 0], k[:, 1:] = a.shape[1], a
    c.ImportLegacyFormat(numpy_to_vtkIdTypeArray(k.ravel(), deep=True))
    return c


def _poly(V):
    p, d = vtkPoints(), vtkPolyData()
    p.SetData(numpy_to_vtk(np.ascontiguousarray(V, float), deep=True))
    d.SetPoints(p)
    return d


class View3D(QVTKRenderWindowInteractor):
    """Right drag turns, middle drag moves, wheel up zooms in. A click without a drag selects, with the right or the left button.

    A left drag draws a lasso where can_lasso is set, and turns the view elsewhere. grab_mouse, if set, is called with (event name, position, buttons, modifiers) and may
    return True to take over the mouse, for placing, dragging and brushing.
    """
    moved = Signal()                     # camera changed
    clicked = Signal(QPointF, object)    # a click that was not a drag
    hovered = Signal(QPointF)
    lassoed = Signal(object, object)     # corners on the widget (n, 2), and the modifiers held at the end

    def __init__(self, parent=None):
        super().__init__(parent)
        self.ren = vtkRenderer()
        self.win = self.GetRenderWindow()
        self.win.SetMultiSamples(4)
        self.win.AddRenderer(self.ren)
        self.actors, self.corner = {}, {}
        self.grab_mouse = None
        self.min_dist, self.max_dist = 1e-4, 1e7
        self._last = self._press = None
        self._taken = False
        self.can_lasso, self._loop = False, None
        self.setMouseTracking(True)
        self.setMinimumSize(120, 120)
        self.camera = self.ren.GetActiveCamera()
        self.camera.SetViewUp(0, 0, 1)
        self.restyle()

    def restyle(self):
        self.ren.SetBackground(*theme.rgb("sky"))
        self.ren.SetBackground2(*theme.rgb("sky_top"))
        self.ren.GradientBackgroundOn()

    # ------------------------------------------------------------ drawing
    def remove(self, *prefixes):
        for k in [k for k in self.actors if k.startswith(tuple(prefixes))]:
            self.ren.RemoveViewProp(self.actors.pop(k))

    def _put(self, name, actor):
        old = self.actors.pop(name, None)
        if old is not None:
            self.ren.RemoveViewProp(old)
        self.actors[name] = actor
        self.ren.AddViewProp(actor)
        return actor

    def mesh(self, name, V, F, color="mesh", rgb=None, opacity=1.0, uv=None, image=None, smooth=False, light=True, over=False):
        """over: lies on another mesh, and shows in front of it. rgb: (n, 3) uint8, per node or per face. uv and image show a repeating texture."""
        d = _poly(V)
        d.SetPolys(_cells(F))
        if rgb is not None:
            a = numpy_to_vtk(np.ascontiguousarray(rgb, np.uint8), deep=True)
            (d.GetPointData() if len(rgb) == len(V) and len(V) != len(F) else d.GetCellData()).SetScalars(a)
        m = vtkPolyDataMapper()
        act = vtkActor()
        if uv is not None:
            d.GetPointData().SetTCoords(numpy_to_vtk(np.ascontiguousarray(uv, np.float32), deep=True))
            im = np.ascontiguousarray(image, np.uint8)
            g = vtkImageData()
            g.SetDimensions(im.shape[1], im.shape[0], 1)
            g.GetPointData().SetScalars(numpy_to_vtk(im.reshape(-1, 3), deep=True))
            t = vtkTexture()
            t.SetInputData(g)
            t.RepeatOn()
            t.InterpolateOn()
            t.MipmapOn()
            act.SetTexture(t)
        m.SetInputData(d)
        if over:
            m.SetResolveCoincidentTopologyToPolygonOffset()
            m.SetRelativeCoincidentTopologyPolygonOffsetParameters(-1, -2)
        act.SetMapper(m)
        p = act.GetProperty()
        p.SetColor(*theme.rgb(color))
        p.SetOpacity(opacity)
        p.SetAmbient(.35 if light else 1)
        p.SetDiffuse(.75 if light else 0)
        p.SetInterpolationToGouraud() if smooth else p.SetInterpolationToFlat()
        return self._put(name, act)

    def lines(self, name, V, segs, color="grid", width=1.0, opacity=1.0, front=False):
        """front: True draws over everything, "near" only over the surface the lines lie on."""
        d = _poly(V)
        d.SetLines(_cells(segs))
        m = vtkPolyDataMapper()
        m.SetInputData(d)
        m.SetResolveCoincidentTopologyToPolygonOffset()
        if front:
            m.SetRelativeCoincidentTopologyLineOffsetParameters(*((-1, -4) if front == "near" else (0, -66000)))
        a = vtkActor()
        a.SetMapper(m)
        p = a.GetProperty()
        p.SetColor(*theme.rgb(color))
        p.SetLineWidth(width)
        p.SetOpacity(opacity)
        p.LightingOff()
        return self._put(name, a)

    def points(self, name, V, color="accent", size=8.0, round_=True):
        d = _poly(V)
        d.SetVerts(_cells(np.arange(len(V))[:, None]))
        m = vtkPolyDataMapper()
        m.SetInputData(d)
        m.SetResolveCoincidentTopologyToPolygonOffset()
        m.SetRelativeCoincidentTopologyPointOffsetParameter(-66000)
        a = vtkActor()
        a.SetMapper(m)
        p = a.GetProperty()
        p.SetColor(*theme.rgb(color))
        p.SetPointSize(size)
        p.SetRenderPointsAsSpheres(round_)
        p.LightingOff()
        return self._put(name, a)

    def label(self, name, pos, text, color="text", size=13):
        a = self.actors.get(name)
        if a is None:
            a = vtkBillboardTextActor3D()
            a.SetDisplayOffset(10, 10)
            self._put(name, a)
        a.SetInput(text)
        a.SetPosition(*map(float, pos))
        t = a.GetTextProperty()
        t.SetColor(*theme.rgb(color))
        t.SetFontSize(size)
        t.SetBold(True)
        return a

    def corner_text(self, where, text, color="muted", size=12):
        """where: tl, tr, bl or br."""
        a = self.corner.get(where)
        if a is None:
            a = self.corner[where] = vtkTextActor()
            a.GetPositionCoordinate().SetCoordinateSystemToNormalizedViewport()
            x, y = (.01 if where[1] == "l" else .99), (.98 if where[0] == "t" else .015)
            a.SetPosition(x, y)
            t = a.GetTextProperty()
            t.SetJustificationToLeft() if where[1] == "l" else t.SetJustificationToRight()
            t.SetVerticalJustificationToTop() if where[0] == "t" else t.SetVerticalJustificationToBottom()
            self.ren.AddViewProp(a)
        a.SetInput(text or " ")
        a.GetTextProperty().SetColor(*theme.rgb(color))
        a.GetTextProperty().SetFontSize(size)

    def place(self, name, R=None, pos=(0, 0, 0), scale=1.0):
        a = self.actors.get(name)
        if a is None:
            return
        M, T = vtkMatrix4x4(), np.eye(4)
        T[:3, :3] = (np.eye(3) if R is None else np.asarray(R)) * scale
        T[:3, 3] = pos
        M.DeepCopy(T.ravel())
        a.SetUserMatrix(M)

    # ------------------------------------------------------------ camera
    def eye(self):
        return np.array(self.camera.GetPosition())

    def focus(self):
        return np.array(self.camera.GetFocalPoint())

    def distance(self):
        return float(np.linalg.norm(self.eye() - self.focus()))

    def look(self, focus, dist, az=-50.0, el=30.0):
        a, e = np.radians([az, el])
        d = np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])
        self.camera.SetFocalPoint(*map(float, focus))
        self.camera.SetPosition(*map(float, np.asarray(focus) + d * dist))
        self.camera.SetViewUp(0, 0, 1)
        if self.camera.GetParallelProjection():
            self.camera.SetParallelScale(dist * .27)
        self.redraw()
        self.moved.emit()

    def look_at(self, focus, dist):
        """Same direction of view, new centre and distance."""
        d = self.eye() - self.focus()
        n = np.linalg.norm(d)
        d = d / n if n > 0 else np.array([.6, -.6, .5])
        self.look(focus, dist, np.degrees(np.arctan2(d[1], d[0])), np.degrees(np.arcsin(np.clip(d[2], -1, 1))))

    def camera_state(self):
        return [*self.camera.GetPosition(), *self.camera.GetFocalPoint()]

    def set_camera(self, s):
        self.camera.SetPosition(*s[:3])
        self.camera.SetFocalPoint(*s[3:6])
        self.camera.SetViewUp(0, 0, 1)
        self.moved.emit()

    def redraw(self):
        if not self.isVisible():
            return
        d = self.distance()
        self.ren.ResetCameraClippingRange()
        far = max(self.camera.GetClippingRange()[1], d * 3)
        self.camera.SetClippingRange(max(d * .01, far * 1e-6), far)
        self.win.Render()

    def showEvent(self, e):
        super().showEvent(e)
        self.redraw()

    # ------------------------------------------------------------ between screen and scene
    def ray(self, p):
        """(origin, unit direction) through a widget position. The exact inverse of project."""
        w, h = max(self.width(), 1), max(self.height(), 1)
        x, y = (2 * p.x() / w - 1) * w / h, 1 - 2 * p.y() / h
        f = self.focus() - self.eye()
        f /= np.linalg.norm(f)
        r = np.cross(f, self.camera.GetViewUp())
        r /= np.linalg.norm(r)
        u = np.cross(r, f)
        if self.camera.GetParallelProjection():
            k = self.camera.GetParallelScale()
            return self.eye() + k * (x * r + y * u), f
        k = np.tan(np.radians(self.camera.GetViewAngle() / 2))
        d = f + k * (x * r + y * u)
        return self.eye(), d / np.linalg.norm(d)

    def project(self, P):
        """Widget positions (n, 2) and a mask of points in front of the camera."""
        P = np.atleast_2d(np.asarray(P, float))
        w, h = max(self.width(), 1), max(self.height(), 1)
        M = self.camera.GetCompositeProjectionTransformMatrix(w / h, -1, 1)
        A = np.array([[M.GetElement(i, j) for j in range(4)] for i in range(4)])
        q = np.c_[P, np.ones(len(P))] @ A.T
        ok = q[:, 3] > 0
        n = q[:, :2] / np.where(ok, q[:, 3], 1)[:, None]
        return np.stack([(n[:, 0] + 1) / 2 * w, (1 - n[:, 1]) / 2 * h], 1), ok

    def plane_move(self, p0, p1, at):
        """Movement in the scene, parallel to the screen through a point, between two mouse positions."""
        n = self.focus() - self.eye()
        n /= np.linalg.norm(n)

        def hit(p):
            o, d = self.ray(p)
            return o + d * (((at - o) @ n) / (d @ n))
        return hit(p1) - hit(p0)

    # ------------------------------------------------------------ mouse
    def _ask(self, kind, e):
        return bool(self.grab_mouse and self.grab_mouse(kind, e.position(), e.buttons(), e.modifiers()))

    def mousePressEvent(self, e):
        self.setFocus()
        self._press = self._last = e.position()
        self._drag = False
        self._taken = self._ask("press", e)

    def mouseMoveEvent(self, e):
        p = e.position()
        if self._last is None or not e.buttons():
            if not self._ask("hover", e):
                self.hovered.emit(p)
            return
        dx, dy = p.x() - self._last.x(), p.y() - self._last.y()
        if self._press is not None and (p - self._press).manhattanLength() > 4:
            self._drag = True
        if self._taken:
            self._ask("move", e)
            self._last = p
            return
        if not self._drag:
            return
        self._last = p
        b, left = e.buttons(), bool(e.buttons() & Qt.MouseButton.LeftButton)
        shift = bool(e.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        if self.can_lasso and left:
            self._loop = (self._loop or [(self._press.x(), self._press.y())]) + [(p.x(), p.y())]
            self._show_loop()
            return
        if b & Qt.MouseButton.MiddleButton or shift:
            m = self.plane_move(QPointF(0, 0), QPointF(dx, dy), self.focus())
            self.camera.SetPosition(*(self.eye() - m))
            self.camera.SetFocalPoint(*(self.focus() - m))
        elif b & Qt.MouseButton.RightButton or left:
            d = self.eye() - self.focus()
            r = np.linalg.norm(d)
            az = np.arctan2(d[1], d[0]) - np.radians(dx * .35)
            el = np.clip(np.arcsin(np.clip(d[2] / r, -1, 1)) + np.radians(dy * .35), np.radians(-89), np.radians(89))
            d = r * np.array([np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)])
            self.camera.SetPosition(*(self.focus() + d))
            self.camera.SetViewUp(0, 0, 1)
        self.redraw()
        self.moved.emit()

    def mouseReleaseEvent(self, e):
        if self._taken:
            self._ask("release", e)
        elif self._loop is not None and e.button() == Qt.MouseButton.LeftButton:
            loop, self._loop = np.array(self._loop, float), None
            self._show_loop()
            if len(loop) > 2:
                self.lassoed.emit(loop, e.modifiers())
        elif self._press is not None and not self._drag and e.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton):
            self.clicked.emit(e.position(), e.modifiers())
        self._press = self._last = None
        self._taken = False

    def _show_loop(self):
        """The lasso, drawn flat on the window."""
        old = self.actors.pop("lasso", None)
        if old is not None:
            self.ren.RemoveViewProp(old)
        if self._loop:
            P = np.array(self._loop) / [max(self.width(), 1), max(self.height(), 1)]
            i = np.arange(len(P))
            d = _poly(np.c_[P[:, 0], 1 - P[:, 1], np.zeros(len(P))])
            d.SetLines(_cells(np.c_[i, np.roll(i, -1)]))
            m, c, a = vtkPolyDataMapper2D(), vtkCoordinate(), vtkActor2D()
            c.SetCoordinateSystemToNormalizedViewport()
            m.SetTransformCoordinate(c)
            m.SetInputData(d)
            a.SetMapper(m)
            a.GetProperty().SetColor(*theme.rgb("pick"))
            a.GetProperty().SetLineWidth(2)
            self._put("lasso", a)
        self.redraw()
    def mouseDoubleClickEvent(self, e):
        self.mousePressEvent(e)

    def wheelEvent(self, e):
        self._zoom(.88 ** (e.angleDelta().y() / 120))
        self.redraw()
        self.moved.emit()

    def _zoom(self, k):
        if self.camera.GetParallelProjection():
            self.camera.SetParallelScale(np.clip(self.camera.GetParallelScale() * k, self.min_dist, self.max_dist))
            return
        f, d = self.focus(), self.eye() - self.focus()
        r = np.linalg.norm(d)
        self.camera.SetPosition(*(f + d / r * np.clip(r * k, self.min_dist, self.max_dist)))

    # keys belong to the window's shortcuts, not to VTK
    def keyPressEvent(self, e):
        e.ignore()

    def keyReleaseEvent(self, e):
        e.ignore()
