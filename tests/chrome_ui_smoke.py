from __future__ import annotations

import argparse
import asyncio
import base64
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, Optional

import websockets


DEFAULT_URL = "http://127.0.0.1:38761/"
DEFAULT_DEBUG_PORT = 0


def resolve_repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def resolve_browser(explicit_path: str) -> Path:
    candidates = []
    if explicit_path:
        candidates.append(Path(explicit_path))
    candidates.extend(
        [
            Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
            Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
            Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
            Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        ]
    )
    for candidate in candidates:
        if candidate.exists():
            return candidate
    raise FileNotFoundError("Chrome or Edge executable was not found.")


def fetch_json(url: str) -> Any:
    with urllib.request.urlopen(url, timeout=5) as response:
        return json.loads(response.read().decode("utf-8"))


def pick_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def terminate_process_tree(process: subprocess.Popen[Any]) -> None:
    if process.poll() is not None:
        return

    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return

    try:
        process.terminate()
        process.wait(timeout=5)
    except Exception:
        process.kill()


def wait_for_debug_target(debug_port: int, target_url: str, timeout_seconds: int = 30) -> Dict[str, Any]:
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        try:
            tabs = fetch_json(f"http://127.0.0.1:{debug_port}/json/list")
        except urllib.error.URLError:
            time.sleep(0.4)
            continue

        for tab in tabs:
            tab_url = str(tab.get("url", ""))
            if tab.get("type") == "page" and tab_url.startswith(target_url):
                return tab
        time.sleep(0.4)

    raise TimeoutError(f"Chrome debug target did not become ready for {target_url}")


class ChromeCdpClient:
    def __init__(self, websocket_url: str):
        self.websocket_url = websocket_url
        self.websocket: Optional[websockets.ClientConnection] = None
        self.message_id = 0

    async def __aenter__(self) -> "ChromeCdpClient":
        self.websocket = await websockets.connect(self.websocket_url, max_size=8_000_000)
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        if self.websocket:
            await self.websocket.close()

    async def call(self, method: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if not self.websocket:
            raise RuntimeError("CDP websocket is not connected.")
        self.message_id += 1
        request_id = self.message_id
        await self.websocket.send(
            json.dumps(
                {
                    "id": request_id,
                    "method": method,
                    "params": params or {},
                }
            )
        )

        while True:
            raw = await self.websocket.recv()
            payload = json.loads(raw)
            if payload.get("id") != request_id:
                continue
            if "error" in payload:
                raise RuntimeError(f"CDP error for {method}: {payload['error']}")
            return payload.get("result", {})

    async def evaluate(self, expression: str) -> Any:
        result = await self.call(
            "Runtime.evaluate",
            {
                "expression": expression,
                "returnByValue": True,
                "awaitPromise": True,
            },
        )
        return result.get("result", {}).get("value")

    async def wait_for(self, expression: str, timeout_seconds: int = 40) -> Any:
        deadline = time.time() + timeout_seconds
        last_value = None
        while time.time() < deadline:
            last_value = await self.evaluate(expression)
            if last_value:
                return last_value
            await asyncio.sleep(0.4)
        raise TimeoutError(f"Condition timed out: {expression!r}; last={last_value!r}")

    async def capture_screenshot(self, target_path: Path) -> None:
        await self.call("Page.bringToFront")
        screenshot = await self.call("Page.captureScreenshot", {"format": "png", "fromSurface": True})
        target_path.write_bytes(base64.b64decode(screenshot["data"]))


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run a visible Chrome UI smoke test for Lim Workspace.")
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--browser-path", default="")
    parser.add_argument("--debug-port", type=int, default=DEFAULT_DEBUG_PORT)
    parser.add_argument("--headless", action="store_true")
    return parser


async def run_smoke(url: str, browser_path: Path, debug_port: int, headless: bool) -> Dict[str, Any]:
    repo_root = resolve_repo_root()
    tmp_dir = repo_root / "tmp"
    tmp_dir.mkdir(exist_ok=True)
    profile_dir = tmp_dir / f"chrome_ui_smoke_profile_{int(time.time())}_{debug_port}"
    screenshots_dir = repo_root / "docs_internal" / "screenshots"
    screenshots_dir.mkdir(parents=True, exist_ok=True)

    launch_args = [
        str(browser_path),
        f"--remote-debugging-port={debug_port}",
        f"--user-data-dir={profile_dir}",
        "--new-window",
        "--disable-first-run-ui",
        "--disable-default-apps",
        "--disable-popup-blocking",
        "--no-first-run",
        "--no-default-browser-check",
    ]
    if headless:
        launch_args.append("--headless=new")
    launch_args.append(url)

    process = subprocess.Popen(launch_args)

    results: Dict[str, Any] = {
        "browser": str(browser_path),
        "url": url,
        "debug_port": debug_port,
    }

    try:
        target = wait_for_debug_target(debug_port, url)

        async with ChromeCdpClient(target["webSocketDebuggerUrl"]) as client:
            await client.call("Page.enable")
            await client.call("Runtime.enable")
            await client.wait_for("window.__limWorkspaceReady === true", timeout_seconds=50)
            await client.wait_for(
                "document.getElementById('profile-json-editor').value.length > 0",
                timeout_seconds=20,
            )

            initial_screenshot = screenshots_dir / "browser_ui_initial_20260319.png"
            await client.capture_screenshot(initial_screenshot)
            results["initial_screenshot"] = str(initial_screenshot)

            await client.evaluate("document.getElementById('test-ai-btn').click(); true;")
            await client.wait_for(
                "document.getElementById('toast').textContent.includes('AI 응답')",
                timeout_seconds=25,
            )
            results["ai_toast"] = await client.evaluate("document.getElementById('toast').textContent")

            await client.evaluate("document.getElementById('test-server-btn').click(); true;")
            await client.wait_for(
                "document.getElementById('toast').textContent.includes('MCP 도구')",
                timeout_seconds=25,
            )
            results["server_toast"] = await client.evaluate("document.getElementById('toast').textContent")

            await client.evaluate(
                "document.getElementById('message-input').value = "
                "'Use the connected news tool once and summarize the top market headlines in Korean.'; true;"
            )
            await client.evaluate("document.getElementById('send-btn').click(); true;")
            await client.wait_for(
                "window.__limWorkspaceState && "
                "window.__limWorkspaceState.messages.length >= 2 && "
                "window.__limWorkspaceState.tool_events.length >= 1",
                timeout_seconds=80,
            )

            final_screenshot = screenshots_dir / "browser_ui_after_chat_20260319.png"
            await client.capture_screenshot(final_screenshot)
            results["final_screenshot"] = str(final_screenshot)
            results["status"] = await client.evaluate("document.getElementById('status-pill').textContent")
            results["launch_badge"] = await client.evaluate("document.getElementById('launch-badge').textContent")
            results["message_count"] = await client.evaluate("window.__limWorkspaceState.messages.length")
            results["tool_event_count"] = await client.evaluate("window.__limWorkspaceState.tool_events.length")
            results["assistant_preview"] = await client.evaluate(
                "(() => {"
                " const nodes = document.querySelectorAll('.message.assistant .message-body');"
                " return nodes.length ? nodes[nodes.length - 1].textContent.slice(0, 320) : '';"
                "})()"
            )
    finally:
        terminate_process_tree(process)
        shutil.rmtree(profile_dir, ignore_errors=True)

    return results


def main() -> None:
    args = build_arg_parser().parse_args()
    browser_path = resolve_browser(args.browser_path)
    debug_port = args.debug_port or pick_free_port()
    results = asyncio.run(run_smoke(args.url, browser_path, debug_port, args.headless))
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
