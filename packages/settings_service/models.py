from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass(slots=True)
class AIProfile:
    id: str
    label: str
    provider: str
    model: str
    api_key_env: str = ""
    api_key: str = ""
    enabled: bool = True
    schema_version: str = "1.0"
    description: str = ""
    base_url: Optional[str] = None
    base_url_env: Optional[str] = None
    system_prompt: str = ""
    temperature: float = 0.2
    tool_mode: str = "auto"
    max_output_tokens: int = 2048
    visible_in_launcher: bool = True
    source_path: str = ""
    display_source_path: str = ""
    resolved_api_key: str = ""
    resolved_base_url: Optional[str] = None
    extra: Dict[str, Any] = field(default_factory=dict)

    @property
    def has_api_key(self) -> bool:
        return bool(self.resolved_api_key)

    def masked_dict(self) -> Dict[str, Any]:
        data = {
            "id": self.id,
            "label": self.label,
            "provider": self.provider,
            "model": self.model,
            "enabled": self.enabled,
            "description": self.description,
            "tool_mode": self.tool_mode,
            "temperature": self.temperature,
            "max_output_tokens": self.max_output_tokens,
            "visible_in_launcher": self.visible_in_launcher,
            "api_key_env": self.api_key_env,
            "base_url_env": self.base_url_env,
            "base_url": self.base_url,
            "resolved_base_url": self.resolved_base_url,
            "has_api_key": self.has_api_key,
            "source_path": self.source_path,
            "display_source_path": self.display_source_path,
        }
        data.update(self.extra)
        return data


@dataclass(slots=True)
class MCPServerConfig:
    id: str
    label: str
    transport: str
    enabled: bool = False
    schema_version: str = "1.0"
    description: str = ""
    command: Optional[str] = None
    command_env: Optional[str] = None
    args: List[str] = field(default_factory=list)
    working_directory: Optional[str] = None
    env: Dict[str, str] = field(default_factory=dict)
    env_refs: Dict[str, str] = field(default_factory=dict)
    url: Optional[str] = None
    headers_env: Dict[str, str] = field(default_factory=dict)
    headers: Dict[str, str] = field(default_factory=dict)
    startup_timeout_seconds: int = 20
    request_timeout_seconds: int = 30
    source_path: str = ""
    display_source_path: str = ""

    def summary_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "transport": self.transport,
            "enabled": self.enabled,
            "description": self.description,
            "source_path": self.source_path,
            "display_source_path": self.display_source_path,
        }
