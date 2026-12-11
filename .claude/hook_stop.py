import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
LOG_FILE = ROOT / ".claude" / "test_errors.log"
RUNNER = ROOT / ".claude" / "run_tests.py"


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        payload = {}

    if payload.get("stop_hook_active"):
        return 0

    proc = subprocess.run(
        [sys.executable, str(RUNNER)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    if proc.returncode != 0 and LOG_FILE.exists():
        errors = LOG_FILE.read_text(
            encoding="utf-8",
            errors="replace",
        )[:3500]
        print(json.dumps({
            "decision": "block",
            "reason": (
                "Tests or syntax checks failed. Review "
                ".claude/test_errors.log and fix the root cause:\n\n"
                + errors
            ),
        }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
