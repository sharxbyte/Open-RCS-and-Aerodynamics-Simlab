# Program notes

Working notes on how the program should function. One fact per line where possible, so grep returns complete answers. Unfinished work is in [ROADMAP.md](../ROADMAP.md).

## What the program does
- INPUT: a shape (mesh, CAD solid or drawn polygon), a layer stack per face, emitters, sensors, and the object's motion.
- OUTPUT: received signal per emitter and sensor pair, RCS or target strength, absorbed power per layer, temperature, infrared emission.
- MODES: radar in air, or sonar in seawater. The emitter's type decides; one range may hold both. Same geometry and stacks, different wave solver and material data.
- WINDOW: four tabs (Test Range, Model, Wind Tunnel, Report). How to use them: USER_GUIDE.md. Controls not built yet are in UI.md.
- AIR AND WATER: radar never reaches below the sea surface and sonar never above it. No signal crosses.
- FLOW: stack response table -> surface currents (PO) -> edge waves (PTD) -> bounces (SBR) -> received signal -> heat.

## Conventions
- UNITS: SI everywhere internally. Convert only for import, export and display.
- TIME CONVENTION: e^{+jwt}. Permittivity eps = eps' - j eps''. Permeability mu = mu' - j mu''. Loss is positive eps''.
- OPTICS DATA: often uses e^{-iwt} and n + ik. Convert to n - jk on import.
- LOSS TANGENT: tan d = eps''/eps'.
- FIELD AMPLITUDES: peak, not RMS. Power formulas use a factor of 1/2.
- POSITIONS: world in double precision; object geometry relative to its own centre. Single precision is off by 8 mm at 100 km.
- POLARIZATION: TE = electric field perpendicular to the plane of incidence. TM = parallel.
- STACK ORDER: interfaces numbered from the base outward. z_0 is the base surface.

## Equations: radar
- WAVELENGTH: lambda = c/f. 10 GHz = 3 cm.
- FREE-SPACE IMPEDANCE: eta0 = 376.73 ohm.
- CONDUCTIVITY TO LOSS: eps'' = sigma/(w eps0) = 17.98 sigma/f_GHz.
- LAYER (TE): q = sqrt(eps mu - sin^2 th); Z = mu/q; phase = k0 q t. Choose the root with Im(q) <= 0.
- LAYER (TM): same q; Z = q/eps.
- LAYER MATRIX: [[cos d, j Z sin d],[j sin d / Z, cos d]], impedances normalized to eta0. Multiply from the outer layer inward.
- OUTER MEDIUM: Z0 = 1/cos th (TE), cos th (TM).
- REFLECTION: R = (Zin - Z0)/(Zin + Z0). Metal backing: start from Z = 0.
- MATRIX WARNING: this form overflows for thick, lossy layers. Use a scattering-matrix form there.
- CONDUCTIVE SHEET (graphene, resistive film): surface conductivity sigma_s; add as a shunt admittance eta0 sigma_s, not as a thick layer.
- ENERGY CHECK: R + T + A = 1.
- RCS, FLAT PLATE at normal incidence: 4 pi A^2 / lambda^2.
- RCS, LARGE CONDUCTING SPHERE: pi a^2.
- dBsm = 10 log10(RCS in m^2).
- RADAR EQUATION: Pr = Pt Gt Gr lambda^2 RCS / ((4 pi)^3 Rt^2 Rr^2 L).
- FAR FIELD: distance > 2 D^2 / lambda. 1 m object at 10 GHz: 67 m.
- HORIZON: d_km = 4.12 (sqrt(h1_m) + sqrt(h2_m)), with normal refraction (4/3 Earth radius).
- DOPPLER: fd = -(1/lambda) d(Rt + Rr)/dt, from the exact velocities. A spinning body adds a spread of +-2 w r/lambda, r = its farthest point from the axis.
- AIR LOSS: ITU-R P.676-13 Annex 1 line by line, through a standard atmosphere. Vapour falls with a 2 km scale height.
- RAIN LOSS: ITU-R P.838-3, k R^alpha. Uniform below a typed height. Ignored below 1 GHz.
- GROUND BOUNCE: Fresnel reflection x exp(-2 (k s sin g)^2) roughness loss x spreading on a curved earth, added to the direct path with phase. Sea: ITU-R P.527-6.
- ROZANOV LIMIT: metal-backed absorber, |integral of ln|R| d(lambda)| <= 2 pi^2 x sum(mu_static x thickness).

