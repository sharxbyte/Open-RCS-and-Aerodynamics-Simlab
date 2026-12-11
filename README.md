# Radar Cross Section Test Program

A Python program for radar cross section (RCS) testing. Work in progress.

These were programmed using Visual Studio Code, with the assistance of Claude Code.

## What it does

- Place objects, radar, sonar and receivers on a land, sea or mixed range, and play back who detects what.
- Add air defences, fly documented missions past them in rain, fog or cloud, and see in coloured rings when the aircraft is detected within their reach.
- Import a CAD solid or mesh (STEP, IGES, STL, OBJ, 3MF and others), or build a shape. Round its edges, bend it, and cover it with textured layers of real materials.
- Make a heavy mesh light and watertight, by itself or with a threshold and a live preview, while its shape stays the same.
- Sketch on the surface, put faces into groups, and mark them as a window, an intake, an exhaust, a control surface or an intake cover.
- See how much each layer reduces the echo, and how much comes from its material or its geometry.
- See the echo against angle and frequency, where on the model it comes from, and how warm the layers get.
- See the echo in every direction as a 3D graph, with the directions above a limit marked, and as a heat map on the ground or seabed.
- Test see-through shells, such as a cardboard drone, with or without parts inside.
- Cut windows, thrust ports and intakes into a model, with or without a grid over the intake.
- Search for layers that reflect least, start from published absorber patterns, and compare measured data with the calculation.
- Put a wing section or a whole model in a wind tunnel, from a hover to Mach 2.3. See lift, drag, pressure and shock waves, and whether it can fly, glide or hover.
- See how fast flight warms and stretches the skin, when a layer melts, bends, cracks or peels, and how the echo changes with it.

The [user guide](docs/USER_GUIDE.md) explains each part. Results are estimates from high-frequency methods. Methods, missing data and assumptions are listed beside them. [ROADMAP.md](ROADMAP.md) lists what is not finished.

## Run

**Without Python:** download the Windows program from [Releases](https://github.com/sharxbyte/Open-RCS-and-Aerodynamics-Simlab/releases), unzip it and start `RCSTestRange.exe`.

**From source**, with Python 3.12 on Windows:

```
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python main.py
```

**File > Open example** loads a small made-up range. Saved projects also run without the window:

```
python main.py simulate project.rcsproj --out results.csv
python main.py report project.rcsproj --out report.html
```

## Test and build

```
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python quiet.py -m pytest
.venv\Scripts\python build.py
```

`quiet.py` runs the tests on a hidden desktop, so their windows stay out of the way.

The build needs the Visual Studio C++ Build Tools. It puts the program in `dist\RCSTestRange`.

## License

Licensed under the GNU General Public License v3.0 (GPL-3.0). See [LICENSE](LICENSE).
