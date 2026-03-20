# Contributing

`Lim Workspace` is being kept public-facing and GitHub-friendly, so contributions should stay small, clear, and safe to publish.

## Before You Open A Pull Request

- run the relevant launcher or smoke test for the area you changed
- update public docs when the user-visible flow changes
- keep secrets, personal paths, and private endpoints out of commits
- prefer one feature or fix per pull request

## Code And Docs Expectations

- keep launcher and setup names descriptive
- keep comments short and useful
- prefer relative links in repository markdown
- make public docs understandable without insider context

## Validation

For changes that affect startup or MCP wiring, verify at least one of these:

- `ui_workspace_desktop_gui_launcher.py`
- `ui_workspace_browser_mode_launcher.py`
- `ui_workspace_web_server_launcher.py`
- `ui_workspace_smoke_test_launcher.py`
- `ui_global_finance_mcp_server_launcher.py`

If a change affects docs only, check that the root README and the relevant public doc page still read cleanly on GitHub.
