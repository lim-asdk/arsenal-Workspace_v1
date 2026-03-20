# Launch Modes And Verification

## Goal

`Lim Workspace` ships as a developer-first skeleton with a small set of public launchers so the same repo can be used as:

- a desktop shell
- a browser-friendly local app
- a local HTTP server

## Launchers

### `ui_workspace_desktop_gui_launcher.py`

Use this when you want the embedded desktop shell. It starts the shared UI through `pywebview`.

### `ui_workspace_browser_mode_launcher.py`

Use this when you want the browser mode. It starts the local server and opens the local UI in a browser.

Default address:

- `http://127.0.0.1:38761`

### `ui_workspace_web_server_launcher.py`

Use this when you only want the local HTTP server. This is useful for automation, integration tests, and future online deployments.

### `ui_workspace_smoke_test_launcher.py`

Use this when you want to validate the workspace bootstrap, profile loading, and MCP wiring without opening the full UI.

### `ui_global_finance_mcp_server_launcher.py`

Use this when you want the bundled Global Finance MCP server directly.

## What To Verify After Launch

Run this short checklist:

1. An active AI profile is visible.
2. The MCP server panel shows the correct status.
3. The tool list is populated after the MCP connection test.
4. `Setup Studio` loads local AI and MCP JSON.
5. Saving AI JSON and MCP JSON works without breaking reload.
6. A chat message can trigger at least one MCP tool.

## Local MCP HTTP/SSE Notes

- For loopback `http`/`sse` entries that target `127.0.0.1` or `localhost`, keep `command`, `args`, and `working_directory` in the JSON instead of saving only the URL.
- This lets the workspace launch the local MCP process before connecting to the `/sse` endpoint.
- Heavier servers such as `global_finance` may need `startup_timeout_seconds` in the 35 to 40 second range.
- Raising `request_timeout_seconds` can reduce false failures during the initial `list_tools` handshake on slow-starting servers.

## Automated Checks

The repository currently includes:

- `tests/chrome_ui_smoke.py`
- `tests/browser_ui_regression.py`
- `tests/desktop_ui_smoke.py`

These scripts are intended for real launcher and UI validation, not only backend unit checks.
