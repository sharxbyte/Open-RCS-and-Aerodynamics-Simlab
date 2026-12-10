# Data notes

What the saved tables contain, how far each was checked, and known problems. All files are UTF-8 CSV with a header row. An empty cell means unknown, never zero.

## Files
- data/INDEX.md: list of every table and its columns.
- data/materials/radar_permittivity.csv: 105 values. 47 measured at 0.71-10 GHz from NIST TN 1536; the rest are glass, concrete, ceramics, PVB, cardboard, radome laminates, resins, honeycomb, silicon carbide fibre and carbon nanotubes, from makers and papers.
- data/materials/conductors.csv: pure metals, aerospace alloys and carbon fibre laminate, as conductivity. heat_k is at the same temperature.
- data/materials/magnetic_absorbers.csv: permittivity and permeability of black iron oxide in epoxy and carbonyl iron in rubber. eps = eps_real - j eps_imag, the same for mu.
- data/materials/cardboard_flutes.csv: flute sizes, used to work out corrugated board.
- data/materials/stealth_use.csv: materials known or suspected on stealth aircraft, and how sure each is. Not read by the program.
- data/materials/sound.csv: density, stiffness and loss of one tile rubber. The speeds of both wave types are worked out from them.
- data/aircraft/echo_thresholds.csv: source of the default limits in the Report tab.
- data/textures/presets.csv: source of the pattern presets. The ready column says what is missing before one can be used.
- data/aircraft/speeds.csv, intake_echoes.csv: where the speed presets and the engine face figure come from. Read by tests, not by the program.
- data/aircraft/wind_checks/: measurements that the airflow tests compare with. Not read by the program. See below.
- data/terrain/sources.csv: where terrain may be taken from, and license terms.
- data/materials/itu_p2040_4_fits.csv: all 38 rows of ITU-R P.2040-4 Table 3 (printed pp. 25-26). eps' = a f^b; sigma = c f^d in S/m; f in GHz.
- data/materials/wood_panel_emissivity.csv: 11 panels from the USDA Wood Handbook, Table 18-2.
- data/materials/coverage.csv: every material, with data status and water rating.
- data/sensors/presets.csv: 20 radar and sonar types. limit_range_m is the published range x 1.1, rounded down. target_m2 is the target size the range was published for; empty means none was given, and 1 m^2 is assumed.
- data/air/oxygen_lines.csv, water_vapour_lines.csv: ITU-R P.676-13 Tables 1 and 2. rain_coefficients.csv: ITU-R P.838-3 Tables 1 to 4.
- data/seawater/reference_values.csv: calculated, not measured. For testing code.
- data/sources/citations.csv: every DOI in docs/SOURCES.md, with topic.

## Status words in radar_permittivity.csv
- measured: one reported measurement.
- datasheet: typical value published by a maker. Not guaranteed for a given batch.
- fitted: read from a straight-line fit to measurements.
- read from figure: taken from a plotted curve, so less exact than a printed number.

## Confidence words in data/aircraft/speeds.csv
- secondary: encyclopedia or specification site. press: news report quoting a pilot or an investigation. weak: blog, forum or unsourced figure. missing: not found.
- Official US Air Force pages block scripted reading, so none were opened. Check there before quoting these figures.

## Status words in coverage.csv
- entered: a value is in the tables.
- proxy: a similar material's value is in the tables.
- lead: a source is identified, but its values have not been read.
- missing: nothing found yet.

## Airflow measurements in data/aircraft/wind_checks
- naca0012_ladson.csv: Ladson, NASA TM 4074 (1988), Mach 0.15, Reynolds number 6 million, with grit to trip the boundary layer. Taken from the file CLCD_Ladson_expdata.dat of NASA's turbulence modelling resource. Their section gives lift of -0.013 at 0 degrees.
- onera_m6_pressure.csv, onera_m6_section.csv: Schmitt and Charpin, AGARD AR-138 (1979), test 2308. Mach 0.8395, 3.06 degrees, Reynolds number 11.72 million. Taken from NASA Glenn's WIND validation page. Half span 1.1963 m, root chord 0.8059 m, taper 0.562, leading edge swept 30 degrees.
- delta65_normal_force.csv: read by eye from the page image of Figure 7(a), run 84, NASA TM-4645 vol. 1. Expect about 0.01 of reading error.

## How it was checked
- NIST TN 1536 and ITU tables: read from page images, because extracted text scrambled the columns (it gave oak the wrong row).
- SCHOTT, Ferrotec, CoorsTek and Wallace tables: read from page images. Text extraction had shifted the Ferrotec columns.
- PVB: read from the text of US 11,999,134 B2.
- Wood Handbook emissivity: read from extracted text. Compare with the page before relying on it.
- Metals, cardboard, Toray and Hexcel tables: read from page images.
- Alloys: read from the web version of the paper's tables.
- Black iron oxide: curves read from Figs. 6 and 7 and fitted with the paper's own formula. Typical misfit 0.003-0.005 in eps and 0.002 in mu.
- Carbonyl iron: read from the line coordinates inside the PDF figure, not by eye.
- citations.csv: DOI, author, title and year matched in the Crossref registry. The papers themselves were mostly not read.
- presets.csv: the confidence column says whether the source was opened or only seen as a search extract.

