"""Filesystem tools — read, write, list, diff operations on the local workspace."""
from __future__ import annotations

import asyncio
import difflib
import fnmatch
import os
from pathlib import Path

from forge_core.tools.registry import forge_tool


class DiffApplicationError(Exception):
    """Raised when applying a unified diff fails."""


@forge_tool(
    risk="low",
    description="Read the full text content of a file.",
    category="data",
)
async def read_file(path: str) -> str:
    """Returns the file contents as a UTF-8 string."""

    def _read() -> str:
        return Path(path).read_text(encoding="utf-8")

    return await asyncio.to_thread(_read)


@forge_tool(
    risk="medium",
    description="Write (overwrite) a file with the given content.",
    category="action",
)
async def write_file(path: str, content: str) -> None:
    """Creates parent directories if necessary."""

    def _write() -> None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")

    await asyncio.to_thread(_write)


@forge_tool(
    risk="low",
    description="List files in a directory matching an optional glob pattern.",
    category="data",
)
async def list_files(directory: str, pattern: str = "**/*") -> list[str]:
    """Returns relative paths matching the pattern, sorted alphabetically."""

    def _list() -> list[str]:
        root = Path(directory)
        matches = []
        # rglob() always searches recursively — strip the "**/" prefix if present
        # so "**/*.py" → rglob("*.py"), "**/*" → rglob("*"), "*.py" → rglob("*.py")
        rglob_pattern = pattern[3:] if pattern.startswith("**/") else pattern
        if not rglob_pattern:
            rglob_pattern = "*"
        for p in root.rglob(rglob_pattern):
            if p.is_file():
                try:
                    matches.append(str(p.relative_to(root)))
                except ValueError:
                    matches.append(str(p))
        return sorted(matches)

    return await asyncio.to_thread(_list)


@forge_tool(
    risk="medium",
    description="Apply a unified diff to a file on disk.",
    category="action",
)
async def apply_diff(path: str, diff: str) -> None:
    """
    Applies a unified diff to the file at `path`.
    Prefers the system `patch` command; falls back to a pure-Python applier.
    Raises DiffApplicationError if the patch cannot be applied cleanly.
    """

    async def _via_patch() -> None:
        proc = await asyncio.create_subprocess_exec(
            "patch",
            "--unified",
            path,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await asyncio.wait_for(
            proc.communicate(diff.encode("utf-8")),
            timeout=30.0,
        )
        if proc.returncode != 0:
            raise DiffApplicationError(
                f"patch command failed for {path!r}: {stderr.decode(errors='replace')}"
            )

    def _via_python() -> None:
        p = Path(path)
        original = p.read_text(encoding="utf-8")
        patched = _apply_unified_diff_python(original, diff)
        p.write_text(patched, encoding="utf-8")

    try:
        await _via_patch()
    except FileNotFoundError:
        # `patch` binary not available; fall back to Python implementation
        await asyncio.to_thread(_via_python)


@forge_tool(
    risk="low",
    description="Compute a unified diff between two strings of text.",
    category="data",
)
async def get_file_diff(original: str, modified: str, path: str = "file") -> str:
    """Returns a unified diff string comparing original to modified."""

    def _diff() -> str:
        orig_lines = original.splitlines(keepends=True)
        mod_lines = modified.splitlines(keepends=True)
        diff_lines = list(
            difflib.unified_diff(
                orig_lines,
                mod_lines,
                fromfile=f"a/{path}",
                tofile=f"b/{path}",
            )
        )
        return "".join(diff_lines)

    return await asyncio.to_thread(_diff)


# ---------------------------------------------------------------------------
# Internal
# ---------------------------------------------------------------------------


def _apply_unified_diff_python(original: str, diff: str) -> str:
    """Pure-Python unified diff applier used as the fallback."""
    import re

    orig_lines = original.splitlines(keepends=True)
    patch_lines = diff.splitlines(keepends=True)
    result = list(orig_lines)
    offset = 0
    hunk_re = re.compile(r"^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@")

    i = 0
    while i < len(patch_lines):
        m = hunk_re.match(patch_lines[i])
        if not m:
            i += 1
            continue
        orig_start = int(m.group(1)) - 1  # 0-indexed
        i += 1
        pos = orig_start + offset

        while i < len(patch_lines) and not hunk_re.match(patch_lines[i]):
            line = patch_lines[i]
            if line.startswith("---") or line.startswith("+++"):
                i += 1
                continue
            if line.startswith("-"):
                if pos < len(result):
                    result.pop(pos)
                    offset -= 1
            elif line.startswith("+"):
                result.insert(pos, line[1:])
                pos += 1
                offset += 1
            else:
                pos += 1
            i += 1

    return "".join(result)
