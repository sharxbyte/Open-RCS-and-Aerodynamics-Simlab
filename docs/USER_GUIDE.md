# User guide

This program estimates how strongly a shape echoes radar or sonar, how layers on its surface change that, whether a radar or sonar on a test range would detect it, and whether the shape can fly.

- [A first run](#a-first-run)
- [Moving around](#moving-around)
- [Test Range tab](#test-range-tab)
- [Model tab](#model-tab)
- [Wind Tunnel tab](#wind-tunnel-tab)
- [Report tab](#report-tab)
- [Measured data](#measured-data)
- [How far to trust the results](#how-far-to-trust-the-results)
- [Saving and running without the window](#saving-and-running-without-the-window)
- [If something goes wrong](#if-something-goes-wrong)

## A first run

1. Start the program and choose **File > Open example**. A small aircraft shape flies past a radar.
2. In the **Test Range** tab, open **Simulate** and press **Run**.
3. Press **▶ Play**. The strip under the view shows when the radar detects the aircraft, and the list beside it gives the reason when it does not.
4. Open the **Report** tab and press **Calculate** to see the echo from every direction.

## Moving around

| To do this | Use |
|---|---|
| Turn the view | Drag with the left button |
| Move the view | Drag with the middle button, or Shift and drag |
| Zoom | Mouse wheel |
| Zoom to the selected thing | F |
| Switch tabs | Ctrl+1 to Ctrl+4 |
| Undo, redo | Ctrl+Z, Ctrl+Y |
| Cancel what you are placing | Esc |

Hold the pointer over a control to see what it does.

## Test Range tab

**Site** describes the place.

- Choose land, sea, or both. Shape the ground with the brushes, import a map, or fetch one by latitude and longitude.
- **Water** takes one temperature and salinity, or a list of depths. Turn on **Follow bent sound paths and echoes** to let sound bend and return from the surface and seabed. The loss at each seabed echo is a figure you choose.
- **Weather** adds losses from air, humidity, rain, fog and cloud to radar. Below 1 GHz rain is ignored. Fog and cloud also shorten the range of weapons that must see the aircraft: heat seekers, cameras and lasers.
- **Radar reflection** adds the second path that bounces off the ground or sea, which can strengthen or cancel the echo.

**Objects** holds everything on the range.

- Add an object, radar, sonar, receiver or defence, then click on the grid to place it.
- An object can stay still, move at a steady speed or follow waypoints. It can also spin.
- A radar or sonar starts from a published type. The line under **Type** says what its range figure means. Some figures are the furthest distance on the display, not a distance at which anything was detected.
- A receiver has its own noise level and polarization, so it can sit apart from the radar it listens to.
- **Mission** gives an object the height and speed of a documented flight, such as reconnaissance, bombing or a cruise missile. The most advanced aircraft comes first, and others are under **Flown like**. Guessed figures are named. The aircraft is taken to send nothing and to keep its bomb bays closed.
- A **defence** is a missile system, turret or laser. Any radar on the range alerts it. Choose its class and system, or type a range. Where only a guess of the range exists, 150% is added to it.
- A radar or receiver also has a weapon that answers it, under **Answered by**.
- **Sensitivity** is either the published range, or typed power, gain and noise.

**Simulate** runs the whole path. The plot of received signal and the 3D view share one timeline. **Assumptions and warnings** lists everything that was assumed.

**Range rings** stand around radars, receivers and defences. The dashed blue ring is the furthest a radar can detect anything. The solid ring is where a weapon can answer an aircraft at its present height and in this weather. After a run its colour and word show the state:

| Colour | Word | Meaning |
|---|---|---|
| Blue | Clear | The aircraft has not come within detection range |
| Yellow | In range | It is within detection range, but was not detected within reach of the weapon |
| Red | Detected | It was detected within reach of the weapon. This stays |
| Green | Passed | It has left, and was never detected within reach |

A defence answers at once. No time is allowed for aiming or for the missile's flight, so a real aircraft would have longer.

**Heat map** in Simulate colours the ground, the sea, the seabed or a level slice by the reflected signal a receiver would get there. It follows the timeline, or shows the strongest level over the whole path. The emitter's own light on the ground is left out.

Fast flight warms an object. The path turns red where a layer melts, softens, bends for good, cracks, peels or loses its glue, and a mark there gives the time of flight, temperature and speed. The echo follows the warm, grown model. To leave all this out, turn off **Heat and growth in fast flight** in the Calculation menu.

Parts of a path that a model cannot fly are also drawn in red with the reason, once the Wind Tunnel tab has worked out what it can do.

Radar does not reach below the sea surface, and sonar does not reach above it.

## Model tab

**Shape**

- **Import…** reads STEP, IGES, BREP, STL, OBJ, PLY, 3MF, glTF and OFF files. **Basic shape…** makes a simple one.
- Choose **Node**, **Edge**, **Face** or **Area**, then click on the model. Ctrl+click adds to the selection.
- Basic shapes and imported CAD files are solids: they show and select their real faces, edges and corners. STL, OBJ and other mesh files show their triangles.
- The program asks before an edit that would turn a solid into a mesh.
- **Symmetrical: edit both sides together** repeats each edit on the other side of the mirror plane. It is on for basic shapes. An imported model that is nearly symmetrical brings up a question with the choice of half to keep.
- **Join with** fuses another model into this one, and its inside is gone. **Put inside** keeps the other model as a separate part with its own layers, where it stands.
- Drag a selected node to bend the surface. **Reach** sets how much around it follows. One option bends without stretching, and locked nodes never move.
- To round one edge, choose **Edge**, click it, type a radius and press **Round edge**.
- On a solid the radius is exact. Round the edges first, then bend, because bending makes it a mesh.
- **Show the RCS while dragging** gives a rough figure during the drag and a full one when you let go.

**Windows, thrust ports and intakes**

- Choose a place on the surface, then an outline: rectangle, circle, polygon or free curve. Type its size.
- A **window** gets its own layers. A **thrust port** can be set into the body and tilted. An **intake** can be open or covered by a grid.
- With symmetry on, an opening is made on both sides and is one entry in the list.
- An open intake reflects strongly. The depth of its duct and the echo of the engine face are assumptions until you type your own.

**Layers**

- Layers are listed from the body outward. **+ Add** puts a new one on the outside.
- **Details** sets the material and thickness. A thickness is measured straight up, or square to the surface for an even coat over relief.
- **Tile** gives a layer a pattern: a built-in one, an image, a formula, or your own sculpting. To start from a published test instead, choose **Published pattern…** when adding a stack. Each one says where it was tested and whether it matches here.
- **Covering** puts the stack on the whole model, or on the faces you have selected.
- **Cut** shows the stack sliced open and marks places where a layer is too thin.
- **Plots…** shows the power reflected, passed through and absorbed.
- **Search for a design…** looks for the weakest echo within your limits on thickness, weight and materials. Treat the results as starting points.

**Cardboard drones and other see-through shells**

Cardboard does not absorb radar. It lets nearly all of it through, and the echo comes from the motor, battery, wiring and payload inside.

1. Make the body. When adding a stack, start from **Cardboard shell, see-through**, and put it on the surface. For another material, set **Body behind it** to **Nothing: thin sheet**.
2. Make the motor, battery and other parts as models of their own, and place them where they belong in the body.
3. Select the body and use **Put inside** for each part.

**Fast flight**, under the layers, says at what speeds a stack lasts.

1. Choose what the **Body's skin** is made of, and its thickness. Without it, only the layers themselves are checked.
2. Choose the **Surface finish**. Rough surfaces drag more and warm faster. **Own roughness** lists everyday surfaces, from mirror polish to pumice, with the size of their grains. The line below gives the same in industrial terms (Ra and N grade), with the pattern of the tile included.
3. Choose the **Glue**: a toughened epoxy (to 204 °C), a soft silicone (to 260 °C), **Best for the temperature**, or **Own** if you have a test of another one. The result is shown with each of the two, so you can compare them.
4. Read the result: the range of speeds that holds, what fails first, and which values are missing.

This is for long, steady flight at the height you type. A short dash may survive more, which the Test Range works out second by second. Cold air at height can crack or peel a coating too, so some stacks also have a lowest speed.

A material with missing data says so, and its figures are never filled in for you. **New material…** takes your own values.

The iron powder absorbers come in two versions, bound with epoxy and with silicone rubber. One of each pair was measured. The other is worked out from it, and its **Status** says estimated.

Under water, only materials rated waterproof are offered for the outer layer. Sonar refuses to run on an object whose outside is not waterproof, and names the stack to change.

## Wind Tunnel tab

Choose **Whole model** or **Wing section** at the top, set the air on the left, and press **Calculate**.

- **Quick** takes seconds and works up to Mach 0.7. **Detailed** shows shock waves and works from Mach 0.1 to 2.3. Its expected time and memory are shown before it starts, and **Stop** ends it.
- Colours on the model show pressure: blue is suction, orange is pressure. Dots mark shock waves.
- **Friction of the surface** lists the friction of each stack, and how it falls as the skin warms, up to the temperature where the material stops being usable.
- **Radar echo of sharp edges** draws the edges thicker and green where they reflect more, so shape changes can be judged for both.
- **Keep for comparison** lists designs side by side by lift, drag and edge echo.

**Flight** needs the mass. The centre of gravity is taken at a quarter of the mean chord until you type one.

| Kind | What it tells you |
|---|---|
| Powered flight | Angle, control setting and thrust for level flight, the steepest climb and the tightest turn |
| Gliding | Best glide, least sink and stall speed |
| Hover and vertical take-off | Whether the ports lift the weight and balance it, the effect of the ground, and the change to flight on the wings |

- Add thrust ports and intakes in the Model tab. Their pressure, temperature and jet direction are set here. A message says whether the intakes or the outlets limit the flow.
- Add control surfaces along the trailing edge. Those marked **Used to hold the nose** are moved to balance the model.
- Above Mach 0.7, first run the detailed method with **Curves against angle of attack** on.
- **Mark paths it cannot fly on the Test Range** checks level flight, climb and speed up to Mach 0.7.

**Wing section** takes a cut through the model, a NACA number or a file of points. It also shows how the radius of the leading edge changes both lift and echo.

Left out: engine power, fuel, and air inside the ducts.

## Report tab

Choose the model, the radar or sonar, the directions and the height angle, then press **Calculate**.

- The echo is in dBsm: decibels compared with one square metre. 10 dB less is a tenth of the echo, and 20 dB less is a hundredth.
- **Where the mitigation comes from** shares the reduction between the layers, and between each layer's material and its pattern.
- **Keep for comparison** holds a design on the plot while you try another.
- **Other views of the echo** shows it against frequency, with separate emitter and receiver, as a map of all directions, or as colours on the model.
- **All directions, with a limit** shows the echo around the model from the side, from above and in 3D. Directions above the limit are marked and listed. Choose one to see which faces and edges cause it.
- **Fast flight** lists the speeds each stack lasts at, at sea level and at 11 km.
- **Absorbed power and heating** shows where power is lost in the layers, and how warm they get over time. This needs density, heat conductivity and heat capacity for every layer.
- **Show infrared on the model** shows what the warmed surface gives off.

A result is marked as out of date when the project changes after it was calculated.

## Measured data

| To do this | Use |
|---|---|
| Turn a measured sample into a material | **Model > Layers > Details > Import…** with a Touchstone file holding S11 and S21, and the sample's thickness |
| Use a table of values | The same button, with a CSV of GHz, ε′, ε″ |
| Compare a measured echo with the calculated one | **Report > Load measurement…** with a Touchstone file, or a CSV of angle or frequency and level in dB |

The thickness of a sample must be right. An error there goes straight into ε and μ.

## How far to trust the results

The methods suit objects larger than a few wavelengths. A radar at 10 GHz has a wavelength of 3 cm.

| Case | Agreement found |
|---|---|
| Bare metal ball | Within 0.5 dB of the exact answer |
| Metal ball with an absorbing coat | Within 0.5 dB |
| Metal ball with a 3 mm coat that absorbs little | Up to 5 dB off at single frequencies, because waves that travel around the surface are left out |
| Hard or soft ball in water | Within 0.5 dB |

The wind tunnel was compared with measurements too:

| Case | Agreement found |
|---|---|
| NACA 0012 wing section | Lift up to 11% high, drag within 3%, stall 2 to 3 degrees early |
| Swept wing at Mach 0.84 | Both shock waves in place, pressure coefficient within about 0.1 |
| Sharp delta wing | Lift 8 to 24% high, mostly near the trailing edge |
| Detailed method on a wing section without friction | Lift 9 to 24% low, closest with the finest cells |
| Wedge at Mach 2 | Within 0.3 degrees and 0.1% of the exact shock |

These are not included yet:

- Waves that travel along a surface.
- The delay in a see-through shell, its far walls, and bounces between the shell and the parts inside.
- Echoes from the ground, sea or seabed that could hide an object.
- Ringing inside hollow or solid objects under water.
- Differences along and across the grain of wood or carbon fibre.
- Stall and air breaking away behind shock waves in the detailed airflow method.
- Lift lost to friction, in the detailed airflow method.
- Air pulling at the layers. Only uneven growth, heat and the glue are checked. The aircraft itself is taken to hold.
- Bank in a turn on the test range. An object stays level, so its echo there is not that of a banked aircraft.

The test range is virtual: no physical samples are made or measured. Results are checked against published ones, and the checks still to do are in the roadmap. [ROADMAP.md](../ROADMAP.md) has the full list.

## Saving and running without the window

**File > Save** writes one `.rcsproj` file with the range, models, layers and results. Saved projects also run from the command line:

```
python main.py simulate project.rcsproj --out results.csv
python main.py report project.rcsproj --out report.html
```

## If something goes wrong

| What you see | What to do |
|---|---|
| "The mesh is too coarse" | Press **Finer mesh** in the Model tab, or import a smoother model |
| "under two wavelengths across" | Use a higher frequency. The estimate is unreliable for small objects |
| Layers have no effect on sonar | Type in the density and sound speed of each material. Only one tile rubber has them in the tables |
| A calculation is slow | Turn off **Calculation > Multiple bounces**, or lower the number of steps. Keep the graphics card turned on if it is listed there |
| You are not sure the program is working | Run `python main.py check`, which tries every part and names any that fail |
