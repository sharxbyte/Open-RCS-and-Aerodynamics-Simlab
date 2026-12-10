# Reference works

Use this page only when `data/` and the other notes do not have the answer. Papers are listed by topic in [citations.csv](../data/sources/citations.csv) and [SOURCES.md](SOURCES.md).

## Where to look, by question

| Question | Go to |
|---|---|
| Permittivity of plastics, ceramics, building materials | NIST TN 1536, TN 1520; Riddle 2003; Lamb 1996 |
| Older permittivity tables, many materials | von Hippel, Tables of Dielectric Materials (DTIC ADA288986, AD0746686) |
| Wood permittivity by species, density, moisture, grain | Torgovnikov 1993; James 1975 (USDA FPL 245); Sahin and Ay 2004; Peyskens 1984 |
| Paper and cardboard permittivity | Yang 2007; Linge 2024 (open access) |
| Glass and concrete permittivity | Wallace 2020; ITU-R P.2040-4; SCHOTT (borosilicate) |
| Ceramic permittivity at 10 GHz | Ferrotec fine ceramics table; von Hippel |
| Terrain and seabed maps, with licenses | data/terrain/sources.csv |
| Radar over ridges | Deygout 1966, 1991; ITU-R P.526 |
| Foam permittivity | Plonus 1965; Chambers thesis (AFIT); mixing formulas |
| Metal resistivity | data/materials/conductors.csv. Then Matula 1979 (copper, gold, palladium, silver), Desai 1984 (aluminium, manganese). The second Desai paper covers hafnium, molybdenum, tantalum, tungsten and zinc, not iron |
| Aerospace alloys, electrical and heat | Hust, Weitzel and Powell 1971 |
| Materials on stealth aircraft | data/materials/stealth_use.csv |
| Tested absorber patterns | data/textures/presets.csv |
| Public echo estimates of stealth aircraft and submarines | data/aircraft/echo_thresholds.csv |
| Radome laminates, resins, syntactic films | Toray selector guide, pp. 4-5 (more products than were entered) |
| Honeycomb core | Hexcel HRH-10 data sheet, p. 5 |
| Corrugated board sizes | data/materials/cardboard_flutes.csv |
| Metals in the infrared | Ordal 1983, 1985; Rakic 1998; refractiveindex.info |
| Plastics in the infrared | Zhang 2020, with free data on Mendeley |
| Emissivity tables | Touloukian, TPRC vols. 7, 8, 9 |
| Magnetic absorbers | Gama and Rezende 2010; Wang and Afsar 2004; Naito and Suetake 1971 |
| Gold in the infrared | Ordal 1983, 1985 |
| Black iron oxide (magnetite) | Ghigna 2020, free on arXiv (powder in epoxy, 7-170 GHz); Schlegel and Wachter 1980 (infrared) |
| Intake grids and metal mesh | Whitbourn and Compton 1985; Ulrich 1967; Munk 2000 |
| Air through a grid | Roach 1987 |
| Aircraft speeds | data/aircraft/speeds.csv |
| Echo of open intakes | data/aircraft/intake_echoes.csv; Chung and Tuan 2021; Anastassiu 2003 (review); Wong 2006 (measured) |
| Airflow near and above the speed of sound | Toro 1994; Jameson 1981; Aftosmis 1998; Spalart and Allmaras 1992 |
| Airflow over shapes | Katz and Plotkin 2001; Hess and Smith 1967 |
| Wing sections | data/aircraft/wind_checks; Drela 1989 (XFOIL); NACA report 824 (measured data) |
| Sharp swept wings | Polhamus 1971; NASA TM-4645 (measured pressures) |
| Intakes | Seddon and Goldsmith 1999; NASA Glenn on choked flow |
| Ejector thrust | Alperin and Wu 1983, two parts; Bevilaqua 1974 |
| Hover and ground effect | Margason and Kuhn 1988; Kuhn et al. 1991, two reports |
| Graphene | Hanson 2008 (arXiv); Balci 2015 and Batrakov 2014 (open access) |
| Edge waves, how to implement | Ufimtsev 2014; Michaeli 1984, 1986; Johansen 1996 |
| Physical optics on triangles | Gordon 1975; Ludwig 1968; Chatzigeorgiadis thesis (free) |
| RCS methods and absorbers, textbook | Knott, Shaeffer and Tuley |
| Measured RCS for validation | Woo 1993; Baldauf 1991 |
| Stacked textures | Li et al. 1996; Chandezon 1982; Tabatabaeenejad 2006 |
| Radar range, refraction, gases, rain | Blake 1969; ITU-R P.525, P.676, P.838, P.453 |
| Sound speed and absorption in seawater | Mackenzie 1981; Francois and Garrison 1982; NPL technical guides |
| Acoustic properties of solids, plastics, rubbers | Selfridge 1985; Mott 2002 |
| Sonar echoes from simple shapes | Anderson 1950; Faran 1951; Jech 2015 |
| Sonar propagation | Jensen 2011; Porter and Bucker 1987; Urick, Principles of Underwater Sound |

