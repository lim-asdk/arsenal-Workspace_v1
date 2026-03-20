from __future__ import annotations

import json
from typing import Any, Dict, List

from openai import OpenAI

from packages.mcp_gateway.manager import McpWorkspaceManager
from packages.settings_service.models import AIProfile


class ChatService:
    def __init__(self, mcp_manager: McpWorkspaceManager):
        self.mcp_manager = mcp_manager

    def test_profile(self, profile: AIProfile) -> Dict[str, Any]:
        client = self._build_client(profile)
        response = client.chat.completions.create(
            model=profile.model,
            messages=[
                {"role": "system", "content": "You are a connection test assistant."},
                {"role": "user", "content": "Reply with READY only."},
            ],
            max_tokens=32,
        )
        content = response.choices[0].message.content or ""
        return {"status": "ok", "message": content.strip()}

    def chat(
        self,
        profile: AIProfile,
        conversation: List[Dict[str, str]],
        user_message: str,
    ) -> Dict[str, Any]:
        client = self._build_client(profile)
        messages = self._build_messages(profile, conversation, user_message)
        tool_events: List[Dict[str, Any]] = []
        openai_tools = (
            self.mcp_manager.build_openai_tools()
            if profile.tool_mode.lower() != "off"
            else []
        )

        for _ in range(4):
            request: Dict[str, Any] = {
                "model": profile.model,
                "messages": messages,
                "max_tokens": profile.max_output_tokens,
            }
            if profile.temperature is not None:
                request["temperature"] = profile.temperature
            if openai_tools:
                request["tools"] = openai_tools
                request["tool_choice"] = "auto"

            response = client.chat.completions.create(**request)
            message = response.choices[0].message

            if not message.tool_calls:
                return {
                    "status": "ok",
                    "assistant_message": message.content or "",
                    "tool_events": tool_events,
                }

            messages.append(
                {
                    "role": "assistant",
                    "content": message.content or "",
                    "tool_calls": [
                        {
                            "id": tool_call.id,
                            "type": "function",
                            "function": {
                                "name": tool_call.function.name,
                                "arguments": tool_call.function.arguments,
                            },
                        }
                        for tool_call in message.tool_calls
                    ],
                }
            )

            for tool_call in message.tool_calls:
                arguments = json.loads(tool_call.function.arguments or "{}")
                tool_result = self.mcp_manager.call_tool(tool_call.function.name, arguments)
                tool_events.append(
                    {
                        "tool_name": tool_call.function.name,
                        "server_id": tool_result["server_id"],
                        "server_label": tool_result["server_label"],
                        "arguments": arguments,
                        "result_preview": tool_result["content_text"][:600],
                    }
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": tool_result["content_text"]
                        or json.dumps(tool_result["content_json"], ensure_ascii=False),
                    }
                )

        return {
            "status": "error",
            "assistant_message": "Tool loop limit reached before the model produced a final answer.",
            "tool_events": tool_events,
        }

    @staticmethod
    def _build_messages(
        profile: AIProfile,
        conversation: List[Dict[str, str]],
        user_message: str,
    ) -> List[Dict[str, str]]:
        messages: List[Dict[str, str]] = []
        system_prompt = profile.system_prompt.strip() or (
            "You are Lim Workspace, a desktop AI assistant. "
            "When the user asks for live data, rankings, market/news updates, "
            "account details, or explicitly names a connected MCP tool, call the "
            "relevant MCP tool instead of answering from general knowledge. "
            "If multiple connected tools are requested, use them before you summarize."
        )
        messages.append({"role": "system", "content": system_prompt})
        for item in conversation[-12:]:
            role = item.get("role", "")
            content = item.get("content", "")
            if role in {"user", "assistant"} and content:
                messages.append({"role": role, "content": content})
        messages.append({"role": "user", "content": user_message})
        return messages

    @staticmethod
    def _build_client(profile: AIProfile) -> OpenAI:
        if not profile.resolved_api_key:
            if profile.api_key_env:
                raise RuntimeError(
                    "Missing API key. Add 'api_key' to the local profile JSON or "
                    f"set the environment variable '{profile.api_key_env}'."
                )
            raise RuntimeError("Missing API key. Add 'api_key' to the local profile JSON.")
        return OpenAI(
            api_key=profile.resolved_api_key,
            base_url=profile.resolved_base_url,
            timeout=90.0,
        )
