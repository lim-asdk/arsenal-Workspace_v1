# Quick Start

This repo is a developer-first skeleton for wiring AI profiles and MCP servers into one shared workspace.

## 1. Get the project

Clone the repository or download a release package.

## 2. Set up secrets

Copy `.env.example` to `.env`, then add your own API keys or private endpoints.

Keep secrets out of public JSON files.

## 3. Configure AI profiles

Public templates live in `config/profiles/*.json`, while local runtime files live in `user_data/profiles/*.json`.

Useful fields:

- profile name
- provider
- model
- system prompt
- API key or API key reference

## 4. Configure MCP servers

Public templates live in `config/mcp/*.json`, while local runtime files live in `user_data/mcp/*.json`.

Useful fields:

- server name
- transport type
- launch command or URL
- environment variable references when needed

## 5. Run the app

Use the public launchers in `ui_launchers/`:

- `ui_workspace_desktop_gui_launcher.py`: start the embedded desktop shell
- `ui_workspace_browser_mode_launcher.py`: start browser mode and open the local UI
- `ui_workspace_web_server_launcher.py`: start the local HTTP/API backend only
- `ui_workspace_smoke_test_launcher.py`: run the workspace smoke test

## 6. Verify the first run

After the UI opens, the recommended first pass is:

1. confirm that an active AI profile is visible
2. confirm that the MCP server panel shows the expected status and tool count
3. run the AI connection test
4. run the MCP connection test
5. save the local AI JSON and local MCP JSON once through `Setup Studio`
6. send one chat request that makes the AI use an MCP tool

This verifies the launcher, setup flow, AI runtime, MCP connection, and shared UI together.

## Important Rule

- secrets belong in `.env` or local-only `user_data` JSON
- normal setup belongs in JSON
- developers should be able to extend the repo without editing source code for basic usage
