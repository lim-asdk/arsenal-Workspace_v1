from __future__ import annotations

import runpy
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
TARGET = REPO_ROOT / "servers" / "global_finance" / "mcp_server.py"

# Original entry point: servers/global_finance/mcp_server.py
# Purpose: launch the bundled Global Finance MCP server.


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
