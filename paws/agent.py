"""Core Paws agent loop connecting LLM decisions, approvals, and tools."""

from __future__ import annotations

from paws.llm import LLMClient
from paws.tools import Toolkit
from paws.types import Message, ToolResult
from paws.ui import TerminalUI

DEFAULT_SYSTEM_PROMPT = (
    "You are Paws, a tiny experimental terminal coding agent. "
    "Stay strictly inside the workspace, inspect files before editing, "
    "and keep answers concise."
)


class Agent:
    """Runs the ready -> thinking -> approve? -> execute -> done loop."""

    def __init__(
        self,
        *,
        llm: LLMClient,
        toolkit: Toolkit,
        ui: TerminalUI,
        max_steps: int = 12,
        system_prompt: str = DEFAULT_SYSTEM_PROMPT,
    ) -> None:
        self.llm = llm
        self.toolkit = toolkit
        self.ui = ui
        self.max_steps = max(1, max_steps)
        self.system_prompt = system_prompt
        self.messages: list[Message] = []
        self.reset()

    def reset(self) -> None:
        """Clear conversation history while keeping the system prompt."""
        self.messages = [Message(role="system", content=self.system_prompt)]

    def run_turn(self, user_input: str) -> str:
        """Process one user prompt through tool calls until a final answer."""
        self.messages.append(Message(role="user", content=user_input))

        for step in range(1, self.max_steps + 1):
            self.ui.show_thinking(step)
            response = self.llm.complete(self.messages, self.toolkit.definitions())

            assistant_msg = Message(
                role="assistant",
                content=response.content,
                tool_calls=list(response.tool_calls),
            )
            self.messages.append(assistant_msg)

            if not response.tool_calls:
                self.ui.show_done(response.content)
                return response.content

            for call in response.tool_calls:
                self.ui.show_tool_call(call.name, call.arguments)
                if self.toolkit.requires_approval(call.name):
                    preview = self.toolkit.preview_action(call.name, call.arguments)
                    if not self.ui.ask_approval(call.name, preview):
                        result = ToolResult(
                            ok=False,
                            output=f"User denied permission for '{call.name}'.",
                        )
                    else:
                        result = self.toolkit.execute(call.name, call.arguments)
                else:
                    result = self.toolkit.execute(call.name, call.arguments)

                self.ui.show_tool_result(call.name, result)
                self.messages.append(
                    Message(
                        role="tool",
                        tool_call_id=call.id,
                        name=call.name,
                        content=result.output,
                    )
                )

        limit_msg = f"Stopped after reaching max_steps ({self.max_steps})."
        self.ui.show_error(limit_msg)
        return limit_msg
