"""Built-in workspace tools for Paws."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from paws.safety import (
    WorkspaceError,
    format_relative_path,
    format_write_preview,
    resolve_workspace_path,
    truncate_output,
)
from paws.types import ToolDefinition, ToolResult

DEFAULT_IGNORED_DIRS = {".git", "__pycache__", ".venv", "venv", "node_modules"}


@dataclass
class _RegisteredTool:
    definition: ToolDefinition
    handler: Callable[..., ToolResult]


class Toolkit:
    """Registry and executor for workspace-scoped tools."""

    def __init__(self, workspace_root: Path, command_timeout: int = 30) -> None:
        self.workspace_root = workspace_root.resolve()
        self.command_timeout = command_timeout
        self._tools: dict[str, _RegisteredTool] = {}
        self._register_defaults()

    def _register(self, definition: ToolDefinition, handler: Callable[..., ToolResult]) -> None:
        self._tools[definition.name] = _RegisteredTool(definition=definition, handler=handler)

    def _register_defaults(self) -> None:
        self._register(
            ToolDefinition(
                name="list_files",
                description="List files and directories inside a workspace path.",
                parameters={
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "Relative directory path (default '.')"},
                        "max_entries": {"type": "integer", "description": "Max entries to return (default 200)"},
                    },
                },
                requires_approval=False,
            ),
            self.list_files,
        )
        self._register(
            ToolDefinition(
                name="read_file",
                description="Read a text file inside the workspace with optional 1-based line range.",
                parameters={
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "Path to file inside workspace"},
                        "start_line": {"type": "integer", "description": "1-based start line (default 1)"},
                        "end_line": {"type": "integer", "description": "1-based inclusive end line"},
                    },
                    "required": ["path"],
                },
                requires_approval=False,
            ),
            self.read_file,
        )
        self._register(
            ToolDefinition(
                name="write_file",
                description="Create or overwrite a text file inside the workspace.",
                parameters={
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "Target file path inside workspace"},
                        "content": {"type": "string", "description": "Full text content to write"},
                    },
                    "required": ["path", "content"],
                },
                requires_approval=True,
            ),
            self.write_file,
        )
        self._register(
            ToolDefinition(
                name="run_command",
                description="Run a shell command inside the workspace directory.",
                parameters={
                    "type": "object",
                    "properties": {
                        "command": {"type": "string", "description": "Shell command to execute"},
                    },
                    "required": ["command"],
                },
                requires_approval=True,
            ),
            self.run_command,
        )

    def definitions(self) -> list[ToolDefinition]:
        """Return schemas for all registered tools."""
        return [entry.definition for entry in self._tools.values()]

    def requires_approval(self, name: str) -> bool:
        """Whether a tool must be confirmed by the user before execution."""
        entry = self._tools.get(name)
        return entry.definition.requires_approval if entry else True

    def preview_action(self, name: str, arguments: dict[str, Any]) -> str:
        """Return a human-readable preview for approval prompts."""
        if name == "write_file":
            raw_path = str(arguments.get("path", ""))
            content = str(arguments.get("content", ""))
            try:
                target = resolve_workspace_path(self.workspace_root, raw_path, for_write=True)
                return format_write_preview(self.workspace_root, target, content)
            except WorkspaceError as exc:
                return f"[blocked path: {exc}]"
        if name == "run_command":
            command = str(arguments.get("command", ""))
            return f"cwd: {self.workspace_root}\ncmd: {command}"
        return f"{name}({arguments})"

    def execute(self, name: str, arguments: dict[str, Any]) -> ToolResult:
        """Invoke a registered tool safely, returning errors as ToolResult."""
        entry = self._tools.get(name)
        if entry is None:
            return ToolResult(ok=False, output=f"Unknown tool: {name}")
        try:
            return entry.handler(**arguments)
        except TypeError as exc:
            return ToolResult(ok=False, output=f"Invalid arguments for '{name}': {exc}")
        except WorkspaceError as exc:
            return ToolResult(ok=False, output=f"Workspace error: {exc}")
        except Exception as exc:  # pragma: no cover - defensive fallback
            return ToolResult(ok=False, output=f"Tool '{name}' failed: {exc}")

    def list_files(self, path: str = ".", max_entries: int = 200) -> ToolResult:
        target = resolve_workspace_path(self.workspace_root, path)
        if not target.exists():
            return ToolResult(ok=False, output=f"Path does not exist: {path}")
        if not target.is_dir():
            return ToolResult(ok=False, output=f"Not a directory: {path}")

        limit = max(1, min(int(max_entries), 1000))
        entries: list[str] = []
        truncated = False

        def walk(current: Path) -> None:
            nonlocal truncated
            if truncated:
                return
            for child in sorted(current.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
                if child.name in DEFAULT_IGNORED_DIRS:
                    continue
                rel = format_relative_path(self.workspace_root, child)
                entries.append(f"{rel}/" if child.is_dir() else rel)
                if len(entries) >= limit:
                    truncated = True
                    return
                if child.is_dir():
                    walk(child)

        walk(target)
        if not entries:
            return ToolResult(ok=True, output="(empty directory)")
        if truncated:
            entries.append(f"... (truncated at {limit} entries)")
        return ToolResult(ok=True, output="\n".join(entries))

    def read_file(
        self,
        path: str,
        start_line: int = 1,
        end_line: int | None = None,
    ) -> ToolResult:
        target = resolve_workspace_path(self.workspace_root, path)
        if not target.exists():
            return ToolResult(ok=False, output=f"File not found: {path}")
        if not target.is_file():
            return ToolResult(ok=False, output=f"Not a file: {path}")

        start = max(1, int(start_line))
        text = target.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        if not lines:
            return ToolResult(ok=True, output="(empty file)")

        end = len(lines) if end_line is None else min(len(lines), int(end_line))
        if end < start:
            return ToolResult(ok=False, output=f"Invalid line range: {start}..{end}")

        numbered = [f"{idx}: {lines[idx - 1]}" for idx in range(start, end + 1)]
        return ToolResult(ok=True, output=truncate_output("\n".join(numbered)))

    def write_file(self, path: str, content: str) -> ToolResult:
        target = resolve_workspace_path(self.workspace_root, path, for_write=True)
        if target.exists() and target.is_dir():
            return ToolResult(ok=False, output=f"Cannot overwrite directory: {path}")

        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(str(content), encoding="utf-8")
        rel = format_relative_path(self.workspace_root, target)
        return ToolResult(ok=True, output=f"Wrote {len(str(content))} characters to {rel}")

    def run_command(self, command: str) -> ToolResult:
        cmd_text = str(command).strip()
        if not cmd_text:
            return ToolResult(ok=False, output="Command cannot be empty.")

        try:
            proc = subprocess.run(
                cmd_text,
                shell=True,
                cwd=self.workspace_root,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.command_timeout,
            )
        except subprocess.TimeoutExpired:
            return ToolResult(
                ok=False,
                output=f"Command timed out after {self.command_timeout}s: {cmd_text}",
            )

        parts = [f"exit_code: {proc.returncode}"]
        if proc.stdout.strip():
            parts.append(f"stdout:\n{proc.stdout.rstrip()}")
        if proc.stderr.strip():
            parts.append(f"stderr:\n{proc.stderr.rstrip()}")
        return ToolResult(ok=proc.returncode == 0, output=truncate_output("\n".join(parts)))
