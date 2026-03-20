from __future__ import annotations

import asyncio
import json
import logging
import os
import subprocess
import threading
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from mcp import ClientSession, StdioServerParameters
from mcp.client.sse import sse_client
from mcp.client.stdio import stdio_client
from mcp.types import Tool

from packages.settings_service.config_store import ConfigStore
from packages.settings_service.models import MCPServerConfig

logger = logging.getLogger("LimWorkspace.MCP")


@dataclass(slots=True)
class McpToolRecord:
    server_id: str
    server_label: str
    tool: Tool

    def as_dict(self) -> Dict[str, Any]:
        payload = self.tool.model_dump()
        payload["server_id"] = self.server_id
        payload["server_label"] = self.server_label
        return payload


class ManagedMcpSession:
    def __init__(self, config: MCPServerConfig, runtime_config: Dict[str, Any]):
        self.config = config
        self.runtime_config = runtime_config
        self.status = "stopped"
        self.error_message = ""
        self.tools: List[Tool] = []
        self.session: Optional[ClientSession] = None
        self._thread: Optional[threading.Thread] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._stop_event: Optional[asyncio.Event] = None
        self._ready_event = threading.Event()
        self._proc: Optional[subprocess.Popen[Any]] = None
        self._started_at = 0.0

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self.status = "connecting"
        self.error_message = ""
        self.tools = []
        self._ready_event.clear()
        self._started_at = time.monotonic()
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self.status = "stopped"
        if self._loop and self._stop_event and not self._loop.is_closed():
            self._loop.call_soon_threadsafe(self._stop_event.set)
        if self._proc and self._proc.poll() is None:
            try:
                self._proc.terminate()
                self._proc.wait(timeout=5)
            except Exception:
                try:
                    self._proc.kill()
                except Exception:
                    pass
            finally:
                self._proc = None

    def wait_until_ready(self, timeout_seconds: int) -> bool:
        self._ready_event.wait(timeout=timeout_seconds)
        return self.status == "connected"

    def remaining_startup_seconds(self, configured_timeout: int) -> float:
        if not self._started_at:
            return float(configured_timeout)
        elapsed = time.monotonic() - self._started_at
        return max(0.0, float(configured_timeout) - elapsed)

    def summary(self) -> Dict[str, Any]:
        return {
            "id": self.config.id,
            "label": self.config.label,
            "transport": self.config.transport,
            "enabled": self.config.enabled,
            "status": self.status,
            "error_message": self.error_message,
            "tool_count": len(self.tools),
            "source_path": self.config.source_path,
            "display_source_path": self.config.display_source_path,
        }

    def call_tool_sync(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        if not self.session or not self._loop or self.status != "connected":
            raise RuntimeError("MCP server is not connected.")

        future = asyncio.run_coroutine_threadsafe(
            self.session.call_tool(tool_name, arguments),
            self._loop,
        )
        result = future.result(timeout=90)
        text_chunks = [chunk.text for chunk in result.content if getattr(chunk, "type", "") == "text"]
        combined_text = "\n".join(text_chunks).strip()
        try:
            parsed = json.loads(combined_text) if combined_text else {}
        except json.JSONDecodeError:
            parsed = {"text": combined_text}

        return {
            "tool_name": tool_name,
            "arguments": arguments,
            "content_text": combined_text,
            "content_json": parsed,
        }

    def _run_loop(self) -> None:
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        self._stop_event = asyncio.Event()
        try:
            self._loop.run_until_complete(self._connect())
        finally:
            self.session = None
            self._loop.close()

    async def _connect(self) -> None:
        startup_timeout = max(int(self.runtime_config.get("startup_timeout_seconds", 20)), 1)
        deadline = asyncio.get_running_loop().time() + startup_timeout
        delay_seconds = 0.5
        last_error: Optional[Exception] = None

        try:
            while True:
                try:
                    if self.config.transport == "stdio":
                        await self._connect_stdio()
                        return
                    if self.config.transport in {"sse", "http"}:
                        self._launch_local_sse_server_if_needed()
                        await self._connect_sse()
                        return
                    raise ValueError(f"Unsupported MCP transport: {self.config.transport}")
                except Exception as exc:
                    last_error = exc
                    if not self._should_retry_sse_connection(deadline):
                        raise
                    logger.warning(
                        "Retrying MCP server '%s' while waiting for HTTP/SSE startup: %s",
                        self.config.id,
                        exc,
                    )
                    await asyncio.sleep(delay_seconds)
                    delay_seconds = min(delay_seconds * 2, 2.0)
        except Exception as exc:
            final_error = last_error or exc
            self.status = "error"
            self.error_message = str(final_error)
            logger.exception("Failed to connect MCP server '%s'", self.config.id)
            self._ready_event.set()

    async def _connect_stdio(self) -> None:
        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        env.update(self.runtime_config.get("env", {}))
        params = StdioServerParameters(
            command=self.runtime_config.get("command") or "python",
            args=self.runtime_config.get("args", []),
            env=env,
            cwd=self.runtime_config.get("cwd"),
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await self._manage_session(session)

    async def _connect_sse(self) -> None:
        url = self.runtime_config.get("url")
        if not url:
            raise ValueError("URL is required for HTTP/SSE MCP servers.")
        async with sse_client(url=url, headers=self.runtime_config.get("headers", {})) as (read, write):
            async with ClientSession(read, write) as session:
                await self._manage_session(session)

    def _build_launch_spec(self) -> tuple[str, List[str], Dict[str, str], Optional[str]]:
        command = self.runtime_config.get("command") or "python"
        args = list(self.runtime_config.get("args", []))
        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        env.update(self.runtime_config.get("env", {}))
        cwd = self.runtime_config.get("cwd")
        return command, args, env, cwd

    def _launch_local_sse_server_if_needed(self) -> None:
        url = self.runtime_config.get("url") or ""
        if not self._is_loopback_url(url):
            return
        if self._proc and self._proc.poll() is None:
            return

        command = self.runtime_config.get("command")
        args = self.runtime_config.get("args", [])
        if not command or not args:
            return

        cmd, launch_args, env, cwd = self._build_launch_spec()
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        self._proc = subprocess.Popen(
            [cmd, *launch_args],
            cwd=cwd,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=creationflags,
        )
        logger.info("Launched local MCP HTTP/SSE server '%s' for %s", self.config.id, url)

    def _should_retry_sse_connection(self, deadline: float) -> bool:
        if self.config.transport not in {"sse", "http"}:
            return False
        if self._stop_event and self._stop_event.is_set():
            return False
        return asyncio.get_running_loop().time() < deadline

    @staticmethod
    def _is_loopback_url(url: str) -> bool:
        if not url:
            return False
        hostname = urlparse(url).hostname
        return hostname in {"127.0.0.1", "localhost", "::1"}

    async def _manage_session(self, session: ClientSession) -> None:
        self.session = session
        request_timeout = max(int(self.runtime_config.get("request_timeout_seconds", 30)), 1)
        await asyncio.wait_for(session.initialize(), timeout=request_timeout)
        tool_result = await asyncio.wait_for(session.list_tools(), timeout=request_timeout)
        self.tools = list(tool_result.tools)
        self.status = "connected"
        self.error_message = ""
        self._ready_event.set()
        if self._stop_event is not None:
            await self._stop_event.wait()


class McpWorkspaceManager:
    def __init__(self, config_store: ConfigStore):
        self.config_store = config_store
        self.configs: Dict[str, MCPServerConfig] = {}
        self.sessions: Dict[str, ManagedMcpSession] = {}

    def set_configs(self, server_configs: List[MCPServerConfig]) -> None:
        self.disconnect_all()
        self.configs = {config.id: config for config in server_configs}
        self.sessions = {}

    def autoconnect_enabled(self, wait: bool = False) -> None:
        # Start enabled servers without blocking app startup unless a caller explicitly asks to wait.
        for config in self.configs.values():
            if config.enabled:
                self.connect_server(config.id, wait=wait)

    def connect_server(self, server_id: str, wait: bool = True) -> Dict[str, Any]:
        config = self.configs.get(server_id)
        if not config:
            raise KeyError(f"Unknown MCP server: {server_id}")

        existing = self.sessions.get(server_id)
        if existing:
            if existing.status == "connected":
                return existing.summary()
            if existing.status == "connecting":
                if wait:
                    existing.wait_until_ready(existing.runtime_config.get("startup_timeout_seconds", 20))
                return existing.summary()

        runtime_config = self.config_store.resolve_server_runtime(config)
        session = ManagedMcpSession(config, runtime_config)
        self.sessions[server_id] = session
        session.start()
        if wait:
            session.wait_until_ready(runtime_config.get("startup_timeout_seconds", 20))
        return session.summary()

    def disconnect_server(self, server_id: str) -> Dict[str, Any]:
        session = self.sessions.pop(server_id, None)
        if not session:
            config = self.configs.get(server_id)
            if not config:
                raise KeyError(f"Unknown MCP server: {server_id}")
            return {
                "id": config.id,
                "label": config.label,
                "transport": config.transport,
                "enabled": config.enabled,
                "status": "stopped",
                "error_message": "",
                "tool_count": 0,
                "source_path": config.source_path,
                "display_source_path": config.display_source_path,
            }
        session.stop()
        return session.summary()

    def disconnect_all(self) -> None:
        for session in list(self.sessions.values()):
            session.stop()
        self.sessions = {}

    def get_server_states(self) -> List[Dict[str, Any]]:
        states: List[Dict[str, Any]] = []
        for config in self.configs.values():
            session = self.sessions.get(config.id)
            if session:
                states.append(session.summary())
            else:
                states.append(
                    {
                        "id": config.id,
                        "label": config.label,
                        "transport": config.transport,
                        "enabled": config.enabled,
                        "status": "stopped",
                        "error_message": "",
                        "tool_count": 0,
                        "source_path": config.source_path,
                        "display_source_path": config.display_source_path,
                    }
                )
        return states

    def get_tool_records(self) -> List[McpToolRecord]:
        records: List[McpToolRecord] = []
        for server_id, session in self.sessions.items():
            if session.status != "connected":
                continue
            for tool in session.tools:
                records.append(
                    McpToolRecord(
                        server_id=server_id,
                        server_label=session.config.label,
                        tool=tool,
                    )
                )
        return records

    def get_tool_payloads(self) -> List[Dict[str, Any]]:
        return [record.as_dict() for record in self.get_tool_records()]

    def build_openai_tools(self) -> List[Dict[str, Any]]:
        tools: List[Dict[str, Any]] = []
        seen_names: set[str] = set()
        for record in self.get_tool_records():
            if record.tool.name in seen_names:
                continue
            seen_names.add(record.tool.name)
            schema = record.tool.inputSchema or {"type": "object", "properties": {}}
            tools.append(
                {
                    "type": "function",
                    "function": {
                        "name": record.tool.name,
                        "description": record.tool.description or record.tool.name,
                        "parameters": schema,
                    },
                }
            )
        return tools

    def call_tool(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        server_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        target_session: Optional[ManagedMcpSession] = None
        if server_id:
            target_session = self.sessions.get(server_id)
        else:
            for session in self.sessions.values():
                if any(tool.name == tool_name for tool in session.tools):
                    target_session = session
                    break

        if not target_session:
            raise RuntimeError(f"No connected server provides tool '{tool_name}'.")

        result = target_session.call_tool_sync(tool_name, arguments)
        result["server_id"] = target_session.config.id
        result["server_label"] = target_session.config.label
        return result
