from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from packages.agent_runtime.chat_service import ChatService
from packages.mcp_gateway.manager import McpWorkspaceManager
from packages.settings_service.config_store import ConfigStore
from packages.settings_service.env_loader import EnvLoader
from packages.settings_service.models import AIProfile
from packages.settings_service.paths import WorkspacePaths

logger = logging.getLogger("LimWorkspace.DesktopAPI")


class LimWorkspaceDesktopAPI:
    def __init__(self) -> None:
        self._paths = WorkspacePaths()
        self._paths.ensure_runtime_dirs()
        self._env_loader = EnvLoader(self._paths.env_file)
        self._config_store = ConfigStore(self._paths, self._env_loader)
        self._mcp_manager = McpWorkspaceManager(self._config_store)
        self._chat_service = ChatService(self._mcp_manager)
        self._profiles: List[AIProfile] = []
        self._messages: List[Dict[str, str]] = []
        self._tool_events: List[Dict[str, Any]] = []
        self._active_profile_id: Optional[str] = None
        self.reload_runtime()

    def get_bootstrap_state(self) -> Dict[str, Any]:
        return self._build_state()

    def get_health(self) -> Dict[str, Any]:
        return self._build_health()

    def build_health(
        self,
        launch_mode: str = "desktop",
        server_url: str = "",
    ) -> Dict[str, Any]:
        return self._build_health(launch_mode, server_url)

    def shutdown(self) -> None:
        self._mcp_manager.disconnect_all()

    def refresh_state(self) -> Dict[str, Any]:
        self.reload_runtime()
        return self._build_state()

    def set_active_profile(self, profile_id: str) -> Dict[str, Any]:
        profile = self._get_profile(profile_id)
        self._active_profile_id = profile.id
        return {"status": "ok", "active_profile_id": self._active_profile_id}

    def connect_server(self, server_id: str) -> Dict[str, Any]:
        summary = self._mcp_manager.connect_server(server_id)
        return {
            "status": "ok",
            "server": summary,
            "state": self._build_state(),
            "health": self._build_health(),
        }

    def disconnect_server(self, server_id: str) -> Dict[str, Any]:
        summary = self._mcp_manager.disconnect_server(server_id)
        return {
            "status": "ok",
            "server": summary,
            "state": self._build_state(),
            "health": self._build_health(),
        }

    def test_server(self, server_id: str) -> Dict[str, Any]:
        summary = self._mcp_manager.connect_server(server_id)
        return {
            "status": "ok",
            "server": summary,
            "tools": self._mcp_manager.get_tool_payloads(),
            "state": self._build_state(),
            "health": self._build_health(),
        }

    def test_profile(self, profile_id: str) -> Dict[str, Any]:
        try:
            profile = self._get_profile(profile_id)
            result = self._chat_service.test_profile(profile)
            return {"status": "ok", "result": result}
        except Exception as exc:
            logger.exception("AI profile test failed.")
            return {"status": "error", "message": str(exc)}

    def send_message(self, text: str) -> Dict[str, Any]:
        message = text.strip()
        if not message:
            return {"status": "error", "message": "Please enter a message first."}

        try:
            profile = self._get_active_profile()
            result = self._chat_service.chat(profile, self._messages, message)
            if result["status"] != "ok":
                return result

            self._messages.append({"role": "user", "content": message})
            self._messages.append(
                {
                    "role": "assistant",
                    "content": result["assistant_message"].strip(),
                }
            )
            self._tool_events.extend(result["tool_events"])
            return {
                "status": "ok",
                "assistant_message": result["assistant_message"],
                "tool_events": result["tool_events"],
                "state": self._build_state(),
            }
        except Exception as exc:
            logger.exception("Chat request failed.")
            return {"status": "error", "message": str(exc)}

    def clear_conversation(self) -> Dict[str, Any]:
        self._messages = []
        self._tool_events = []
        return {"status": "ok", "state": self._build_state()}

    def get_setup_bundle(
        self,
        profile_id: Optional[str] = None,
        server_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        profile = self._resolve_setup_profile(profile_id)
        server = self._resolve_setup_server(server_id)
        return {
            "status": "ok",
            "profile": {
                "id": profile.id if profile else None,
                "path": profile.source_path if profile else "",
                "display_path": profile.display_source_path if profile else "",
                "json_text": self._read_text(Path(profile.source_path)) if profile else "",
            },
            "server": {
                "id": server["id"] if server else None,
                "path": server["source_path"] if server else "",
                "display_path": server.get("display_source_path", "") if server else "",
                "json_text": self._read_text(Path(server["source_path"])) if server else "",
            },
        }

    def save_profile_json(self, json_text: str) -> Dict[str, Any]:
        profile = self._get_active_profile()
        path = Path(profile.source_path)
        self._validate_profile_json(json_text)
        path.write_text(self._pretty_json(json_text), encoding="utf-8")
        self.reload_runtime()
        return {
            "status": "ok",
            "state": self._build_state(),
            "setup": self.get_setup_bundle(),
            "health": self._build_health(),
        }

    def save_server_json(self, server_id: str, json_text: str) -> Dict[str, Any]:
        server = self._resolve_setup_server(server_id)
        if not server:
            raise RuntimeError("No MCP server is configured yet.")
        path = Path(server["source_path"])
        self._validate_server_json(json_text)
        path.write_text(self._pretty_json(json_text), encoding="utf-8")
        self.reload_runtime()
        return {
            "status": "ok",
            "state": self._build_state(),
            "setup": self.get_setup_bundle(),
            "health": self._build_health(),
        }

    def import_legacy_grok_profile(self) -> Dict[str, Any]:
        legacy_path = self._find_legacy_grok_config()
        if not legacy_path:
            raise FileNotFoundError("Legacy Grok config was not found in the expected local workspace.")

        data = json.loads(legacy_path.read_text(encoding="utf-8-sig"))
        profile_entry = next(
            (
                item
                for item in data.get("profiles", [])
                if str(item.get("model", "")).startswith("grok-")
            ),
            None,
        )
        if not profile_entry:
            raise RuntimeError("Legacy Grok profile was not found.")

        target_path = self._paths.user_profile_dir / "dev_xai_grok.local.json"
        target_payload = {
            "schema_version": "1.0",
            "id": "dev-xai-grok",
            "label": "Dev Grok Local",
            "description": "Imported from the legacy Lim Chat local profile.",
            "provider": "xai",
            "model": profile_entry.get("model", "grok-4-1-fast-non-reasoning"),
            "api_key": profile_entry.get("api_key", ""),
            "base_url": profile_entry.get("base_url", "https://api.x.ai/v1"),
            "system_prompt": profile_entry.get("system_prompt", ""),
            "temperature": 0.2,
            "tool_mode": "auto",
            "max_output_tokens": 2048,
            "visible_in_launcher": True,
            "enabled": True,
        }
        target_path.write_text(
            json.dumps(target_payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        self.reload_runtime()
        return {
            "status": "ok",
            "state": self._build_state(),
            "setup": self.get_setup_bundle(),
            "health": self._build_health(),
        }

    def call_tool(
        self,
        tool_name: str,
        arguments_text: str = "{}",
        server_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        try:
            arguments = json.loads(arguments_text or "{}")
            result = self._mcp_manager.call_tool(tool_name, arguments, server_id=server_id)
            event = {
                "tool_name": result["tool_name"],
                "server_id": result["server_id"],
                "server_label": result["server_label"],
                "arguments": arguments,
                "result_preview": result["content_text"][:600],
            }
            self._tool_events.append(event)
            return {"status": "ok", "result": result, "state": self._build_state()}
        except Exception as exc:
            logger.exception("Manual tool execution failed.")
            return {"status": "error", "message": str(exc)}

    def reload_runtime(self) -> None:
        self._env_loader.reload()
        self._config_store.clear_warnings()
        self._profiles = self._config_store.load_profiles()
        server_configs = self._config_store.load_servers()
        self._mcp_manager.set_configs(server_configs)
        # Bring up MCP servers in the background so the UI can render immediately.
        self._mcp_manager.autoconnect_enabled(wait=False)
        if not self._active_profile_id or not any(
            profile.id == self._active_profile_id for profile in self._profiles
        ):
            default_profile = self._pick_default_profile()
            self._active_profile_id = default_profile.id if default_profile else None

    def _build_state(self) -> Dict[str, Any]:
        return {
            "app": {
                "name": "Lim Workspace",
                "stage": "Desktop v0.1",
                "desktop_ready": True,
                "future_targets": ["web", "chrome-extension"],
            },
            "active_profile_id": self._active_profile_id,
            "profiles": [profile.masked_dict() for profile in self._profiles],
            "servers": self._mcp_manager.get_server_states(),
            "tools": self._mcp_manager.get_tool_payloads(),
            "messages": self._messages,
            "tool_events": self._tool_events[-20:],
            "config_warnings": self._config_store.get_warnings()[-20:],
            "config_paths": {
                "public_profiles": self._config_store.to_display_path(self._paths.public_profile_dir),
                "public_mcp": self._config_store.to_display_path(self._paths.public_mcp_dir),
                "local_profiles": self._config_store.to_display_path(self._paths.user_profile_dir),
                "local_mcp": self._config_store.to_display_path(self._paths.user_mcp_dir),
            },
            "setup": self._build_setup_summary(),
        }

    def _build_health(
        self,
        launch_mode: str = "desktop",
        server_url: str = "",
    ) -> Dict[str, Any]:
        label = "Browser v0.1" if launch_mode == "browser-server" else "Desktop v0.1"
        server_states = self._mcp_manager.get_server_states()
        connected_servers = [server for server in server_states if server["status"] == "connected"]
        connecting_servers = [server for server in server_states if server["status"] == "connecting"]
        failed_servers = [server for server in server_states if server["status"] == "error"]
        tool_payloads = self._mcp_manager.get_tool_payloads()
        return {
            "status": "ok",
            "app_name": "Lim Workspace",
            "launch_mode": launch_mode,
            "launch_label": label,
            "server_url": server_url,
            "has_active_profile": bool(self._active_profile_id),
            "mcp": {
                "configured_servers": len(server_states),
                "connected_servers": len(connected_servers),
                "connecting_servers": len(connecting_servers),
                "failed_servers": len(failed_servers),
                "tool_count": len(tool_payloads),
                "connected_server_ids": [server["id"] for server in connected_servers],
                "connecting_server_ids": [server["id"] for server in connecting_servers],
                "failed_server_ids": [server["id"] for server in failed_servers],
            },
        }

    def _pick_default_profile(self) -> Optional[AIProfile]:
        if not self._profiles:
            return None
        for profile in self._profiles:
            if profile.enabled:
                return profile
        return self._profiles[0]

    def _get_profile(self, profile_id: str) -> AIProfile:
        for profile in self._profiles:
            if profile.id == profile_id:
                return profile
        raise KeyError(f"Unknown profile: {profile_id}")

    def _get_active_profile(self) -> AIProfile:
        if not self._active_profile_id:
            raise RuntimeError("No active AI profile is configured.")
        return self._get_profile(self._active_profile_id)

    def _get_primary_server(self) -> Optional[Dict[str, Any]]:
        servers = self._mcp_manager.get_server_states()
        if not servers:
            return None
        selected_id = next(iter(self._mcp_manager.configs), None)
        if selected_id:
            for server in servers:
                if server["id"] == selected_id:
                    return server
        return servers[0]

    def _get_server_state(self, server_id: str) -> Dict[str, Any]:
        for server in self._mcp_manager.get_server_states():
            if server["id"] == server_id:
                return server
        raise KeyError(f"Unknown server: {server_id}")

    def _resolve_setup_profile(self, profile_id: Optional[str]) -> Optional[AIProfile]:
        if profile_id:
            return self._get_profile(profile_id)
        if self._active_profile_id:
            return self._get_active_profile()
        return self._pick_default_profile()

    def _resolve_setup_server(self, server_id: Optional[str]) -> Optional[Dict[str, Any]]:
        if server_id:
            return self._get_server_state(server_id)
        return self._get_primary_server()

    def _build_setup_summary(self) -> Dict[str, Any]:
        profile = self._get_active_profile() if self._active_profile_id else None
        primary_server = self._get_primary_server()
        return {
            "profile_path": profile.display_source_path if profile else "",
            "server_path": primary_server.get("display_source_path", "") if primary_server else "",
            "legacy_import_available": self._find_legacy_grok_config() is not None,
        }

    def _find_legacy_grok_config(self) -> Optional[Path]:
        search_roots = []
        for candidate_root in (self._paths.repo_root.parent, *self._paths.repo_root.parents):
            if candidate_root not in search_roots:
                search_roots.append(candidate_root)

        candidates = []
        for root in search_roots:
            candidates.extend(
                [
                    root / "rpg" / "lim_pack_v5_1" / "lim_chat_pro" / "user_data" / "configs" / "config_pro.json",
                    root / "rpg" / "lim_pack_public_test" / "lim_chat_pro" / "user_data" / "configs" / "config_pro.json",
                ]
            )
        for candidate in candidates:
            if candidate.exists():
                return candidate
        return None

    @staticmethod
    def _read_text(path: Path) -> str:
        if not path.exists():
            return ""
        return path.read_text(encoding="utf-8")

    @staticmethod
    def _pretty_json(json_text: str) -> str:
        return json.dumps(json.loads(json_text), ensure_ascii=False, indent=2)

    @staticmethod
    def _validate_profile_json(json_text: str) -> None:
        data = json.loads(json_text)
        required = ("id", "label", "provider", "model")
        for field in required:
            if not data.get(field):
                raise ValueError(f"Profile JSON is missing '{field}'.")
        if not data.get("api_key") and not data.get("api_key_env"):
            raise ValueError("Profile JSON needs either 'api_key' or 'api_key_env'.")

    @staticmethod
    def _validate_server_json(json_text: str) -> None:
        data = json.loads(json_text)
        servers = data.get("servers", [])
        if not servers:
            raise ValueError("Server JSON needs a non-empty 'servers' list.")
        seen_ids: set[str] = set()
        for index, item in enumerate(servers, start=1):
            if not isinstance(item, dict):
                raise ValueError(f"Server JSON entry #{index} must be an object.")
            for field in ("id", "label", "transport"):
                if not item.get(field):
                    raise ValueError(f"Server JSON entry #{index} is missing '{field}'.")
            server_id = str(item["id"])
            if server_id in seen_ids:
                raise ValueError(f"Server JSON contains a duplicate id: '{server_id}'.")
            seen_ids.add(server_id)
