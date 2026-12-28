"""Closing the window ends the program and its helpers, whatever is still busy."""
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

# The real run(), with the user's settings and spare copy replaced by files in a test folder.
PROGRAM = r'''
import sys, threading, time
from pathlib import Path
from PySide6.QtCore import QSettings, QTimer
from PySide6.QtWidgets import QWidget
from rcsrange import procs
from rcsrange.ui import window as W
folder, case = Path(sys.argv[1]), sys.argv[2]
W.QSettings = lambda *a: QSettings(str(folder / "s.ini"), QSettings.Format.IniFormat)
W.Window.copy_path = staticmethod(lambda: folder / "copy.rcsproj")
W.CLOSING = 3
keep = []

def close():
    w = keep[0]
    p = procs.popen([sys.executable, "-c", "import time; time.sleep(120)"])
    if case == "thread":
        threading.Thread(target=time.sleep, args=(120,)).start()
    if case == "window":
        keep.append(QWidget())
        keep[-1].show()
    if case == "closing":
        w.model_tab.tools.wait = lambda: time.sleep(120)
    w.dirty = False
    (folder / "closed").write_text(str(p.pid))
    w.close()

class Window(W.Window):
    def __init__(self):
        super().__init__()
        keep.append(self)
        QTimer.singleShot(500, close)

W.Window = Window
W.run()
'''


def alive(pid):
    out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True).stdout
    return str(pid) in out.split()


@pytest.mark.skipif(sys.platform != "win32", reason="looks processes up the Windows way")
@pytest.mark.parametrize("case", ["idle", "thread", "window", "closing"])
def test_nothing_is_left_after_closing(tmp_path, case):
    root = Path(__file__).parents[1]
    script = tmp_path / "program.py"
    script.write_text(PROGRAM, encoding="utf-8")
    p = subprocess.Popen([sys.executable, str(script), str(tmp_path), case], cwd=root, env={**os.environ, "PYTHONPATH": str(root)})
    try:
        mark, end = tmp_path / "closed", time.monotonic() + 60
        while not (mark.exists() and mark.read_text()):
            assert p.poll() is None and time.monotonic() < end, "the window did not open"
            time.sleep(.1)
        assert p.wait(12) == 0
        assert not alive(int(mark.read_text()))
    finally:
        if p.poll() is None:
            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)


def test_a_window_leaves_the_spare_copy_of_another(tmp_path, monkeypatch):
    from PySide6.QtCore import QSettings, Qt
    from PySide6.QtWidgets import QApplication
    from rcsrange.project import demo
    from rcsrange.ui.window import Window
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    app = QApplication.instance() or QApplication([])
    spare = tmp_path / "copy.rcsproj"
    monkeypatch.setattr(Window, "copy_path", staticmethod(lambda: spare))
    spare.write_text("work of another window")
    w = Window(demo(), settings=QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat))
    w.show()
    app.processEvents()
    w.drop_copy()
    assert spare.read_text() == "work of another window"
    w.dirty = True
    w.keep_copy()                                      # now it is this window's own
    w.dirty = False
    w.close()
    app.processEvents()
    assert not spare.exists()