## Equations: heat and infrared
- ABSORBED POWER DENSITY: p = 1/2 w eps0 eps'' |E|^2 + 1/2 w mu0 mu'' |H|^2.
- KIRCHHOFF: emissivity = absorptivity at the same wavelength, direction and polarization only.
- STEFAN-BOLTZMANN: M = e x 5.670e-8 x T^4.
- MISCONCEPTION TO AVOID: absorbed radar is not converted straight to infrared. It heats the material, which emits according to temperature and emissivity.
- DEPTH: each layer is cut into slices and the loss in each is summed, at any angle and polarization.
- CONDUCTION: one dimension, through the stack. Solved by its natural modes, so any time is exact without stepping. Nothing flows into the body behind (worst case). Surface loss 10 W/m^2 K unless changed.
- STILL AIR LAYER: conduction only, no convection or radiation across the gap.
- SCALE: 1 W/m^2 absorbed warms a surface about 0.1 K at a combined loss of 10 W/m^2 K.

## Equations: sonar
- WAVELENGTH: lambda = c/f. 50 kHz = 3 cm at 1500 m/s.
- IMPEDANCE: Z = density x sound speed.
- SOUND SPEED (Mackenzie 1981): c = 1448.96 + 4.591T - 5.304e-2 T^2 + 2.374e-4 T^3 + 1.340(S-35) + 1.630e-2 D + 1.675e-7 D^2 - 1.025e-2 T(S-35) - 7.139e-13 T D^3.
- MACKENZIE RANGE: T 2-30 C, S 25-40, D 0-8000 m. Check: T=25, S=35, D=1000 gives 1550.744 m/s.
- ABSORPTION (Ainslie and McColm 1998), dB/km, f in kHz, z in km: f1 = 0.78 sqrt(S/35) e^(T/26); f2 = 42 e^(T/17); a = 0.106 f1 f^2/(f1^2+f^2) e^((pH-8)/0.56) + 0.52(1+T/43)(S/35) f2 f^2/(f2^2+f^2) e^(-z/6) + 0.00049 f^2 e^(-(T/27+z/17)).
- ABSORPTION (Francois and Garrison 1982): more accurate and longer. Results are tabulated in data/seawater/reference_values.csv.
- EQUATION STATUS: coefficients were entered from memory, not read from the papers. Mackenzie reproduces the check value. The two absorption formulas agree within about 10% at 0.5-500 kHz. Confirm against the papers before release.
- PRESSURE: about 10 MPa at 1000 m.
- SOLID LAYERS: materials with a typed shear speed use stress and velocity matrices with both wave types. Checked against the Lamb-wave formula for a plate. Without a shear speed a layer is a fluid.
- BENT PATHS: 1,200 rays within 75 degrees of level, turned by the sound-speed gradient, up to 6 paths kept. Surface echo = -1. Seabed echo loses a typed number of dB.
- SOUND TRAVEL TIME: the receiver and object are placed where they are when the sound arrives.
- SEA NOISE: Coates' fit to the Wenz curves (turbulence, shipping, wind, heat), less the beam's directivity.
- BUBBLE RESONANCE: rises with the square root of pressure, so about 10x from the surface to 1000 m.
- SOLIDS: carry shear waves as well as compression waves. The radar layer matrix is not enough.
- RADAR IN SEAWATER: reaches about 12 mm at 1 GHz and 2 mm at 10 GHz (rough estimate). Not a supported mode.