## Free to read
- NIST TN 1536: https://nvlpubs.nist.gov/nistpubs/Legacy/TN/nbstechnicalnote1536.pdf (wood p. 142, building materials p. 143, plastics p. 71)
- NIST TN 1520: https://nvlpubs.nist.gov/nistpubs/Legacy/TN/nbstechnicalnote1520.pdf
- ITU-R P.2040-4: https://www.itu.int/rec/R-REC-P.2040-4-202509-I/en (Table 3, pp. 25-26)
- USDA Wood Handbook: https://research.fs.usda.gov/treesearch/62200 (104 MB; electrical properties pp. 4-17 to 4-19, emissivity p. 18-12)
- Ufimtsev 1962, translation: https://apps.dtic.mil/sti/pdfs/AD0733203.pdf
- Chatzigeorgiadis thesis: https://calhoun.nps.edu/entities/publication/d27555d2-094e-4b7e-b150-682ce35111f1
- MIT Radiation Laboratory Series: https://archive.org/details/mit-rad-lab-series-version-3 (rights not confirmed)
- Polymer infrared data: https://data.mendeley.com/datasets/8yp4jf6vn3/1
- Optical constants index: https://refractiveindex.info/
- Sound in seawater, NPL: https://resource.npl.co.uk/acoustics/techguides/soundseawater/
- BeTSSi and target strength, FOI: https://arxiv.org/abs/1604.02257
- Sonar basics, DOSITS: https://dosits.org/

- SR Hawk ground-surveillance radar, data sheet: https://www.srcinc.com/pdf/radars-and-sensors-srhawk-ground-surveillance-radar.pdf (ranges by target size, p. 2)
- ASR-11 airport radar, FAA: https://www.faa.gov/air_traffic/technology/asr-11/
- ASR-9 and moving-target detection, Lincoln Laboratory Journal: https://archive.ll.mit.edu/publications/journal/pdf/vol02_no3/2.3.3.advancesprimaryradar.pdf (requirements in Table 1; bird echoes; small aircraft taken as 1 m^2)
- IntuVue RDR-4000 weather radar, Honeywell white paper: https://aerospace.honeywell.com/content/dam/aerobt/en/documents/landing-pages/white-papers/C61-1471-000-000-IntuVue-wp.pdf
- Wallace 2020: https://sites.lafayette.edu/wallacjw/files/2020/11/wallace2020_material_char_report-1.pdf (Table IV, p. 19)
- Copernicus DEM license: https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/DEM/resources/license/License-COPDEM-30.pdf

