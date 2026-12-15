"""Single-terminal CLI entrypoint and slash-command handler for Paws."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence

from paws.agent import Agent
from paws.llm import MockLLM
from paws.tools import Toolkit
from paws.ui import TerminalUI


def _handle_slash_command(command: str, agent: Agent, ui: TerminalUI) -> bool:
    """Handle built-in terminal commands. Returns False when user exits."""
    cmd = command.strip().lower()
    if cmd in {"/exit", "/quit"}:
        ui.show_info("Bye!")
        return False

    if cmd == "/help":
        ui.show_info(
            "Commands:\n"
            "  /help     Show this help\n"
            "  /tools    List available tools and approval policy\n"
            "  /history  Show message count in current session\n"
            "  /clear    Reset conversation memory\n"
            "  /exit     Quit Paws\n"
            "\n"
            "Offline mock prompts to try:\n"
            "  list files | read README.md | write demo | run command"
        )
        return True

    if cmd == "/tools":
        lines = ["Available tools:"]
        for tool in agent.toolkit.definitions():
            gate = "requires approval" if tool.requires_approval else "auto"
            lines.append(f"  - {tool.name} ({gate}): {tool.description}")
        ui.show_info("\n".join(lines))
        return True

    if cmd == "/history":
        user_turns = sum(1 for msg in agent.messages if msg.role == "user")
        ui.show_info(f"Session has {len(agent.messages)} messages ({user_turns} user turns).")
        return True

    if cmd == "/clear":
        agent.reset()
        ui.show_info("Conversation cleared.")
        return True

    ui.show_error(f"Unknown command: {command}. Type /help for options.")
    return True


def run_session(
    *,
    workspace: Path | None = None,
    max_steps: int = 12,
    ui: TerminalUI | None = None,
) -> int:
    """Run the interactive single-terminal Paws loop."""
    workspace_root = (workspace or Path.cwd()).resolve()
    terminal_ui = ui or TerminalUI()
    toolkit = Toolkit(workspace_root=workspace_root)
    llm = MockLLM()
    agent = Agent(llm=llm, toolkit=toolkit, ui=terminal_ui, max_steps=max_steps)

    terminal_ui.show_banner(workspace_root, llm.model_name)

    while True:
        user_text = terminal_ui.prompt_user()
        if user_text is None:
            terminal_ui.show_info("Bye!")
            break

        stripped = user_text.strip()
        if not stripped:
            continue

        if stripped.startswith("/"):
            if not _handle_slash_command(stripped, agent, terminal_ui):
                break
            continue

        agent.run_turn(stripped)

    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="paws",
        description="Paws — tiny experimental single-terminal AI agent.",
    )
    parser.add_argument(
        "--workspace",
        type=Path,
        default=Path.cwd(),
        help="Workspace directory Paws is confined to (default: current directory).",
    )
    parser.add_argument(
        "--max-steps",
        type=int,
        default=12,
        help="Maximum model/tool iterations per turn (default: 12).",
    )
    args = parser.parse_args(argv)
    return run_session(workspace=args.workspace, max_steps=args.max_steps)
