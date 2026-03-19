from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Dict, Mapping, Optional


_PLACEHOLDER_RE = re.compile(r"\$\{([A-Z0-9_]+)\}")


class EnvLoader:
    def __init__(self, env_path: Path):
        self.env_path = env_path
        self.values: Dict[str, str] = {}
        self.reload()

    def reload(self) -> None:
        self.values = {}
        if not self.env_path.exists():
            return

        for raw_line in self.env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            self.values[key.strip()] = value.strip()

    def get(self, name: str, default: str = "") -> str:
        if name in self.values and self.values[name] != "":
            return self.values[name]
        return os.environ.get(name, default)

    def resolve_placeholders(
        self,
        value: Optional[str],
        extra_values: Optional[Mapping[str, str]] = None,
    ) -> Optional[str]:
        if value is None:
            return None

        def replace(match: re.Match[str]) -> str:
            key = match.group(1)
            if extra_values and key in extra_values:
                return extra_values[key]
            return self.get(key, match.group(0))

        return _PLACEHOLDER_RE.sub(replace, value)
