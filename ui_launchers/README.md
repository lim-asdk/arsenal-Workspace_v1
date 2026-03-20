# UI Launchers

This folder contains the public launcher entry points for the developer-first `Lim Workspace` skeleton.
The file names are intentionally descriptive so GitHub visitors can tell what each launcher does without opening the file first.

## Launchers

| File | Purpose | Original entry point |
| --- | --- | --- |
| `ui_workspace_desktop_gui_launcher.py` | Start the embedded desktop shell | `apps/desktop/main.py` |
| `ui_workspace_browser_mode_launcher.py` | Start browser mode and open the local UI | `apps/server/main.py` |
| `ui_workspace_web_server_launcher.py` | Start the local HTTP/API server only | `apps/server/main.py` |
| `ui_workspace_smoke_test_launcher.py` | Run the workspace smoke test | `tests/smoke_workspace.py` |
| `ui_global_finance_mcp_server_launcher.py` | Start the bundled Global Finance MCP server | `servers/global_finance/mcp_server.py` |

## Notes

- The launcher files keep the original entry point in a comment at the top of each script.
- The older `run_*.cmd` launchers remain only for compatibility with existing local workflows.
- These launchers are meant to be the public-facing entry points for GitHub visitors and contributors.
