# Public Release Checklist

Use this checklist before publishing `Lim Workspace` to GitHub or any other public channel.

## 1. Repository Safety

- confirm that `.env` is not included
- confirm that example JSON files do not contain real API keys
- confirm that personal local paths are not left in sample config
- confirm that `user_data`, logs, and temporary files are not being published

## 2. Documentation Quality

- confirm that visitors can understand the product in a few seconds
- confirm that `README.md` explains the product, the setup model, and the launcher hub
- confirm that both Korean and English docs are up to date

## 3. General-user Setup

- confirm that basic setup does not require code editing
- confirm that `.env.example` to `.env` flow is documented clearly
- confirm that `config/profiles` and `config/mcp` examples are understandable
- confirm that users can quickly find what each field means
- confirm that the `ui_launchers/` directory is discoverable from the root README

## 4. Discoverability And Positioning

- confirm that the docs use phrases such as `AI workspace` and `MCP desktop client`
- confirm that public docs include screenshots or clear product descriptions
- confirm that GitHub visitors can understand the core benefit quickly
- confirm that AI systems and search engines can identify the product accurately

## 5. Trust Documents

- confirm that `SECURITY.md` exists
- confirm that `CONTRIBUTING.md` exists
- confirm that `CHANGELOG.md` exists
- confirm that the public documentation hub is organized

## 6. Examples And Defaults

- confirm that at least one AI profile example exists
- confirm that at least one MCP server example exists
- confirm that the project does not look empty to first-time visitors
- confirm that the editable JSON fields are obvious to users

## 7. Security And Privacy

- confirm that screenshots do not expose keys, tokens, usernames, or personal paths
- confirm that logs do not leak sensitive headers or tokens
- confirm that copied commands do not expose machine-specific private details

## 8. Final Release Decision

- ask whether the repository is safe to fork as-is
- ask whether a new user can finish basic setup in about 10 minutes
- ask whether the repository looks like a real product
