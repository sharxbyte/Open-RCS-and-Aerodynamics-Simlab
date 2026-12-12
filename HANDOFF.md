# Handoff State

- **Active Goal:** Build and publish v0.1.2. The published v0.1.1 source and Windows archives are the pre-change snapshot.
- **Completed:** Added the requested airflow, flight stability, thrust/exhaust, shape editing, tile, terrain and performance work to the matching sections of `ROADMAP.md`. Added an aerodynamic-only flight analysis mode that does not require mass or call thrust calculations. Default flight stability now uses a closed mesh's uniform-density volume centre; the Wind Tunnel UI identifies inferred and user-adjusted centres and provides a labelled manual-entry fallback when a volume centre cannot be inferred. Updated `build.py` to version 0.1.2.
- **In Progress / Next Steps:** Create the source ZIP from release commit `f4c101d`, push the release commit to `main`, and publish GitHub release `v0.1.2`.
- **Validation:** The complete pytest suite and repository syntax checks passed via the local one-shot worker. The 0.1.2 Windows executable version is 0.1.2.0; its compiled-app self-check reported “All parts work.” The Windows distribution ZIP was created and checked for the executable and bundled third-party licenses. The external PowerShell wrapper returned 1 after reporting Nuitka diagnostics on stderr; the saved transcript confirms build completion.
- **Blockers / Open Errors:** None.
