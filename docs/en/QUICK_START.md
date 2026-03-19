# Quick Start

## 1. Get the project

Clone the repository or download a release package.

## 2. Set up secrets

Copy `.env.example` to `.env`, then enter your own API keys.

`.env` is mainly for:

- AI provider API keys
- private tokens
- sensitive endpoint values

## 3. Configure AI profiles

Public templates live in `config/profiles/*.json`,
while local runtime files live in `user_data/profiles/*.json`.

Update:

- profile name
- provider
- model
- system prompt
- API key or API key reference

## 4. Configure MCP servers

Public templates live in `config/mcp/*.json`,
while local runtime files live in `user_data/mcp/*.json`.

Update:

- server name
- transport type
- launch command or URL
- environment variable references when needed

## 5. Run the app

On Windows, use one of these launchers:

- `run_desktop.cmd`: start the embedded desktop app
- `run_browser.cmd`: start the browser/Chrome version
- `run_server.cmd`: start server-only mode

The browser/server launcher uses `127.0.0.1:38761` by default and is designed to clear the previous process on the same port before restarting.

## 6. Verify the first run

After the UI opens, the recommended first pass is:

1. confirm that an active AI profile is visible
2. confirm that the MCP server panel shows the expected status and tool count
3. run the AI connection test
4. run the MCP connection test
5. save the local AI JSON and local MCP JSON once through `Setup Studio`
6. send one chat request that makes the AI use an MCP tool

This is the fastest way to confirm that the launcher, setup flow, AI runtime, MCP connection, and shared UI are all working together.

## Important Rule

- secrets belong in `.env` or local-only `user_data` JSON
- normal setup belongs in JSON
- users should not need to edit source code for basic usage
