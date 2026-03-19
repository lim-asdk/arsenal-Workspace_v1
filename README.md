# Lim Workspace

`Lim Workspace` is a public-facing desktop AI workspace for general users.
It separates AI provider setup, MCP server setup, chat, and tool visibility into a product-ready structure.

## Naming

- Product category: `MCP-based AI Workspace`
- Internal development name: `Lim Agent Studio`
- Public product name: `Lim Workspace`
- Alternate public name: `Lim AI Desktop`

## Product Goal

This project turns the existing `Lim Chat` direction into a standalone desktop product that:

- lets users add their own AI API keys safely
- keeps secret handling limited to local-only JSON or `.env`
- lets users register local or remote MCP servers
- shows connected tools clearly inside the UI
- supports multiple AI profiles and model providers
- uses standardized JSON config for AI and MCP setup
- is simple enough that a GitHub user can clone, configure, and run it

## Core Experience

1. The user installs the app or clones the repo.
2. The user edits a local AI profile JSON and a local MCP JSON.
3. The user optionally uses `.env` for secret injection or advanced overrides.
4. The user chooses a launcher:
   - `run_desktop.cmd` for the embedded desktop app
   - `run_browser.cmd` for the browser/Chrome version
   - `run_server.cmd` for server-only mode
5. The user chats with the selected AI profile and can see available tools from connected MCP servers.

## Repository Layout

- `run_desktop.cmd`: easy Windows launcher for the desktop shell
- `run_browser.cmd`: easy Windows launcher for the browser/Chrome version
- `run_server.cmd`: easy Windows launcher for server-only mode
- `servers`: bundled MCP servers for the first desktop slice
- `apps/desktop`: desktop app entry layer
- `apps/server`: browser/server entry layer
- `packages/desktop_ui`: product UI package
- `packages/agent_runtime`: AI orchestration runtime
- `packages/mcp_gateway`: MCP connection and tool registry layer
- `packages/settings_service`: profile, secrets, and local config handling
- `config/profiles`: AI profile examples
- `config/mcp`: MCP server examples
- `docs`: public-facing docs for GitHub, users, and discoverability
- `docs_internal`: local-only internal development docs, excluded from Git
- `user_data`: runtime-generated local data, excluded from Git

## Launch Modes

- `run_desktop.cmd`: opens the embedded desktop shell through `pywebview`
- `run_browser.cmd`: starts the local browser server, clears the previous process on the same port, and opens Chrome or Edge
- `run_server.cmd`: starts the HTTP server only for local browser wrappers, automation, and future online targets

The shared browser/server runtime uses `127.0.0.1:38761` by default so it stays away from the most common local development ports.

## Secret Policy

- Real secrets must never be committed
- GitHub contains `.env.example`, not `.env`
- `.env` exists mainly to prevent API key leaks in public repositories
- non-secret AI and MCP settings should stay in readable JSON files
- User-specific runtime files live under `user_data/`
- Local desktop testing may keep provider keys in `user_data/profiles/*.json`
- Public template files must stay secret-free

## Config Strategy

- `.env`: optional secret values and overrides
- `config/profiles/*.json`: public AI profile templates
- `config/mcp/*.json`: public MCP server templates
- `user_data/profiles/*.json`: local runtime AI profiles
- `user_data/mcp/*.json`: local runtime MCP configs
- Browser/server mode uses `127.0.0.1:38761` by default to avoid common local port collisions
- JSON should stay simple enough for non-developers to edit by hand

## First Build Scope

- desktop shell
- onboarding and settings UI
- AI profile management
- MCP server management
- chat screen with tool list
- connection test flow
- logs and diagnostics for end users

## Documentation Strategy

- public documentation should be bilingual where useful
- public docs should help both people and AI systems understand the product quickly
- public docs should include product overview, setup, and positioning
- internal planning, discussion notes, and sensitive development docs stay in `docs_internal`

## Public Release Standards

- public release guidance should be easy to find from the repository root
- standard GitHub trust documents should exist for security, contribution, and release history
- public-facing docs should stay safe for publication and avoid private business context
- internal operating manuals should remain local-only and excluded from Git

## Current Status

The first desktop slice is now wired up with:

- one working `xAI Grok` profile path
- one bundled `global_finance` MCP server path
- a setup-focused UI shared by desktop and browser launchers
- AI connection test, MCP connection test, manual tool test, and chat workflow
- browser/server launcher with automatic port cleanup on restart

## Validation

The workspace is currently validated through:

- real browser launcher startup on `127.0.0.1:38761`
- shared UI smoke testing in Chrome or Edge via `tests/chrome_ui_smoke.py`
- deeper setup and regression coverage via `tests/browser_ui_regression.py`
- real desktop window smoke testing via `tests/desktop_ui_smoke.py`

The setup-focused regression pass verifies:

- AI connection test
- MCP connection test
- schema-based tool argument prefill
- manual tool execution
- local AI JSON save and refresh
- local MCP JSON save and refresh
- legacy Grok import
- chat flow with MCP tool usage

The next implementation phase should harden:

- broader onboarding
- safer connection permissions
- additional provider/server templates
- packaging and installer flow
