"""Unified diff generation utilities for WasteZero AI."""

from __future__ import annotations

import difflib


def make_unified_diff(file_path: str, original: str, patched: str) -> str:
    """Return a git-compatible unified diff between original and patched text."""
    orig_lines = original.splitlines(keepends=True)
    new_lines = patched.splitlines(keepends=True)
    if orig_lines and not orig_lines[-1].endswith("\n"):
        orig_lines[-1] += "\n"
    if new_lines and not new_lines[-1].endswith("\n"):
        new_lines[-1] += "\n"
    diff = difflib.unified_diff(
        orig_lines,
        new_lines,
        fromfile=f"a/{file_path}",
        tofile=f"b/{file_path}",
        n=2,
    )
    return "".join(diff)


def make_new_file_diff(file_path: str, content: str) -> str:
    """Return a unified diff for adding a brand-new file (e.g. .dockerignore)."""
    lines = content.splitlines()
    body = "\n".join(f"+{line}" for line in lines)
    return (
        f"--- /dev/null\n"
        f"+++ b/{file_path}\n"
        f"@@ -0,0 +1,{len(lines)} @@\n"
        f"{body}\n"
    )
