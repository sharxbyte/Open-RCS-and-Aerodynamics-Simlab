# Roadmap

Everything listed here is unfinished. Finished features are removed, so what the program does today is in [README.md](README.md). Where each unfinished feature will go in the window is in [UI.md](UI.md), and the equations are in [docs/PROGRAM_NOTES.md](docs/PROGRAM_NOTES.md).

Where part of a feature exists, the line says what works now. Sections are not in order of priority.

- [1. Shape editing and import](#1-shape-editing-and-import)
- [2. Windows, thrust ports and intakes](#2-windows-thrust-ports-and-intakes)
- [3. Layers and textures](#3-layers-and-textures)
- [4. Radar calculation](#4-radar-calculation)
- [5. Radar range and motion](#5-radar-range-and-motion)
- [6. Sonar](#6-sonar)
- [7. Heat and infrared](#7-heat-and-infrared)
- [8. Metamaterials and design search](#8-metamaterials-and-design-search)
- [9. Wind tunnel](#9-wind-tunnel)
- [10. Measurement and release](#10-measurement-and-release)
- [11. Missing material data](#11-missing-material-data)
- [12. Checks not yet done](#12-checks-not-yet-done)
- [13. To decide](#13-to-decide)

## 1. Shape editing and import

- [ ] Choose the edge-wave method from radius ÷ wavelength. Sharp-edge theory stops being valid as the radius approaches a wavelength. *Now: a warning when a curve's radius is below a wavelength.*

## 2. Windows, thrust ports and intakes

- [ ] Coatings on the bars of an intake grid. *Now: bars are bare metal, or resistive with a resistance that changes through the depth.*
- [ ] F-117 grid depth. *Now: the preset has the 1.5 cm spacing. Its 1 mm bars and 30 mm depth are assumptions, because no source gives them.*
- [ ] Follow radar that passes through a window into the body. *Now: what lies behind is metal, an absorber, or open with no echo from inside, with a note.*

**Done when:** an open box-shaped recess matches a published result. *Now: it matches an independent calculation from waveguide modes to within about 3 dB, and reads high.*

## 3. Layers and textures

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

## 5. Radar range and motion

- [ ] Spinning parts of an object, such as rotor blades. *Now: whole objects spin, with their Doppler spread.*
- [ ] Ground echo by terrain type, which can hide a target. Needs measured data: Billingsley and Larrabee 1991 for land

## 6. Sonar

**Target**
- [ ] Textured layers: include scattering between neighbouring points. *Now: each point is treated as flat, which suits gentle relief only.*
- [ ] Edge waves for real materials. *Now: exact for ideally hard and soft surfaces, approximate otherwise, with a warning.*
- [ ] Internal resonances of shells and solid objects

**Depth**
- [ ] Use pressure-dependent properties where data exists

**Water**
- [ ] Seabed echo by type. Needs measured data: Chotiros 2006. *Now: the loss at each seabed bounce is a typed value.*

**Done when:** elastic spheres match Faran 1951, and results agree with published BeTSSi benchmark cases. Hard, soft and absorbing fluid spheres already match the exact solutions.

## 7. Heat and infrared

- [ ] Heat spreading sideways along the model. *Now: heat moves through the stack only.*

## 8. Metamaterials and design search

- [ ] Layers that differ by direction (4×4 matrix), for wood grain and carbon fibre
- [ ] Calculate a metamaterial from its metal pattern. *Now: its ε and μ come from imported S-parameters or typed values.*

**Done when:** the Landy absorber's published peak near 11.5 GHz is reproduced.

## 9. Wind tunnel

Air only, with no sonar, from a hover to Mach 2.3. Engine power, fuel and airflow inside the ducts are left out on purpose.

- [ ] Friction from a turbulence model in the detailed method. *Now: the quick method's formulas. Without it, stall and shock-induced separation are not shown.*
- [ ] Control surfaces in the detailed method. *Now: drawn straight, with a note. Above Mach 0.7 their effect is taken from Mach 0.7.*
- [ ] Upright fins in the quick method. *Now: partly left out, with a note. The detailed method includes them.*
- [ ] Lift gained where more than two jets meet in a hover. *Now: the two-jet formula, or the one-jet formula for every other number.*
- [ ] Check the hover formulas against the measured points in NASA TM-102261 and TM-102268. *Now: the formulas are used as printed.*
- [ ] Find why the normal force of the 65° delta wing reads high. *Now: 12 to 20% above NASA TM-4645 in the detailed method and 8 to 24% in the quick one. The two methods agree with each other.*
- [ ] Lift of an unswept wing in the detailed method at low speed. *Now: 10% below the quick method at Mach 0.3 and 6% below at Mach 0.6.*
- [ ] Runs on the processor with as many cells as on the graphics card. *Now: 25 times fewer, which is too coarse for thin wings.*

**Done when:** the 65° delta wing is within 10% of the NASA figures, the two methods agree within 5% at Mach 0.3 to 0.6 on every wing tested, and the lift lost in a hover matches the NASA measurements.

## 10. Measurement and release

- [ ] Windows installer. Needs an installer builder such as Inno Setup, which is not on the development PC

## 11. Missing material data

Never fill a gap with a guess. Sources to try are in [coverage.csv](data/materials/coverage.csv), [docs/REFERENCES.md](docs/REFERENCES.md) and [docs/SOURCES.md](docs/SOURCES.md).

**Radar**

| Status | Materials |
|---|---|
| Nothing found yet | Papier-mâché, hickory, polyurethane, solid silicon carbide and boron carbide, reinforced concrete, gold and indium tin oxide window films |
| Needs conductivity | Steel, stainless steel, brass and galvanized steel by alloy, with permeability for steel. Graphite by grade |
| Source known, values not entered | Paper, balsa, iron, graphene, polycarbonate, polypropylene, HDPE, expanded polystyrene, polyester resin, 3D-printed plastics, rubbers, ferrites |
| Similar material used instead | Birch plywood, white oak, tempered glass |
| Incomplete | Laminated-glass film (PVB) and aramid honeycomb: no loss figure. Porcelain and mullite: 1 MHz only. Cardboard: 0.5 to 3 GHz only. Carbon fibre and silicon carbide fibre: near 10 GHz only |

- [ ] Thin metal film on a window, set by its resistance per square. *Now: solid gold only. A film conducts worse than solid gold.*
- [ ] Any share of powder in an absorber, between the shares measured. *Now: black iron oxide at 27 and 60%, and carbonyl iron at 50, 60 and 70%, as separate materials.*
- [ ] Absorbers known or suspected on stealth aircraft that still have no values: ferrites, carbon-coated honeycomb, silver-filled polyurethane, and the F-117 sheets. The list, with how sure each one is, is in [stealth_use.csv](data/materials/stealth_use.csv)
- [ ] Moisture as an input for wood, paper and cardboard. *Now: dry and moist samples are separate materials.*

**Infrared**
- [ ] Emissivity for anything other than wood panels. Those are the only values entered

**Sound**
- [ ] Density, compression and shear wave speeds, and absorption. Only one tile rubber has any, so other layers have no effect on sonar until values are typed in. Try Selfridge 1985 first. The tables found online list compression speed without shear speed or density
- [ ] Change with temperature and pressure, above all for rubbers, plastics and foams
- [ ] Pressure at which each material crushes. The program warns once a value is typed in
- [ ] Check the water ratings against product data. They are starting assumptions

## 12. Checks not yet done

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
| Coated and textured samples | Bench measurement |
| Seawater equations | The original papers. Coefficients were entered from memory |
| Intake grids | Whitbourn and Compton 1985 |
| Box-shaped recess | A published cavity measurement |
| Uncovered intakes with an S shape, and off the nose | Chung and Tuan 2021; Wong 2006 |
| Cambered and thick wing sections | NACA report 824 |
| Delta wing above Mach 0.4 | NASA TM-4645 |
| Lift lost in hover | NASA TM-102261 and TM-102268 |
| Compiled program | A PC other than the development one |

## 13. To decide

- [ ] Will there be physical test samples, and a way to measure them?
- [ ] Should a calculation refuse to run when a surface is not waterproof? *Now: unsuitable materials are hidden for the outer layer, and a project that still has one runs with a warning.*

**Libraries planned for this work**

| Job | Library | License |
|---|---|---|
| Full-wave surface reference, also for sound in fluids | [Bempp-cl](https://github.com/bempp/bempp-cl) | MIT |
| Solid shapes, sketches and outlines | [OCP](https://github.com/CadQuery/OCP), already in use | Apache-2.0 |
| Wing-section reference | [XFOIL](https://web.mit.edu/drela/Public/web/xfoil/) | GPL |
| Full-wave volume reference | [openEMS](https://github.com/thliebig/openEMS) | GPL-3.0 |
| Sound in elastic solids, reference | Not chosen | |