## Free to read: airflow and thrust
Found by search in December 2026. Titles checked in NASA's registry. Only the parts named here were read.
- NACA 0012 measurements by Ladson (NASA TM 4074): https://tmbwg.github.io/turbmodels/, files at https://github.com/TMBWG/turbmodels (NACA0012_validation). The older address, turbmodels.larc.nasa.gov, failed its certificate check
- NACA report 824, Summary of Airfoil Data: https://ntrs.nasa.gov/citations/19930090976
- 65 degree delta wing pressures, NASA TM-4645 vol. 1: https://ntrs.nasa.gov/citations/19960025648 (Mach 0.4 to 0.9; pressures, normal force and pitching moment, no drag)
- VSTOL powered lift, NASA TM-100048: https://ntrs.nasa.gov/citations/19880008197
- Single-jet hover lift loss, NASA TM-102261: https://ntrs.nasa.gov/citations/19920024062
- Two-jet hover, NASA TM-102268: https://ntrs.nasa.gov/citations/19920024374
- Tandem-jet hover, NASA TM-102817: https://ntrs.nasa.gov/citations/19910014795
- Choked flow, NASA Glenn: https://www.grc.nasa.gov/WWW/k-12/airplane/mflchk.html
- Turbofan thrust, NASA Glenn: https://www.grc.nasa.gov/WWW/K-12/airplane/turbfan.html
- Magnetite powder in epoxy: https://arxiv.org/abs/2001.02336
- Magnetite in epoxy at X-band, Scientific Reports 2021: https://www.nature.com/articles/s41598-021-82590-w.pdf

## Free to read: added with the stealth and high-speed research (December 2026)
- Matula 1979: https://srd.nist.gov/jpcrdreprint/1.555614.pdf (tables pp. 1161, 1209)
- Desai 1984, aluminium: https://srd.nist.gov/jpcrdreprint/1.555725.pdf (Table 1, p. 1133)
- Aerospace alloys, Hust 1971: https://pmc.ncbi.nlm.nih.gov/articles/PMC6715987/ (Tables 6 to 9)
- Carbonyl iron, Gama and Rezende 2010: http://www.jatm.com.br/ojs/index.php/jatm/article/download/43/219 (Figs. 2 and 3 also hold 0, 30, 35, 40, 45, 55 and 65% iron)
- Carbon fibre, Galehdar 2011: https://www.jpier.org/ac_api/download.php?id=11031512
- Cardboard, Linge 2024: https://doi.org/10.3390/electronics13132499 (Table 2, p. 7)
- Flute sizes, Snap-on CS19: https://www.snapon.com/Snap-on-Files/Suppliers/Packaging-and-Labeling-Guidelines/StandardforCorrugatedBoxConstruction.pdf
- Take-up of fluting, FEFCO: https://www.fefco.org/lca/dscription-of-production-system/corrugated-board-production
- Toray radome guide: https://www.toraytac.com/media/2f1ed017-889b-45e9-aadb-9d107078fe88/HNcupw/TAC/Documents/Selector%20Guides/Toray_Radome-Antenna-Systems_Advanced-Composite-Materials_Selector-Guide.pdf
- Hexcel HRH-10: https://www.hexcel.com/wp-content/uploads/2025/12/HexWeb_HRH10_DataSheet_eu1.pdf
- Carbon nanotubes in epoxy: https://www.scirp.org/pdf/OJCM_2013041216500860.pdf
- Silicon carbide fibre composites: https://assets-eu.researchsquare.com/files/rs-27933/v1/1f40f6c9-b1f0-4e38-afbc-2d642b0a8032.pdf
- Carbon-based absorbers, review: https://pmc.ncbi.nlm.nih.gov/articles/PMC10646258/ (not read in full)
- S-shaped inlet echo, Chung and Tuan 2021: https://doi.org/10.2528/pierb21060803
- Pyramid and wedge absorbers, DeWitt and Burnside 1986: https://ntrs.nasa.gov/citations/19870018440 (238 scanned pages, permittivity pp. 45-53)
- 3D-printed iron-filled pyramids, Zheng and Wang 2022: https://www.mdpi.com/2073-4360/14/22/4960
- Submarine echo tests, with tile data, Tyagi 2026 preprint: https://arxiv.org/abs/2611.25977 (Tables 3, 5 and 8)
- Millimetre-wave pyramids with height 3 times the base: https://arxiv.org/abs/2607.14198 (not read)
- ONERA M6 wing, NASA: https://www.grc.nasa.gov/www/wind/valid/m6wing/m6wing.html (Mach 0.70 to 0.92; data from AGARD AR-138)
- FluidX3D, lattice Boltzmann on graphics cards: https://github.com/ProjectPhysX/FluidX3D (Mach 0.3 at most; non-commercial license)
- Canopy film patents: US 7,618,580; US 9,085,349; US 9,309,589; US 10,780,972. Absorber in laminates: US 7,834,799

