"""Compiles the program with Nuitka into dist/RCSTestRange, then runs its self-check.

Needs requirements-dev.txt and a C compiler (Visual Studio Build Tools).
"""
import shutil
import subprocess
import sys
from importlib.metadata import distributions
from pathlib import Path

import quiet

ROOT = Path(__file__).parent
OUT = ROOT / "dist" / "RCSTestRange"
VERSION = "0.1.1"
LICENSE_DISTRIBUTIONS = {
    "embreex", "imagecodecs", "lxml", "manifold3d", "networkx", "numpy",
    "platformdirs", "pyopencl", "pytools", "pyside6essentials", "scipy",
    "shiboken6", "tifffile", "trimesh", "typingextensions", "vtk",
}
# only the parts of imagecodecs that elevation maps use
CODECS = ["_imcd", "_shared", "_shared_cython", "_zlib", "_deflate", "_lzma", "_zstd", "_lerc", "_jpeg", "_numpy"]
SKIP = ["matplotlib", "pyvista", "pyvistaqt", "qtpy", "tkinter", "pytest", "IPython", "pymupdf", "onnxruntime", "PIL", "pooch",
        "requests", "rich", "tmm", "pytools.test", "mako", "vtkmodules.web", "vtkmodules.tk", "vtkmodules.wx", "vtkmodules.test"]


def copy_third_party_licenses():
    root = OUT / "third-party-licenses"
    copied = set()
    for dist in distributions():
        name = dist.metadata.get("Name", "")
        key = name.casefold().replace("-", "").replace("_", "").replace(".", "")
        if key not in LICENSE_DISTRIBUTIONS:
            continue
        for entry in dist.files or ():
            parts = list(entry.parts)
            filename = entry.name.casefold()
            if not any(part.casefold() == "licenses" for part in parts) and not filename.startswith(
                ("license", "licence", "copying", "notice")
            ):
                continue
            source = Path(dist.locate_file(entry))
            if not source.is_file():
                continue
            info = next((i for i, part in enumerate(parts) if part.casefold().endswith(".dist-info")), None)
            if info is not None:
                parts = parts[info + 1:]
            if parts and parts[0].casefold() == "licenses":
                parts = parts[1:]
            target = root / name / Path(*(parts or [entry.name]))
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            copied.add(key)
    missing = sorted(LICENSE_DISTRIBUTIONS - copied)
    if missing:
        raise RuntimeError("Missing third-party license texts for: " + ", ".join(missing))


def main():
    cmd = [sys.executable, "-m", "nuitka", "--standalone", "--assume-yes-for-downloads", "--enable-plugin=pyside6",
           "--msvc=latest", "--windows-console-mode=attach", "--output-dir=build", "--output-filename=RCSTestRange.exe", "--windows-icon-from-ico=data/icon.ico",
           "--include-data-dir=data=data", "--include-package=rcsrange", "--include-package=embreex",
           "--include-package=OCP", "--include-package=pyopencl", "--include-package-data=pyopencl",
           "--include-module=vtkmodules.vtkRenderingOpenGL2", "--include-module=vtkmodules.vtkRenderingFreeType",
           "--include-module=vtkmodules.util.numpy_support", "--include-data-files=LICENSE=LICENSE",
           "--product-name=Radar Cross Section Test Program", "--file-description=Radar Cross Section Test Program",
           f"--product-version={VERSION}", f"--file-version={VERSION}"]
    cmd += [f"--include-module=imagecodecs.{m}" for m in CODECS] + [f"--nofollow-import-to={m}" for m in SKIP] + ["main.py"]
    subprocess.run(cmd, cwd=ROOT, check=True)
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.parent.mkdir(exist_ok=True)
    shutil.move(ROOT / "build" / "main.dist", OUT)
    copy_third_party_licenses()
    licenses = OUT / "third-party-licenses"
    if not licenses.is_dir() or not any(path.is_file() for path in licenses.rglob("*")):
        raise RuntimeError("The compiled distribution is missing third-party license texts")
    if quiet.run([OUT / "RCSTestRange.exe", "check"], cwd=OUT.parent):       # hidden, so no window appears
        sys.exit("The self-check failed")
    print("Built", OUT)


if __name__ == "__main__":
    main()
