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

## Done 2026-12-27 (version 0.1.8.3): closing
- 0.1.8.1's main process stayed after its window closed. `procs.leave/leave_within`, `Window.alone`, `window.run`; `tests/test_close.py`. Which thread or window held it was not found. Still to do: check in the built program (ROADMAP section 2).

## Done 2026-12-27 (version 0.1.8.3): deleting parts, glass, chamfer, loft
- `rcsrange/heal.py`: deleting what a box took and closing the holes. `Box` (the drawn outline as a space), `delete_boxes` (skin that goes on past the box stays: `_on_skin`; elsewhere the model is cut along the box), `delete`. Window: `choosing.delete_and_close`, `dialogs.HealDialog`. Delete after choosing with a box asks; Delete on clicked faces works as before.
- `rcsrange/panels.py`: `cover` (curved panel over a sketch, `openings_panel.cover`) and `loft`. `model.round_some(flat=True)`: chamfer; only the parts that hold the chosen edges are worked on (`on_parts`).
- Freeze on very fine meshes: drawing an outline went over the whole mesh up to 8 times (43 s on 1.34 million faces). `openings.imprint` now works on the faces under the outline (under 3 s).
- `tests/test_heal.py`. Tried on the user's Raven (1,337,562 faces): one landing gear removed in about 8 s with the window free, the body closed.

- The spare copy of unsaved work (`window.drop_copy`) was deleted by any window that closed, also those of the tests and `main.py check`; it cost the user a copy. Now only the window that wrote it or offered it deletes it, and `tests/conftest.py` gives tests a user folder of their own.

## Next
- Roadmap items listed in ROADMAP.md section 0; then commit, build and release (no full pytest possible while tests/ is deleted: ask).
