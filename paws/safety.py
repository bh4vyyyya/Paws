"""Safety helpers for workspace confinement, previews, and output limits."""

from __future__ import annotations

import difflib
from pathlib import Path


class WorkspaceError(ValueError):
    """Raised when a path escapes the allowed workspace or hits a protected area."""


def resolve_workspace_path(
    workspace_root: Path,
    raw_path: str,
    *,
    for_write: bool = False,
) -> Path:
    """Resolve a user/model path strictly inside ``workspace_root``."""
    if not raw_path or not raw_path.strip():
        raise WorkspaceError("Path cannot be empty.")

    root = workspace_root.resolve()
    candidate = Path(raw_path)
    resolved = candidate.resolve() if candidate.is_absolute() else (root / candidate).resolve()

    if not resolved.is_relative_to(root):
        raise WorkspaceError(f"Path '{raw_path}' escapes workspace '{root}'.")

    rel_parts = resolved.relative_to(root).parts
    if for_write and rel_parts and rel_parts[0] == ".git":
        raise WorkspaceError("Writing inside '.git' is blocked for safety.")

    return resolved


def format_relative_path(workspace_root: Path, target: Path) -> str:
    """Return a clean workspace-relative path string."""
    rel = target.resolve().relative_to(workspace_root.resolve())
    return "." if str(rel) == "." else rel.as_posix()


def format_write_preview(
    workspace_root: Path,
    target: Path,
    new_content: str,
    *,
    max_lines: int = 40,
) -> str:
    """Build a unified diff (for existing files) or content preview (for new files)."""
    rel_name = format_relative_path(workspace_root, target)
    new_lines = new_content.splitlines(keepends=True)

    if target.exists() and target.is_file():
        old_text = target.read_text(encoding="utf-8", errors="replace")
        old_lines = old_text.splitlines(keepends=True)
        diff_lines = list(
            difflib.unified_diff(
                old_lines,
                new_lines,
                fromfile=f"a/{rel_name}",
                tofile=f"b/{rel_name}",
                n=3,
            )
        )
        if not diff_lines:
            return f"[no content changes for {rel_name}]"
        lines = [line.rstrip("\r\n") for line in diff_lines]
    else:
        lines = [f"[new file: {rel_name}]"]
        lines.extend(line.rstrip("\r\n") for line in new_lines)

    if len(lines) > max_lines:
        omitted = len(lines) - max_lines
        lines = lines[:max_lines] + [f"... ({omitted} more lines omitted)"]

    return "\n".join(lines)


def truncate_output(text: str, max_chars: int = 8000) -> str:
    """Cap long tool output while preserving both start and end context."""
    if len(text) <= max_chars:
        return text

    head_size = max_chars // 2
    tail_size = max_chars - head_size
    omitted = len(text) - max_chars
    return (
        f"{text[:head_size]}\n"
        f"... [{omitted} characters truncated] ...\n"
        f"{text[-tail_size:]}"
    )
