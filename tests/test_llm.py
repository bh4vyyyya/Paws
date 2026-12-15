"""Unit tests for the LLM protocol and offline MockLLM."""

from __future__ import annotations

import unittest

from paws.llm import MockLLM
from paws.types import LLMResponse, Message, ToolCall, ToolDefinition


def _sample_tools() -> list[ToolDefinition]:
    return [
        ToolDefinition(name="list_files", description="list", parameters={}),
        ToolDefinition(name="read_file", description="read", parameters={}),
        ToolDefinition(name="write_file", description="write", parameters={}, requires_approval=True),
        ToolDefinition(name="run_command", description="run", parameters={}, requires_approval=True),
    ]


class MockLLMTests(unittest.TestCase):
    def test_scripted_responses(self) -> None:
        llm = MockLLM(
            script=[
                LLMResponse(tool_calls=[ToolCall(id="1", name="list_files", arguments={})]),
                LLMResponse(content="all done"),
            ]
        )
        first = llm.complete([Message(role="user", content="hi")], _sample_tools())
        self.assertEqual(len(first.tool_calls), 1)
        self.assertEqual(first.tool_calls[0].name, "list_files")

        second = llm.complete([Message(role="tool", name="list_files", content="README.md")], _sample_tools())
        self.assertEqual(second.content, "all done")

    def test_demo_triggers_and_tool_observation(self) -> None:
        llm = MockLLM()
        tools = _sample_tools()

        res_read = llm.complete([Message(role="user", content="read README.md")], tools)
        self.assertEqual(res_read.tool_calls[0].name, "read_file")
        self.assertEqual(res_read.tool_calls[0].arguments["path"], "README.md")

        res_write = llm.complete([Message(role="user", content="write demo")], tools)
        self.assertEqual(res_write.tool_calls[0].name, "write_file")

        res_run = llm.complete([Message(role="user", content="run test")], tools)
        self.assertEqual(res_run.tool_calls[0].name, "run_command")

        res_obs = llm.complete(
            [Message(role="tool", name="run_command", tool_call_id="mock_call_1", content="exit_code: 0")],
            tools,
        )
        self.assertIn("Observed result from `run_command`", res_obs.content)


if __name__ == "__main__":
    unittest.main()
