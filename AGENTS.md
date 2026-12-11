# Shared Agent Workflow

- Do not run full test suites or exploratory verification commands while implementing features.
- Append test work to `.claude/test_queue.json` using `{"id":"short-name","cmd":"pytest tests/test_example.py -q","status":"pending"}`.
- Update `HANDOFF.md` after each completed file or subtask.
- Troubleshoot only syntax/test failures in `.claude/test_errors.log` or tasks with `"status":"escalate"`.
- Preserve targeted tests for new or changed behavior.
- The local worker runs one queue batch and exits by default; use `-Watch` only when a persistent watcher is intended.
