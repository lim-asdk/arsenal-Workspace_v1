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

## Automated checks

The repository currently includes:

- `tests/chrome_ui_smoke.py`
- `tests/browser_ui_regression.py`
- `tests/desktop_ui_smoke.py`

These scripts are intended for real launcher and UI validation, not only backend unit checks.
