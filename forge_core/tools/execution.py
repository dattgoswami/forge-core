"""Execution tools — run tests, linter, and type checker locally.

All tools invoke via `sys.executable -m <tool>` so they always use the
tools installed in the current Python environment, regardless of PATH.
"""
from __future__ import annotations

import sys

from forge_core.sandbox.executor import CommandExecutor, ExecutionResult
from forge_core.tools.registry import forge_tool


@forge_tool(
    risk="medium",
    description="Run the pytest test suite in a local directory.",
    category="execution",
)
async def run_tests(directory: str, filter: str | None = None) -> ExecutionResult:
    """
    Executes pytest with fail-fast (-x) and short tracebacks.
    Returns an ExecutionResult; .passed is True iff all tests pass.
    """
    executor = CommandExecutor(cwd=directory, timeout_seconds=180)
    cmd = [sys.executable, "-m", "pytest", "-x", "--tb=short"]
    if filter:
        cmd += ["-k", filter]
    return await executor.run(cmd)


@forge_tool(
    risk="low",
    description="Run ruff linter on specified paths (defaults to entire directory).",
    category="execution",
)
async def run_linter(directory: str, paths: list[str] | None = None) -> ExecutionResult:
    executor = CommandExecutor(cwd=directory, timeout_seconds=60)
    cmd = [sys.executable, "-m", "ruff", "check", *(paths or ["."])]
    return await executor.run(cmd)


@forge_tool(
    risk="low",
    description="Run mypy type checker on specified paths (defaults to entire directory).",
    category="execution",
)
async def run_type_checker(directory: str, paths: list[str] | None = None) -> ExecutionResult:
    executor = CommandExecutor(cwd=directory, timeout_seconds=120)
    cmd = [sys.executable, "-m", "mypy", *(paths or ["."])]
    return await executor.run(cmd)


@forge_tool(
    risk="low",
    description="Run ruff formatter (check mode, no writes) on the directory.",
    category="execution",
)
async def check_formatting(directory: str, paths: list[str] | None = None) -> ExecutionResult:
    executor = CommandExecutor(cwd=directory, timeout_seconds=60)
    cmd = [sys.executable, "-m", "ruff", "format", "--check", *(paths or ["."])]
    return await executor.run(cmd)
