from __future__ import annotations

import argparse
import asyncio
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional

from chrome_ui_smoke import (
    ChromeCdpClient,
    DEFAULT_URL,
    pick_free_port,
    resolve_browser,
    resolve_repo_root,
    terminate_process_tree,
    wait_for_debug_target,
)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run a visible browser regression pass against the Lim Workspace UI."
    )
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--browser-path", default="")
    parser.add_argument("--debug-port", type=int, default=0)
    parser.add_argument("--headless", action="store_true")
    return parser


def js_string(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


async def click(client: ChromeCdpClient, element_id: str) -> None:
    await client.evaluate(
        f"(() => {{ const el = document.getElementById({js_string(element_id)}); el.click(); return true; }})()"
    )


async def set_value(client: ChromeCdpClient, element_id: str, value: str) -> None:
    await client.evaluate(
        "(() => {"
        f" const el = document.getElementById({js_string(element_id)});"
        f" el.value = {js_string(value)};"
        " el.dispatchEvent(new Event('input', { bubbles: true }));"
        " return el.value.length;"
        "})()"
    )


async def select_tool(client: ChromeCdpClient, tool_name: str) -> None:
    await client.evaluate(
        "(() => {"
        " const select = document.getElementById('tool-select');"
        f" select.value = {js_string(tool_name)};"
        " select.dispatchEvent(new Event('change', { bubbles: true }));"
        " return select.value;"
        "})()"
    )


async def wait_for_toast(client: ChromeCdpClient, contains: str, timeout_seconds: int = 30) -> str:
    await client.wait_for(
        "document.getElementById('toast').textContent.includes("
        f"{js_string(contains)})",
        timeout_seconds=timeout_seconds,
    )
    return str(await client.evaluate("document.getElementById('toast').textContent"))


async def restore_editor_json(
    client: ChromeCdpClient,
    editor_id: str,
    button_id: str,
    setup_expression: str,
    original_text: str,
) -> None:
    await set_value(client, editor_id, original_text)
    await click(client, button_id)
    await client.wait_for(
        "JSON.stringify(JSON.parse("
        f"{setup_expression})) === JSON.stringify(JSON.parse({js_string(original_text)}))",
        timeout_seconds=30,
    )


async def run_regression(url: str, browser_path: Path, debug_port: int, headless: bool) -> Dict[str, Any]:
    repo_root = resolve_repo_root()
    tmp_dir = repo_root / "tmp"
    tmp_dir.mkdir(exist_ok=True)
    profile_dir = tmp_dir / f"chrome_ui_regression_profile_{int(time.time())}_{debug_port}"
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

    original_profile_text: Optional[str] = None
    original_server_text: Optional[str] = None
    original_profile_path: Optional[str] = None
    original_server_path: Optional[str] = None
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
                "window.__limWorkspaceSetup && "
                "document.getElementById('profile-json-editor').value.length > 0 && "
                "document.getElementById('server-json-editor').value.length > 0",
                timeout_seconds=25,
            )

            original_profile_text = str(
                await client.evaluate("document.getElementById('profile-json-editor').value")
            )
            original_server_text = str(
                await client.evaluate("document.getElementById('server-json-editor').value")
            )
            original_profile_path = str(await client.evaluate("window.__limWorkspaceSetup.profile.path"))
            original_server_path = str(await client.evaluate("window.__limWorkspaceSetup.server.path"))

            results["launch_badge"] = await client.evaluate("document.getElementById('launch-badge').textContent")
            results["launch_copy"] = await client.evaluate("document.getElementById('launch-copy').textContent")
            results["initial_status"] = await client.evaluate("document.getElementById('status-pill').textContent")
            results["bridge_mode"] = await client.evaluate("window.__limWorkspaceBridgeMode")
            results["profile_path"] = original_profile_path
            results["server_path"] = original_server_path

            initial_screenshot = screenshots_dir / "browser_ui_regression_setup_20260319.png"
            await client.capture_screenshot(initial_screenshot)
            results["setup_screenshot"] = str(initial_screenshot)

            await click(client, "test-ai-btn")
            results["ai_toast"] = await wait_for_toast(client, "AI")

            await click(client, "test-server-btn")
            results["server_toast"] = await wait_for_toast(client, "MCP")

            tool_names = await client.evaluate(
                "window.__limWorkspaceState.tools.map(tool => tool.name)"
            )
            results["tool_names"] = tool_names
            if not tool_names:
                raise RuntimeError("No MCP tools were available after the server test.")

            if "analyze_us_stock" in tool_names:
                await select_tool(client, "analyze_us_stock")
                await client.wait_for(
                    "document.getElementById('tool-args').value.includes('AAPL')",
                    timeout_seconds=15,
                )
                results["schema_prefill_tool"] = "analyze_us_stock"
                results["schema_prefill_args"] = await client.evaluate(
                    "document.getElementById('tool-args').value"
                )

            manual_tool_name = "get_global_top_news" if "get_global_top_news" in tool_names else tool_names[0]
            await select_tool(client, manual_tool_name)
            await set_value(client, "tool-args", "{}" if manual_tool_name != "analyze_us_stock" else '{\n  "ticker": "AAPL"\n}')
            await click(client, "run-tool-btn")
            await client.wait_for(
                "document.getElementById('tool-result').textContent.trim().length > 20",
                timeout_seconds=80,
            )
            results["manual_tool_name"] = manual_tool_name
            results["manual_tool_preview"] = await client.evaluate(
                "document.getElementById('tool-result').textContent.slice(0, 220)"
            )

            profile_json = json.loads(original_profile_text)
            profile_marker = f"Regression profile marker {int(time.time())}"
            profile_json["description"] = profile_marker
            updated_profile_text = json.dumps(profile_json, ensure_ascii=False, indent=2)
            await set_value(client, "profile-json-editor", updated_profile_text)
            await click(client, "save-profile-btn")
            await client.wait_for(
                "window.__limWorkspaceSetup && "
                f"window.__limWorkspaceSetup.profile.json_text.includes({js_string(profile_marker)})",
                timeout_seconds=30,
            )
            await click(client, "setup-refresh-btn")
            await client.wait_for(
                f"document.getElementById('profile-json-editor').value.includes({js_string(profile_marker)})",
                timeout_seconds=15,
            )
            results["profile_roundtrip_marker"] = profile_marker

            server_json = json.loads(original_server_text)
            server_marker = f"Regression server marker {int(time.time())}"
            server_json["servers"][0]["description"] = server_marker
            updated_server_text = json.dumps(server_json, ensure_ascii=False, indent=2)
            await set_value(client, "server-json-editor", updated_server_text)
            await click(client, "save-server-btn")
            await client.wait_for(
                "window.__limWorkspaceSetup && "
                f"window.__limWorkspaceSetup.server.json_text.includes({js_string(server_marker)})",
                timeout_seconds=30,
            )
            await client.wait_for(
                "window.__limWorkspaceState && window.__limWorkspaceState.tools.length >= 1",
                timeout_seconds=30,
            )
            results["server_roundtrip_marker"] = server_marker

            await click(client, "setup-import-btn")
            results["legacy_import_toast"] = await wait_for_toast(client, "Grok")

            await restore_editor_json(
                client,
                "profile-json-editor",
                "save-profile-btn",
                "window.__limWorkspaceSetup.profile.json_text",
                original_profile_text,
            )
            await restore_editor_json(
                client,
                "server-json-editor",
                "save-server-btn",
                "window.__limWorkspaceSetup.server.json_text",
                original_server_text,
            )
            results["restored_profile_json"] = True
            results["restored_server_json"] = True

            await click(client, "clear-btn")
            await client.wait_for(
                "window.__limWorkspaceState && window.__limWorkspaceState.messages.length === 0",
                timeout_seconds=20,
            )

            await set_value(
                client,
                "message-input",
                "Use the connected news tool once, then summarize the top market headlines in Korean.",
            )
            await click(client, "send-btn")
            await client.wait_for(
                "window.__limWorkspaceState && "
                "window.__limWorkspaceState.messages.length >= 2 && "
                "window.__limWorkspaceState.tool_events.length >= 1",
                timeout_seconds=90,
            )

            chat_screenshot = screenshots_dir / "browser_ui_regression_chat_20260319.png"
            await client.capture_screenshot(chat_screenshot)
            results["chat_screenshot"] = str(chat_screenshot)
            results["final_status"] = await client.evaluate("document.getElementById('status-pill').textContent")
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

        if original_profile_text and original_profile_path:
            Path(original_profile_path).write_text(original_profile_text, encoding="utf-8")
        if original_server_text and original_server_path:
            Path(original_server_path).write_text(original_server_text, encoding="utf-8")

    return results


def main() -> None:
    args = build_arg_parser().parse_args()
    browser_path = resolve_browser(args.browser_path)
    debug_port = args.debug_port or pick_free_port()
    results = asyncio.run(run_regression(args.url, browser_path, debug_port, args.headless))
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
