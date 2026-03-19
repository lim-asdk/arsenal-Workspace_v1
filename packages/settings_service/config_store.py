from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from packages.settings_service.env_loader import EnvLoader
from packages.settings_service.models import AIProfile, MCPServerConfig
from packages.settings_service.paths import WorkspacePaths

logger = logging.getLogger("LimWorkspace.ConfigStore")


class ConfigStore:
    def __init__(self, paths: WorkspacePaths, env_loader: EnvLoader):
        self.paths = paths
        self.env_loader = env_loader
        self._warnings: List[Dict[str, str]] = []

    def clear_warnings(self) -> None:
        self._warnings = []

    def get_warnings(self) -> List[Dict[str, str]]:
        return list(self._warnings)

    def to_display_path(self, path: Path | str | None) -> str:
        if not path:
            return ""
        candidate = Path(path)
        try:
            return str(candidate.resolve().relative_to(self.paths.repo_root.resolve()))
        except Exception:
            return candidate.name or str(candidate)

    def load_profiles(self) -> List[AIProfile]:
        merged: Dict[str, AIProfile] = {}
        for directory in (self.paths.public_profile_dir, self.paths.user_profile_dir):
            for path in self._iter_json_files(directory):
                profile = self._parse_profile(path)
                if profile:
                    merged[profile.id] = profile
        return sorted(merged.values(), key=lambda item: item.label.lower())

    def load_servers(self) -> List[MCPServerConfig]:
        merged: Dict[str, MCPServerConfig] = {}
        for directory in (self.paths.public_mcp_dir, self.paths.user_mcp_dir):
            for path in self._iter_json_files(directory):
                for server in self._parse_servers(path):
                    merged[server.id] = server
        return sorted(merged.values(), key=lambda item: item.label.lower())

    def resolve_profile(self, profile: AIProfile) -> AIProfile:
        profile.resolved_api_key = profile.api_key or self.env_loader.get(profile.api_key_env, "")
        if profile.base_url_env:
            profile.resolved_base_url = self.env_loader.get(profile.base_url_env, "")
        elif profile.base_url:
            profile.resolved_base_url = profile.base_url
        else:
            profile.resolved_base_url = self.default_base_url(profile.provider)
        return profile

    def resolve_server_runtime(self, server: MCPServerConfig) -> Dict[str, Any]:
        base_values = {
            "REPO_ROOT": str(self.paths.repo_root),
            "SERVER_ROOT": str(self.paths.repo_root / "servers"),
            "USER_DATA_ROOT": str(self.paths.user_data_dir),
            "CURRENT_PYTHON": sys.executable,
        }
        command = server.command
        if server.command_env:
            command = self.env_loader.get(server.command_env, command or "")
        command = self.env_loader.resolve_placeholders(command, base_values)
        if command and command.lower() in {"python", "python.exe"}:
            command = sys.executable

        args = [
            self.env_loader.resolve_placeholders(argument, base_values)
            for argument in server.args
        ]
        working_directory = self.env_loader.resolve_placeholders(
            server.working_directory, base_values
        )
        url = self.env_loader.resolve_placeholders(server.url, base_values)

        headers = {
            key: self.env_loader.resolve_placeholders(value, base_values) or ""
            for key, value in server.headers.items()
        }
        for header_name, env_name in server.headers_env.items():
            env_value = self.env_loader.get(env_name, "")
            if env_value:
                headers[header_name] = env_value

        runtime_env = {
            key: self.env_loader.resolve_placeholders(value, base_values) or ""
            for key, value in server.env.items()
        }
        for target_name, source_env in server.env_refs.items():
            env_value = self.env_loader.get(source_env, "")
            if env_value:
                runtime_env[target_name] = env_value

        return {
            "id": server.id,
            "label": server.label,
            "transport": server.transport,
            "command": command,
            "args": args,
            "cwd": working_directory,
            "url": url,
            "headers": headers,
            "env": runtime_env,
            "startup_timeout_seconds": server.startup_timeout_seconds,
            "request_timeout_seconds": server.request_timeout_seconds,
        }

    @staticmethod
    def default_base_url(provider: str) -> Optional[str]:
        provider_key = provider.lower()
        if provider_key in {"xai", "grok"}:
            return "https://api.x.ai/v1"
        if provider_key == "openai":
            return "https://api.openai.com/v1"
        return None

    @staticmethod
    def _iter_json_files(directory: Path) -> Iterable[Path]:
        if not directory.exists():
            return []
        skipped_markers = (".example.", ".template.")
        return sorted(
            path
            for path in directory.glob("*.json")
            if path.is_file() and not any(marker in path.name for marker in skipped_markers)
        )

    def _parse_profile(self, path: Path) -> Optional[AIProfile]:
        data = self._load_json(path)
        if not data:
            return None

        required = ["id", "label", "provider", "model"]
        if any(not data.get(field) for field in required):
            self._add_warning(path, "AI profile JSON is missing one or more required fields.")
            return None
        if not data.get("api_key") and not data.get("api_key_env"):
            self._add_warning(path, "AI profile JSON needs either 'api_key' or 'api_key_env'.")
            return None

        profile = AIProfile(
            id=str(data["id"]),
            label=str(data["label"]),
            provider=str(data["provider"]),
            model=str(data["model"]),
            api_key_env=str(data.get("api_key_env", "")),
            api_key=str(data.get("api_key", "")),
            enabled=bool(data.get("enabled", True)),
            schema_version=str(data.get("schema_version", "1.0")),
            description=str(data.get("description", "")),
            base_url=data.get("base_url"),
            base_url_env=data.get("base_url_env"),
            system_prompt=str(data.get("system_prompt", "")),
            temperature=float(data.get("temperature", 0.2)),
            tool_mode=str(data.get("tool_mode", "auto")),
            max_output_tokens=int(data.get("max_output_tokens", 2048)),
            visible_in_launcher=bool(data.get("visible_in_launcher", True)),
            source_path=str(path),
            display_source_path=self.to_display_path(path),
            extra={
                key: value
                for key, value in data.items()
                if key
                not in {
                    "id",
                    "label",
                    "provider",
                    "model",
                    "api_key",
                    "api_key_env",
                    "enabled",
                    "schema_version",
                    "description",
                    "base_url",
                    "base_url_env",
                    "system_prompt",
                    "temperature",
                    "tool_mode",
                    "max_output_tokens",
                    "visible_in_launcher",
                }
            },
        )
        return self.resolve_profile(profile)

    def _parse_servers(self, path: Path) -> List[MCPServerConfig]:
        data = self._load_json(path)
        if not data:
            return []

        server_entries = data.get("servers") if isinstance(data, dict) else None
        if server_entries is None:
            server_entries = [data]

        result: List[MCPServerConfig] = []
        for index, item in enumerate(server_entries, start=1):
            if not isinstance(item, dict):
                self._add_warning(path, f"MCP server entry #{index} is not a JSON object.")
                continue
            if any(not item.get(field) for field in ("id", "label", "transport")):
                self._add_warning(
                    path,
                    f"MCP server entry #{index} is missing one or more required fields: id, label, transport.",
                )
                continue

            result.append(
                MCPServerConfig(
                    id=str(item["id"]),
                    label=str(item["label"]),
                    transport=str(item["transport"]).lower(),
                    enabled=bool(item.get("enabled", False)),
                    schema_version=str(item.get("schema_version", "1.0")),
                    description=str(item.get("description", "")),
                    command=item.get("command"),
                    command_env=item.get("command_env"),
                    args=[str(argument) for argument in item.get("args", [])],
                    working_directory=item.get("working_directory"),
                    env={str(key): str(value) for key, value in item.get("env", {}).items()},
                    env_refs={
                        str(key): str(value)
                        for key, value in item.get("env_refs", {}).items()
                    },
                    url=item.get("url"),
                    headers_env={
                        str(key): str(value)
                        for key, value in item.get("headers_env", {}).items()
                    },
                    headers={
                        str(key): str(value)
                        for key, value in item.get("headers", {}).items()
                    },
                    startup_timeout_seconds=int(item.get("startup_timeout_seconds", 20)),
                    request_timeout_seconds=int(item.get("request_timeout_seconds", 30)),
                    source_path=str(path),
                    display_source_path=self.to_display_path(path),
                )
            )

        return result

    def _load_json(self, path: Path) -> Optional[Dict[str, Any]]:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            self._add_warning(path, f"Invalid JSON: {exc}")
            return None

    def _add_warning(self, path: Path, message: str) -> None:
        display_path = self.to_display_path(path)
        self._warnings.append(
            {
                "path": str(path),
                "display_path": display_path,
                "message": message,
            }
        )
        logger.warning("%s: %s", display_path, message)
