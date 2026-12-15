"""LLM backend protocol and offline mock implementation (no API/local model yet)."""

from __future__ import annotations

import re
from typing import Protocol

from paws.types import LLMResponse, Message, ToolCall, ToolDefinition


class LLMClient(Protocol):
    """Minimal contract any future API or local model backend must implement."""

    model_name: str

    def complete(
        self,
        messages: list[Message],
        tools: list[ToolDefinition],
    ) -> LLMResponse:
        """Return either a final assistant message or requested tool calls."""


class MockLLM:
    """Offline mock LLM for developing and testing the Paws agent loop."""

    def __init__(
        self,
        script: list[LLMResponse] | None = None,
        model_name: str = "mock-offline",
    ) -> None:
        self.model_name = model_name
        self._script = list(script) if script is not None else None
        self._call_counter = 0

    def _next_call_id(self) -> str:
        self._call_counter += 1
        return f"mock_call_{self._call_counter}"

    def complete(
        self,
        messages: list[Message],
        tools: list[ToolDefinition],
    ) -> LLMResponse:
        if self._script is not None:
            if not self._script:
                return LLMResponse(content="(mock script finished)")
            return self._script.pop(0)

        if not messages:
            return LLMResponse(content="Ready when you are.")

        last = messages[-1]
        if last.role == "tool":
            tool_name = last.name or "tool"
            return LLMResponse(
                content=(
                    f"[mock] Observed result from `{tool_name}`:\n"
                    f"{last.content}"
                )
            )

        prompt = last.content.strip()
        lower = prompt.lower()
        available = {tool.name for tool in tools}

        if ("list" in lower or "files" in lower) and "list_files" in available:
            return LLMResponse(
                tool_calls=[
                    ToolCall(id=self._next_call_id(), name="list_files", arguments={})
                ]
            )

        read_match = re.search(r"\bread\s+([^\s]+)", prompt, re.IGNORECASE)
        if read_match and "read_file" in available:
            target = read_match.group(1).strip("'\"")
            return LLMResponse(
                tool_calls=[
                    ToolCall(
                        id=self._next_call_id(),
                        name="read_file",
                        arguments={"path": target},
                    )
                ]
            )

        if ("write" in lower or "demo" in lower) and "write_file" in available:
            return LLMResponse(
                tool_calls=[
                    ToolCall(
                        id=self._next_call_id(),
                        name="write_file",
                        arguments={
                            "path": "paws_demo.txt",
                            "content": "hello from paws!\n",
                        },
                    )
                ]
            )

        if "run" in lower and "run_command" in available:
            return LLMResponse(
                tool_calls=[
                    ToolCall(
                        id=self._next_call_id(),
                        name="run_command",
                        arguments={"command": "python --version"},
                    )
                ]
            )

        return LLMResponse(
            content=(
                "[mock-offline] No API or local model is connected yet.\n"
                "Try one of these prompts to test the agent loop:\n"
                "  - list files\n"
                "  - read README.md\n"
                "  - write demo\n"
                "  - run command"
            )
        )
