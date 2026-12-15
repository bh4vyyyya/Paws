"""Core message, tool, and response data types for Paws."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

Role = Literal["system", "user", "assistant", "tool"]


@dataclass(frozen=True)
class ToolCall:
    """Represents a single tool invocation requested by a model."""

    id: str
    name: str
    arguments: dict[str, Any] = field(default_factory=dict)


@dataclass
class Message:
    """Represents one turn in the conversation history."""

    role: Role
    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_call_id: str | None = None
    name: str | None = None


@dataclass(frozen=True)
class ToolDefinition:
    """Schema metadata describing a tool exposed to the model."""

    name: str
    description: str
    parameters: dict[str, Any]
    requires_approval: bool = False


@dataclass(frozen=True)
class ToolResult:
    """Outcome of running a tool."""

    ok: bool
    output: str


@dataclass(frozen=True)
class LLMResponse:
    """Structured response returned by an LLM backend."""

    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
