"""DockerSandbox — rootless container lifecycle for isolated code execution."""
from __future__ import annotations

import asyncio
import io
import pathlib
import tarfile
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING

from forge_core.sandbox.executor import ExecutionResult

if TYPE_CHECKING:
    from forge_core.sandbox.snapshot import SandboxSnapshot


class SandboxViolation(Exception):
    """Raised when a write is attempted outside the sandbox workspace."""


@dataclass
class DockerSandbox:
    """
    Manages a rootless Docker container with the repository mounted at /workspace.

    The container is provisioned once per agent run (via async context manager)
    and destroyed on exit.  All write-side operations enforce the workspace
    boundary via _assert_within_workspace(); attempts to write outside raise
    SandboxViolation.

    Network is disabled by default (network="none"). Enable only during the
    dependency install phase.

    Example::

        async with DockerSandbox(repo_path="/tmp/myrepo") as sandbox:
            result = await sandbox.run_tests()
            print(result.stdout)
    """

    repo_path: str
    image: str = "forge-sandbox:latest"
    memory_limit: str = "2g"
    timeout_seconds: int = 300
    network: str = "none"

    def __post_init__(self) -> None:
        self._container: object | None = None
        self._resolved_root = pathlib.Path(self.repo_path).resolve()

    async def __aenter__(self) -> "DockerSandbox":
        self._container = await asyncio.to_thread(self._provision_sync)
        return self

    async def __aexit__(self, *args: object) -> None:
        if self._container is not None:
            await asyncio.to_thread(self._remove_sync)
            self._container = None

    # ------------------------------------------------------------------
    # Execution methods
    # ------------------------------------------------------------------

    async def run_tests(self, filter: str | None = None) -> ExecutionResult:
        cmd = ["pytest", "-x", "--tb=short"]
        if filter:
            cmd += ["-k", filter]
        return await self._exec(cmd)

    async def run_linter(self, paths: list[str] | None = None) -> ExecutionResult:
        cmd = ["ruff", "check", *(paths or ["."])]
        return await self._exec(cmd)

    async def run_type_checker(self, paths: list[str] | None = None) -> ExecutionResult:
        cmd = ["mypy", *(paths or ["."])]
        return await self._exec(cmd)

    async def run(self, cmd: list[str]) -> ExecutionResult:
        """Run an arbitrary command inside the container."""
        return await self._exec(cmd)

    # ------------------------------------------------------------------
    # Filesystem methods (enforce workspace boundary)
    # ------------------------------------------------------------------

    async def write_file(self, path: str, content: str) -> None:
        """Write content to a file inside the workspace (on the host-mounted volume)."""
        self._assert_within_workspace(path)

        def _write() -> None:
            target = pathlib.Path(path)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")

        await asyncio.to_thread(_write)

    async def apply_diff(self, path: str, diff: str) -> None:
        """Apply a unified diff to a file inside the workspace."""
        self._assert_within_workspace(path)

        async def _apply() -> None:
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
                raise SandboxViolation(
                    f"Diff application failed for {path!r}: {stderr.decode(errors='replace')}"
                )

        try:
            await _apply()
        except FileNotFoundError:
            # `patch` binary not available — fall back to Python
            from forge_core.tools.filesystem import _apply_unified_diff_python

            def _py_apply() -> None:
                p = pathlib.Path(path)
                original = p.read_text(encoding="utf-8")
                patched = _apply_unified_diff_python(original, diff)
                p.write_text(patched, encoding="utf-8")

            await asyncio.to_thread(_py_apply)

    async def snapshot(self) -> "SandboxSnapshot":
        """Capture a point-in-time snapshot of the workspace for later restore."""
        from forge_core.sandbox.snapshot import SandboxSnapshot

        return await SandboxSnapshot.capture(self.repo_path)

    # ------------------------------------------------------------------
    # Safety
    # ------------------------------------------------------------------

    def _assert_within_workspace(self, path: str) -> None:
        """
        Resolve symlinks and verify `path` is inside the sandbox workspace.
        Uses pathlib.Path.resolve() to defeat path traversal (e.g. ../../etc).
        """
        try:
            target = pathlib.Path(path).resolve()
        except Exception as exc:
            raise SandboxViolation(f"Cannot resolve path {path!r}: {exc}") from exc

        try:
            target.relative_to(self._resolved_root)
        except ValueError as exc:
            raise SandboxViolation(
                f"Write attempt outside workspace: {path!r} resolves to {target}, "
                f"which is outside {self._resolved_root}"
            ) from exc

    # ------------------------------------------------------------------
    # Docker internals (run synchronously inside asyncio.to_thread)
    # ------------------------------------------------------------------

    def _provision_sync(self) -> object:
        import docker  # type: ignore[import]

        client = docker.from_env()
        container = client.containers.create(
            self.image,
            command="sleep infinity",
            detach=True,
            mem_limit=self.memory_limit,
            network_mode=self.network,
            volumes={
                str(self._resolved_root): {"bind": "/workspace", "mode": "rw"},
            },
            working_dir="/workspace",
            user="sandbox",
        )
        container.start()
        return container

    def _remove_sync(self) -> None:
        try:
            self._container.remove(force=True)  # type: ignore[union-attr]
        except Exception:
            pass

    async def _exec(self, cmd: list[str]) -> ExecutionResult:
        def _run() -> ExecutionResult:
            start = time.monotonic()
            exit_code, output = self._container.exec_run(  # type: ignore[union-attr]
                cmd,
                workdir="/workspace",
                demux=True,
            )
            duration_ms = int((time.monotonic() - start) * 1000)
            stdout_b, stderr_b = output if output else (b"", b"")
            return ExecutionResult(
                stdout=(stdout_b or b"").decode("utf-8", errors="replace"),
                stderr=(stderr_b or b"").decode("utf-8", errors="replace"),
                exit_code=exit_code if exit_code is not None else -1,
                duration_ms=duration_ms,
            )

        return await asyncio.to_thread(_run)
