"""Compiles the program with Nuitka into dist/RCSTestRange, then runs its self-check.

Needs requirements-dev.txt and a C compiler (Visual Studio Build Tools).
"""
import shutil
import subprocess
import sys
from pathlib import Path

import quiet

ROOT = Path(__file__).parent
OUT = ROOT / "dist" / "RCSTestRange"
# only the parts of imagecodecs that elevation maps use
CODECS = ["_imcd", "_shared", "_shared_cython", "_zlib", "_deflate", "_lzma", "_zstd", "_lerc", "_jpeg", "_numpy"]
SKIP = ["matplotlib", "pyvista", "pyvistaqt", "qtpy", "tkinter", "pytest", "IPython", "pymupdf", "onnxruntime", "PIL", "pooch",
        "requests", "rich", "tmm", "pytools.test", "mako", "vtkmodules.web", "vtkmodules.tk", "vtkmodules.wx", "vtkmodules.test"]


def main():
    cmd = [sys.executable, "-m", "nuitka", "--standalone", "--assume-yes-for-downloads", "--enable-plugin=pyside6",
           "--msvc=latest", "--windows-console-mode=attach", "--output-dir=build", "--output-filename=RCSTestRange.exe", "--windows-icon-from-ico=data/icon.ico",
           "--include-data-dir=data=data", "--include-package=rcsrange", "--include-package=embreex",
           "--include-package=OCP", "--include-package=pyopencl", "--include-package-data=pyopencl",
           "--include-module=vtkmodules.vtkRenderingOpenGL2", "--include-module=vtkmodules.vtkRenderingFreeType",
           "--include-module=vtkmodules.util.numpy_support", "--include-data-files=LICENSE=LICENSE",
           "--product-name=Radar Cross Section Test Program", "--file-description=Radar Cross Section Test Program",
           "--product-version=0.1.0", "--file-version=0.1.0"]
    cmd += [f"--include-module=imagecodecs.{m}" for m in CODECS] + [f"--nofollow-import-to={m}" for m in SKIP] + ["main.py"]
    subprocess.run(cmd, cwd=ROOT, check=True)
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.parent.mkdir(exist_ok=True)
    shutil.move(ROOT / "build" / "main.dist", OUT)
    if quiet.run([OUT / "RCSTestRange.exe", "check"], cwd=OUT.parent):       # hidden, so no window appears
        sys.exit("The self-check failed")
    print("Built", OUT)


if __name__ == "__main__":
    main()
