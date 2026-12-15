"""Single-terminal ASCII cat UI for Paws."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Callable, TextIO

from paws.types import ToolResult

CAT_SPRITES: dict[str, tuple[str, str]] = {
    "ready": (" /\\_/\\ ", "( o.o )"),
    "thinking": (" /\\_/\\ ", "( -.- )"),
    "approve": (" /\\_/\\ ", "( O.O )"),
    "done": (" /\\_/\\ ", "( ^.^ )"),
}


def format_cat(state: str, label: str) -> str:
    """Format a two-line ASCII cat status badge."""
    ears, face = CAT_SPRITES.get(state, CAT_SPRITES["ready"])
    return f"{ears}\n{face}  {label}"


class TerminalUI:
    """Handles all input and output within a single terminal session."""

    def __init__(
        self,
        *,
        out: TextIO | None = None,
        input_fn: Callable[[str], str] | None = None,
    ) -> None:
        self.out = out if out is not None else sys.stdout
        self._input_fn = input_fn if input_fn is not None else input

    def _write(self, text: str = "") -> None:
        self.out.write(f"{text}\n")
        self.out.flush()

    def show_banner(self, workspace_root: Path, model_name: str) -> None:
        self._write("=" * 56)
        self._write("  Paws v0.1.0  |  Single-Terminal Agent")
        self._write(f"  Workspace : {workspace_root}")
        self._write(f"  Backend   : {model_name} (offline mock)")
        self._write("  Commands  : /help  /tools  /history  /clear  /exit")
        self._write("=" * 56)

    def prompt_user(self) -> str | None:
        self._write()
        self._write(format_cat("ready", "ready"))
        try:
            return self._input_fn("you > ")
        except (EOFError, KeyboardInterrupt):
            self._write()
            return None

    def show_thinking(self, step: int) -> None:
        self._write()
        self._write(format_cat("thinking", f"thinking (step {step})..."))

    def show_tool_call(self, name: str, arguments: dict[str, Any]) -> None:
        args_text = json.dumps(arguments, ensure_ascii=False)
        self._write(f"  -> tool: {name}({args_text})")

    def ask_approval(self, name: str, preview: str) -> bool:
        self._write()
        self._write(format_cat("approve", f"approve? ({name})"))
        for line in preview.splitlines():
            self._write(f"  | {line}")
        try:
            answer = self._input_fn("  allow? [y/N] > ")
        except (EOFError, KeyboardInterrupt):
            self._write()
            return False
        return answer.strip().lower() in {"y", "yes"}

    def show_tool_result(self, name: str, result: ToolResult) -> None:
        status = "ok" if result.ok else "error"
        lines = result.output.splitlines()
        head = lines[0] if lines else "(no output)"
        if len(lines) > 1:
            self._write(f"  <- {name} [{status}]: {head} (+{len(lines) - 1} lines)")
        else:
            self._write(f"  <- {name} [{status}]: {head}")

    def show_done(self, reply: str) -> None:
        self._write()
        if reply.strip():
            self._write(reply)
            self._write()
        self._write(format_cat("done", "done"))

    def show_info(self, text: str) -> None:
        self._write(text)

    def show_error(self, text: str) -> None:
        self._write(f"[error] {text}")
