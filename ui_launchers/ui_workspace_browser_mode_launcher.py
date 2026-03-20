from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SERVER_TARGET = REPO_ROOT / "apps" / "server" / "main.py"

# Original entry point: apps/server/main.py
# Purpose: launch the browser-facing server and open the UI in a browser.


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Launch the Lim Workspace browser mode."
    )
    parser.add_argument(
        "--host",
        default=os.environ.get("LIM_WORKSPACE_HOST", "127.0.0.1"),
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("LIM_WORKSPACE_PORT", "38761")),
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Start the server without opening a browser window.",
    )
    return parser.parse_args()


def wait_for_health(url: str, timeout_seconds: int = 30) -> None:
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=3) as response:
                payload = json.loads(response.read().decode("utf-8"))
                if payload.get("status") == "ok":
                    return
        except Exception:
            time.sleep(0.4)
    raise TimeoutError(f"Server did not become ready at {url}")


def open_browser(url: str) -> None:
    if os.name == "nt":
        os.startfile(url)  # type: ignore[attr-defined]
        return
    webbrowser.open(url)


def main() -> None:
    args = parse_args()
    server_url = f"http://{args.host}:{args.port}"
    health_url = f"{server_url}/api/health"

    server_process = subprocess.Popen(
        [
            sys.executable,
            str(SERVER_TARGET),
            "--host",
            args.host,
            "--port",
            str(args.port),
        ],
        cwd=str(REPO_ROOT),
    )

    try:
        wait_for_health(health_url)
        if not args.no_browser:
            open_browser(server_url)
        server_process.wait()
    except KeyboardInterrupt:
        pass
    finally:
        if server_process.poll() is None:
            server_process.terminate()
            try:
                server_process.wait(timeout=10)
            except Exception:
                server_process.kill()


if __name__ == "__main__":
    main()
