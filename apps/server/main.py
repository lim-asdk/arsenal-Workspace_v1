from __future__ import annotations

import argparse
from contextlib import asynccontextmanager
import logging
import os
import sys
import threading
from pathlib import Path
from typing import Any, Callable, Dict, Optional

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel


REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from apps.desktop.api import LimWorkspaceDesktopAPI


DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 38761

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("LimWorkspace.Server")


class ProfileSelectionPayload(BaseModel):
    profile_id: str


class ChatPayload(BaseModel):
    text: str


class ProfileJsonPayload(BaseModel):
    json_text: str


class ServerJsonPayload(BaseModel):
    server_id: str
    json_text: str


class ToolCallPayload(BaseModel):
    tool_name: str
    arguments_text: str = "{}"
    server_id: Optional[str] = None


class WorkspaceHttpRuntime:
    def __init__(self) -> None:
        self.api = LimWorkspaceDesktopAPI()
        self.lock = threading.RLock()

    def call(self, func: Callable[..., Dict[str, Any]], *args: Any, **kwargs: Any) -> Dict[str, Any]:
        with self.lock:
            try:
                return func(*args, **kwargs)
            except Exception as exc:
                logger.exception("HTTP API call failed.")
                raise HTTPException(status_code=400, detail=str(exc)) from exc

    def shutdown(self) -> None:
        with self.lock:
            try:
                self.api.shutdown()
            except Exception:
                logger.exception("Failed to disconnect MCP sessions during shutdown.")


runtime = WorkspaceHttpRuntime()


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        yield
    finally:
        runtime.shutdown()


app = FastAPI(
    title="Lim Workspace Browser Server",
    version="0.1.0",
    lifespan=lifespan,
)
ui_dir = REPO_ROOT / "packages" / "desktop_ui" / "web"


@app.get("/api/health")
def get_health(request: Request) -> Dict[str, Any]:
    base_url = str(request.base_url).rstrip("/")
    return runtime.call(runtime.api.build_health, "browser-server", base_url)


@app.get("/api/bootstrap-state")
def get_bootstrap_state() -> Dict[str, Any]:
    return runtime.call(runtime.api.get_bootstrap_state)


@app.post("/api/refresh-state")
def refresh_state() -> Dict[str, Any]:
    return runtime.call(runtime.api.refresh_state)


@app.post("/api/profiles/active")
def set_active_profile(payload: ProfileSelectionPayload) -> Dict[str, Any]:
    return runtime.call(runtime.api.set_active_profile, payload.profile_id)


@app.post("/api/profiles/{profile_id}/test")
def test_profile(profile_id: str) -> Dict[str, Any]:
    return runtime.call(runtime.api.test_profile, profile_id)


@app.post("/api/servers/{server_id}/connect")
def connect_server(server_id: str) -> Dict[str, Any]:
    return runtime.call(runtime.api.connect_server, server_id)


@app.post("/api/servers/{server_id}/disconnect")
def disconnect_server(server_id: str) -> Dict[str, Any]:
    return runtime.call(runtime.api.disconnect_server, server_id)


@app.post("/api/servers/{server_id}/test")
def test_server(server_id: str) -> Dict[str, Any]:
    return runtime.call(runtime.api.test_server, server_id)


@app.post("/api/chat/send")
def send_message(payload: ChatPayload) -> Dict[str, Any]:
    return runtime.call(runtime.api.send_message, payload.text)


@app.post("/api/chat/clear")
def clear_conversation() -> Dict[str, Any]:
    return runtime.call(runtime.api.clear_conversation)


@app.get("/api/setup-bundle")
def get_setup_bundle(
    profile_id: Optional[str] = None,
    server_id: Optional[str] = None,
) -> Dict[str, Any]:
    return runtime.call(runtime.api.get_setup_bundle, profile_id, server_id)


@app.post("/api/setup/profile-json")
def save_profile_json(payload: ProfileJsonPayload) -> Dict[str, Any]:
    return runtime.call(runtime.api.save_profile_json, payload.json_text)


@app.post("/api/setup/server-json")
def save_server_json(payload: ServerJsonPayload) -> Dict[str, Any]:
    return runtime.call(runtime.api.save_server_json, payload.server_id, payload.json_text)


@app.post("/api/setup/import-legacy-grok")
def import_legacy_grok_profile() -> Dict[str, Any]:
    return runtime.call(runtime.api.import_legacy_grok_profile)


@app.post("/api/tools/call")
def call_tool(payload: ToolCallPayload) -> Dict[str, Any]:
    return runtime.call(
        runtime.api.call_tool,
        payload.tool_name,
        payload.arguments_text,
        payload.server_id,
    )

app.mount("/", StaticFiles(directory=str(ui_dir), html=True), name="web")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the Lim Workspace browser/server runtime.")
    parser.add_argument("--host", default=os.environ.get("LIM_WORKSPACE_HOST", DEFAULT_HOST))
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("LIM_WORKSPACE_PORT", DEFAULT_PORT)),
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    logger.info("Launching Lim Workspace browser server on http://%s:%s", args.host, args.port)
    uvicorn.run(
        app,
        host=args.host,
        port=args.port,
        reload=False,
        access_log=False,
        log_level="info",
    )


if __name__ == "__main__":
    main()