## Textured, conforming stacks
- RULE: z_i(x,y) = z_(i-1)(x,y) + t_i + h_i(x,y). The underside of layer i is the top of layer i-1.
- CARRY-THROUGH: 1 = relief below shows through, like paint. 0 = layer levels off, like poured resin.
- VALID ONLY IF: local thickness z_i - z_(i-1) > 0 everywhere.
- EFFECTS DO NOT ADD: waves from different interfaces interfere. Compare complete runs with and without a feature. Absorbed power does add across layers.
- METHOD BY FEATURE SIZE (against the wavelength inside the material): much smaller = effective medium; similar and periodic = RCWA or Chandezon; random and shallow = layered rough-surface model; much larger = local flat stack; otherwise full-wave.
- KEY PAPER: Li, Granet, Plumey and Chandezon 1996, doi 10.1088/0963-9659/5/2/002.

## Tiles
- DEFAULT TILE: half the shortest wavelength in the test range. No standard was found for tile size.
- LARGEST TILE: the longest wavelength in the test range.
- WHY HALF: a pattern of period p reflects straight back where sin th = m lambda/(2p). Impossible for p < lambda/2.
- EDGES: relief fades to flat within one tile of a sharp edge or seam. Area between uses a mix of textured and flat reflection.

- SHARED TILE: patterns of different lengths get the shortest tile that holds whole repeats of each, or a message that none is practical.
- EVEN COAT: thickness measured square to the surface, by offsetting the relief below it.
- RANDOM ROUGH SURFACE: shallow relief with a Gaussian correlation. Power leaving the mirror direction is spread by the Kirchhoff series and added without phase.

## Shape editing
- SOLIDS: the CAD shape (OCP, OpenCascade) is the model. Triangles are remade from it for drawing and calculation, and are not saved. Built-in shapes are solids too.
- SOLIDS STAY SOLID through moving flat faces, rounding, extruding, deleting faces, joining, scaling and mirroring. Anything else turns them into a mesh, after a question.
- SYMMETRY: one mirror plane per model. Drawn shapes start with it on (y = 0). Edits are repeated on the other side.
- SYMMETRY TEST ON IMPORT: try the principal planes, settle the plane on the middle line of the outline, then compare the outlines of the two halves. Uneven share = largest gap / half the size across the plane. 5% or less: ask. The 5% is the user's; this way of measuring it is ours.
- MIRRORING: cut at the plane, keep the chosen half, reflect it, join. A CAD solid stays a solid.
- ROUNDING, CAD: exact fillets. ROUNDING, MESH: a prism with a circular side is cut away along each edge; corners take the shape a ball leaves.
- BEND WITHOUT STRETCHING: as-rigid-as-possible (Sorkine and Alexa 2007). Locked nodes and nodes outside the reach are fixed.
- EVEN MESH: split long edges, join short ones, flip to Delaunay. Sharp edges, seams and locked nodes stay.

## Bounces
- CORRECTED December 2026: before this, one ray that met a face almost edge-on could supply most of the echo. The faceted aircraft at 9.4 GHz read +15.1 dBsm and is -10.9 dBsm. Bounce results saved before then are wrong for any shape that is not convex. Recalculate them.
- GRAPHICS CARD: OpenCL, single precision, positions relative to the body. Agrees with the processor within 2%. Uses 12 times the rays.
- PATTERNED FACES: rays follow the mirror reflection and the side lobes of a repeating pattern. Side lobes run on the processor only. Swapping emitter and receiver gives the same echo (tested).

## Samples and search
- EPS AND MU FROM S11, S21: Nicolson-Ross-Weir, free space or waveguide. The number of whole wavelengths in the sample is the one whose group delay matches the measured delay. Unreliable where the sample is a whole number of half wavelengths thick.
- DESIGN SEARCH: tries every allowed order of layers, then differential evolution on thickness and sheet resistance. Random start with a fixed seed. Flat layers only.

