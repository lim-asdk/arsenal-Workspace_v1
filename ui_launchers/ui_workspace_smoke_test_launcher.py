from __future__ import annotations

import runpy
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
TARGET = REPO_ROOT / "tests" / "smoke_workspace.py"

# Original entry point: tests/smoke_workspace.py
# Purpose: run the workspace bootstrap smoke test.


def main() -> None:
    original_argv = sys.argv[:]
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    sys.argv[0] = str(TARGET)
    try:
        runpy.run_path(str(TARGET), run_name="__main__")
    finally:
        sys.argv[:] = original_argv


if __name__ == "__main__":
    main()
