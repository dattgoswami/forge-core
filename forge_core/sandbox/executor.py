"""CommandExecutor — async subprocess runner with timeout enforcement."""
from __future__ import annotations

import asyncio
import os
import time
from dataclasses import dataclass


@dataclass
class ExecutionResult:
    """Captured result of a shell command execution."""

    stdout: str
    stderr: str
    exit_code: int
    duration_ms: int

    @property
    def passed(self) -> bool:
        return self.exit_code == 0

    def combined_output(self) -> str:
        """Return stdout + stderr combined, useful for display."""
        parts = []
        if self.stdout.strip():
            parts.append(self.stdout)
        if self.stderr.strip():
            parts.append(self.stderr)
        return "\n".join(parts)


class ExecutionTimeout(Exception):
    """Raised when a command exceeds its timeout."""

    def __init__(self, cmd: list[str], timeout_seconds: int) -> None:
        self.cmd = cmd
        self.timeout_seconds = timeout_seconds
        super().__init__(
            f"Command timed out after {timeout_seconds}s: {' '.join(cmd)}"
        )


class CommandExecutor:
    """
    Runs shell commands as async subprocesses with timeout enforcement.

    This is the local execution engine used by forge_core tools when no
    DockerSandbox is active.  DockerSandbox uses its own exec_run path
    but returns the same ExecutionResult type.
    """

    def __init__(
        self,
        cwd: str | None = None,
        timeout_seconds: int = 120,
    ) -> None:
        self.cwd = cwd
        self.timeout_seconds = timeout_seconds

    async def run(
        self,
        cmd: list[str],
        cwd: str | None = None,
        env: dict[str, str] | None = None,
        timeout: int | None = None,
    ) -> ExecutionResult:
        """
        Execute `cmd` and return an ExecutionResult.

        Raises ExecutionTimeout if the command does not complete within
        `timeout` seconds (defaults to self.timeout_seconds).
        """
        effective_cwd = cwd or self.cwd
        effective_timeout = timeout or self.timeout_seconds

        # Merge with current env so PATH etc. are inherited
        effective_env: dict[str, str] | None = None
        if env:
            effective_env = {**os.environ, **env}

        start = time.monotonic()
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                cwd=effective_cwd,
                env=effective_env,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout_bytes, stderr_bytes = await asyncio.wait_for(
                proc.communicate(),
                timeout=float(effective_timeout),
            )
        except asyncio.TimeoutError:
            try:
                proc.kill()
            except ProcessLookupError:
                pass
            raise ExecutionTimeout(cmd, effective_timeout)

        duration_ms = int((time.monotonic() - start) * 1000)
        return ExecutionResult(
            stdout=stdout_bytes.decode("utf-8", errors="replace"),
            stderr=stderr_bytes.decode("utf-8", errors="replace"),
            exit_code=proc.returncode if proc.returncode is not None else -1,
            duration_ms=duration_ms,
        )
