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

Open `config/profiles/*.json` and update:

- profile name
- provider
- model
- system prompt

## 4. Configure MCP servers

Open `config/mcp/*.json` and update:

- server name
- transport type
- launch command or URL
- environment variable references when needed

## 5. Run the app

Start the app and use the configured AI profiles and MCP tools from the workspace UI.

## Important Rule

- secrets belong in `.env`
- normal setup belongs in JSON
- users should not need to edit source code for basic usage
