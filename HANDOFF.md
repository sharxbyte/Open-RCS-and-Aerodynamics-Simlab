# Handoff State

- **Active Goal:** Finish `ROADMAP.md` section 0 (what is left from the 0.1.7.5 requests).

## Done (uncommitted)
- `rcsrange/crash.py` (crash physics), `rcsrange/battle.py` (time-ordered pass, outcome, summary, route fitting), `simulate.fit/_battle/_silence`.
- New `Item` fields: side, targets, weapon. Controls: range tab, Objects, "Strike game". Timeline markers, key, readout, map drawing.
- `defence.py` loaders tolerate the stripped CSV columns (game defaults, marked as estimates).
- `tests/test_battle.py` (8 pass). `tests/` is otherwise deleted in the working tree on purpose (user): do not restore it.
- `python quiet.py main.py check` passes.

- Jets: `Chase` aircraft in `battle.resolve`, built from air strips in `simulate._battle`; strip answers rebuilt in `_strip_answers`. Ring states: Detected yellow, Hit orange, Killed red (`defence.STATES`, `range_tab.RING`, theme keys seen/hit/shutdown).
- Missile count control added (Item.missiles). 10 tests pass in tests/test_battle.py.

## Done 2026-12-27 (version 0.1.8.2): sketching
- Sketch lies on one plane by default ("Bounding box"), or follows the faces: `openings_panel.Openings.lay/begin/under`. Plane: of the first face, or square to X, Y or Z.
- "Extrude or cut…" for flat sketches (`openings.sweep`), and "Extrude…" on faces, both ask the direction (`dialogs.SweepDialog`, `model.extrude(way=)`).
- Drawn lines join at the nearest point (`openings.splice`); covered sketch points can be dragged; `imprint` retries beside mesh edges (`NUDGE`).
- `tests/test_sketch.py` (14 tests).

## Next
- Roadmap items listed in ROADMAP.md section 0; then commit, build and release (no full pytest possible while tests/ is deleted: ask).