## Access notes
- af.mil, nationalmuseum.af.mil, migflug.com, globalsecurity.org: block scripted reading with error 403.
- corning.com: blocks scripted downloads.
- DTIC (apps.dtic.mil): blocks scripted downloads with error 403. Open in a browser.
- Crossref (api.crossref.org/works/DOI): free check that a DOI matches its paper. Use it for every new citation.
- IEEE, Springer, Wiley, AIP, JASA: mostly paywalled. Try arXiv, NTRS, DTIC or the author's page.
- Open RCS paper: paywalled. The code is at https://github.com/comp-ime-eb-br/open-rcs
- Mitzner 1974 (AD0918861): cover limits distribution to US government agencies. Use Shore and Yaghjian 1988 or Knott 1985 instead.

## Already searched without success (December 2026)
- Hickory permittivity at microwave frequencies. Next: full text of James 1975 and Torgovnikov 1993.
- Loss tangent of PVB interlayer. Next: the University of Michigan thesis on windshields at 1-35 GHz, https://deepblue.lib.umich.edu/handle/2027.42/194383
- Permittivity of silicon carbide and boron carbide armour ceramics. NIST TN 1520 Table 3 lists ceramics but gives no permittivity.
- A standard size for a repeating absorber or anechoic tile. Only test-panel sizes turned up: at least 6 wavelengths on a side in US 5,039,949 (https://patents.google.com/patent/US5039949A/en). IEEE 1128 is inactive and was not read.
- Balsa permittivity from a primary source. RF Cafe lists 1.22 at 3 GHz with no source, so it was not used.
- Papier-mache, any property.
- Infrared emissivity spectra for paper, cardboard or solid wood.
- Published detection ranges for low-frequency active sonar.
- Antenna gains for ARSR-4 or FPS-117.
- Sizes of Alberich sonar tiles. Yang et al. 2024 has them and is open, but https://doi.org/10.24425/aoa.2024.148777 checks for a browser. Ivansson 2006 is paywalled. One review gives early German tiles with holes of 2-5 mm, seen only as a search extract.
- Official radar echoes of stealth aircraft.
- Depth and airflow loss of the F-117 intake grid. One secondary source gives opening and spacing: https://baike.baidu.com/en/item/F-117A%20Attack%20Aircraft/1436737. Press: https://www.airandspaceforces.com/article/the-f-117-and-the-future-of-stealth
- Resistance per square of gold or indium tin oxide canopy films. Patents name the films only. Films on plastic in display papers run from 208 to over 500 ohms per square.
- Microwave permittivity of double-wall corrugated board, and of any cardboard near 10 GHz.
- Loss of aramid honeycomb, plain or carbon-coated.
- Approach speeds of the B-21, J-20 and Su-57, and an official one for the F-117.
- Silicon carbide powder in epoxy at 10 GHz.
- One table with compression speed, shear speed and density together, to fill the sound data. Evident (Olympus) lists compression speeds only: https://ims.evidentscientific.com/en/learn/ndt-tutorials/thickness-gauge/appendices-velocities. It blocks scripted downloads.
- NEXRAD details: NOAA's PDF failed to download. Reported 650-750 kW peak, 8.54 m dish; not confirmed.