## Mitigation report
- TOTAL: mean RCS of the same shape in bare metal, in dBsm, minus mean RCS with layers. Mean is taken in m^2, then converted.
- SHARES: Shapley value over two features per layer, material and geometry. Shares add up to the total.
- MATERIAL OFF: layer becomes air of equal thickness. GEOMETRY OFF: texture becomes flat.
- BODY SHAPE: reported separately, as the change between the first and current shape, both in bare metal.
- dB/m^2: not a correct unit for RCS. Use dBsm.

## Detection
- CALIBRATED SENSITIVITY: where power and noise are unknown, assume the published range is where a reference target is just detected. Reference RCS is an assumption (default 1 m^2) and is shown.
- RADAR: margin_dB = 40 log10(Rmax/R) + 10 log10(RCS/RCSref) - extra losses. R = sqrt(Rt Rr).
- SONAR: margin_dB = 40 log10(Rmax/R) + 2 a (Rmax - R) + TS - TSref.

## Terrain
- HEIGHTS: metres above sea level, sea surface at 0. One height map for land and seabed.
- STORAGE: flat ground and brush strokes as settings; imported maps as compressed heights.
- RIDGES: Deygout's method, at most three edges. v = h sqrt(2(d1+d2)/(lambda d1 d2)).
- GOOGLE EARTH: not allowed by its terms. See data/terrain/sources.csv.

## Waterproofing (sonar mode)
- RULE: the outermost layer must be rated waterproof, on every exposed face, edge and hole.
- ASSUMPTION: materials under the coating stay completely dry. Leaks are not modelled.
- PRESSURE STILL APPLIES: a coating does not protect foam, balsa or cardboard from being crushed.
- NYLON: absorbs some water, so it needs a coating.
- RATINGS: data/materials/coverage.csv, columns water_rating and outer_layer_in_sonar.

## Range limits
- RULE: published figure for a real system, plus 10%. Values in data/sensors/presets.csv.
- ACHIEVED RANGE: smallest of the preset limit, the horizon, and where the echo falls below noise.
- SCOPE: ground, ship and airborne radar. No satellites.
- 10% MORE RANGE: needs 1.1^4 = 1.46x the power.

## Windows, ports and intakes
- STORAGE: a model keeps its shape before any opening (bare) and a list of openings. The cut shape is made again from both after each change, so an opening can be edited or removed later.
- OUTLINE: drawn on a plane that touches the surface, then carried onto the surface along its own axis, so it may cross several faces.
- INTAKE RULE (changed December 2026): an intake may be covered or uncovered. Never refuse to calculate an uncovered one.
- UNCOVERED INTAKE: open metal duct with an engine face at its end. Bounces are followed inside. Default depth 4 x width is an assumption, not sourced.
- ENGINE FACE: flat plate 4 pi A^2 / lambda^2, less 15 dB. The 15 dB is from one X-band measurement (8.9 GHz) seen only as a search extract. Adjustable.
- CHECK, UNCOVERED: a round intake of 60 cm radius is within 6 dB of the published engine figures from 2 to 10 GHz (data/aircraft/intake_echoes.csv).
- CHECK, BOX RECESS: compared with the waveguide modes of the recess, worked out separately. Rays read up to about 3 dB high, because they leave out how waves spread at the mouth.
- DUCT LIMITS: ray methods lose accuracy in ducts deeper than about 3 widths with changing cross-section (van der Heul 2006). The program warns beyond that.
- F-117 GRID: 1.5 cm spacing is the user's figure and the default. A secondary source gives openings of 1.9 x 3.8 cm spaced 1.5 cm, so opening and spacing are separate settings. Cut-off: 10 GHz for 1.5 cm, 7.9 for 1.9 cm, 3.9 for 3.8 cm. Above it only absorption in the grid helps.
- GRID OF METAL BARS: mode matching between plane waves outside and waveguide modes in the cell. Matches Marcuvitz's formula for thin strips in the long-wave limit. No bars gives the open duct, and no openings gives the solid surface.
- GRID OF RESISTIVE BARS: lowest mode between resistive walls, slice by slice through the depth, so resistance may change from front to back.
- GRID, DEEP CELLS: a square cell of side a passes waves only above f = c/(2a). 15 mm gives 10 GHz. Below that the wave fades with depth as exp(-2 pi d sqrt((1/(2a))^2 - (f/c)^2)).
- BEHIND A GRID: the share of radar that gets through continues into the same duct as an uncovered intake, and passes the grid again on the way out.

