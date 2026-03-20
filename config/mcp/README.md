# MCP Configs

This folder stores standardized MCP server JSON files.

Rules:

- keep API keys and tokens out of JSON
- reference secrets by env variable name
- support `stdio`, `http`, and `sse`
- keep the file understandable for normal users
- local loopback `http`/`sse` entries may still keep `command`, `args`, and
  `working_directory` so the workspace can launch the backing MCP process
- use `startup_timeout_seconds` generously for heavier local servers that need
  extra time before their `/sse` endpoint starts accepting connections
