# User interface: unfinished parts

Only controls and views that do not exist yet. Each belongs to an unfinished feature in [ROADMAP.md](ROADMAP.md). When one is built, remove it from here.

## Rules for new controls

1. **One home per feature.** A setting can be changed in one place only. Other tabs may show its value.
2. **Tools that cannot be used together are not shown together.**
3. **Only what applies is shown.** Sonar settings appear only when the range has water.
4. **Nothing is guessed silently.** Missing data, assumptions and approximate methods are labelled where they are used.
5. **No placeholders.** A control appears only once it works.
6. **Colour is never the only clue.** Every state also has a pattern or a word.

## Test Range tab

| Place | To add |
|---|---|
| Site | Type of seabed and ground, for their echoes |
| Objects, object | Spinning parts, such as rotor blades |
| Objects, object | Flight plan: waypoints with speed, height and hover time, and handles on the 3D curve |
| 3D view | Sensor models on their bases, buoys and boats |
| 3D view | Flown path coloured by echo, with the values under the pointer |
| Simulate | Time-of-flight timeline with a handle and markers. It replaces the present slider and strips |
| Simulate | Size of a spike, in dB |

## Model tab

| Place | To add |
|---|---|
| Layers, Details | Moisture and grain direction |
| Layers, Details | Share of powder in an absorber, within the measured range |
| Shape, covered intake | Coating on the grid bars |
| Shape, thrust port | How far the jet can turn |

## Wind Tunnel tab

| Place | To add |
|---|---|
| Air | Turbulence of the tunnel |
| Shown on the model | One choice for the colours: pressure, lift, forward force and drag, or turbulence |
| Shown on the model | Vortices, in the detailed method |
| Shown on the model | Curve of lift along the span |
| Flight | Thrust needed at each port to stay level, beside its limit |
| Flight | Share of the work done by turned jets, uneven thrust and control surfaces |
| Flight | Resistance to turning: typed or estimated |
