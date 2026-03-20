from __future__ import annotations

import logging
import sys
from pathlib import Path

import webview


REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from apps.desktop.api import LimWorkspaceDesktopAPI


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("LimWorkspace.Desktop")


def main() -> None:
    api = LimWorkspaceDesktopAPI()
    ui_path = REPO_ROOT / "packages" / "desktop_ui" / "web" / "index.html"
    ui_url = f"{ui_path}?desktop=1"
    logger.info("Launching Lim Workspace desktop window from %s", ui_url)
    webview.create_window(
        title="Lim Workspace Desktop",
        url=ui_url,
        js_api=api,
        width=1440,
        height=920,
        resizable=True,
        background_color="#101828",
    )
    webview.start(debug=False)


if __name__ == "__main__":
    main()
