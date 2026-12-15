"""Integration tests for the Paws agent loop, approval gate, and CLI."""

from __future__ import annotations

import io
import tempfile
import unittest
from pathlib import Path

from paws.agent import Agent
from paws.cli import run_session
from paws.llm import MockLLM
from paws.tools import Toolkit
from paws.types import LLMResponse, ToolCall
from paws.ui import TerminalUI


class AgentLoopTests(unittest.TestCase):
    def test_read_only_tool_runs_without_approval_prompt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "hello.txt").write_text("hi paws", encoding="utf-8")

            prompts: list[str] = []
            out = io.StringIO()
            ui = TerminalUI(out=out, input_fn=lambda p: prompts.append(p) or "n")
            llm = MockLLM(
                script=[
                    LLMResponse(tool_calls=[ToolCall(id="1", name="read_file", arguments={"path": "hello.txt"})]),
                    LLMResponse(content="Read hello.txt successfully."),
                ]
            )
            agent = Agent(llm=llm, toolkit=Toolkit(root), ui=ui)

            reply = agent.run_turn("read hello.txt")
            self.assertEqual(reply, "Read hello.txt successfully.")
            self.assertEqual(prompts, [])
            self.assertIn("( ^.^ )  done", out.getvalue())

    def test_write_file_requires_and_respects_approval(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = io.StringIO()
            ui = TerminalUI(out=out, input_fn=lambda _: "y")
            llm = MockLLM(
                script=[
                    LLMResponse(
                        tool_calls=[
                            ToolCall(
                                id="1",
                                name="write_file",
                                arguments={"path": "note.txt", "content": "approved!"},
                            )
                        ]
                    ),
                    LLMResponse(content="Created note.txt."),
                ]
            )
            agent = Agent(llm=llm, toolkit=Toolkit(root), ui=ui)
            reply = agent.run_turn("create note.txt")

            self.assertEqual(reply, "Created note.txt.")
            self.assertEqual((root / "note.txt").read_text(encoding="utf-8"), "approved!")
            self.assertIn("( O.O )  approve? (write_file)", out.getvalue())

    def test_denied_command_is_not_executed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = io.StringIO()
            ui = TerminalUI(out=out, input_fn=lambda _: "n")
            llm = MockLLM(
                script=[
                    LLMResponse(
                        tool_calls=[
                            ToolCall(
                                id="1",
                                name="run_command",
                                arguments={"command": "python -c \"open('should_not_exist.txt','w').write('x')\""},
                            )
                        ]
                    ),
                    LLMResponse(content="Understood, skipped command."),
                ]
            )
            agent = Agent(llm=llm, toolkit=Toolkit(root), ui=ui)
            reply = agent.run_turn("run something")

            self.assertEqual(reply, "Understood, skipped command.")
            self.assertFalse((root / "should_not_exist.txt").exists())
            tool_msgs = [m for m in agent.messages if m.role == "tool"]
            self.assertIn("User denied permission", tool_msgs[0].content)

    def test_max_steps_stops_runaway_loop(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = io.StringIO()
            ui = TerminalUI(out=out, input_fn=lambda _: "n")
            llm = MockLLM(
                script=[
                    LLMResponse(tool_calls=[ToolCall(id="1", name="list_files", arguments={})]),
                    LLMResponse(tool_calls=[ToolCall(id="2", name="list_files", arguments={})]),
                    LLMResponse(tool_calls=[ToolCall(id="3", name="list_files", arguments={})]),
                ]
            )
            agent = Agent(llm=llm, toolkit=Toolkit(root), ui=ui, max_steps=2)
            reply = agent.run_turn("loop forever")

            self.assertIn("max_steps (2)", reply)
            self.assertIn("[error]", out.getvalue())

    def test_single_terminal_cli_slash_commands(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            inputs = iter(["/help", "/tools", "/clear", "/exit"])
            out = io.StringIO()
            ui = TerminalUI(out=out, input_fn=lambda _: next(inputs))

            exit_code = run_session(workspace=Path(tmp), ui=ui)
            text = out.getvalue()
            self.assertEqual(exit_code, 0)
            self.assertIn("Available tools:", text)
            self.assertIn("Conversation cleared.", text)
            self.assertIn("Bye!", text)


if __name__ == "__main__":
    unittest.main()
