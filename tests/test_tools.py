"""Unit tests for workspace safety and built-in tools."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from paws.safety import WorkspaceError, format_write_preview, resolve_workspace_path, truncate_output
from paws.tools import Toolkit


class SafetyTests(unittest.TestCase):
    def test_blocks_path_escape(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(WorkspaceError):
                resolve_workspace_path(root, "../outside.txt")
            with self.assertRaises(WorkspaceError):
                resolve_workspace_path(root, str(root.parent / "outside.txt"))

    def test_blocks_writing_inside_git(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(WorkspaceError):
                resolve_workspace_path(root, ".git/config", for_write=True)

    def test_write_preview_diff_and_new_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            new_file = root / "hello.txt"
            self.assertIn("[new file: hello.txt]", format_write_preview(root, new_file, "hi\n"))

            new_file.write_text("line1\nline2\n", encoding="utf-8")
            diff = format_write_preview(root, new_file, "line1\nline2-updated\n")
            self.assertIn("-line2", diff)
            self.assertIn("+line2-updated", diff)

    def test_truncate_output(self) -> None:
        text = "a" * 200
        truncated = truncate_output(text, max_chars=50)
        self.assertIn("characters truncated", truncated)
        self.assertTrue(truncated.startswith("a" * 25))
        self.assertTrue(truncated.endswith("a" * 25))


class ToolkitTests(unittest.TestCase):
    def test_write_read_and_list_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            kit = Toolkit(root)

            write_res = kit.execute("write_file", {"path": "notes/todo.txt", "content": "one\ntwo\nthree\n"})
            self.assertTrue(write_res.ok)

            read_res = kit.execute("read_file", {"path": "notes/todo.txt", "start_line": 2, "end_line": 3})
            self.assertTrue(read_res.ok)
            self.assertEqual(read_res.output, "2: two\n3: three")

            list_res = kit.execute("list_files", {})
            self.assertTrue(list_res.ok)
            self.assertIn("notes/", list_res.output)
            self.assertIn("notes/todo.txt", list_res.output)

    def test_run_command_in_workspace(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            kit = Toolkit(root)
            res = kit.execute("run_command", {"command": "python -c \"print('paw-ok')\""})
            self.assertTrue(res.ok)
            self.assertIn("exit_code: 0", res.output)
            self.assertIn("paw-ok", res.output)

    def test_rejects_escape_in_tools(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            kit = Toolkit(Path(tmp))
            res = kit.execute("read_file", {"path": "../secret.txt"})
            self.assertFalse(res.ok)
            self.assertIn("Workspace error", res.output)


if __name__ == "__main__":
    unittest.main()