## Cardboard and published patterns
- CORRUGATED BOARD: liners plus wavy paper, solved as a pattern. Flute height = typed thickness - liners (2 for single, 3 for double). Double uses a C and a B flute, sharing the height in the ratio 3.6 : 2.5.
- PAPER: 0.24 mm, worked out so that a C-flute board has the measured density, 139 of 696 kg/m3. Flat board (eps 1.93, tan 0.056) is taken as the paper.
- CHECK: calculated boards fall inside the measured permittivity range of 1.17 to 1.24.
- PATTERN PRESETS: data/textures/presets.csv holds the figures, rcsrange/presets.py makes the stacks. A stack remembers its preset, so the program says when it was changed, scaled, or used outside the tested range.
- PRESET AGREEMENT: the chamber pyramids meet their 40 dB rating. The iron-filled pyramids and honeycombs do NOT match their paper (-36, -8 and -10 dB at best against -50, -13 and -37), because the paper gives no material values and a similar rubber is used.
- SEALED HOLES: cylinders inside rubber with their own resonance, Leroy et al. 2009. Other holes sealed on all sides are not modelled.
- METAL RELIEF: solved as a strong conductor, about 0.1 of the reflected wave off in tests, and more near a quarter wavelength of depth. A sheet over relief is off by up to about 0.15.

## Echo graphs and heat map
- FULL SPHERE: emitter and receiver together. Coarse directions first, then finer near strong echoes. Says when lobes are narrower than the step.
- 3D SURFACE: radius = level in dB above a floor. Colour carries the same value. Depth peeling mixes the near and far sides.
- SIDE AND TOP GRAPHS: cuts at azimuth 0/180 and elevation 0, taken from their own fine sweep, not from the sphere.
- LIMIT, RADAR: -30 dBsm. No official figures exist. Public estimates: F-22 -40, F-35 -30, F-117 -25 to -30, B-2 -20 to -40, mostly nose-on and with no frequency stated.
- LIMIT, SONAR: 15 dB, from a tiled 1:15 BeTSSi model at 5 kHz (-8.1 dB) plus 20 log10(15) = 23.5 dB. That is 333 Hz at full size.
- LIMIT AND SIZE: a level in dB is for one size of object. Compare a small test model only after scaling: full size = model + 20 log10(scale), at frequency / scale.
- LOW ECHOES: at -30 to -40 dBsm the parts left out (creeping waves, coated edges, gaps) can be larger than the echo.
- HEAT MAP: each spot has a receiver as good as the emitter's own, pointed at the object. Uses the two-direction echo, air loss, hills and, for sound, bent paths. Equal to receivers in the simulation (tested). The emitter's own light on the ground is left out.

