# Roadmap

Everything listed here is unfinished. Finished features are removed, so what the program does today is in [README.md](README.md). Where each unfinished feature will go in the window is in [UI.md](UI.md), and the equations are in [docs/PROGRAM_NOTES.md](docs/PROGRAM_NOTES.md).

Where part of a feature exists, the line says what works now. Sections are not in order of priority. The new flight features depend on each other, so build them in this order:

1. Airflow accuracy, the first four items of [section 10](#10-wind-tunnel). The forces feed everything after it.
2. Finish the control surfaces, then thrust needed to stay level ([section 11](#11-control-surfaces-and-flight-control))
3. Lift, thrust and turbulence on the model ([section 10](#10-wind-tunnel)). Turbulence waits for the friction model.
4. Splines and the flight plan, then the step-by-step run, then the timeline ([section 6](#6-flight-path-and-timeline))
5. Flight control ([section 11](#11-control-surfaces-and-flight-control)), which needs the path and the control surfaces
6. Sensor models ([section 5](#5-radar-range-and-sensors)). These need nothing from the steps above, so they can be built at any time.

**Version 0.1.2 focus:** airflow and stability without engine thrust; an explicit uniform-density centre-of-gravity default; clearer separation of thrusters and residual exhaust; more reliable shape editing and undo; terrain and tile workflow improvements; and faster, animated wind-tunnel results. The requested work is marked **0.1.2** below.

**Contents**

- [1. Shape editing and import](#1-shape-editing-and-import)
- [2. Windows, thrust ports and intakes](#2-windows-thrust-ports-and-intakes)
- [3. Layers and textures](#3-layers-and-textures)
- [4. Radar calculation](#4-radar-calculation)
- [5. Radar range and sensors](#5-radar-range-and-sensors)
- [6. Flight path and timeline](#6-flight-path-and-timeline)
- [7. Sonar](#7-sonar)
- [8. Heat and infrared](#8-heat-and-infrared)
- [9. Metamaterials and design search](#9-metamaterials-and-design-search)
- [10. Wind tunnel](#10-wind-tunnel)
- [11. Control surfaces and flight control](#11-control-surfaces-and-flight-control)
- [12. Measurement and release](#12-measurement-and-release)
- [13. Missing material data](#13-missing-material-data)
- [14. Checks not yet done](#14-checks-not-yet-done)
- [15. Libraries for this work](#15-libraries-for-this-work)

## 1. Shape editing and import

**Model editing — 0.1.2**

- [ ] **0.1.2:** Separate import and symmetry controls from a model-manipulation tab for faces and nodes. Make face merging the prominent operation, and keep import-only controls off the manipulation tab after import.
- [ ] **0.1.2:** Draw a seam to divide adjacent faces (including facets within a chosen tolerance), then flatten each resulting section onto its own plane. Offer a smooth option as well.
- [ ] **0.1.2:** Keep lasso selections attached to the selected surface so zooming, panning or revolving the camera does not change the selected area.
- [ ] **0.1.2:** Complete undo and redo for model manipulation and moves, including Ctrl+Z and Ctrl+Y.
- [ ] **0.1.2:** When deleting faces, close the resulting hole with the minimum number of triangles needed.

**Import**

- [ ] Wrap a mesh that has large missing areas. *Now: every hole gets a flat or a pointed lid, whatever its size, and the widest one is shown.*
- [ ] Name an aircraft's front after an import. *Now: the +x side is the front until you choose another.*
- [ ] Colours and materials of 3MF files. *Now: only the shape and its size are read.*
- [ ] Choose the edge-wave method from radius ÷ wavelength. Sharp-edge theory stops being valid as the radius approaches a wavelength. *Now: a warning when a curve's radius is below a wavelength.*

## 2. Windows, thrust ports and intakes

- [ ] **0.1.2:** Treat intake covers as intakes in airflow and engine-flow calculations.
- [ ] Coatings on the bars of an intake grid. *Now: bars are bare metal, or resistive with a resistance that changes through the depth.*
- [ ] F-117 grid depth. *Now: the preset has the 1.5 cm spacing. Its 1 mm bars and 30 mm depth are assumptions, because no source gives them.*
- [ ] See-through shells: the delay in the sheets, the echo of their far walls, and bounces between shell and contents. *Now: parts inside a cardboard or similar shell echo, less the loss on both ways.*
- [ ] A measured echo of a cardboard or foam drone to compare with. *None was found.*
- [ ] Follow radar that passes through a window into the body. *Now: what lies behind is metal, an absorber, or open with no echo from inside, with a note.*

**Done when:** an open box-shaped recess matches a published result. *Now: it matches an independent calculation from waveguide modes to within about 3 dB, and reads high.*

## 3. Layers and textures

- [ ] **0.1.2:** Keep tile edits local until Apply; applying updates the complete layer stack at once. Mirror edits on an edge to the opposite edge so repeated tiles join smoothly.
- [ ] Presets that are still missing, with the reason for each in [presets.csv](data/textures/presets.csv):
  - Cut-off pyramids of iron alloy in PLA: no material values
  - Chamber wedges: no spacing
  - Plain rubber tile for scale models: no loss figure
  - Alberich tile: no hole sizes. Holes sealed inside a layer can already be calculated
- [ ] Bring the iron-filled pyramid and honeycomb presets to within 5 dB of their published results. *Now: they use a similar iron-filled rubber, because the paper gives no values for its own material, and the program says so.*
- [ ] Relief on metal closer than about 0.1 of the reflected wave
- [ ] Side lobes of a pattern in multiple bounces on the graphics card. *Now: the processor does it, which is slower.*

**Done when:** a two-layer textured tile matches openEMS within an agreed tolerance, and each preset comes within 5 dB of its published result over its tested range.

## 4. Radar calculation

- [ ] Johansen's correction for finite-length strips on flat faces
- [ ] Coated edges, using impedance-wedge coefficients. *Now: approximated and labelled.*
- [ ] Creeping waves and surface travelling waves. *Now: left out. The largest error found was 5 dB, at single frequencies on a ball with a 3 mm low-loss coat. Coats that absorb, and bare metal, are within 0.5 dB.*

## 5. Radar range and sensors

- [ ] **0.1.2:** Keep placing the selected range object until the user chooses a different object type.
- [ ] **0.1.2:** Let terrain downloads run while the wind tunnel is calculating, without making terrain editing unresponsive.
- [ ] **0.1.2:** Before replacing terrain, offer to save the current map. Allow larger downloads spanning multiple grid squares; retain fetch-by-position settings and default the width to the full map surface.
- [ ] Spinning parts of an object, such as rotor blades. *Now: whole objects spin, with their Doppler spread.*
- [ ] Time for a defence to aim, fire and for its missile to fly there. *Now: an alert is answered at once, the worst case for the aircraft.*
- [ ] Weapons firing together, or running out. *Now: each stands alone.*
- [ ] Ground echo by terrain type, which can hide a target. Needs measured data: Billingsley and Larrabee 1991 for land

**Sensor models.** *Now: one simple marker for each kind, with no base. Defences have one marker for all classes.*

| Sensor | On land | On water |
|---|---|---|
| Radar (active) | Dish | Dish on a small boat |
| Receiver (passive) | Antenna | Antenna on a buoy |

- [ ] The four models above. The kind of site under the sensor picks the land or water version. Sonar keeps its marker.
- [ ] A square base for land sensors. Its sides rise from the ground, whatever its slope, until the top is a full level square, and the dish or antenna stands on that. The sensor's height is measured from the top of the base.

**Done when:** a base stands level on a 30 degree slope.

## 6. Flight path and timeline

For aircraft and radar. Sonar is left out.

**Path**

- [ ] Smooth curves through the waypoints, with handles to shape them. *Now: straight legs with sharp corners.*
- [ ] A full flight plan: speed, height and, where wanted, a hover time at each waypoint, with take-off and landing
- [ ] Bank and pitch that follow from the path: bank from speed and turn radius, pitch from climb and the angle of attack needed. *Now: the aircraft stays level in a turn, so its echo there is wrong.*
- [ ] Mark the parts that cannot be flown by turn and by bank as well. *Now: by speed and climb only.*
- [ ] Let the other simulations use the same path: Doppler, heat map, and the forces in section 11
- [ ] A grid that grows to hold the whole path and every ring. *Now: it covers the longest range limit and the starting positions, so a long path can leave it.*

**Step-by-step run**

- [ ] Calculate only the present moment as the aircraft flies, and keep each finished step. *Now: the whole path is calculated before playback.*
- [ ] Keep, for each step: position, attitude, the echo toward every sensor, the state of every sensor, port thrusts and control-surface angles
- [ ] Draw the flown part of the path coloured by echo. Holding the pointer over a point shows the echo there toward each sensor, and the time.
- [ ] Changing the path ahead keeps the part already flown. Changing the model, its layers or a sensor clears it.

**Timeline**

- [ ] Time of flight on a timeline with a handle to drag. Behind the aircraft it shows the kept results. Ahead it shows the planned position, marked "not calculated yet". *Now: a slider and detection strips over a finished run.*
- [ ] Markers for: entering and leaving each ring, detected and lost, spikes in the echo, and control surfaces moving. Each has its own shape, a name and the sensor concerned, and jumps to that moment when clicked.
- [ ] What counts as a spike: 10 dB above the middle value of the path so far, adjustable

**Done when:** a step-by-step run gives the same echoes and detections as the present full run on the same path, a banked turn matches the textbook bank angle, and dragging over 10,000 kept steps stays smooth.

## 7. Sonar

**Target**
- [ ] Textured layers: include scattering between neighbouring points. *Now: each point is treated as flat, which suits gentle relief only.*
- [ ] Edge waves for real materials. *Now: exact for ideally hard and soft surfaces, approximate otherwise, with a warning.*
- [ ] Internal resonances of shells and solid objects

**Depth**
- [ ] Use pressure-dependent properties where data exists

**Water**
- [ ] Seabed echo by type. Needs measured data: Chotiros 2006. *Now: the loss at each seabed bounce is a typed value.*

**Done when:** elastic spheres match Faran 1951, and results agree with published BeTSSi benchmark cases. Hard, soft and absorbing fluid spheres already match the exact solutions.

## 8. Heat and infrared

- [ ] Heat spreading sideways along the model. *Now: heat moves through the stack only.*

**Fast flight.** *Now: friction by surface finish and skin temperature, heat soaking in along the path, growth of skin and layers, seven kinds of failure with time, speed and temperature, and the echo of the warm, grown model.*

- [ ] Peak heat at a sharp nose or leading edge. *Now: the temperature there is right for long flight, but the rate of warming comes from a flat plate at the nearest distance calculated, 1% of the length.*
- [ ] Smooth (laminar) air near the nose, which warms the skin less. *Now: turbulent from the nose on, the hotter case.*
- [ ] Air that speeds up and slows down over the body, from the airflow result. *Now: the speed and pressure of the free air are used everywhere.*
- [ ] Each part of the body growing with its own temperature, and bending where one side is warmer. *Now: the whole model grows evenly, by its average.*
- [ ] Suction of the air on the layers, which can pull them off. *Now: only the stress from uneven growth is checked. The aircraft's own structure is taken to hold.*
- [ ] Slow stretching (creep) and weakening over many flights
- [ ] Check of the friction formulas against measurements above Mach 1 (NASA TN D-5089, NACA TN 4299). *Now: compared with one formula only.*

**Done when:** the skin temperature along a flight matches a published flight or wind-tunnel measurement within 10%.

## 9. Metamaterials and design search

- [ ] Layers that differ by direction (4×4 matrix), for wood grain and carbon fibre
- [ ] Calculate a metamaterial from its metal pattern. *Now: its ε and μ come from imported S-parameters or typed values.*

**Done when:** the Landy absorber's published peak near 11.5 GHz is reproduced.

## 10. Wind tunnel

Air only, with no sonar, from a hover to Mach 2.3. Engine power, fuel and airflow inside the ducts are left out on purpose.

**0.1.2 airflow and performance**

- [ ] **0.1.2:** Provide an aerodynamic-only analysis that reports airflow forces and stability without requiring or including engine thrust.
- [ ] **0.1.2:** Draw animated airflow lines from the calculated wind field.
- [ ] **0.1.2:** Profile Quick and Fine runs, GPU use, and terrain interaction while a run is active; optimize measured bottlenecks. Consider an optional compiled backend (including Rust) only if benchmarks show it is worthwhile.

**Accuracy.** How our methods differ from other programs, with the tests behind each item, is in [PROGRAM_NOTES.md](docs/PROGRAM_NOTES.md#wind-tunnel-how-other-programs-differ). Largest effect first.

- [ ] Detailed method: correct the pressure at curved walls (Dadone and Grossman 1994). *Now: the wall acts as a flat mirror. On a NACA 0012 section this costs 4 to 9% of the lift, depending on cell size. It is the likely main reason unswept wings read low, but the fix has been tried in 2D only.*
- [ ] Detailed method: move the outer boundary further out, or give it the aircraft's own circulation (Thomas and Salas 1986). *Now: 12 body lengths away. It costs another 3 to 4% of the lift on the same section.*
- [ ] Lift lost to friction along the whole span, and in the detailed method. *Now: the quick method takes it from one section, at a quarter of the span. The detailed method leaves it out and says so: on a section that is 13 to 19% too much lift, hidden today by the two errors above.*
- [ ] Wing section: solve the air and its boundary layer together, with the wake included, as XFOIL does. *Now: they take turns, and the wake is left out. Lift is 5 to 11% high, and above 8 degrees the two often do not settle, so friction's effect on lift is dropped.*
- [ ] Detailed method: friction from a turbulence model (Spalart and Allmaras) with a wall formula, as in Berger and Aftosmis 2012. *Now: the quick method's formulas. Without it, stall and shock-induced separation are not shown. It is also the likely cure for the 65 degree delta wing, where the extra lift sits at the trailing edge.*
- [ ] Tunnel turbulence as an input that moves the point where smooth flow ends. *Now: one fixed formula (Michel), or a rough strip.*
- [ ] Finer cells only where the air changes fast. *Now: fine cells fill a whole box around the model.*
- [ ] Use the normal force printed in NASA TM-4645 (Appendix D, run 84) in place of the figures read from its graph. They agree within 0.003.
- [ ] Upright fins in the quick method. *Now: partly left out, with a note. The detailed method includes them.*
- [ ] Lift gained where more than two jets meet in a hover. *Now: the two-jet formula, or the one-jet formula for every other number.*
- [ ] Check the hover formulas against the measured points in NASA TM-102261 and TM-102268. *Now: the formulas are used as printed.*
- [ ] Runs on the processor with as many cells as on the graphics card. *Now: 25 times fewer, which is too coarse for thin wings.*

**Lift, thrust and turbulence on the model.** *Now: pressure in colour, airflow lines, and one arrow each for the whole air force and each port's thrust.*

- [ ] **Lift** in colour: the upward force on each part of the surface, with a curve of lift along the span. Parts that push down are marked.
- [ ] **Forward force and drag** in colour: which parts of the surface pull the model forward and which hold it back
- [ ] **Thrust** at each port: an arrow with its direction and size, beside the most that port can give
- [ ] **Turbulence** in colour: smooth, turbulent, or broken away from the surface, each with its own pattern. The wing-section boundary layer supplies this first, and the turbulence model replaces it later.
- [ ] **Vortices** in the air around the model, found with the Q-criterion (Hunt, Wray and Moin 1988). Detailed method only

**Done when:**

- In 2D without friction, the NACA 0012 at 4 degrees is within 2% of the panel method's lift at Mach 0.3 and 0.6, gets closer as the cells get finer, and has less than 0.001 of false drag.
- The NACA 0012 with friction is within 3% of Ladson's lift up to 10 degrees, and stalls within 1 degree.
- The 65 degree delta wing is within 10% of the NASA figures. NASA's own uncertainty there is 0.012.
- The two methods agree within 5% at Mach 0.3 to 0.6 on every wing tested.
- The lift lost in a hover matches the NASA measurements.
- The lift shown on the model adds up to the total lift.

## 11. Control surfaces and flight control

**0.1.2 mass properties and flow outlets**

- [ ] **0.1.2:** Unless the user sets a centre of gravity, calculate it assuming uniform density by volume. Show clearly whether the displayed value is the default or a user-adjusted value.
- [ ] **0.1.2:** Separate controllable thrusters from residual exhaust. Thrusters direct or vary exit flow to add or remove lift; the exhaust outlet carries intake flow not routed through thrusters.
- [ ] **0.1.2:** Show thrust and exhaust directions separately, and highlight the specific thruster when its settings are edited.

**Control surfaces.** *Now: faces marked in the Model tab become a control surface, with their front edge as the hinge. Both airflow methods and the echo turn them, and the saved model stays as it is.*

- [ ] Finish testing them. *Now: the hinge, the turned shape and the quick method have passed. The echo, saving, the cut openings, the detailed method and the window have not been run.*
- [ ] Reduce the effect of large angles in the quick method by a measured factor (Olson 2015, Fig. 3). *Now: the full ideal effect, with a note.*
- [ ] Above Mach 0.7, the balance of the aircraft uses the detailed effect. *Now: it is taken from Mach 0.7.*
- [ ] Turn surfaces in the graph of what each face adds to the echo. *Now: drawn straight there, with a note.*
- [ ] Turn the typed strips of older projects in the detailed method. *Now: they still open and work in the quick method only.*

**Thrust needed to stay level**

- [ ] The thrust each port must give to hold the aircraft steady, in a hover and in flight: force, share of its maximum, air flow, and direction. *Now: the share for each port in a hover, with fixed directions.*
- [ ] Limits on it:
  - each port passes no more than its diameter allows (choked flow)
  - all ports together pass no more air than the intakes take in
  - air sent to the lower ducts is taken from the main exhaust
  - each port turns only as far as its typed limit
- [ ] Lower ducts may use anything from nothing to their full flow to turn and steady the aircraft
- [ ] When the limits cannot be met, say which one stops it and how much is missing

**Flight control (IFCS)**

- [ ] The turning force needed at each step, from the path in section 6. This needs the aircraft's resistance to turning, which is typed or estimated from its shape and mass, and labelled when estimated.
- [ ] Share it out in this order:
  1. Pitch and yaw from turning the jets
  2. Pitch and yaw from uneven thrust between ports
  3. Control surfaces, only for what the first two cannot supply
- [ ] Show which of these is in use, and how much of each is left
- [ ] Use the angles chosen here for the echo at each step, so an extreme turn shows its higher echo

**Done when:** a sketched flap matches the measured lift of a plain flap in NACA report 661 within 10%, the echo of a turned surface matches the same shape modelled with it turned within 1 dB, the port thrusts add up to zero left-over force and turning, air out never exceeds air in, and no control surface moves while the jets can do the job.

## 12. Measurement and release

- [ ] Windows installer. Needs an installer builder such as Inno Setup, which is not on the development PC

## 13. Missing material data

Never fill a gap with a guess. Sources to try are in [coverage.csv](data/materials/coverage.csv), [docs/REFERENCES.md](docs/REFERENCES.md) and [docs/SOURCES.md](docs/SOURCES.md).

**Radar**

| Status | Materials |
|---|---|
| Nothing found yet | Papier-mâché, hickory, polyurethane, solid silicon carbide and boron carbide, reinforced concrete, indium tin oxide window film, and the resistance of gold film on a real canopy |
| Needs conductivity | Steel, stainless steel, brass and galvanized steel by alloy, with permeability for steel. Graphite by grade |
| Source known, values not entered | Paper, balsa, iron, graphene, polycarbonate, polypropylene, HDPE, expanded polystyrene, polyester resin, 3D-printed plastics, rubbers, ferrites |
| Similar material used instead | Birch plywood, white oak, tempered glass |
| Incomplete | Laminated-glass film (PVB) and aramid honeycomb: no loss figure. Porcelain and mullite: 1 MHz only. Cardboard: 0.5 to 3 GHz only, and held at its 3 GHz value above that, with a warning. Carbon fibre and silicon carbide fibre: near 10 GHz only |

- [ ] Any share of powder in an absorber, between the shares measured. *Now: black iron oxide at 27 and 60%, and carbonyl iron at 50, 60 and 70%, as separate materials.*
- [ ] Measured values for carbonyl iron in epoxy and black iron oxide in silicone. *Now: estimated from the version in the other binder.*
- [ ] Silicone versions of the carbon nanotube epoxy and of the glass and quartz laminates. *Now: epoxy or cyanate only. The nanotubes form a conducting network that the estimate for powders does not cover.*
- [ ] Absorbers known or suspected on stealth aircraft that still have no values: ferrites, carbon-coated honeycomb, silver-filled polyurethane, and the F-117 sheets. The list, with how sure each one is, is in [stealth_use.csv](data/materials/stealth_use.csv)
- [ ] Moisture as an input for wood, paper and cardboard. *Now: dry and moist samples are separate materials.*

**Heat and strength.** What each material lacks is shown in the window, and a stack with a gap is never called safe.

| Material | Missing |
|---|---|
| Rexolite, floor, wall and roof tiles, plywood, chipboard, plasterboard, PVB, silicon carbide fibre, nanotube epoxy, carbon foam, black iron oxide in epoxy, tile rubber | Everything |
| Pine and mahogany | Everything. *The other woods have values* |
| Materials named "(ITU)", except concrete | Everything. Each stands for a whole class, so use the named brick, marble or wood instead |
| Cardboard | Expansion, strength, highest temperature. Corrugated: everything |
| Granite, marble, red brick | Highest temperature |
| Carbon fibre IM7/977-3 | Expansion, stiffness, strength, heat. *Now: temperature limits only* |
| Carbonyl iron and black iron oxide in silicone | Expansion, stiffness, heat. *Now: strength and limit of a similar sheet* |
| Carbonyl iron in epoxy | Expansion, stiffness, strength, heat. *Now: the temperature limit of the bare epoxy* |
| E-glass, quartz and cyanate laminates, their resins, aramid honeycomb | Strength and stiffness. Expansion and heat for all but E-glass |
| Nylon, PVC, porcelain, solid gold | One of density, heat capacity and conductivity, so heat soaking in cannot be followed |
| Alumina 96%, zirconia, LE101 ceramic | Highest temperature |
| Titanium A-110AT | Strength above 21 °C |
| Most other metals, plastics, ceramics, glass, wood and stone | Stiffness and strength above room temperature |

- [ ] Data sheets found but not opened: Toray BT250E-1 and EX-1522 (the site refused the download), DTIC AD0813758 (7039)
- [ ] A glue for skins hotter than 260 °C, and the peeling energy of glues when hot or cold. *Now: two glues, each with one figure from a test at room temperature.*
- [ ] The glue as a thin layer of its own in the echo. *Now: left out, because neither maker gives radar values.*
- [ ] A measurement of the roughness of pumice. *Now: a guess.*
- [ ] Permittivity and loss when hot. *Now: alumina only, to 400 °C. Every other layer keeps its cold values.*
- [ ] Check [finishes.csv](data/aircraft/finishes.csv) against the page of the Missile DATCOM manual. *Now: read through a search result.*

**Infrared**
- [ ] Emissivity for anything other than wood panels and window glass. Without it the skin is taken to lose no heat by glowing, the hotter case

**Sound**
- [ ] Density, compression and shear wave speeds, and absorption. Only one tile rubber has any, so other layers have no effect on sonar until values are typed in. Try Selfridge 1985 first. The tables found online list compression speed without shear speed or density
- [ ] Change with temperature and pressure, above all for rubbers, plastics and foams
- [ ] Pressure at which each material crushes. The program warns once a value is typed in
- [ ] Check the water ratings against product data. They are starting assumptions, and sonar refuses to run on an outer layer that is not rated waterproof

## 14. Checks not yet done

| Check | Compare with |
|---|---|
| Flat plate at wide angles | Full-wave solution in Bempp-cl |
| Wedge | Sommerfeld and Macdonald exact solutions |
| Corner reflectors | Baldauf 1991 measurements. *Now: peak formulas only* |
| NASA almond, ogive, double ogive, cone-sphere | Woo 1993 measurements |
| Simple shapes | Open RCS and POFACETS, same inputs |
| Textured tiles | openEMS |
| Landy absorber | Landy 2008 |
| Elastic spheres in water | Faran 1951, Foote 1982 |
| Submarine-shaped target | BeTSSi benchmark |
| Coated and textured surfaces | Published measurements |
| Seawater equations | The original papers. Coefficients were entered from memory |
| Intake grids | Whitbourn and Compton 1985 |
| Box-shaped recess | A published cavity measurement |
| Uncovered intakes with an S shape, and off the nose | Chung and Tuan 2021; Wong 2006 |
| Cambered and thick wing sections | NACA report 824 |
| Detailed method without friction, in 3D after the wall fix | The quick method, and a published Euler solution |
| Plain flaps | NACA report 661 |
| Lift, drag and stall of a section | XFOIL, same inputs |
| Skin temperature in fast flight | A published flight or wind-tunnel measurement |
| Friction above Mach 1, smooth and rough | NASA TN D-5089, NACA TN 4299 |
| Delta wing above Mach 0.4 | NASA TM-4645 |
| Lift lost in hover | NASA TM-102261 and TM-102268 |
| Compiled program | A PC other than the development one |

## 15. Libraries for this work

| Job | Library | License |
|---|---|---|
| Full-wave surface reference, also for sound in fluids | [Bempp-cl](https://github.com/bempp/bempp-cl) | MIT |
| Solid shapes, sketches and outlines | [OCP](https://github.com/CadQuery/OCP), already in use | Apache-2.0 |
| Wing-section reference | [XFOIL](https://web.mit.edu/drela/Public/web/xfoil/) | GPL |
| Full-wave volume reference | [openEMS](https://github.com/thliebig/openEMS) | GPL-3.0 |
| Sound in elastic solids, reference | Not chosen | |
