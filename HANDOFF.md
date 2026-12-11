# Handoff State

- **Active Goal:** Publish Windows release v0.1.1 from current `main`.
- **Completed:** Build and compiled-app self-check passed; the executable is version 0.1.1 and includes runtime license texts. The shared one-shot worker behavior test passed.
- **In Progress / Next Steps:** Apply the release and worker commits to the updated remote base, create both v0.1.1 archives, and publish the GitHub release.
- **Blockers / Open Errors:** The remote main branch was rewritten after the local release commit; replay local commits onto the current remote without force-pushing.