## Wind tunnel
Air only. Leaves out engine power, fuel, airflow inside ducts, heat damage, and anything in water. Openings are closed over.
- FILES: section.py (wing sections), wind.py (quick), flow.py (detailed), thrust.py, flight.py, tunnel.py (complete runs for the window).
- BODY AXES: x to the nose, y to the left, z up. Nose-up moment and left side force are positive.
- CHOICE: quick to Mach 0.7. Detailed covers Mach 0.1 to 2.3, and is the only choice above 0.7.
- WHY MACH 0.7: the simple correction 1/sqrt(1 - M^2) fails once air over the body reaches the speed of sound. Thick shapes get there earlier, so the quick method warns when its own result shows it.
- AIR: US Standard Atmosphere 1976, with a typed temperature offset.
- WING SECTION: vortex panels (Kuethe and Chow), boundary layer by Thwaites, Michel and Head, drag by Squire and Young, separation by Kirchhoff's flat-plate rule. Separation at a shape factor of 1.8, the low end of the usual 1.8 to 2.4.
- QUICK: potential panels with a trailing wake (Hess and Smith 1967; Katz and Plotkin 2001) on matched rows above and below, so a thin wing gets no false lift. Lift due to vortices over sharp edges swept more than 45 degrees: suction analogy (Polhamus 1966, 1971).
- QUICK, DRAG: from lift (wake), friction (flat-plate formula), and blunt areas (least certain), shown apart.
- DETAILED: compressible finite volumes without friction on a stretched Cartesian grid, with the body immersed in the cells (Mittal and Iaccarino 2005). HLLC fluxes (Toro 1994), second order with a limiter, explicit local time steps. Starts on two coarser grids.
- DETAILED, FRICTION: added afterwards from the quick method's formula. Stall and shock-induced separation are not shown.
- DETAILED, SYMMETRY: half the model when there is no sideslip and the model is symmetrical.
- DETAILED, SIZE: 72 bytes per cell. Quick 2.5, Normal 12 and Fine 40 million cells. 25 times fewer on the processor.
- DETAILED, STEPS: up to twice as many below Mach 0.6 and three times as many on the coarse grids, because lift builds up slowly there.
- WALL DIRECTION AT EDGES: a grid line that meets a sharp edge exactly uses the mean of both faces, and a line that only skims a surface is not blocked. Without these two rules an unswept wing had false lift of 0.02 at 0 degrees.
- NOT LATTICE BOLTZMANN: FluidX3D is limited to about Mach 0.3 and its license is non-commercial.
- STALL: 0.9 x the section's stall at a quarter of the span, corrected for aspect ratio. Sharp, swept edges: 25 degrees, the limit of the comparison below.
- SPEED PRESETS: approach Mach 0.23, cruise 0.85, engagement 1.2, cruise without afterburner 1.6, top 2.0. Chosen inside the ranges of data/aircraft/speeds.csv.
- CHOKED FLOW: mdot = A pt / sqrt(Tt) sqrt(g/R) ((g+1)/2)^(-(g+1)/(2(g-1))), g = ratio of specific heats. Total pressure and temperature, not static. Source: NASA Glenn.
- INTAKE FLOW: area open between the grid's bars x choked flow x pressure recovery. Recovery is typed, 97% unless changed. Above Mach 1 a normal shock is added.
- THRUST: the smaller of what intakes and outlets pass. F = mdot V + (p_exit - p0) A, less the drag of the air taken in. Added fuel mass is ignored. Bypass air is mixed into the main stream, or has a port of its own.
- EJECTOR: thrust gain from momentum and mass balance in a straight duct (Alperin and Wu 1983), reduced by a mixing efficiency. Tends to 2 for a large duct.
- HOVER NEAR THE GROUND: one-jet formula in Fig. 15 of NASA TM-102261, two-jet method in Fig. 10 of TM-102268. TM-102261 says the one-jet method underestimates the loss for most shapes tested.
- LEVEL FLIGHT: angle, control and thrust that balance lift, drag, weight and the moment about the centre of gravity. Above Mach 0.7 the forces come from a detailed curve and the controls from Mach 0.7.
- EDGE ECHO: each straight sharp edge by the same edge waves as the echo calculation, at its strongest within the chosen angle of the nose.
- ROUNDED LEADING EDGE: the larger of the sharp edge's echo and that of a cylinder, 2 pi r / lambda per metre squared. Least certain where the radius is near a sixth of the wavelength.

