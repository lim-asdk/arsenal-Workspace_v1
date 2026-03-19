from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class WorkspacePaths:
    repo_root: Path = Path(__file__).resolve().parents[2]

    @property
    def env_file(self) -> Path:
        return self.repo_root / ".env"

    @property
    def public_profile_dir(self) -> Path:
        return self.repo_root / "config" / "profiles"

    @property
    def public_mcp_dir(self) -> Path:
        return self.repo_root / "config" / "mcp"

    @property
    def user_data_dir(self) -> Path:
        return self.repo_root / "user_data"

    @property
    def user_profile_dir(self) -> Path:
        return self.user_data_dir / "profiles"

    @property
    def user_mcp_dir(self) -> Path:
        return self.user_data_dir / "mcp"

    @property
    def ui_entry_file(self) -> Path:
        return self.repo_root / "packages" / "desktop_ui" / "web" / "index.html"

    def ensure_runtime_dirs(self) -> None:
        self.user_data_dir.mkdir(exist_ok=True)
        self.user_profile_dir.mkdir(exist_ok=True)
        self.user_mcp_dir.mkdir(exist_ok=True)
