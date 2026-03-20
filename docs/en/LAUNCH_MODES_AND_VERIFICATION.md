# Launch Modes And Verification

## Goal

`Lim Workspace` ships with three Windows entry points so the same product can be used as:

- a desktop app
- a browser or Chrome-style local app
- a local HTTP server

## Launchers

### `run_desktop.cmd`

Use this when you want the embedded desktop shell.
It starts the shared UI through `pywebview`.

### `run_browser.cmd`

Use this when you want the browser version.
It starts the local server, clears the previous process on the same port, and opens Chrome or Edge.

Default address:

- `http://127.0.0.1:38761`

### `run_server.cmd`

Use this when you only want the local HTTP server.
This is useful for testing wrappers, local integrations, and future online deployments.

## What to verify after launch

Run this short checklist:

1. An active AI profile is visible.
2. The MCP server panel shows the correct status.
3. The tool list is populated after the MCP connection test.
4. `Setup Studio` loads local AI and MCP JSON.
5. Saving AI JSON and MCP JSON works without breaking reload.
6. A chat message can trigger at least one MCP tool.

## Local MCP HTTP/SSE notes

- For loopback `http`/`sse` entries that target `127.0.0.1` or `localhost`,
  keep `command`, `args`, and `working_directory` in the JSON instead of
  saving only the URL
- This lets the workspace launch the local MCP process before connecting to
  the `/sse` endpoint
- Heavier servers such as `global_finance` may need
  `startup_timeout_seconds` in the 35-40 second range
- Raising `request_timeout_seconds` can reduce false failures during the
  initial `list_tools` handshake on slow-starting servers

## Automated checks

The repository currently includes:

- `tests/chrome_ui_smoke.py`
- `tests/browser_ui_regression.py`
- `tests/desktop_ui_smoke.py`

These scripts are intended for real launcher and UI validation, not only backend unit checks.