### Wind tunnel: comparison with measurements
| Case | Result | Source |
|---|---|---|
| NACA 0012, Re 6 million, Mach 0.15, rough surface | Lift up to 11% high to 10 degrees. Drag .0079 against .0081 at 0 degrees. Stall at about 14 degrees and 1.45 against 16 to 17 and 1.6 | Ladson, NASA TM 4074 |
| 65 degree delta, Mach 0.4, 4 to 25 degrees | Normal force reads high in both methods. Quick: by 8 to 24%, never more than 0.085. Detailed, 12 million cells: .163, .472 and 1.097 against .136, .423 and .941 at 4.2, 10.35 and 20.45 degrees, so 12 to 20% high. 30 million cells give .490 at 10.35 | NASA TM-4645 |
| ONERA M6, Mach 0.84, 3.06 degrees, 12 million cells | Lift .277. Mean error in pressure coefficient .08 to .10 above and .02 to .07 below. Both shock waves appear. 49 seconds | AGARD AR-138 |
| Wedge of 10 degrees, Mach 2 | Pressure .2523 against .2524, shock within 0.3 degrees | NACA 1135 equations |
| Quick against detailed, swept wing, 4 degrees | Lift within 4% at Mach 0.3 and 1% at 0.6 | |
| Quick against detailed, unswept wing, 4 degrees | Detailed 10% lower at Mach 0.3 and 6% lower at 0.6 | |
| Choked flow | Within 0.1% | NASA Glenn's worked figure |

## Testing
- HIDDEN RUNS: quiet.py runs a command on a separate Windows desktop. Its windows cannot appear or take the keyboard and mouse. Use it for pytest, main.py check and built programs.

## Validity limits
- PO and PTD: need features larger than about a wavelength.
- PTD coefficients: perfect conductors only. Coated and textured edges are approximate. Any emitter and receiver directions.
- SPHERE CHECK (tests/test_spheres.py, ka 25 to 67): metal, lossy and absorbing-coat spheres within 0.5 dB of Mie. Hard and soft spheres in water within 0.5 dB, absorbing fluid sphere within 1 dB of Anderson.
- CLEAR COATS: a 3 mm coat (eps 3 - 0.3j) on a 0.2 m metal ball swings from -4.8 to +2.0 dB around the program's value between 3 and 9 GHz. The cause is a wave guided around the ball, which the program leaves out. It warns when a coat is over 0.02 wavelengths thick and reflects over half the power.
- ROUNDED EDGES: sharp-edge PTD fails as the radius approaches a wavelength.
- DENSE BEM: 40,000 unknowns = about 26 GB, about 115 square wavelengths of surface.

## Decisions
- LANGUAGE: Python 3.12, with compiled or GPU kernels for slow loops.
- GPU: AMD RX 7900 XTX, so OpenCL. NVIDIA Warp and OptiX need CUDA on the GPU.
- LIBRARIES in use: PySide6, VTK (directly, not PyVista), trimesh, Manifold, embreex, tifffile, imagecodecs, lxml (3MF), OCP (CAD), PyOpenCL, SciPy. Reference solvers: tmm in use; Bempp-cl and openEMS planned.
- LICENSE: GPL-3.0.
- OPEN RCS: write our own; use it only to compare simple shapes. No license file as of December 2026, so no code reuse.
- OPEN RCS DEFECT: reflCoeffMultiLayers (free-standing) takes phase from the real part of eps and mu, so absorption inside layers is missing. Found by reading the code at commit b41dad3; not tested by running it.
- LOWOBSERVABLES.JL: MIT licensed PO + PTD in Julia, conductors only. Useful to study for edge waves. https://github.com/el-oso/LowObservables.jl