## Known problems
- OAK: source says only "oak", not white oak.
- HICKORY: no radar or infrared value found.
- PLYWOOD: ITU fit gives a constant 0.33 S/m, so loss is very high at low frequencies. NIST gives loss tangent 0.108 at 0.71 GHz. Treat both with caution.
- RED BRICK: NIST 10.78 at 9.56 GHz against ITU 3.91. Very different samples; do not average.
- MOISTURE: raises wood loss tangent about 4 to 6 times at about 10% water. Always record moisture.
- WOOD GRAIN: NIST values do not state grain direction. Real wood differs along and across the grain.
- EMISSIVITY OF WOOD PANELS: one broadband number from fire testing, not a spectrum.
- POLYSTYRENE: the value is for Rexolite, a cross-linked grade, not ordinary or expanded polystyrene.
- PVB: permittivity 2.60 at 10 GHz only. Loss is not stated, so laminated glass results understate loss.
- WINDOW GLASS LOSS: Wallace gives loss tangent 0.018-0.022 at 4-40 GHz; the ITU fit gives 0.022 at 10 GHz. Permittivity differs: 6.9 against 6.31.
- BLACK IRON OXIDE FIT: eps = einf + (edc - einf)/(1 + j f/fe); mu = 1 + (mudc - 1)/(1 + j f/fr - (f/f0)^2), f in GHz. 27%: 6.329, 7.574, 125.0, 1.214, 17.349, 17.902. 60%: 13.887, 17.804, 173.66, 1.348, 10.773, 11.046.
- BLACK IRON OXIDE BELOW 7 GHz: not measured. Values are held, with a warning far outside the range.
- BLACK IRON OXIDE: measured figures are for powder in epoxy or paraffin, at a stated share of powder. Do not use them for solid magnetite, or for another share.
- METALS: pure and annealed. Gold is good to about 1%. Plating, films and work-hardened metal conduct worse.
- INCONEL AND AL 7039: 280 K is the last temperature in the table, not 300 K. Heat treatment changes both.
- CARBON FIBRE: conductivity at 10 GHz, read by eye (4,000-5,000 S/m along, about 1,150 across). The authors call it limited by their analyser and say the real figure may be higher. It is a quasi-isotropic laminate, so the two directions are treated as separate materials.
- CARDBOARD: middle of the measured range, 0.5-3 GHz. The paper gives a range, not a curve. Nothing found at 10 GHz. Moisture not stated.
- HONEYCOMB: middle of four directions at 9.375 GHz, 1.05-1.11 and 1.11-1.19. No loss given, so treated as lossless with a warning.
- RADOME LAMINATES: the maker gives bands, not frequencies. Entered at 6, 10, 19 and 33 GHz.
- CARBON NANOTUBES: the paper's bare epoxy shows mu near 1.2, which must be a measurement offset. mu is taken as 1.
- SILICON CARBIDE FIBRE: a preprint, at 10 GHz. Three fibres differ six-fold in loss.
- STEALTH ECHOES: public estimates that repeat each other, mostly nose-on and with no frequency. No official figure exists.
- PATTERN PRESETS: only the rows marked measured were tested, with the materials named in the row. A similar material will behave differently.
- INTAKE ECHOES: one simulation study, at single frequencies. They swing by 10 dB or more between frequencies.
- GOLD FILM: thin films conduct worse than solid gold. Record the film thickness.
- ALUMINA: loss varies over 100 times between grades. Always record purity.
- CERAMICS AT 1 MHz (CoorsTek): do not use at radar frequencies.
- SILICON CARBIDE, SOLID: conductive. Makers leave permittivity blank.
- GLASS: ITU fit is for building glass. Kitamura 2007 covers pure silica in the infrared. Different materials.
- POLYPROPYLENE: not listed in the abstract of Riddle 2003. Try Lamb 1996.
- METAL in the ITU table: a generic 1e7 S/m, not a specific metal.
- ACOUSTIC DATA: entered for one tile rubber only.
- LOW-FREQUENCY SONAR RANGE: no published detection range. 55 km is a placeholder from the convergence-zone distance.
- WEATHER RADAR RANGE (RDR-4000): 320 nautical miles is for storms. An object on the range will seem easier to detect than it is.
- AIRPORT RADAR RANGE (ASR-11): the FAA gives 60 nautical miles without a target size.
- FROM MEMORY: still-air heat values (Incropera Table A.4), and the Coates noise formula. Check before release.
- MARINE RADAR RANGE: 96 nautical miles is a display scale, not a detection range.
- CONVERGENCE ZONE: about 50 km is a typical figure for deep water. It varies with location and season.

## Adding data
1. Add the row with source, location in the source, conditions and status.
2. Update coverage.csv for that material.
3. Add any new paper to docs/SOURCES.md and citations.csv.
4. Note any conflict with existing values under Known problems.
