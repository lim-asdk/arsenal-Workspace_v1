from __future__ import annotations

import json
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from apps.desktop.api import LimWorkspaceDesktopAPI


def main() -> None:
    api = LimWorkspaceDesktopAPI()
    state = api.get_bootstrap_state()
    print(
        json.dumps(
            {
                "profiles": [item["id"] for item in state["profiles"]],
                "servers": [item["id"] for item in state["servers"]],
                "tools": [item["name"] for item in state["tools"]],
                "active_profile_id": state["active_profile_id"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )

    for server in state["servers"]:
        if server["status"] == "connected":
            print(f"Connected server: {server['id']} ({server['tool_count']} tools)")


if __name__ == "__main__":
    main()
