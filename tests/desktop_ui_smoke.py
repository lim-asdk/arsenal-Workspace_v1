from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path
from typing import Any, Dict

import webview


REPO_ROOT = Path(__file__).resolve().parents[1]

import sys

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from apps.desktop.api import LimWorkspaceDesktopAPI


def wait_for(window: webview.Window, expression: str, timeout_seconds: int = 60) -> Any:
    deadline = time.time() + timeout_seconds
    last_value = None
    while time.time() < deadline:
        last_value = window.evaluate_js(expression)
        if last_value:
            return last_value
        time.sleep(0.4)
    raise TimeoutError(f"Condition timed out: {expression!r}; last={last_value!r}")


def run_desktop_smoke() -> Dict[str, Any]:
    api = LimWorkspaceDesktopAPI()
    ui_path = REPO_ROOT / "packages" / "desktop_ui" / "web" / "index.html"
    ui_url = f"{ui_path}?desktop=1"
    results: Dict[str, Any] = {}
    failure: Dict[str, str] = {}

    window = webview.create_window(
        title="Lim Workspace Desktop Smoke",
        url=ui_url,
        js_api=api,
        width=1440,
        height=920,
        resizable=True,
        background_color="#101828",
    )

    def automate() -> None:
        try:
            time.sleep(2)
            wait_for(window, "window.__limWorkspaceReady === true", timeout_seconds=90)
            wait_for(
                window,
                "document.getElementById('profile-json-editor').value.length > 0",
                timeout_seconds=30,
            )

            results["launch_badge"] = window.evaluate_js("document.getElementById('launch-badge').textContent")
            results["launch_copy"] = window.evaluate_js("document.getElementById('launch-copy').textContent")
            results["status"] = window.evaluate_js("document.getElementById('status-pill').textContent")
            results["bridge_mode"] = window.evaluate_js("window.__limWorkspaceBridgeMode")

            window.evaluate_js("document.getElementById('test-ai-btn').click(); true;")
            wait_for(
                window,
                "document.getElementById('toast').textContent.includes('AI')",
                timeout_seconds=30,
            )
            results["ai_toast"] = window.evaluate_js("document.getElementById('toast').textContent")

            window.evaluate_js("document.getElementById('test-server-btn').click(); true;")
            wait_for(
                window,
                "document.getElementById('toast').textContent.includes('MCP')",
                timeout_seconds=30,
            )
            results["server_toast"] = window.evaluate_js("document.getElementById('toast').textContent")

            window.evaluate_js(
                "document.getElementById('message-input').value = "
                "'Use the connected news tool once and summarize the top market headlines in Korean.'; true;"
            )
            window.evaluate_js("document.getElementById('send-btn').click(); true;")
            wait_for(
                window,
                "window.__limWorkspaceState && "
                "window.__limWorkspaceState.messages.length >= 2 && "
                "window.__limWorkspaceState.tool_events.length >= 1",
                timeout_seconds=90,
            )
            results["message_count"] = window.evaluate_js("window.__limWorkspaceState.messages.length")
            results["tool_event_count"] = window.evaluate_js("window.__limWorkspaceState.tool_events.length")
            results["assistant_preview"] = window.evaluate_js(
                "(() => {"
                " const nodes = document.querySelectorAll('.message.assistant .message-body');"
                " return nodes.length ? nodes[nodes.length - 1].textContent.slice(0, 320) : '';"
                "})()"
            )
        except Exception as exc:
            failure["error"] = str(exc)
        finally:
            try:
                window.destroy()
            except Exception:
                pass

    def on_loaded() -> None:
        thread = threading.Thread(target=automate, daemon=True)
        thread.start()

    window.events.loaded += on_loaded
    webview.start(debug=False)
    api.shutdown()

    if failure:
        raise RuntimeError(failure["error"])
    return results


def main() -> None:
    results = run_desktop_smoke()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
